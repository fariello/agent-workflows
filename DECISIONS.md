# Decisions Log

Append-only, dated record of significant decisions for the `agent-workflows` repository
(formerly named `ai-coding`; see D27), with the reasoning, alternatives considered, and
trade-offs. Newest entries at the
bottom of each dated section. This log exists so a future maintainer or an LLM with
no prior context can understand not just *what* the project is, but *why* it is the
way it is.

This is the same discipline the `release-review/` framework asks of every project it
reviews (see `release-review/00-run-protocol.md`, "Durable project knowledge and LLM
cold-start orientation"). We hold ourselves to it.

---

## 2026-06-29 - Establishing and hardening the release-review framework

The bulk of this repository's value is `release-review/`: an executable, modular
runbook that an AI coding agent (OpenCode, Antigravity, etc.) follows to perform a
deep pre-release review of *another* repository and leave it materially better. The
following decisions shaped it.

### D1. One canonical copy lives in `ai-coding`; other repos get copies

The framework had drifted across eight project repositories (`fariel.com`,
several consuming repos), each having evolved different improvements.

- **Decision:** Treat `ai-coding/release-review/` as the single source of truth and
  synthesize the best of every divergent copy into it.
- **Alternatives considered:** (a) edit all copies in place - rejected as
  unmaintainable and guaranteeing further drift; (b) start from the single most
  evolved copy - rejected because valuable improvements were scattered across
  several copies.
- **Trade-off:** Other repos' copies are now stale until re-installed from here. We
  accept that in exchange for a coherent canon.

### D2. Generic framework, not project-specific checklists

Some copies (notably `a consuming repo`) had embedded project-specific checklists
(Node/Express/React/SQLite). These are useful as *examples* but wrong for a generic
runbook.

- **Decision:** Keep the canon project-agnostic. Generalize project-specific
  insights into universal concepts (e.g. the "live-interaction-surface" class of
  bugs) and drop hardcoded stack checklists. Section 9 (release execution) was
  rewritten from project-specific (npm/React, PHP/SSH deploy) to a generic,
  derive-the-commands-from-the-repo procedure.
- **Trade-off:** Slightly less turn-key for any one stack; far more broadly correct.

### D3. The eight reviewer personas

- **Decision:** Conduct the review from eight explicit expert viewpoints (QA/QC,
  testing/regression, UI/UX, architect, software engineer, power user, complete
  novice, stakeholder). A finding obvious to one persona is invisible to another;
  the novice and stakeholder views in particular catch usability and
  fitness-for-purpose problems engineers miss.
- **Problem found later & fixed:** "Reason from 8 personas in every section" is a
  large, unforced instruction that weaker models reduce to a token gesture. We
  mapped 2-3 lead personas to each section and added a forcing function (one
  recorded observation per lead persona per section) so the pass is real and
  verifiable without 8x redundant analysis.

### D4. The Fix Bar: fix-by-default, gated by Remediation Risk

Sourced from `.agents/docs/prompts/fix-bar.md`.

- **Decision:** Replace the older "favor high-priority / minimize changes" framing
  with: **fix every finding by default; defer only when the Remediation Risk of the
  fix itself is Medium-High or higher** (the four axes: complexity, usability,
  security, functionality). Severity is for *reporting*; Remediation Risk is for
  *deciding*. Effort/time/token cost are explicitly excluded as reasons to skip.
- **Why:** The executing model is cheap and fast, so "is this important enough to
  fix?" is the wrong question; "is there a strong reason NOT to fix this?" is right.
  This closes the recurring loophole where cheap, safe correctness/usability fixes
  were dropped as "not important enough".
- **Trade-off / guard:** Fix-by-default invites scope creep, so the Complexity axis
  is the explicit counterweight against gold-plating, and over-scope items are
  flagged for removal. The `LIVE`/High data-integrity non-deferral rule overrides
  the Fix Bar (those must be fixed or escalated regardless).

### D5. Run artifacts are committed deliverables

- **Decision:** `repository-review/<RUN_ID>/` (per-phase reports, registers, plans,
  final report) is tracked and committed by default, not git-ignored local notes.
- **Why:** The reasoning trail is as valuable as the changes; making it durable lets
  a later run or person understand what was done and why. It also makes the run
  authoritative state (see D7).
- **Trade-off:** Adds review artifacts to project history; opt-out exists for users
  who want local-only artifacts.

### D6. Memory/resource and live-interaction-surface rigor as first-class

- **Decision:** Treat `MEM` (leaks, unbounded growth, lifetime, concurrency) and
  `LIVE` (resume/idempotency, multi-process coordination, spend/cap accounting,
  fetch completeness, overwrite-of-verified-output) as first-class, with a High
  severity floor and a mandatory non-deferral / release gate for the data-integrity
  class.
- **Why:** These are the defects hermetic unit tests pass over and that cause real
  production incidents; green tests are not evidence of correctness here.

### D7. Authoritative run directory over conversational memory

- **Decision:** `repository-review/<RUN_ID>/` is the authoritative record; TodoWrite
  and chat memory are only live progress aids.
- **Why:** Long multi-step runs degrade if state lives only in context. Externalizing
  state to files makes runs recoverable and (later) enables phase-isolated execution
  (see D11). This was the enabling decision for much of the reliability work.

### D8. Durable cold-start knowledge as a constructive objective

- **Decision:** Make "a no-context engineer or LLM can orient from the project's own
  docs" a first-class objective: establish/maintain intent, philosophy
  (`GUIDING_PRINCIPLES`), architecture (`ARCHITECTURE`/`DESIGN`), and decision
  rationale (`DECISIONS`/ADR) - creating missing docs by default under the Fix Bar,
  respecting the project's existing convention.
- **Why:** Prior versions only audited docs if they existed; a project with no
  rationale docs got a pass, which is the opposite of the goal.

### D9. Mine the conversation for intent - as a guarded secondary source

- **Decision:** When authoring "why" docs, recover intent from the current chat, but
  treat code/tests/existing-docs as authoritative for behavior; verify material
  claims with the user or mark passages "inferred, needs confirmation"; degrade
  gracefully when no history exists; never commit sensitive/ephemeral transcript.
  A bounded exception permits a few high-value questions to the user when intent is
  missing and unrecoverable.
- **Alternative rejected:** Treating chat as authoritative - would manufacture
  fiction and violate the honest-documentation principle.

### D10. Instruction-design hardening for reliable LLM execution

After the feature work, an instruction-design review fixed nine execution hazards,
notably: resolving the `09` filename collision (run artifact renamed
`implementation-plan.md` vs section `09-release-execution.md`); a mandatory
per-section execution loop (re-open the section file rather than work from memory);
de-duplicating the Fix Bar (canonical in `fix-decision-policy.md`); a single
canonical final-report table shape; a cross-cutting ownership map; planning-only
clarifications; and a restart loop guard.

- **Why:** The set had grown to ~15 always-on obligations; density (not context
  size) causes weaker models to silently drop low-salience rules. The fix is
  structural (forcing functions, single sources of truth), not deletion.

### D11. Reliability under model-capability differences (in progress as of this date)

Triggered by the question of whether Opus-class and Gemini-Flash-class models can
both execute the (large) set well.

- **Assessment:** It fits any modern context window many times over; the real risk
  is instruction-following degradation under *density*, worst on fast/small models.
- **Decisions:** (a) move reference material out of the always-read core into
  `reference.md`; (b) tier obligations MUST vs SHOULD so weaker models shed the right
  things first; (c) add a context-assembly ordering rule (front = MUST rules +
  section contract; middle = reference + prior registers; end = active section +
  exit-gate) to exploit recency/primacy and counter "lost in the middle"; (d) add
  per-section context contracts and exit-gate checklists; (e) document an optional
  phase-isolated execution mode (fresh context per audit phase, state carried by the
  run directory), keeping Sections 7 and 8 continuous.
- **Key nuance:** Recency-ordering and re-loading registers fix *instruction
  salience* but not *evidence grounding*. A re-loaded register is a summary, not the
  lived reading of the code. Therefore Sections 7-8 stay continuous, and Section 7
  must **re-open the actual source files cited by High/`LIVE`/`MEM` findings** rather
  than trust summaries.
- **Single instruction set, not a fork:** One set tiered by MUST/SHOULD, rather than
  a separate "lite" variant, to avoid drift between two copies.
- **Progress (2026-06-29):** Step (a) done - `reference.md` created and the
  type-code table, ID examples, and schema/CI lists removed from
  `00-run-protocol.md` (460 to 389 lines), leaving single sources of truth.
- **Completed (2026-06-29):** D11 fully implemented. Added to `00-run-protocol.md`
  an "Execution model" section defining MUST vs SHOULD tiers (with a small fixed
  global MUST set), the context-assembly ordering rule (front = MUST set + Fix Bar
  + section contract; middle = `reference.md` + prior registers; end = active
  section + exit gate), the model-capability expectation (MUST always required,
  SHOULD depth best-effort and honestly scaled on fast/small models), and an
  optional phase-isolated execution mode (fresh context per audit phase, run
  directory carries state, Sections 7-8 kept continuous). Each section file
  (01-09) now opens with a context contract and ends with an exit-gate checklist.
  Section 7 now MUST re-open the actual source files cited by High/`LIVE`/`MEM`
  findings before fixing (grounding mitigation), since a re-loaded register is a
  summary, not the lived reading of the code. README points at all of this.

### D12. The checked-in `release-review.zip`

- **Decision:** Ship a git-tracked zip of the framework plus a conservative Python
  installer, rebuilt whenever the source changes and verified with an installer
  dry-run.
- **Trade-off:** The zip is redundant with the unzipped source and can drift if not
  rebuilt; we accept that for one-step distribution into other repos. (Open future
  option: build it on demand instead of checking it in.)
- **Superseded (2026-06-29):** Reversed. The committed `release-review.zip` was
  removed (`git rm`, not git-ignored) and the installer now copies directly from the
  live `release-review/` + `.opencode/commands/` directories. Reasons: the zip was a
  redundant binary blob that bloated diffs and could not be reviewed, and it had to
  be rebuilt and re-verified after every source change - exactly the drift the
  trade-off warned about. Install-from-directory is correct by construction (no
  drift) and simpler. The "one-step distribution" benefit was illusory: the normal
  path is a git checkout, from which the files are already present. If a detached
  single-file artifact is ever needed, build a zip on demand at release time (e.g. a
  CI/release-tag asset) rather than committing it. While rewriting the installer we
  also fixed a stale bug: it had been adding `repository-review/` to `.gitignore`,
  which contradicts D5/D14 (run artifacts are committed deliverables). The installer
  no longer touches `.gitignore`; it only warns if the target repo ignores
  `repository-review/`.

### D13. Style conventions

- **No em dashes** in the framework Markdown/CSV (a package validation check
  enforces this); use hyphens or rephrase.
- **Numbered artifacts are proper-noun filenames, not a strict sequence:** when the
  implementation plan moved out of the `09` slot, the numbered set became
  `00-08, 10-12` with the plan unnumbered. The gap is intentional and signals the
  move.

### D14. Review scope excludes the framework's own directories

- **Problem:** With `repository-review/` no longer git-ignored (D5) and
  `release-review/` living inside the target repo, a run could review its own
  runbook and its own prior run records - wasting effort, generating findings/`KD`
  docs about the framework, and tempting the agent to edit the very instructions it
  is executing.
- **Decision:** Add a global "Review scope exclusions" rule: `release-review/` and
  `repository-review/` are out of *review* scope (no findings, not counted in
  project size/structure/tests/docs/cold-start), with a self-modification guard
  (never edit `release-review/` during a run; raise runbook concerns as a `DEC`
  note instead). It is an exclusion from *review*, not from *action* - the run still
  creates, writes, and commits `repository-review/<RUN_ID>/` and may read prior run
  records as input.
- **Exception:** if the user explicitly makes the framework itself the subject of
  the review (e.g. the repo that maintains `release-review/`), the exclusion on
  `release-review/` is lifted; `repository-review/` run records stay excluded.
- **Note:** these directories are not git-ignored (they are committed deliverables),
  so the exclusion is an instruction-level rule, not a `.gitignore` effect.

### D15. Installer performs a clean, git-aware sync (prunes stale framework files)

- **Problem:** After D12 the installer copied from the source directory but was
  additive-only: it added/overwrote files and never removed any. A target that had
  an older version of the framework would keep orphaned files when the framework
  renamed or dropped one (e.g. an old section file), so the agent could read stale
  instructions. There was no "clean install".
- **Decision:** Make the installer a clean sync by default. It computes the desired
  file set and prunes framework files in the target that are no longer in the source.
  Pruning is strictly scoped to the framework namespace (`release-review/` and the two
  `.opencode/commands/` wrappers) with defense-in-depth checks; it never touches
  `repository-review/`, user code, or anything outside that namespace, and never
  prunes the authoring/installer files.
- **Git handling:** the installer is git-aware but NEVER commits. Installed files are
  staged with `git add`; pruned tracked files are removed with `git rm` (staged);
  untracked files are written/removed on disk. The user reviews and commits with their
  own message. In a non-Git target it just writes/removes files. Pruned and
  overwritten files are backed up first (timestamped) unless `--no-backup`.
- **Alternatives considered:** (a) prune only with an explicit `--prune` flag -
  rejected because the default would still leave stale instruction files, defeating
  the goal; (b) auto-commit the sync - rejected as too surprising to do inside a
  user's repo; printing a suggested commit and leaving changes staged is the right
  boundary. `--no-prune` remains as an additive-only escape hatch.
- **Trade-off:** prune-by-default deletes files, which is more aggressive; mitigated
  by the strict namespace scope, backups, `--dry-run`, git staging (reviewable before
  commit), and `--no-prune`.

### D16. Generic pre-execution plan reviewer (`plan-review`)

- **Origin:** `<a-consuming-repo>/.agents/prompts/reusable/prompt_ipd_reviewer.md` was a
  strong but RhodyPACT-specific reviewer that checks a proposed Implementation Plan
  Document *before code is written* and revises it in place. Notably, its fix/defer
  gate was an independent re-derivation of our Fix Bar, which is good evidence the
  policy is sound.
- **Decision:** Generalize it into `release-review/plan-review.md` plus a
  `/plan-review` command wrapper - the plan-time sibling of release-review (plan
  review before building; release review before shipping).
- **Reuse over duplication:** the generic version references
  `fix-decision-policy.md` (the Fix Bar) and the eight personas in
  `00-run-protocol.md` instead of inlining its own copy, keeping single-source-of-
  truth. It falls back to applying the rules from memory if those files are absent.
- **Discover, don't hardcode:** a Step 0 discovers the project's guiding principles,
  contributor contract, plan location/format, production stack, and domain
  invariants, replacing RhodyPACT's hardcoded `GP-1..9`, `.agents/plans/` lifecycle,
  procurement edge cases, and Postgres specifics. The generic A-I rubric (data
  integrity, security, scalability, anti-regression, observability, testing, KISS,
  principles, domain invariants) is kept as a checkable baseline.
- **Safety property preserved:** it edits planning documents only, never code.
- **Form factor:** a single prompt, not a modular multi-phase framework, because plan
  review is a lighter job (KISS; the complexity axis of the Fix Bar applied to our own
  tooling). It ships with the framework and is installed/pruned like the other command
  wrappers (added to the installer's `COMMAND_FILES`).

### D17. Restructure into `.agents/workflows/<capability>/` with generated shims and an AGENTS.md pointer

- **Problem:** Two questions converged: (a) "do we keep adding top-level directories
  as we add capabilities (release-review, plan-review, ...)?" and (b) "how do we make
  these runnable across OpenCode, Claude Code, Codex, Antigravity, and plain VSCode
  agents without polluting the repo or duplicating instructions?"
- **Key distinction:** a capability has a tool-agnostic *body* (the runbook/prompt)
  and a per-tool *invocation shim* (the `/command` file). Conflating them is what
  created the "keep adding directories" worry. There is no cross-tool command
  standard; native `/commands` are inherently per-tool. But "read and execute <body>"
  works everywhere and is the universal fallback.
- **Decision:**
  1. Bodies live under `.agents/workflows/<capability>/` - each capability its own
     subdir (even single-file ones), so growth is "new subdir + manifest row", never a
     new top-level dir. Repo root stays clean. (Moved `release-review/` and
     `plan-review/` here from the repo root.)
  2. `.agents/workflows/index.md` is the manifest (a `command | body | description`
     table between markers). It is the single source of the capability list.
  3. The installer (`install-workflows.py`, moved up from inside release-review and
     renamed) reads the manifest and *generates* per-tool shims into
     `.opencode/commands/` and `.claude/commands/`; shims are never hand-maintained.
     Shims accept OpenCode `$ARGUMENTS` (e.g. `/plan-review <plan-path>`).
  4. `AGENTS.md` gets a one-line *pointer* block to the index - never the payload, so
     always-loaded context stays tiny (consistent with keeping reference material out
     of the always-read core).
- **Naming pushback applied:** the parent is `workflows/`, not `commands/` - the
  bodies are workflows; "command" is the per-tool invocation, which lives in each
  tool's own dir. Naming the body dir `commands/` would re-conflate the two.
- **Rejected:** putting the framework (or pointers to all of it) directly into
  `AGENTS.md`/`CLAUDE.md` - those are always-loaded context and would bloat every
  unrelated prompt with tens of thousands of tokens of occasionally-used instructions.
- **Cross-sibling dependency:** `plan-review` references `release-review`'s shared
  policy via `../release-review/...` (relative across siblings), preserving
  single-source-of-truth at the cost of a slightly longer path.
- **Run output unchanged:** `repository-review/<RUN_ID>/` stays at the target repo
  root (it is the project's review record, not agent tooling).
- **Also folded in:** removed the stale one-time `release-review-validation-report.md`
  (superseded by MANIFEST/index and direct installer testing); the scope-exclusion
  rule (D14) now refers to "the framework's own directory wherever installed" instead
  of a hardcoded `release-review/`.

### D18. Single-concern assessment workflows (the `assess-*` family)

- **Goal:** a set of focused workflows that each review/assess/improve ONE concern
  (performance, security, accessibility, UI/UX, self-documentation, documentation,
  functionality, use-cases, edge-cases, bugs, reliability, testing, architecture,
  API design, compatibility, supply-chain, guiding-principles, compliance,
  memory/resources) using the same approaches as release-review, but producing an IPD
  for human approval rather than fixing in place or auto-executing.
- **Where they sit:** between `plan-review` and `release-review` in a pipeline -
  `assess-<concern> -> IPD in pending/ -> plan-review (optional) -> approval ->
  execution`. `release-review` remains the broad, all-concerns, fix-in-place review;
  the assess family is the deep, single-concern, propose-a-plan front end.
- **Architecture - shared harness + lenses (not N standalone prompts):** one
  `assess/assess.md` defines the common protocol (Step 0 discovery, eight personas,
  Fix Bar applied as "what to propose", write a dated IPD into the project's
  pending-plans dir, never execute, report format). Each concern is a thin
  `assess/lenses/<concern>.md` (focus, lead personas, rubric). This avoids duplicating
  the persona/Fix-Bar/IPD preamble across 20 files (the drift trap) and makes adding a
  concern cheap: one lens + one manifest row.
- **Manifest carries the lens:** `index.md` gained an optional `lens` column so many
  commands can share the harness body; the installer (back-compatible with 3-column
  rows) passes the lens into each generated shim ("read and execute the harness,
  applying lens X"). The list we built: the very-high + strong-high tier from the
  exhaustive concern table, 20 lenses total.
- **Compliance is parameterized, not per-regime:** a single `assess-compliance` lens
  discovers (or takes via `$ARGUMENTS`) the applicable regimes (GDPR/CCPA, HIPAA, PCI,
  SOC2/ISO, accessibility law, responsible-AI, ...) rather than many near-empty
  regime-specific workflows. WCAG stays its own `assess-accessibility` lens because it
  is broad (any UI) and deep. The compliance lens is explicit that it assesses
  technical conformance signals, not legal advice, and separates "repo can fix" from
  "org-level control".
- **Never auto-execute:** every assessment writes an IPD with an explicit approval +
  execution gate and stops. Output location is discovered (the project's plan
  convention) or defaults to `.agents/plans/pending/`. `repository-review/` run output
  is unaffected.
- **Rejected:** composite "do 8+9 together" convenience workflows (the pipeline lets a
  user just run two), and a single `/assess <concern>` argument-only command (loses
  discrete discoverable `/assess-security` etc. slash commands).

### D19. Unified artifact location `workflow-artifacts/<workflow>/<run-id>/`, with installer migration

- **Problem:** `repository-review/<RUN_ID>/` was named when release-review was the only
  workflow. With a family of workflows (release-review, assess-*), a single
  release-review-centric output directory is misleading.
- **Decision:** Run records go to `workflow-artifacts/<workflow-name>/<RUN_ID>/` at the
  repo root - one timestamped directory per run, namespaced by the workflow that
  produced it. The run ID already encodes `YYYYMMDD-HHMMSS`, so there is no separate
  date level (rejected the deeper `.../<workflow>/YYYYMMDD/<run-id>/` form as redundant).
- **At the root, not under `.agents/`:** `.agents/` is agent *tooling/configuration*;
  run *outputs* are review evidence about the project. Keeping outputs at the root
  preserves a clean boundary (`.agents/` = tooling, `workflow-artifacts/` = outputs,
  your code = the rest) and keeps the scope-exclusion rule simple (exclude
  `.agents/workflows/` and `workflow-artifacts/`). IPDs are the middle case and stay in
  `.agents/plans/pending/` (a living, team-owned, lifecycle'd plan, established
  convention), not in `workflow-artifacts/`.
- **Volume:** deferred retention. One subdir per run is harmless (dozens/year);
  add retention/archival only if real volume appears (avoid premature complexity).
- **Migration of legacy repos (the install-time story):** the installer now detects a
  pre-restructure layout and migrates it, staged and reviewable, never committed:
  - Pre-D17: removes the old root `release-review/` framework dir (the new copy is
    installed under `.agents/workflows/`), backed up first.
  - Pre-D19: `git mv`s old `repository-review/<RUN_ID>/` run records into
    `workflow-artifacts/release-review/` so committed history moves (renames) rather
    than being lost. We chose to migrate historical artifacts (not just leave them) for
    a consistent end state; git rename detection preserves history.
  - Guarded so it never fires on the framework's own repo (`is_self`) or a repo already
    on the new layout; reports exactly what it moved/removed; honors `--dry-run`.
- **Verified** on a simulated legacy repo: artifacts moved as git renames, old root
  framework staged for deletion, user code and new install intact; and confirmed no
  false migration on ai-coding itself or a fresh new-layout repo.

### D20. Cybersecurity assessment lenses + an honest compliance-readiness lens

- **Request:** workflows for ransomware mitigation, intrusion detection, data
  exfiltration, broader cybersecurity, and readiness assessment for FIPS /
  NIST 800-171 / CMMC L2 federal regimes.
- **Key distinction (drove the design):** these split into two groups with very
  different feasibility for a repo-scoped, static, agent-driven assessment.
  1. **Security engineering practices** are partly repo-assessable - a codebase
     contains the building blocks (egress paths, security logging, backup/immutability,
     least privilege, integrity checks). Built as five new `assess-*` lenses:
     `data-exfiltration`, `intrusion-detection`, `ransomware-resilience`,
     `threat-model` (broad defense-in-depth, complementing the focused `security`
     lens), and `logging-audit` (foundational, cross-referenced by the others).
  2. **Formal compliance regimes (FIPS, NIST 800-171's 110 controls, CMMC L2)** are
     *mostly organizational/operational* - policies, training, physical security, IR
     processes, assessor evidence - none of which live in a repo. A repo agent can see
     only a thin technical slice.
- **Decision on Group 2 - build it, but as an HONEST readiness assessor, never a
  "compliance checker":** one parameterized `assess-compliance-readiness` lens with
  per-regime control catalogues. Non-negotiable honesty constraints baked into the
  lens: it states it is NOT a certification/audit/assessor-substitute; classifies every
  control as repo-verifiable / repo-partial / org-level-out-of-scope / N/A with
  evidence; **never emits an overall "compliant"/"ready" verdict**; and recommends a
  qualified human assessment (e.g. C3PAO for CMMC). In a federal/CUI context, a
  repo-scan that printed "CMMC L2 ready" would be actively harmful; under-claiming is
  the safe default.
- **Why not separate per-regime workflows:** one parameterized lens (regime via
  `$ARGUMENTS`) with internal FIPS / 800-171 / CMMC-L2 catalogues, consistent with the
  existing parameterized `compliance` lens; avoids many near-duplicate workflows.
- **Architecture:** all six are thin lenses on the existing `assess` harness + manifest
  rows (the cheap-to-extend path D18 was designed for); no new machinery. 29 commands
  total now. They reuse the Fix Bar/personas and emit IPDs for human approval, never
  auto-executing, and consistently route infrastructure/organizational controls to the
  operator as out-of-repo notes.

### D21. Installer updates an existing AGENTS file safely, in place

- **Problem:** the installer wrote the pointer to a root `AGENTS.md`, but a target may
  keep its agent instructions elsewhere (a consuming repo uses `.agents/AGENTS.md`). Writing
  root would create a second, ignored file. Also raised: is modifying a user-owned
  AGENTS file safe, or is it the `echo >> .bashrc` antipattern?
- **Decision - update the existing file, with a disciplined contract:**
  - **Discovery:** prefer an existing candidate (`AGENTS.md`, then `.agents/AGENTS.md`)
    and update that one; create root `AGENTS.md` only if none exists.
  - **Marker-delimited, idempotent:** the installer owns ONLY the region between
    `<!-- AGENT-WORKFLOWS:BEGIN -->` / `END`. A well-formed pair is replaced in place,
    so re-runs never stack blocks (the key difference from append-to-config installers).
  - **Touches only its region:** never reflows or edits the user's own prose.
  - **Fail-safe on malformed markers:** if exactly one well-formed BEGIN..END pair is
    not present (partial/hand-edited), it appends a fresh block rather than risk a
    destructive regex over user text.
  - **Backup first:** backs up the existing file before the first modification (unless
    --no-backup), and stages (never commits).
- **Verified** across four cases: existing `.agents/AGENTS.md` updated (no duplicate
  root file, prose intact); idempotent re-run (one block); malformed marker -> safe
  append with prose preserved; no AGENTS -> root created.

### D22. Generalization/productization review adopted as a lens, not a standalone workflow

- **Origin:** an external, detailed review prompt for making a repository more generic,
  extensible, configurable, and administrable (reuse across organizations, tenants, and
  deployments) was proposed for inclusion. It was a strong statement of the concern but
  ~700 lines of prose with its own personas, method, output format, and constraints.
- **Decision:** adopt its substance as a single lens,
  `assess/lenses/generalization.md`, on the shared `assess` harness, wired via one
  `index.md` manifest row and the generated `/assess-generalization` shims. Do not
  import it as a standalone workflow.
- **Why:** the harness already owns the personas, the Fix Bar, the IPD template, and the
  output format. Importing the full prompt would duplicate all of that (violating P8,
  single source of truth) and add bloat (violating P6, KISS). The prompt's unique value
  is its concern framing and rubric, which distill to a peer-sized (~45-line) lens. This
  is exactly the "a new lens file plus a manifest row" extension path the family was
  designed for (P7, solve the general case).
- **Boundary:** `generalization` is the reuse/productization sibling of the
  `architecture` lens (structural soundness); it cross-references and defers to
  `security` for authorization and secrets. Stated in the lens and docs so users know
  which to run.
- **Trade-off:** the concern overlaps `architecture` at the edges (configurability,
  extensibility). Accepted, because the center of gravity (de-hardcoding org-specific
  assumptions, config architecture, admin/operability, clean handoff) is distinct and
  was previously unserved; the boundary note manages the overlap.

### D23. Installer updates framework files by default; `--force` removed

- **Problem:** the installer refused to overwrite any framework file that differed from
  the source unless `--force` was passed, aborting the whole sync. But "the target file
  differs" is the normal case for an *update* (e.g. `index.md` after a new lens ships
  upstream), so the ordinary update path required `--force`. That trained users to pass
  `--force` reflexively, and it was internally inconsistent with D15, which already
  *prunes* (deletes) stale framework files by default.
- **Decision:** framework-namespace files are updated in place by default. A differing
  file is overwritten (backed up first unless `--no-backup`) rather than treated as a
  conflict, and `--force` is **removed entirely**. The only remaining hard error is a
  directory where a file must go, which still aborts with a clear message.
- **Why it is safe (same mitigations as D15's prune-by-default):** strict framework
  namespace scope, timestamped backups on by default, `--dry-run` to preview, and git
  staging (never commit) so the user reviews before committing. Overwriting a stale
  framework file is strictly safer than deleting one, which D15 already does by default.
- **Backup-gate fix:** the backup previously fired only when `--force` was set. With
  overwrite-by-default, the backup condition was changed to run on every overwrite
  unless `--no-backup`, so the default path is never a silent, un-backed-up overwrite.
- **User-owned surface unaffected:** the `AGENTS.md` prose region keeps its careful,
  marker-delimited, idempotent handling (D21). Only framework-owned files (everything
  under `.agents/workflows/` plus the generated shims) update by default.
- **Trade-off:** removing `--force` is a (tiny) CLI breaking change; a script passing
  it will error. Accepted: it had no remaining purpose once framework files update by
  default, and leaving a no-op flag would mislead. `--no-prune` and `--no-backup` are
  unchanged.

### D24. Installer skips Python build cruft and ignores its own backups dir

- **Problem (found while updating a target repo):** the installer copies every file
  under the source `.agents/workflows/` via `rglob`, so a stray `__pycache__/*.pyc`
  (e.g. from running `python3 -m py_compile` on the installer) would be installed into
  every target. Separately, the installer's own backup dir
  (`.agent-workflows-installer-backups/`) was left untracked in the target and could be
  committed accidentally by `git add -A`.
- **Decision (two hygiene fixes):**
  - **Skip build cruft:** a single shared `is_ignored_source_path` helper excludes
    `__pycache__` components and `.pyc`/`.pyo` files (alongside the installer's own
    files and `:Zone.Identifier`). It is applied at BOTH filesystem-walk sites (the
    source-collect walk and the prune walk) so the install set and the prune set cannot
    diverge. Applying it to the prune walk matters: otherwise a stray target `.pyc`
    would be seen as a stale framework file and deleted.
  - **Ignore the backups dir:** the installer adds `.agent-workflows-installer-backups/`
    to the target's `.gitignore` (idempotently; creating the file if absent). This is a
    deliberate, narrow exception to the installer's "does not modify `.gitignore`"
    posture: it manages only its own local scratch, never user or artifact ignores.
- **Contrast with `workflow-artifacts/`:** run artifacts are committed deliverables, so
  the installer still only *warns* if a target ignores them (D5); it never auto-ignores
  them. Only the local backup scratch is auto-ignored. The two are opposite on purpose.
- **Trade-off:** modifying `.gitignore` at all is a small departure from the previous
  absolute policy; scoped to one self-owned line, idempotent, staged-not-committed, and
  documented, so the risk is negligible.

### D22b. assess-* workflows persist a run record to workflow-artifacts/

- **Gap found:** the `assess-*` workflows produced only the IPD (in the pending-plans
  dir); their report and evidence trail were shown in chat and then lost. This was
  inconsistent with `release-review`, which persists a durable run record, and it meant
  the reasoning behind an assessment was not auditable after the session.
- **Decision:** the assess harness now also writes a lightweight run record to
  `workflow-artifacts/assess-<concern>/<RUN_ID>/` - `report.md` (the full report),
  `findings.csv` (all findings, not just the top ones), `decisions.md` (decisions,
  assumptions, what was intentionally not proposed and why), `evidence.md` (what was
  inspected, for reproducibility), and `ipd-link.md` (cross-link to the IPD). Added
  `templates/run-report.md` and `templates/findings.csv`.
- **Committed by default**, consistent with release-review's artifact policy (D5), and
  out of review scope like other `workflow-artifacts/`.
- **Two outputs, distinct roles:** the IPD (pending-plans dir) is the living proposal
  in the approval/execution lifecycle; the run record (workflow-artifacts) is the
  durable evidence/report of the assessment run. The IPD location is unchanged.
- **Answer to "were they supposed to already?":** no - by original design (D18) the
  IPD was their only durable output; this decision adds the run record to match
  release-review.
- Target repos that already installed the assess workflows must re-run the installer
  to pick up the updated harness and the two new templates.

### D23b. Committed-secrets/PII scanning: a deterministic tool + a lens + a release-review step

- **Gap found:** the workflows treated secrets as a *design habit* ("don't hardcode
  secrets", in the `security` lens) and outward *leakage* (`data-exfiltration`), but
  nothing systematically hunted for secrets/keys/PII/PHI actually **committed** to the
  repo - and crucially nothing scanned **git history**, where a secret removed from HEAD
  still lives and remains compromised.
- **Decision - deterministic tool + LLM judgment, not LLM-crawls-everything:** add
  `assess/tools/scan_secrets.py`, a dependency-free (stdlib), strictly read-only,
  redacting scanner of the working tree AND git history. It detects secrets
  (API/cloud/SaaS keys, PEM private keys, JWTs, tokens, passwords, connection strings,
  high-entropy strings, sensitive filenames) and PII/PHI (SSN, Luhn-checked cards,
  email, phone, IBAN). The tool does the exhaustive crawl; the LLM triages false
  positives and severity. Findings are CANDIDATES, never verdicts.
- **Safety properties (a scanner is itself a data hazard):** read-only (never rotates/
  purges/writes to the repo), no network, redacts every match to a masked preview so
  the report/artifact never becomes a new leak, bounded (size caps, binary skip,
  `--max-commits`/`--since`).
- **Prefer mature tools; recommend installing them:** if `gitleaks`/`trufflehog`/
  `detect-secrets` are present the tool runs and merges them; if absent it prints
  install guidance and the lens/report recommend installing one and adding it to CI.
  The built-in is a dependency-free safety net, explicitly not a replacement.
- **Remediation order is rotate-first:** any confirmed committed secret is assumed
  compromised, so the proposed plan is (1) rotate/revoke at the provider, (2) purge
  from history (`git filter-repo`/BFG - operator action, rewrites history), (3) prevent
  (secret manager, `.gitignore`, pre-commit hook, CI scan). Never surface a raw secret
  value in any artifact/finding/chat.
- **Wiring:** new `assess-secrets` lens (uses the shared harness -> IPD + run record);
  new manifest row; and a **mandatory committed-secrets scan step + exit-gate item in
  release-review Section 02**. Installer preserves the executable bit for tools/scripts.
- Target repos already installed need a re-install to get the tool, lens, and shims.

### D24b. Guided wizard workflows: setup-repo and scaffold (interactive, may change files)

- **Request:** (1) a `setup-repo` "command" that walks the user through best-practices
  and security setup wizard-style, including installing useful tools; (2) a wizard-style
  way for repo owners to add custom assessments/workflows/commands with easy-to-edit
  files.
- **Key design tension resolved:** our workflows are agent-executed instruction files,
  not TUIs. "Wizard" therefore means an **agent-driven conversational wizard** (a `.md`
  that instructs the agent to ask step-by-step and act), not a standalone terminal TUI.
  This fits every agent, needs no new runtime, and - crucially - lets the wizard *reason
  about this specific repo* (stack, what is missing), which a dumb script cannot. For
  the purely mechanical tool installs, a small deterministic helper script does the work
  the wizard orchestrates.
- **setup-repo:** `setup-repo/setup-repo.md` (wizard) + `setup-repo/tools/setup_tools.py`
  (detect/report/install helper). Covers: install the framework, secret scanning (CI +
  local hook + baseline), `.gitignore` hygiene, hygiene files (README/CONTRIBUTING/
  LICENSE/.editorconfig), a stack CI baseline, a pre-commit multi-hook config, dependency
  hygiene, and branch-protection ADVICE (out-of-repo, cannot set from a repo).
  Principles baked in: **ask before each change, idempotent, respect existing, stage
  do-not-commit, never push**; tool installs go through the helper only after
  confirmation and use the platform package manager (no curl-pipe-to-shell).
- **scaffold:** `scaffold/scaffold.md` (wizard) to create a new `assess-*` lens,
  standalone workflow, or command, generate from the existing pattern, add the manifest
  row, and re-run the installer to regenerate shims - the guided form of the D18
  "new subdir + manifest row" extension path. Authoring/meta; edits framework files only.
- **These two are a new KIND:** interactive and file-changing (with consent), unlike the
  `assess-*` reviewers (propose-only) and `release-review` (broad fix-in-place). The
  index/README/ARCHITECTURE call this out so the distinction is clear.
- **Helper install script safety:** read-only detect by default; installs only with an
  explicit `--install NAME` (which the wizard runs only after the user confirms); tries
  the platform's known package managers in order; never downloads-and-pipes to a shell.
- 33 commands total now; dogfooded onto ai-coding.

### D25. Cross-tool support: honest per-tool docs + tailored shim frontmatter; installer end-message

- **Trigger:** two asks - (a) have the installer tell the user to run `/setup-repo` (or
  the equivalent read-and-execute in other tools) at the end; (b) verify this all works
  in Codex/Antigravity/etc. and is documented.
- **Verified reality (against current docs), not assumed:**
  - OpenCode: native `/command` from `.opencode/commands/*.md` (frontmatter uses
    `agent:`). Confirmed.
  - Claude Code: `.claude/commands/*.md` still works, but its frontmatter fields differ
    (`description`, `argument-hint`, `allowed-tools`, ...; NO `agent:`). Commands have
    also been merged into "skills" (`.claude/skills/<name>/SKILL.md`), which Anthropic
    now recommends; the commands form remains supported.
  - Cursor, Codex, Antigravity, VS Code Copilot: **no repo-file slash-command
    mechanism**. They can only use the universal "read and execute <path>" fallback.
  - The universal fallback works in ALL of them, because the bodies are plain Markdown +
    stdlib Python invoked via `python3`. The *substance* is portable by construction;
    only the `/command` convenience is tool-specific.
- **Decisions:**
  1. Installer end-message now recommends the next step in tool-aware form: "OpenCode/
     Claude Code: run /setup-repo" and "other agents: Read and execute
     .agents/workflows/setup-repo/setup-repo.md".
  2. Shim generator tailors frontmatter per tool: `.opencode` keeps `agent: build`;
     `.claude` drops it and adds `argument-hint` (matching Claude Code's documented
     fields). Both remain valid command files.
  3. Documented the truth: added a per-tool "Running a workflow (by tool)" table to
     `index.md` and README, explicitly stating that Cursor/Codex/Antigravity/Copilot use
     the read-and-execute fallback (no native commands), and that AGENTS.md aids
     discovery. ARCHITECTURE's invocation section rewritten to match.
- **Deliberately NOT done (Fix Bar complexity axis):** did not build a Claude Code
  `.claude/skills/` generator. The commands form works and is supported; a second
  generation path is complexity we do not yet need. Revisit if Claude Code deprecates
  `.claude/commands/`.

### D26. setup-repo establishes the plan/IPD lifecycle and is a drift-aware conformance check

- **Gaps found:** (1) `setup-repo` did not establish or document the plan/IPD lifecycle,
  even though the `assess-*`/`plan-review` workflows depend on it - and the convention
  was documented nowhere an agent would pick it up (not in AGENTS.md/CONTRIBUTING). (2)
  `setup-repo` was framed as first-time setup; its behavior on re-run / after a framework
  update was only a vague "idempotent" claim, not an explicit conformance check.
- **Decisions:**
  1. **Plan/IPD lifecycle is a setup step (1b).** setup-repo offers to create
     `.agents/plans/pending/` and a terminal dir (with `.gitkeep`) AND to write a short
     marker-delimited "Plan/IPD lifecycle" contract into `AGENTS.md`/`CONTRIBUTING` so
     ANY coding agent in the repo follows it, not just our workflows. Respects an
     existing convention; never renames.
  2. **Canonical terminal dir = `.agents/plans/executed/`** (matches the original IPD
     "executed" semantics), with `done/` accepted as an alias when a repo already uses
     it (discover-and-respect, do not forcibly rename - so ai-coding keeps its `done/`).
     Updated the assess harness Step 0 and the IPD template to say so.
  3. **setup-repo is explicitly idempotent + drift-aware = a conformance check.** One
     command for fresh setup, re-run, and post-update: it classifies each area
     conformant/partial/missing/outdated against the current baseline, reports the drift
     up front, and only proposes the gaps. If all conformant, it says so and stops.
  4. **Installer nudges conformance after updates:** the end-message detects whether the
     run actually changed/migrated anything and, if so, recommends re-running setup-repo
     as a conformance re-check (not just first-time setup).
- **Deliberately NOT done:** did not rename ai-coding's existing `.agents/plans/done/`
  to `executed/` - the "respect existing" rule applies to our own repo too.

### D27. Repository renamed ai-coding -> agent-workflows

- **Decision:** Renamed the GitHub repository (and its conceptual name) from
  `ai-coding` to `agent-workflows`.
- **Why:** the repo's center of gravity became a coherent, installable framework of
  agent workflows (`release-review`, `plan-review`, the `assess-*` family,
  `setup-repo`, `scaffold`) under `.agents/workflows/`, not a broad grab-bag of
  AI-coding resources. `agent-workflows` names literally what it is, which aligns with
  the honest-naming/precise-description discipline the project itself preaches
  (GUIDING_PRINCIPLES P2). `ai-coding` was too broad and `-toolkit` implied a loose
  collection of tools rather than a workflow system.
- **Scope of the change:** updated the git remote to
  `git@github.com:fariello/agent-workflows.git`; updated forward-looking references in
  README, ARCHITECTURE, and the installer usage/messages. The framework's INTERNAL
  paths (`.agents/workflows/`) are unaffected, so repos that already installed it are
  NOT broken by the rename.
- **History preserved:** earlier DECISIONS entries still say `ai-coding` because that
  was the true name when those decisions were made; per the append-only rule
  (GUIDING_PRINCIPLES P4) they are NOT rewritten. This entry records the rename instead.
- **Local working directory** left as `<repo-root>/` (an earlier local dir name) deliberately (the local dir name
  is independent of the repo/remote name; renaming it would disrupt paths for no
  functional benefit).

### D28. assess-prose: a writing-style assessment for all prose

- **Request:** incorporate the maintainer's nonfiction-prose style guides
  (an internal nonfiction-prose prompt toolkit) into an
  assessment covering all prose (docs, comments, prose in code, UIs, etc.).
- **Decision - a NEW `assess-prose` lens, separate from `assess-documentation`:** the
  documentation lens checks doc *accuracy/completeness*; this checks *how the words
  read* - style/quality - across every prose surface. Different concern, rubric, lead
  personas (an editor's eye), and a far broader target than "the docs". Reusable across
  repos, so a workflow, not a one-off IPD.
- **Source of truth:** distilled the toolkit's operative rules into a framework-owned
  `assess/references/prose-style.md` (mechanical-fingerprint avoidance: openings,
  transitions, sentence structures, prestige/filler words, rhythm/conclusion habits;
  modifier + rhetorical restraint; honest evidence; quiet-force positive model; no em
  dashes), attributed to the origin toolkit. The lens references it rather than
  duplicating the long banned-lists. The executive/board-specific *prompts* were left
  out (task-specific, not universal).
- **Surface-adapted intensity:** the toolkit targets executive/long-form documents, so
  the lens applies the universal rules everywhere but the full quiet-force bar only to
  long-form; it explicitly does NOT impose memo cadence on a code comment or a one-line
  UI string.
- **Two modes (author chooses; default = assess):** assess mode produces an IPD/run
  record leading with systemic patterns (not hundreds of line nits); an opt-in
  interactive mode walks the author through edits and MAY apply accepted changes in
  place. Prose edits are subjective and voice-bearing, so an author-in-the-loop option
  suits it; the lens makes voice preservation a hard constraint ("sanding off character
  is a defect, not an improvement"), echoing the toolkit's own warnings. This is the
  only assess lens that can edit prose in place, and only by explicit per-item consent.
- **Overlap acknowledged:** partly overlaps this repo's own no-em-dash / honest-docs
  principles and `assess-guiding-principles`, but is far more comprehensive and
  generally applicable, which justifies its own lens.

### D29. Local working directory renamed to match the repo (reverses D27's "keep the dir")

- **Reversal:** D27 renamed the GitHub repo to `agent-workflows` but deliberately left
  the local working directory as `<repo-root>/` (an earlier local dir name), arguing the local dir name is
  independent of the repo name. This decision reverses that: the local directory is now
  `<repo-root>/`, matching the repo and remote.
- **Why the reversal:** the name mismatch was a standing footgun. In practice it caused
  a real error - an agent reasoned "the repo is `agent-workflows`, so its files are
  under `<repo-root>/`" and wrote files to a stray path outside the repo. Any
  human or agent is prone to the same slip whenever the dir name and repo name disagree.
  Making dir == repo == remote removes the exception-to-remember and the whole class of
  wrong-path mistakes.
- **Hard rename, no compatibility symlink (deliberate):** a symlink at the old path
  would let stale `the earlier local dir name` references keep working locally, masking exactly the
  forgotten references we want to surface - and it would not help anyone who clones the
  repo fresh (they only get `agent-workflows`). A clean rename surfaces every stale
  reference immediately so it can be fixed.
- **Safe by construction:** a git repo does not depend on its parent directory's name;
  remote, history, and `.git` are path-independent. Verified after the rename: remote,
  HEAD, and working tree intact.
- **Reference cleanup:** forward-looking path references were already `agent-workflows`
  (README install examples, installer, ARCHITECTURE). The only in-repo occurrences of
  `ai-coding` that remain are in DECISIONS.md dated entries and executed plan records,
  which are history and are NOT rewritten (append-only, GUIDING_PRINCIPLES P4). This
  entry supersedes the now-stale "local dir left as the earlier local dir name" statement in D27
  rather than editing D27.

### D30. Installer moved to the repo root

- **Change:** moved `install-workflows.py` and `install-workflows.sh` from
  `.agents/workflows/` to the repo root (`<repo-root>/install-workflows.py`).
- **Why:** the installer is a human-run BOOTSTRAP tool, a different kind of thing from
  everything else in `.agents/workflows/`, which is agent-executed workflow instructions.
  Co-locating them muddied the directory's meaning, and burying the primary entry point
  three levels deep made the main invocation awkward
  (`.../.agents/workflows/install-workflows.py`). An installer is conventionally the
  top-level entry point. It also cleanly separates "things an agent runs" from "the tool
  a human runs to set things up".
- **Code change (not just a move):** `resolve_source_root` previously assumed the script
  sat inside `.agents/workflows/` (source = its own parent). It now derives source =
  `<script dir>/.agents/workflows/`, and `--source` accepts either a repo root
  (resolving the `.agents/workflows` subdir) or that directory directly.
- **Side benefit:** the installer no longer lives under the source tree, so it is
  naturally not part of what gets synced into targets (the old `SOURCE_EXCLUDED_NAMES`
  guard for it is now moot, kept only defensively).
- **Verified:** compiles; default source resolution, `--source <root>`, and
  `--source .../.agents/workflows` all resolve correctly; a full install into a fresh
  temp repo installs the framework + 34 shims and does not copy the installer in.
- **Docs updated:** README (install command + Contents), ARCHITECTURE (tree + prose),
  and the workflow bodies that reference the installer now point to the repo-root
  location and note it is not present inside an installed target repo.

### D31. Command-surface redesign: collapse `/assess-<concern>` into one `/assess <concern>`

- **Change:** replaced the 29 per-concern `/assess-<concern>` commands with a single
  parameterized `/assess <concern> [scope]` command. Executes the command-surface
  redesign IPD (2026-07-04), the `/assess` half only; the `/advise <persona>` half is
  deferred until the advise workflow exists.
- **Why:** 34 commands and growing well past 100 as concerns and personas multiply is an
  unusable slash-command menu and violates KISS. The assess family already shares one
  harness body selected by a lens, so a parameterized command matches the architecture
  exactly. Distinct workflows (release-review, plan-review, setup-repo, scaffold) keep
  their own commands.
- **Mechanism:** the manifest gains a single `assess` row that generates the one command;
  the `assess-<concern>` rows remain as the **concern catalog** (source of truth for each
  concern's lens) but no longer each generate a shim (`is_concern_catalog_row` in
  `install-workflows.py`). The `assess` shim body tells the harness to resolve the first
  argument to a lens (case-insensitive, with curated aliases `a11y`->accessibility,
  `perf`->performance, `deps`/`supply`->supply-chain, and closest-match fallback), and to
  list the concerns and ask when invoked bare.
- **Transition (open Q2, resolved):** the retired per-concern shims are REMOVED on the
  next install, not kept for a deprecation period. The installer's existing prune handles
  this automatically (they are no longer in the generated set); no special-casing needed.
- **Discoverability (sequencing, resolved):** the bare-invocation picker is built into the
  harness NOW so discoverability does not regress while the standalone `/list` catalog
  (the toolkit-discovery IPD) is still pending. The concern table in the README/index
  enumerates the valid `<concern>` values.
- **Aliases (open Q3, resolved):** a small curated alias map PLUS case-insensitive
  fuzzy/closest-match, expressed as harness instructions (LLM-resolved), not code.
- **Unchanged:** no workflow's behavior/content changes; the run-record directory
  convention stays `workflow-artifacts/assess-<concern>/<RUN_ID>/`.
- **Verified:** installer compiles; a fresh install generates exactly 6 shims per tool
  (5 core + `assess`) with the concern-resolution text in the `assess` shim; re-running on
  a legacy install prunes all 29 `/assess-<concern>` shims (`git rm`); the 29 concern
  lenses remain installed as the catalog. Dogfooded on this repo (34 -> 6 shims).
- **Docs updated:** README (quick-start example, assessments section, by-tool table),
  `index.md` (pipeline, cybersecurity/compliance examples, a manifest note documenting the
  `assess`/`assess-<concern>` command/catalog split).

### D32. Toolkit discovery (`/list-workflows`) and framework version stamping

- **Change:** executes the toolkit-discovery-and-version IPD (2026-07-04). Adds (a) a
  `/list-workflows` read-only discovery workflow, (b) a framework `VERSION`, and (c) a
  `--version` flag on `install-workflows.py` and `scan_secrets.py`. Completes the
  discoverability story that D31's command collapse leaned on.
- **Why:** there was no in-agent way to answer "what can this toolkit do, and which
  version is installed here?" - discovery meant reading `index.md` by hand, and that got
  worse once per-concern menu autocomplete went away under `/assess <concern>` (D31).
  Installed copies also carried no version, so neither a user nor `setup-repo`'s
  conformance check could say "you are behind."
- **`/list-workflows` (open Q1, resolved):** named `/list-workflows` (not `/list` or
  `/toolkit`) to avoid colliding with any existing `/list` command in a host tool. It
  READS the manifest (single source of truth) and reports grouped, run-ready output:
  core workflows, the `/assess` concerns (the `assess-<concern>` catalog rows, never as
  separate commands), and personas once they exist; plus the installed version. Optional
  filter argument (`/list-workflows security`, `/list-workflows assess`). Generated from
  the manifest so it cannot drift; read-only (no IPD, no file changes, runs nothing).
- **Version scheme (open Q2, resolved):** date-based `YYYYMMDD-NN` (calendar date plus a
  same-day sequence, e.g. `20260704-01`). Chosen over semver: this is a continuously
  evolving instruction set, not a library with a compatibility contract, so semver would
  overpromise. `NN` disambiguates multiple releases on one day.
- **Version location (open Q3, resolved):** BOTH a `.agents/workflows/VERSION` file (the
  machine source of truth the tools read) AND a `<!-- WORKFLOWS-VERSION: ... -->` header
  line in `index.md` (human/agent-visible when reading the manifest).
- **Installed-version stamping:** the `VERSION` file is copied into each target as part
  of the normal file install (it is not an installer authoring file, so
  `collect_source_members` picks it up automatically). The installed `VERSION` file IS
  the record - no separate state file - so source-vs-installed drift is just comparing
  two `VERSION` files. `read_version()` returns "unknown" when the file is absent (older
  install), and the tools/`/list-workflows` report that honestly.
- **Scope held:** no package registry, no auto-update, no telemetry - just listing plus a
  version string, exactly as the IPD scoped.
- **Verified:** both tools compile; `--version` prints `20260704-01` from source and from
  an installed copy; a fresh install generates 7 shims per tool (adds `list-workflows`),
  copies `VERSION` into the target, and prints the version in the summary. Dogfooded on
  this repo.
- **Docs updated:** README (core-workflows table, discovery hint, versioning bullet +
  `--version` option), `index.md` (version header line), manifest (`list-workflows` row).

### D33. Verification / evidence layer: `/verify` + `run_checks.py` (proof, not prose)

- **Change:** executes the verification-evidence-layer IPD (2026-07-04, the trust-critical
  top priority). Adds a `/verify` workflow and a deterministic helper
  `verify/tools/run_checks.py` that discovers the repo's OWN test/lint/build/type-check
  commands, runs the approved ones, and captures real exit codes/metrics/logs as committed
  evidence. Wires `release-review` and `assess-testing` to CITE that evidence instead of
  self-reporting.
- **Why:** every review/assess claim about tests/lint/build/type-check previously rested on
  the LLM's self-report. An enterprise reviewer will not accept "the agent looked and it is
  fine"; the GO recommendation is only as strong as its evidence. This is what makes the
  rest of the toolkit credible.
- **Command shape (open Q3, resolved):** its own `/verify` command + a reusable
  `run_checks.py`, so `release-review`, `assess`, and CI all share one evidence engine
  (rather than a mode of release-review).
- **Interactivity (open Q1, resolved):** confirm-before-each-check by default, with a
  `--yes` batch mode (CI / trusted). The interactive default DECLINES on no input (never
  runs without an explicit yes).
- **Discovery (open Q2, resolved):** auto-discover from `package.json` scripts, `Makefile`,
  `pyproject.toml`/`tox.ini`, `justfile`, and `.github/workflows/*` - PROPOSE, human
  disposes. `--add` adds a missed command; `--only` narrows categories. CI `run:` steps are
  surfaced as context-only (never auto-run; they often need services/credentials).
- **Safety posture:** allowlist of categories (`test`/`lint`/`build`/`typecheck`) PLUS a
  hard denylist (network/deploy/publish/release/install/push/docker-push/infra-apply/
  destructive) that is NEVER run, even under `--yes`. Unclassified commands are never
  auto-run (need explicit interactive yes; skipped under `--yes`). Each check is
  time-bounded (`--timeout`, default 600s); output captured, not acted upon; no network by
  the tool itself.
- **Stdlib-only,** matching `scan_secrets.py`; `--version`, `--format json|csv|text`,
  `--out`, `--list` (discovery-only).
- **Honesty (non-negotiable):** the result reports `discovered`/`ran`/`passed`/`failed`/
  `timed_out`/`skipped` separately; `all_ran_passed` is true only when at least one check
  ran and every check that ran passed. Skipped/denied/unclassified are NOT passes. Exit
  code: 0 = completed and everything that ran passed (or nothing ran); 1 = a run check
  failed/timed out; 2 = usage error. The exit code reflects only checks actually run.
- **Wiring:** release-review Section 03 (evidence-not-self-report block) and Section 08
  (final validation cites `verify-results.json`; an evidence gate downgrades GO to
  CONDITIONAL GO when relevant checks are unverified); the `assess` testing lens (establish
  pass/fail with evidence; UNVERIFIED with reason otherwise).
- **Scope held:** not a CI system, not its own test runner, no deployment; it runs the
  repo's own checks and records results. Does not write or fix tests.
- **Verified:** helper compiles; on a `package.json` fixture it discovers test/lint/build
  and DENIES deploy/release (even under `--yes`); a passing suite -> exit 0
  `all_ran_passed: true`; a broken test -> `failed: 1`, exit 1, `all_ran_passed: false`; a
  no-checks repo reports honestly with no implied success; interactive default with no
  input declines and runs nothing; metric scraping tightened to avoid false positives from
  version banners (validated against pytest/jest-style output). Fresh install generates 8
  shims/tool (adds `verify`) and copies `run_checks.py`; `--version` works from the
  installed copy. Dogfooded on this repo.
- **Docs updated:** README (core-workflows table, count 6->7), `index.md` (`verify` row).

### D34. `advise` workflow + expert-persona library (interrogate and coach)

- **Change:** executes the advise-workflow-and-personas IPD (2026-07-04). Adds a new
  capability MODE - interactive interrogation and mentoring - as one parameterized
  `/advise <persona>` command (harness + a `personas/` library), mirroring the proven
  assess (harness + lenses) pattern. Activates the `/advise <persona>` half deferred in
  D31 and the personas slot in `/list-workflows` (D32).
- **Why:** the requested "grill me" interrogator and the "spec tutors/experts" are the same
  shape (an expert examines something, asks questions, coaches). A command per expert would
  blow past 100 commands (the sprawl KISS worry); one harness parameterized by a persona
  caps the surface at one while allowing unlimited experts (add a persona file + a manifest
  row). This is a different mode from the eight REVIEW personas: those FIND faults and emit
  a register; advise personas INTERROGATE and MENTOR interactively.
- **Command name (open Q1, resolved):** `/advise` (matches the D31 command-surface design
  and the README; neutral, no known built-in clash). The skeptic persona covers the
  "grill me" role under this neutral name; `/grill-me` is deliberately not used (believed
  to be a Gemini built-in, unverified - avoided regardless).
- **Roster (open Q3, resolved):** all seven built now - `skeptic`, `spec-editor`,
  `architect`, `red-teamer`, `staff-engineer` (mentor), `domain-expert`, `naive-user`.
  Each charter states its questioning style, what "good" looks like from its viewpoint, and
  an explicit "do NOT" guardrail (skeptic not merely contrarian; mentor does not
  rubber-stamp; red-teamer gives no exploit how-tos; etc.) so the voices are genuinely
  distinct. More can be added via `scaffold`.
- **Write behavior (open Q2, resolved):** coaches interactively; MAY edit a planning/prose
  artifact only with per-change consent (editing a plan is allowed, like prose interactive
  mode); defaults to recommending changes; NEVER executes code. Matches the toolkit's
  ask-before-each-change discipline.
- **Run record:** on by default - a `session-summary.md` under
  `workflow-artifacts/advise-<persona>/<RUN_ID>/` (persona, artifact, key questions and
  answers, gaps/risks surfaced, improvements agreed, follow-ups). Consistent with assess/
  verify durability; it is a session record, not an IPD, and gates nothing.
- **Installer generalization:** `is_concern_catalog_row` now matches a `CATALOG_ROW_PREFIXES`
  tuple (`assess-`, `advise-`), so `advise-<persona>` rows are catalog entries (persona
  charters), not commands; a single `advise` row generates the one shim with persona-
  resolution text (aliases: grill/grill-me->skeptic, mentor->staff-engineer,
  red-team/adversary->red-teamer, naive/novice->naive-user, etc.). `/list-workflows` updated
  to surface personas as a real group.
- **Scope held:** no command per persona; personas do not duplicate the review personas'
  fault-finding-register role; roster kept focused and genuinely distinct.
- **Verified:** installer compiles; fresh install generates 9 shims/tool (adds one
  `advise`, no `advise-*`/`assess-*`), copies all 7 persona files, and the `advise` shim
  carries the persona-resolution/picker/alias text. Dogfooded on this repo.
- **Docs updated:** README (core table `/advise` row + a Coaching section + count/prose),
  `index.md` (advise family prose + generalized catalog-collapse note), `/list-workflows`
  persona language.

### D35. Lifecycle workflows: `spec`, `incident`, `release-notes`, `migrate`

- **Change:** executes the lifecycle-workflows IPD (2026-07-04). Adds four distinct
  standalone workflows that fill the enterprise-delivery stages the toolkit under-served,
  so it spans discover -> build -> review -> ship -> operate, not just assess/review.
- **Why:** the toolkit was strong on assess/review but thin at the front of the funnel
  (requirements) and the back (incident, release, migration). These are genuinely distinct
  ACTIVITIES (not concerns or personas), so each warrants its own workflow rather than
  folding into the assess/advise families.
- **Scope (open Q1, resolved):** build all four now (each is a bounded, guided workflow on
  established patterns), rather than shipping only `spec` first.
- **Names (open Q2, resolved):** `spec`, `incident`, `release-notes`, `migrate` (short,
  consistent with `assess`/`verify`/`advise`), not the wordier `draft-spec`/`post-mortem`/
  `changelog`/`migration-plan`.
- **release-notes placement (open Q3, resolved):** its own `/release-notes` command (a
  reusable notes/versioning step), NOT folded into release-review Section 9 - which now
  REFERENCES it in its "Finalize, version, and commit" step.
- **Behavior:** guided/ask-first writes to the repo's conventional location.
  - `spec`: produces a reviewable specification (goals/non-goals/users/requirements/
    testable acceptance criteria/constraints/open questions); the PRODUCE half opposite
    `/advise spec-editor`'s INTERROGATE half; feeds plan-review.
  - `incident`: a blameless post-mortem (timeline/impact/systemic factors/what went right-
    wrong), emitting follow-up action IPDs into pending/. Explicitly REPO-SCOPED and honest
    that the operator holds the real monitoring/SIEM/on-call data; must not fabricate a
    timeline or root cause.
  - `release-notes`: decides the version bump from the actual changes (detects the repo's
    scheme), drafts the changelog + human notes (assess-prose style, breaking changes
    prominent), updates CHANGELOG/version files with confirmation. NEVER publishes, tags,
    pushes, or deploys.
  - `migrate`: assess-and-plan a high-risk migration - blast radius (evidence-based, cites
    files), invariants that must survive, a staged/reversible plan with characterization
    tests first and per-stage rollback + `verify` checks. Emits an IPD via the assess
    pipeline; does not execute. (The installer's own legacy-layout migration, D17/D19, is
    the archetype.)
  - `incident`+`migrate` emit follow-up IPDs into `.agents/plans/pending/`.
- **Scope held:** not project management, ticketing, roadmapping, or actual CI/CD/deploy
  execution. `release-notes` drafts + bumps but does not publish; `incident` structures a
  post-mortem but does not monitor; `migrate` plans but does not execute.
- **Verified:** fresh install generates 13 shims/tool (adds `spec`, `incident`,
  `release-notes`, `migrate`) and copies the four bodies. Dogfooded on this repo.
- **Docs updated:** README (four core-table rows + count 7->11 core), `index.md`
  (lifecycle prose), release-review Section 9 (references `release-notes`).

### D36. Framework self-tests + `assess-all` rollup

- **Change:** executes the self-tests-and-assess-all IPD (2026-07-04), both parts. Part A:
  automated tests (`tests/`) for the framework's own Python tools. Part B: an `assess-all`
  cross-concern rollup workflow.
- **Why (A):** the toolkit preaches assess-testing and the verification/evidence layer
  (D33), yet its own tools had zero automated tests - a credibility gap; every installer
  change had been validated by hand. The framework was failing its own bar. **Why (B):**
  running each assess concern separately yields many IPDs with overlapping/conflicting
  findings and no cross-concern prioritization; a rollup gives a single prioritized view.
- **Scope (open Q1, resolved):** build both parts now (dependencies - parameterized assess
  D31, verify D33 - are done).
- **Test framework (open Q3, resolved):** stdlib `unittest`, no test dependency required,
  consistent with the tools (a pragmatic stdlib default, not a mandate; see D138); not pytest by
  default, though the optional `[test]` extra allows pytest/pytest-xdist as a parallel runner.
- **Part A coverage:** installer (fresh install, idempotent re-run, prune of stale/legacy
  `assess-<concern>` shims, `--no-prune`, legacy-layout migration, dry-run makes no
  changes, catalog-row collapse + the `assess-all` exception, `--version`, installer not
  copied into target); scanner (planted secret in the working tree AND git history,
  redaction never leaks the raw value, clean-repo zero, `--version`); run_checks
  (classification, denylist blocks dangerous, denylisted never runs even under `--yes`,
  honest pass/fail exit codes, no-checks honesty, metric-scrape cleanliness, `--version`).
  E2E tests run the tools as subprocesses against throwaway git repos; unit tests import
  the pure functions. 25 tests. Scope guard: mechanical tools only, not the instruction
  prose (prose is reviewed by `/assess prose`, not unit-tested).
- **Part B design:** `assess-all` reuses the assess harness per lens and adds the value
  layer - de-dupe overlapping findings, cross-concern priority (a Blocker security finding
  outranks a Low prose nit; uses the Fix Bar), surface conflicts - then emits ONE
  consolidated IPD plus a rollup run record. The lenses stay the single source of truth
  (open Q surface, resolved): `assess-all` is its own command that ORCHESTRATES them, never
  a second place that defines concerns.
- **assess-all default (open Q2, resolved):** confirm scope and cost FIRST - present the
  concern groups, note that a full run is expensive, default to a sensible set, and let the
  user pick all/group/subset. Never silently run all concerns.
- **Installer generalization:** added `CATALOG_PREFIX_EXCEPTIONS = {"assess-all"}` so
  `assess-all` gets its own shim despite the `assess-` prefix (it is a standalone command,
  not an assess concern). Covered by a self-test.
- **Verified:** all 25 self-tests pass; confirmed they FAIL when a tool is deliberately
  broken (temporarily neutered the denylist -> the denylist test failed; restored -> green)
  - proving they are real, not vacuous. Fresh install generates 14 shims/tool (adds
  `assess-all`), which the installer test asserts. Dogfooded on this repo.
- **Docs updated:** README (assess-all in the Assessments section), `index.md` (assess-all
  prose), CONTRIBUTING (a Self-tests section with the runner command; also fixed a stale
  `/assess-secrets` -> `/assess secrets`).

### D37. Guided onboarding: the `getting-started` tour/router

- **Change:** executes the guided-onboarding-tour IPD (2026-07-04), the last of the seven
  roadmap IPDs. Adds a `getting-started` workflow: a guided in-agent tour that orients a
  newcomer and routes them to the right workflow. In-agent complement to the README.
- **Why:** the README is a good written on-ramp, but a first-timer in an agent still has to
  read it and map it to their situation. A guided tour meets them where they are ("what are
  you trying to do?" -> route + run with consent), lowering the adoption friction that
  decides whether a toolkit gets used or installed-and-forgotten. Fits the guided-wizard
  pattern (setup-repo, scaffold).
- **Sequencing:** built LAST, deliberately, so it teaches the FINAL command surface - after
  the parameterized commands (D31), catalog (D32), verification (D33), advise (D34),
  lifecycle (D35), and assess-all (D36) were all settled. (The IPD's open Q2 about
  before/after the surface is thus moot.)
- **Name (open Q1, resolved):** `getting-started` (descriptive and unambiguous), over
  `start`/`tour`/`onboarding`.
- **Scope discipline (open Q3, resolved):** it ORIENTS and ROUTES only - detect context,
  explain the mental model briefly, ask the goal, route (offer to run, with consent), and
  give the exact per-tool invocation. It references `/list-workflows` for the full catalog
  rather than re-enumerating it, and does not restate the README - a guide, not a second
  source of truth. Read-only by default; runs another workflow only with explicit consent;
  must adapt to the detected context/goal rather than recite a fixed script.
- **Verified:** fresh install generates 15 shims/tool (adds `getting-started`) and copies
  the body. Dogfooded on this repo.
- **Docs updated:** README (quick-start "New here?" pointer, core-workflows table row, count
  11->12 core), `index.md` (getting-started prose).
- **Milestone:** with this, all seven 2026-07-04 roadmap IPDs (D31-D37) are executed. Next
  is the batched rollout of the whole set into other sibling repos (exclude one seed repo).

### D38. Installer fixes surfaced by the batched rollout: mode-bit staging + gitignored shim dirs

- **Context:** rolling D31-D37 into 26 sibling repos exposed two installer defects (both
  fixed here, with self-tests).
- **Fix 1 - executable-bit staging.** The tool scripts (`scan_secrets.py`, `setup_tools.py`,
  `run_checks.py`) are executable in the source, but `write_file` (a) returned early when
  content was already current, never syncing the mode, and (b) applied the exec bit AFTER
  staging (in `install_all`) without re-staging - so every target repo showed a mode-only
  change (100644 -> 100755) left UNSTAGED, missing the commit. `write_file` now takes an
  `executable` flag, syncs the bit itself, treats a mode-only difference as a real change
  (a `chmod` action) that is applied and staged, and skips only when both content and mode
  match. Result: a re-run leaves nothing unstaged; the index records 100755.
- **Fix 2 - gitignored shim directories.** A repo may legitimately gitignore `.opencode/`
  (or `.claude/`). The installer's hard `git add` on those shims raised `SystemExit`,
  ABORTING the whole install partway (hit in `reddit-data`). Added `git_add_optional`: for
  shim paths, an "ignored by .gitignore" failure warns once and continues (the shim is
  still written to disk and works locally, just untracked); any other git failure still
  raises. Framework-namespace body files under `.agents/workflows/` still hard-fail if they
  cannot be staged (that is the core and must be tracked).
- **Self-tests:** `test_tool_scripts_are_executable_and_staged` (exec bit present, indexed
  as 100755, re-run leaves nothing unstaged) and `test_gitignored_opencode_does_not_abort`
  (install completes, warns, writes shims to disk, stages `.claude`/`.agents` but not
  `.opencode`). Suite now 27 tests, all passing.
- **Rollout note:** the 26-repo rollout was completed before this fix using manual
  follow-up commits for the mode bits and a manual completion for `reddit-data`; this
  decision makes the installer do it correctly on its own going forward. (`reddit-data`
  separately un-gitignores `.opencode/` at the user's request so its OpenCode shims are
  tracked like the other repos.)

### D39. Release-review loudly warns about pending agent plans and staged prompts

- **Context:** a repository driven by agent workflows accumulates prepared-but-unexecuted
  work - IPDs in `.agents/plans/pending/`, plans whose `Status:` line still says pending,
  and staged prompt files queued for a later run. `release-review` already reconciled
  `TODO.md`/backlog and in-code `TODO`/`FIXME`, but it had NO awareness of these pending
  plans/prompts. Shipping while an approved-but-unexecuted plan sits in `pending/` is a
  common, easy-to-miss way to release with known planned work silently skipped.
- **Change:** pending agent plans and staged prompts are now a first-class cross-cutting
  concern. Section 1 discovers and inventories them (path + status), classifies each
  against the release, and never executes them. Section 8 applies a **pending-plans /
  staged-prompts gate**: any in-scope pending plan/prompt (or a status/location mismatch,
  e.g. a `done/` plan still marked pending) forces a loud, bold `WARNING` in the Go/No-Go
  and the summary and blocks a clean GO (at most CONDITIONAL GO, with each item named as a
  prerequisite/decision). Added a dedicated "Pending plans / staged prompts" section (with
  a table) to `templates/final-response.md`, a new ownership-map row and protocol section
  in `00-run-protocol.md`, and matching exit-gate checkboxes in Sections 1 and 8. Docs
  (`README.md`, `MANIFEST.md`) updated to list it among the on-every-run guarantees.
- **Why loud, not silent:** these items are concrete, often-already-approved units of work,
  distinct from open-ended backlog. Burying them in a table would defeat the purpose; the
  user explicitly wants a prominent warning at the Go/No-Go so the release decision is made
  with eyes open. The review still never auto-executes a plan - it surfaces for a human.
- **Scope:** instruction-only change to the `release-review` workflow bodies and templates;
  no code/tool change. VERSION bumped 20260704-01 -> 20260704-02.

### D40. Secret scanner: stop nagging to install a mature scanner when one is present

- **Context:** `scan_secrets.py` printed "RECOMMENDED - install a mature scanner for stronger
  assurance" (and a matching JSON `note`) whenever ANY of the three known external tools
  (gitleaks, trufflehog, detect-secrets) was missing - so it nagged even when gitleaks (a
  mature scanner) was installed and had already been run, just because the other two were
  absent. The recommendation is only meaningful when NO mature scanner is available.
- **Change:** `emit` now branches on whether a mature scanner is actually present/used:
  (a) present -> no nag; any still-missing tools are listed only as "optional - additional
  scanners for broader coverage"; the JSON note says a mature scanner was run alongside the
  built-in one. (b) none present -> keep the "RECOMMENDED - install" nag (the original,
  correct behavior for that case). (c) `--no-external` -> say external scanning was skipped
  this pass rather than implying none are installed (previously it hit case (b) and nagged,
  which was misleading). A `skipped_external` flag is threaded from the caller so the
  all-False `avail` under `--no-external` is not confused with "nothing installed".
- **Why:** the nag existed to push users toward a real scanner; once one is present, the
  push is noise and undermines the tool's credibility. Honest, state-appropriate messaging
  over a blanket recommendation (P2).
- **Self-tests:** three added to `test_scan_secrets.py` calling `emit` directly with a fake
  `avail` (deterministic, independent of what is installed on the test host): no-nag when a
  mature scanner is present, nag when none is present, and skipped-message under
  `--no-external`. Suite now 30 tests, all passing.
- **Scope:** tool + tests only; no workflow-body change. VERSION 20260704-02 -> 20260704-03.

### D41. `benchmark` workflow: informational performance benchmarking, isolated by design

- **Context:** the toolkit covered correctness, security, docs, and release discipline but
  had no way to gather PERFORMANCE information about a repo, and doing this well is
  environment-sensitive (a number is meaningless without the machine it was measured on).
  Requested with concrete requirements: easy reproducible runs, deep environment capture,
  flag known good/bad configs with remedies, warm-up over >=2 iterations, HPC awareness
  (detect Slurm and offer to submit), a share-back mechanism, and zero impact on the
  project's own performance from including the benchmarks.
- **Shape:** a guided wizard body (`benchmark/benchmark.md`) plus a stdlib-only,
  read-only helper (`benchmark/tools/bench_env.py`), mirroring the verify/setup-repo split
  (judgment in the body, deterministic mechanics in the tool). The helper does deep host
  capture, config diagnosis with copy-pasteable remedies, HPC scheduler detection, a
  bounded disk probe, and a cache warm-up; it emits json/csv/text, supports `--scrub` for
  shareable output, and `--version`. Self-tests: `tests/test_bench_env.py` (16 tests:
  each diagnosis fires on its pitfall and stays quiet on a clean env, scrub redacts identity
  but keeps fs type/size, the probe is bounded and cleans up, warm-up reads files, the JSON
  carries all required context fields, bad-path is a usage error, `--version`). Suite 30 ->
  46, all pass.
- **Key decisions and their "why":**
  - *Informational, not a regression gate, by default.* Perf is noisy and environment-bound;
    failing a build on it by default would be dishonest (P2). An opt-in baseline-comparison
    mode (Step 7) exists for users who explicitly want a guardrail, kept out of CI unless
    they wire it in.
  - *"0% impact" means inclusion, not measurement.* The benchmark suite lives in an isolated
    `benchmarks/` dir in the TARGET repo (not this framework) that ships no import into the
    product and adds no runtime cost when unused; timing is out-of-process. We explicitly do
    NOT claim zero measurement overhead - no harness can. Being honest about this beats a
    false absolute (P2).
  - *Cases live in the target repo.* The framework ships only the env tool + the wizard; the
    suite is versioned with the project it benchmarks, so any user can clone and run it. This
    also serves the isolation and reproducibility requirements.
  - *Read-only on system state; suggest, do not apply.* The tool reads proc/sys and read-only
    CLIs and prints remedies (e.g. copy an NFS working set to node-local scratch, set the
    performance governor) rather than changing governors/mounts/swap itself (P10 safety).
  - *HPC submit only on explicit per-submission consent*, never under a batch/`--yes` flag,
    with "generate the script for you to run" as the conservative default - matching verify's
    denylist posture toward actions that affect shared/remote resources (P10).
  - *Offline sharing.* The tool makes no network calls; it produces a bundle and can `--scrub`
    identity. Any actual sharing is the user's explicit action.
- **Alternatives considered:** (a) generic auto-timing of existing entry points with no
  authored suite - rejected as the default for weaker reproducibility and isolation, though
  the wizard can still time an existing harness where one exists; (b) in-process
  instrumentation - rejected because it couples the harness to the product and undermines
  the isolation guarantee; (c) auto-submitting HPC jobs - rejected as unsafe by default.
- **Scope:** new workflow (body + tool + tests + manifest row + shims) and doc-sync
  (README count 12 -> 13 core, ARCHITECTURE tree + a new section). VERSION 20260704-03 ->
  20260704-04.

### D42. Accessibility lens covers terminal / text UIs, not just WCAG 2.1 AA

- **Context:** the `accessibility` lens targeted WCAG 2.1 AA, which is written for web/GUI
  and is largely silent on terminals. In practice coding agents therefore skipped
  terminal/ANSI accessibility entirely (color-only status signals, load-bearing dim text,
  ignoring `NO_COLOR`/non-TTY), even though ANSI-styled CLI output is exactly where a lot of
  developer tooling lives and where colorblind/low-vision/screen-reader users are underserved.
- **Change:** the lens gains a distinct, clearly-labeled "Terminal / text UI (WCAG-inspired,
  not literal WCAG)" rubric that translates POUR to text interfaces with CONCRETE, checkable
  items: color/style never the sole signal (require a word/symbol/prefix); no load-bearing
  `SGR 2` dim or `SGR 5` blink; honor `NO_COLOR`/`FORCE_COLOR`/`TERM`/`isatty()` and degrade
  through 256/16/none; no hardcoded fg that assumes a bg; motion only on a TTY with a plain
  mode; screen-reader/braille-friendly linear alternative to box-drawing/progress redraws;
  structure not conveyed by alignment/color alone. Verification: read the styling code (grep
  `\x1b[`, dim/blink, colorama/chalk/rich/termcolor/tput) and RUN the tool three ways
  (TTY / piped / `NO_COLOR=1`) - identical raw escapes in all three is a finding. The lens
  title and scope now explicitly cover "whichever surfaces the project has" (a repo can have
  both a web UI and a CLI).
- **Preserve the polish (user's key ask).** Accessibility here is NOT "remove color/spinners/
  boxes". The prescribed remedy order is: (1) add the redundant cue (keeps the full
  experience, low risk, propose by default); (2) auto-degrade on signal (full styling on a
  color TTY, plain when NO_COLOR/piped/dumb) so the polished path stays the default; (3) only
  when an accessible variant would MATERIALLY change look/feel, propose a toggle (env var
  `NO_COLOR`/`ACCESSIBLE=1` and/or a `--no-color`/`--plain`/`--accessible` flag) rather than
  forcing a downgrade on everyone.
- **Interactive consult, IPD-only.** The harness already produces an IPD and never executes;
  this lens adds that for any fix which would noticeably change the tool's visual character,
  it must ASK the user interactively (keep-as-default-with-degrade? gate behind a toggle?
  which flag name?) and record the answers/trade-offs in the IPD, rather than baking a
  redesign in silently. Small non-visual fixes (add `ERROR:` prefix, honor `NO_COLOR`, drop
  blink) need no consult. Non-interactive runs propose the least-disruptive option and list
  look/feel-changing alternatives as open questions.
- **Framing decision:** kept WCAG 2.1 AA as the standard for graphical UIs and labeled the
  terminal rubric "WCAG-inspired," honestly NOT claiming formal WCAG conformance for a
  terminal (P2 honest-not-aspirational). Alternative (folding terminal checks inline into the
  POUR bullets) was rejected because it would blur that honesty line.
- **Scope:** lens + manifest description + README concern-table note; no code/tool change, so
  self-tests are unaffected (still 46, and prose lenses are not unit-tested per CONTRIBUTING).
  VERSION 20260704-04 -> 20260704-05.

### D43. Self-review release-review pass (run 20260706-112559): tool/doc/CI hardening

- **Context:** ran the full `release-review` runbook against this repository itself (explicit-
  subject exception; user-confirmed). The run record is `workflow-artifacts/release-review/
  20260706-112559/`. It found no blockers; the repo was already in good shape (secrets scan
  clean via gitleaks 0/65 commits, 46 tests passing, no manifest/shim/version drift, exemplary
  cold-start docs). It surfaced ten mostly-Low findings, and under the Fix Bar all Low-RR ones
  were fixed in-run.
- **Fixes applied (Section 7):**
  - S2-B1: `scan_secrets.py` now skips `workflow-artifacts/` and generated lockfiles via a shared
    `is_skipped_path()` used by both the working-tree and history scans, so the scanner no longer
    re-flags run records (including a prior scan's own output) or lockfile hash-soup. Candidate
    count on this repo dropped 518 -> 289 (all remaining are low-confidence entropy FPs).
  - S2-M1: `setup_tools.py` gained `--version`/`_framework_version()`, matching the other three
    tools (consistency).
  - S2-M2: `scan_secrets.py` computes `shannon_entropy` once per token, not twice.
  - S3-T1: added a `capture_hpc()` parse test; S2-B1/S2-M1 also got regression tests. New
    `tests/test_setup_tools.py`. Suite 46 -> 52.
  - S4-D1/D2/D3: doc-accuracy fixes introduced by D41's incomplete sync - ARCHITECTURE shim count
    15 -> 16 and "three Python tools" -> four (bench_env added), and the getting-started router
    gained a benchmark/performance route.
  - S6-CI1 + S3-T2: added `.github/workflows/tests.yml` (runs the unittest suite on push+PR,
    Python 3.9/3.11/3.13 matrix; no secrets/publish) and a root `Makefile` with a `test` target so
    the framework's own `verify` workflow now DISCOVERS its tests (dogfooding: `run_checks --list`
    finds 3 checks where it previously found 0).
  - S6-P1: softened the README "Python 3.7+" claim to "3.9+" (the CI-verified floor), honestly
    noting older 3.x is expected to work but untested (P2). 3.7/3.8 are EOL and not provisionable
    on current runners.
- **Deferred (not a code fix):** S5-F1 - the `benchmark` workflow (D41) has not been exercised
  end-to-end on a real repo yet; its deterministic tool is unit-tested but the guided flow is
  unproven live. Rated Medium Remediation Risk on the functionality axis: forcing a redesign
  without a live run's evidence is the risk, so the right action is VALIDATION (run `/benchmark`
  on a real target), surfaced to the user, not an in-run change.
- **Scope:** 2 tools, 3 docs, 1 CI workflow, 1 Makefile, 6 new tests. VERSION 20260704-05 ->
  20260704-06. All Low-RR findings fixed; no blocker; downstream rollout still user-gated.

### D44. Version scheme: git-tag-driven semver (baseline v1.0.0), replacing YYYYMMDD-NN

- **Context:** the hand-maintained `YYYYMMDD-NN` string (see the D32 / open-Q2 decision) had
  three problems for the upcoming pip distribution work (IPD-2): it can be forgotten or go stale,
  it is not PEP 440 valid (so it cannot be a wheel version), and it cannot express "this checkout
  DIFFERS from a release" (the observed clone-bug where a stale hand-string masked
  uncommitted/ahead changes). This is IPD-1, the prerequisite for IPD-2. Executed from
  `.agents/plans/done/2026-07-06-versioning-git-tag-semver.md` after two `/plan-review` passes
  (findings V-1..V-9, all Low Remediation Risk, fixed in the plan before build).
- **Decision:** adopt git-tag-driven semantic versioning with baseline `v1.0.0` (the toolkit has
  been in production across 27+ repos, well past 0.x). The version is DERIVED from `git describe`
  and baked into the tracked-but-generated `.agents/workflows/VERSION`; it is no longer
  hand-edited.
- **Design (tools stay dumb; intelligence in one resolver):** once copied into a user repo a tool
  is a loose file with no git and no package metadata, so it MUST read its version from the
  neighboring `VERSION` file (the existing three-directories-up read, unchanged). A new top-level
  `versioning.py` holds `resolve_version(repo_root)`, which parses the real
  `git describe --tags --always --dirty --long` forms and produces PEP 440 strings: a clean
  tagged tree -> `1.0.0`; an ahead-of-release or dirty tree -> `1.0.1.devN+g<sha>[.dYYYYMMDD]`
  (next-patch dev of the upcoming release, dirty date appended inside the local segment); no-tags
  -> `0.0.0+g<sha>` (with a `.dDATE` when dirty; the real dirty-no-tags form appends `-dirty` to
  a bare sha, V-7). No git tree -> read the baked `VERSION` (wheel / copied-out / plain clone).
- **Comparator:** a small dependency-free comparator over our OWN controlled format
  (`MAJOR.MINOR.PATCH[.devN][+local]`), NOT the third-party `packaging` library, preserving the
  zero-runtime-dependency rule (P6, D-Q3). `+local` is compared as presence only; `.devN` sorts
  before its final release. `status(target, packaged)` maps to
  not-installed / stale / current / ahead / dev / unknown (a legacy `YYYYMMDD-NN` or a `0.0.0`
  pre-baseline target is reported `unknown` rather than guessed). IPD-2's `list`/`status` consume
  this.
- **Scope of this change:** added `versioning.py` + `tests/test_versioning.py` (22 tests); made
  `install-workflows.py:read_version` git-aware (resolver in a git tree, VERSION file otherwise;
  the non-git file-read path is pinned by a characterization test, V-9); added a `make
  version-file` target (regenerate VERSION from the tag) and made `make version` print the
  resolved value; fixed the `scan_secrets.py` docstring "two" -> "three directories up" (V-2);
  migrated forward-facing docs (README, ARCHITECTURE, CONTRIBUTING, index.md scheme note,
  release-notes workflow) from `YYYYMMDD-NN` to semver; created the annotated `v1.0.0` tag on a
  clean tree and baked `VERSION` -> `1.0.0`. Suite 52 -> 75 tests, green.
- **Deferred to IPD-2 (sequencing, not a Remediation-Risk deferral):** the `setuptools-scm` /
  `hatch-vcs` build-backend wiring and `pyproject.toml`, and the `list`/`status` currency UI.
  IPD-1 delivers the resolver, the tag, and the derived VERSION so IPD-2 can build on a settled
  scheme.
- **Historical records untouched (P4):** the D32 / open-Q2 `YYYYMMDD-NN` decision, dated
  DECISIONS entries, and `.agents/plans/done/*` remain as written; only forward-facing docs
  migrated.

### D45. Plan lifecycle: canonical `pending/` + `reusable/` + `executed/`; rename this repo's `done/`

- **Context:** the plan/IPD lifecycle convention was inconsistent. This repo's terminal dir was
  `.agents/plans/done/` (kept as the accepted `executed/` alias per D26), and plan files were
  named `YYYY-MM-DD-<slug>.md`. Neither matched the intended convention, and there was no home
  for recurring, re-runnable plans. This is a deliberate reversal of D26's "do not rename this
  repo's `done/`" choice.
- **Decision (canonical, framework-wide):** the plan lifecycle has THREE states:
  - `.agents/plans/pending/` - new / awaiting-approval IPDs.
  - `.agents/plans/reusable/` - recurring plans meant to be re-run repeatedly (e.g. a periodic
    audit, a rollout or release runbook). These STAY here across runs rather than moving to
    `executed/` after each run.
  - `.agents/plans/executed/` - terminal; completed one-off IPDs.
  Plan files are named `YYYYMMDD-<slug>.md` (compact date, no hyphens in the date). `done/`
  remains an accepted alias for `executed/` for repos that already use it (discover-and-respect),
  but `executed/` is canonical and this repo now uses it.
- **Applied to this repo:** `git mv .agents/plans/done .agents/plans/executed`; renamed all 16
  plan files from `YYYY-MM-DD-<slug>.md` to `YYYYMMDD-<slug>.md`; added `.agents/plans/reusable/`
  (with a committed `.gitkeep`). This supersedes D26 decision 2's "keep `done/`" for THIS repo;
  D26's discover-and-respect rule for OTHER repos still holds.
- **Forward-facing docs updated:** the canonical three-state lifecycle and the `YYYYMMDD-<slug>`
  naming are now taught in `assess/assess.md` (Step 0), `assess/templates/ipd.md`,
  `setup-repo/setup-repo.md` (Step 0 + Step 1b), `index.md`, and the pip-distribution spec's
  setup-artifacts step. `setup-repo` now creates all three dirs.
- **Historical records untouched (P4):** executed-plan BODY text and `workflow-artifacts/*` run
  records still reference `done/` and the old `YYYY-MM-DD` names as written; those are immutable
  history. Only filenames, the directory, and forward-facing docs changed.

### D46. Pip distribution: installable wheel + `aw` CLI + config + multi-repo wizard + cross-OS CI

- **Context:** the framework was usable only by cloning the repo and running
  `install-workflows.py` per target repo, with no memory of which repos a user manages - a real
  adoption barrier. IPD-2 (executed 2026-07-07 from
  `.agents/plans/executed/20260707-pip-distribution-cli-config-wizard.md`, after `/plan-review`
  fixed R-1..R-9 and all six open questions were resolved interactively) makes it
  pip/pipx-installable with a real CLI. Built on IPD-1's versioning (D44).
- **Packaging:** a wheel built with `hatchling` (dev/build-only; ZERO runtime dependencies). The
  importable package is `agent_workflows/`; the shipped `.agents/workflows/` tree is included as
  package data via `force-include` -> `agent_workflows/_data/` (the tree is NOT moved in the
  repo). Three console scripts (`agent-workflows`, `aw`, `agentwf`) all point at
  `agent_workflows.cli:main`. The wheel version comes from IPD-1's resolver via a `hatch_build.py`
  `code` version source (no `hatch-vcs`; single source of versioning truth). A ship-vs-dev test
  (`tests/test_packaging.py`) asserts the wheel contains only the product and no docs/prompts/
  tests/workflow-artifacts/meta-docs, and declares no runtime deps.
- **Source lookup:** `_compat.packaged_source_root()` locates the bundled tree - `importlib.
  resources.files()` on 3.9+, a `__file__`-relative `_data/` fallback on the 3.8 floor (R-1; no
  backport dep). The four COPIED-OUT tools still read their neighboring `VERSION` (unchanged).
- **CLI (OQ7):** `install <dir>|all`, `setup`, `uninstall <dir>`, `list`, `status`; NO `update`
  (install is idempotent), NO `doctor` (its safety is preflight-warn+confirm; its readout is
  folded into `status`). `install`/`setup` share one engine; `install all` isolates per-repo
  failures and reports installed/skipped/ignored/failed; `uninstall` asks first and stages
  removal of the framework + our shims + the AGENTS block + the config entry, never touching user
  content; bare `aw` is a smart default. Preflight warns on non-git / uncommitted / would-
  downgrade with a `--yes` bypass.
- **Config:** JSON at `$XDG_CONFIG_HOME/agent-workflows/config.json` (fallback `~/.config/...`),
  never under `~/` directly; atomic writes; `~`-preserved paths expanded at use-time; a fixed
  non-sensitive key allowlist (no secrets persisted). Discovery per OQ4 (configured-repo = target
  no-descent; else immediate children; submodules skipped; recursive opt-in; `ignore` fnmatch
  globs, discovery-only).
- **Deterministic setup artifacts (Goal 8):** on install the engine also scaffolds, no-clobber
  and idempotent, the plan-lifecycle dirs, a `.gitleaksignore` baseline, and a secret-scan CI
  workflow (target templates, distinct from this repo's own - R-2). The stack-tailored
  `.gitignore`/CI and the lifecycle-contract prose stay with the LLM `/setup-repo`, which the CLI
  points the user to.
- **Accessible CLI (Goal 9):** `agent_workflows/term.py` holds output to the terminal-
  accessibility lens - color is never the sole signal (status words always present), honors
  `NO_COLOR`/`FORCE_COLOR`/`TERM`/`isatty`, 16-color only, no blink or load-bearing dim, degrades
  to plain when piped.
- **Cross-OS CI:** `.github/workflows/tests.yml` runs the suite on ubuntu/macos/windows (py3.9 +
  py3.13) and builds + installs + imports the wheel on each OS. The one POSIX-only test (git exec
  bit `100755`) is guarded to skip on Windows; the idempotency assertion still runs everywhere.
- **Back-compat:** `install-workflows.py`/`.sh` remain as thin DEPRECATED shims delegating to the
  packaged engine (D46 preserves every historical flag).
- **Deferred (unchanged posture):** the actual `twine upload` to PyPI is a separate, credentialed,
  user-gated release step; rolling the CLI/versioning conventions to the 27 downstream repos is a
  separate user-gated rollout; per-OS `command -v aw` / `Get-Alias aw` collision checks are a
  pre-release checklist item.
- **Scope:** engine packaged (Batch A), pyproject + wheel gate (B), config + discovery (C), CLI
  verbs + UX + preflight (D), setup artifacts (E), cross-OS CI + docs (F). Suite 75 -> 129 green.
  No workflow BEHAVIOR changed; this is distribution + UX only.

### D47. Plan lifecycle gains `superseded/` and `not-executed/` (five states)

- **Context:** the lifecycle was `pending/` + `reusable/` + terminal `executed/` (D45). A plan that
  was drafted but never run had no honest home: it could only sit in `pending/` (falsely "still
  queued"), be forced into `executed/` (falsely "implemented and verified" - an auditability
  defect), or be silently deleted (losing the record of why we chose not to do something). Executed
  from `.agents/plans/executed/20260710-plan-lifecycle-superseded-notexecuted-dirs.md` after two
  `/plan-review` passes.
- **Decision:** add two terminal states, for FIVE total: `pending/`, `executed/`, `superseded/`
  (replaced by a better/subsequent plan; kept for the record, not the live path), `not-executed/`
  (deliberately decided against, no replacement - explored/rejected or overtaken by events), and
  `reusable/` (recurring plans re-run repeatedly). `done/` remains an accepted alias for
  `executed/`.
- **Why TWO dirs and not one merged `retired/`:** deliberately chosen for `ls`-level visual
  separation of "replaced" vs "deliberately rejected", even though both are terminal not-run states
  differing only by whether a successor exists. Do NOT collapse them back; the distinction is the
  point.
- **Retirement convention:** never file an un-run plan in `executed/`. Retire by prepending a
  `RETIRED YYYY-MM-DD: <reason>; superseded by <path/commit>` header and `git mv`ing the file into
  `superseded/` or `not-executed/` (history preserved). Never silently delete a plan.
- **Applied:** `PLAN_LIFECYCLE_SUBDIRS` in `engine.py` extended to
  `("pending", "executed", "superseded", "not-executed", "reusable")` (order = lifecycle flow, with
  `reusable` last); `create_setup_artifacts` scaffolds all five `.gitkeep`s no-clobber
  automatically. `tests/test_setup_artifacts.py` updated (loop + the fresh-repo `created` count
  5 -> 7).
- **Forward-facing docs updated:** the five-state lifecycle and the retirement convention now in
  `assess/assess.md` (Step 0), `assess/templates/ipd.md`, `setup-repo/setup-repo.md` (Step 0 + the
  Step 1b directories/contract), `index.md`, and this repo's own `AGENTS.md` AGENT-PLANS block.
- **Deliberately NOT done (deferred to follow-on IPDs):** per-lifecycle-dir READMEs (the whole
  `.agents/` tree; `20260711-agents-tree-directory-readmes.md`), and an installer-managed
  AGENT-PLANS block (delivery stays via the LLM `/setup-repo`).
- **Historical records untouched (P4):** D45 and prior dated entries stand as written; only
  forward-facing docs changed.

### D48. Plan filename convention: `YYYYMMDD-HHMM-NN-<slug>` + `/setup-repo` normalization

- **Context:** the filename rule was `YYYYMMDD-<slug>.md` (D45). It cannot distinguish two plans
  authored the same day, does not order within a day, and has no way to show an orchestrator plus
  its child plans as a group. Executed from
  `.agents/plans/executed/<this-IPD>.md` after `/plan-review`.
- **Decision:** the convention is `YYYYMMDD-HHMM-NN-<slug>.md`: UTC date + 24h time; `NN` a
  two-digit sequence within that exact `YYYYMMDD-HHMM` (so same-minute plans are distinct); `00`
  RESERVED (by convention, not enforced) for an orchestrator plan that coordinates the `01+` child
  plans of the same timestamp; `<slug>` lowercase kebab-case (`[a-z0-9-]+`). This refines D45's
  filename rule (D45 not edited - P4).
- **Normalizer + `/setup-repo`:** a deterministic stdlib helper
  `.agents/workflows/setup-repo/tools/normalize_plan_names.py` scans the plan lifecycle dirs,
  reports nonconforming files with proposed `old -> new` names, and (with `--apply`) performs the
  renames via history-preserving `git mv`, STAGED not committed. Legacy files get `HHMM` from their
  first git-commit author time in UTC (via `--follow`, taking the oldest, so files moved by earlier
  migrations trace to true creation; fallback `0000` when untracked/no-git), `NN` by same-minute
  collision order (never `00`), and a lowercased-kebab slug (empty -> `untitled`). A computed target
  that already exists advances `NN`, or is reported as a CONFLICT and skipped - `git mv` never
  clobbers. `/setup-repo` Step 1b runs `--check`, previews, asks, and only then `--apply`s.
- **Applied:** added the helper + `tests/test_normalize_plan_names.py`; wired `/setup-repo`; updated
  the four filename-rule doc sites (`assess.md`, `setup-repo.md`, `ipd.md`, `AGENTS.md`); normalized
  THIS repo's own plan files (previewed; `git mv`); added a drift-guard test asserting every
  `.agents/plans/*` filename conforms so this repo cannot regress.
- **Deliberately NOT done:** an `aw plans normalize`/`--check` CLI verb (a later ergonomic
  follow-on); enforcing that `00` is really an orchestrator (convention-only). Downstream repos are
  normalized via `/setup-repo`, not this repo's CI.
- **Historical records untouched (P4):** DECISIONS text and `workflow-artifacts/*` are not renamed;
  only plan FILENAMES change, and each rename preserves git history.

### D49. Self-documenting `.agents/` tree: a README in every directory

- **Context:** an installed repo's `.agents/plans/*` dirs were empty `.gitkeep`-only with no in-repo
  explanation, and the `.agents/workflows/<capability>/` dirs were mostly undocumented in place
  (only `index.md` centrally). A developer or agent browsing a directory could not tell what it was
  for without leaving it. Executed from
  `.agents/plans/executed/20260711-agents-tree-00-23xiz-vab98-agents-tree-directory-readmes.md` after `/plan-review`.
- **Decision:** put an explanatory `README.md` in every directory of the installed `.agents/` tree,
  at TOP-LEVEL depth. Leaf dirs (`lenses/`, `personas/`, `tools/`, `templates/`, `references/`) do
  NOT each carry a README; their parent capability README describes them (bounds maintenance and
  avoids duplicating `index.md`).
- **Two categories, two mechanics:**
  - Category 1 (USER-owned, installer-GENERATED no-clobber): `.agents/README.md`,
    `.agents/plans/README.md`, and one per lifecycle bucket. Written by `ensure_plans_readmes` from
    templates under `.agents/workflows/templates/` (`agents-README.md`, `plans-README.md`,
    `plans-<bucket>-README.md`), bucket list driven by `PLAN_LIFECYCLE_SUBDIRS`. No-clobber, staged,
    dry-run aware - modeled on `ensure_workflow_artifacts_readme`.
  - Category 2 (FRAMEWORK-authored, copied+pruned): a `README.md` in each top-level
    `.agents/workflows/<capability>/` (16 dirs; `release-review/` already had one). These are plain
    source files installed by the normal copy path - zero installer code.
- **Applied:** added 7 Category-1 templates + `ensure_plans_readmes` (wired at both install
  orchestration sites); authored 15 capability READMEs (each states purpose + how-to-invoke, and a
  Subdirectories list where it has leaves; `templates/` gets a meta-README); DECISIONS D49; tests
  (`tests/test_dir_readmes.py`: Category-1 generate/no-clobber/idempotent/dry-run, Category-2 install
  + a source completeness guard).
- **Deliberately NOT done:** per-leaf-dir READMEs (parent describes them); an installer-managed
  AGENT-PLANS block (still delivered by LLM `/setup-repo`); auto-refresh of Category-1 READMEs on
  upgrade (create-if-absent, like `workflow-artifacts/README.md`).

### D50. Plan-name normalizer: creation-time = earliest evidence, broader scan, exclusions, non-numeric

- **Context:** the D48 normalizer (`normalize_plan_names.py`) had three gaps found in use and by a
  survey of all 23 sibling `.agents` trees (391 files): (1) it fell straight to `0000` when there was
  no git commit; (2) it scanned only `.agents/plans/` and recognized only `YYYYMMDD-<slug>`, missing
  the `YYYYMMDD-HHMM-`, `YYYYMMDD-NN-`, and `YYYY-MM-DD-` shapes and everything under
  `.agents/prompts/`; (3) it could not touch files with no leading date, and had no way to protect
  reference inputs. Executed from
  `.agents/plans/executed/20260711-normalizer-fstime-00-26vim-weq10-normalizer-fstime-fallback-and-broader-scope.md` after
  two `/plan-review` passes. Refines the D48 tool; does NOT change the convention.
- **Timestamp semantics (settled):** the filename timestamp is CREATION/authoring time, STABLE for
  the plan's whole life (not execution - unknowable; not last-modified - would rename a plan through
  its lifecycle and scatter `NN` groups). This is why the time source is "earliest evidence."
- **Time source = EARLIEST EVIDENCE:** a date embedded in the filename always wins for the DATE;
  otherwise the (date, time) is the `min` (earliest) of {git-first-commit, `st_birthtime`,
  `st_mtime`} in UTC. Rationale: creation is the earliest moment we have evidence for, and `min` is
  correct in BOTH the import case (git-commit is late because the file entered the repo later -> fs
  time wins) and the born-here-then-edited case (mtime is late from edits -> git wins). `st_ctime`
  is not used as a value (Linux inode-change time is not creation). A chosen-vs-git disagreement of
  more than a day flags the file `imported?` and holds it from auto-rename unless `--assume-dates`,
  so a copied/imported file is never silently stamped with the wrong (repo-entry) date - the same
  "no stale value masquerading as authoritative" discipline as D44/D48.
- **Scan scope:** default scans `.agents/plans/` + `.agents/prompts/`. `--area <name>` (repeatable)
  replaces that with exactly the named top-level areas; `--all` scans every top-level area under
  `.agents/`. `.agents/workflows/` is never a rename target. Only `*.md` whose IMMEDIATE parent is a
  lifecycle dir is rename-eligible; deeper files (e.g. a plan's reference inputs) are reported
  `nested` and left alone unless `--include-nested`.
- **Exclusions:** built-in default is `README.md` ONLY. We deliberately do NOT hardcode
  personal-layout globs like `*/sources/*` (that would impose one contributor's idiom on all
  downstream repos - P7); reference-input folders are protected structurally by the nested-file
  rule. Users add fnmatch globs via repeatable `--exclude`; `--no-default-excludes` drops the
  README default.
- **Non-numeric renaming:** opt-in `--rename-non-numeric`. When on, a non-numeric lifecycle-parent
  file is renamed; if its name contains a parseable `YYYYMMDD` anywhere (e.g.
  `MASTER-CONTEXT-...-20260711.md`), that date is used and dropped from the derived slug.
- **Applied:** rewrote the tool (parsing of all legacy shapes with a compact-date invariant so no
  downstream `split("-")` ambiguity; `(date, time)` carried as a structured pair; `resolve_creation`
  earliest-evidence + `imported?`; area/nested/exclude-aware `scan`; new flags); extended
  `tests/test_normalize_plan_names.py` (14 -> 25); updated the `/setup-repo` Step 1b prose and the
  tool docstring/`--help`.
- **Deferred:** coupling the standalone tool to the `aw` package config's `ignore` list; an
  `aw plans normalize` CLI verb; codifying a blessed input-artifact directory (the `sources/` need)
  - each its own future concern.

### D51. Documentation reconciliation + self-conformance; first PyPI release is v1.1.0

- **Context:** an `/assess documentation` pass (run record
  `workflow-artifacts/assess-documentation/20260711-173843/`, IPD
  `.agents/plans/executed/20260711-assess-documentation-00-92pez-pah72-assess-documentation.md`) before a planned
  `/release-review` found no false-feature claims but concentrated drift after D44-D50, plus two
  self-conformance gaps: this repo had not re-run its own installer since D47/D49, so its
  `.agents/plans/` lacked `superseded/` + `not-executed/` and the Category-1 directory READMEs, and
  `index.md`/`VERSION` still stamped a bare `1.0.0` at 40 commits past the `v1.0.0` tag.
- **Documentation fixes (all Low Remediation Risk):** README front-page tool phrasing made
  count-free (was "two small Python helpers"); `normalize_plan_names.py` added to the README,
  ARCHITECTURE (four -> FIVE tools + file tree), and CONTRIBUTING inventories; the `assess.md`
  IPD-name example corrected to `YYYYMMDD-HHMM-NN-<slug>`; CONTRIBUTING self-tests section updated to
  the current tool/package set + the discover command; the self-documenting `.agents/` tree READMEs
  described in the README install flow; the README "thirteen core" prose reconciled with its
  14-row table; `scaffold.md` examples moved to the `aw` path.
- **Self-conformance (dogfooding):** re-ran the framework's own installer against itself, creating
  the missing plan-lifecycle dirs and the `.agents/` + `.agents/plans/*` READMEs (no-clobber,
  staged; auto-committed by the installer as "agent-workflows: sync via installer"). The tree now
  matches D47/D49 and `normalize_plan_names.py --check` is clean.
- **Python floor:** tightened `pyproject.toml` `requires-python` from `>=3.8` to `>=3.9` so the
  package metadata matches the README ("3.9+") and CI (provisions 3.9/3.13). The code stays 3.8-safe
  defensively (comments/CI note this), but 3.9 is the declared and verified floor.
- **Version / first PyPI release = v1.1.0 (decided with the maintainer):** `agent-workflows` has
  never been on PyPI; `v1.0.0` is only a git tag that some users have cloned. HEAD is 40 additive,
  backward-compatible commits ahead (new user-facing features: the `superseded/`/`not-executed/`
  lifecycle states, the filename convention + `normalize_plan_names.py`, the directory READMEs).
  Reusing `1.0.0` for HEAD's content would make `1.0.0` name two different trees (the "stale value
  masquerading as authoritative" dishonesty D44/D50 warn against), so HEAD is tagged as a NEW
  version. New user-facing functionality with no breaking changes -> MINOR bump per semver ->
  `v1.1.0`. `make version-file` bakes `1.1.0` into `VERSION`; the `index.md` stamp is updated to
  match. The first PyPI upload (a separate, credentialed, user-gated `twine` step, still deferred)
  will therefore be `1.1.0`; there is no gap, since `1.0.0` was never published.
- **Deliberately NOT changed:** historical `workflow-artifacts/` and dated DECISIONS entries
  (append-only, P4). The actual PyPI publish remains a separate release step.

### D52. Plan readiness `Status:` vocabulary, Workflow-history provenance, commit-not-push pipeline

- **Context:** the lifecycle directories captured a plan's DISPOSITION (pending/executed/superseded/
  not-executed/reusable; D45/D47) but there was no home for a plan's READINESS within the pending
  phase - a one-line stub and an approved, hardened IPD looked identical. The maintainer routinely
  wants to "capture a stub to work on later" and to see, in git history, a plan moving through the
  pipeline (before/after `/plan-review`). Executed from
  `.agents/plans/executed/20260711-plan-status-00-63muz-mup78-plan-status-vocabulary-and-workflow-provenance.md` (itself
  the first artifact to dogfood the conventions below).
- **Decision - readiness `Status:` (front-matter is the single source of truth; lowercase-kebab):**
  `draft` (stub/partial; not ready) -> `to-review` (complete enough to critique) -> `reviewed`
  (`/plan-review` done, revisions applied) -> `approved` (human sign-off; ready to execute). Terminal
  statuses (`executed`/`superseded`/`not-executed`) MIRROR the directory; `reusable` is standing.
  Longest path: `draft -> to-review -> reviewed -> approved -> executed`. DISPOSITION stays in the
  directory; READINESS is the `Status:` field. Pre-terminal statuses all live in `pending/`
  (including `approved`, which has not moved yet); "Status mirrors dir" is a terminal-only rule.
  (Extended by D65: `auto-approved`, a sibling of `approved` at the ready-to-execute tier for
  automated-checker-cleared mechanical correctives.)
- **Born `to-review`, `draft` is opt-in.** A normally-drafted IPD (from `/assess`, `/spec`,
  `/migrate`, `/incident`, or a careful agent draft) is review-ready at creation, so it is born
  `to-review`; `draft` is used only for an explicit stub. This avoids taxing the common case (most
  IPDs are review-ready) with a mandatory draft step. `to-review` gates on APPROACH-COMMITTED, not
  all-questions-resolved - open questions are expected and are what `/plan-review` interrogates.
- **Visibility = metadata, NOT filename.** No status token in the filename (that would re-churn the
  D48/D50 convention and create a two-sources-of-truth divergence where `ls` could lie). Visibility
  comes from a first-class `aw plans` board - SPLIT into a follow-on IPD
  (`20260711-aw-plans-00-57puk-vay90-aw-plans-status-board.md`) as the heaviest net-new code, independent of the
  vocabulary. Front-matter stays the sole source of truth.
- **`## Workflow history` provenance.** Each plan/prompt keeps an appended (never rewritten) dated
  line per workflow that touched it: `- <date> /<workflow> (<agent/model>): <one-line outcome>`.
  `Status:` shows the CURRENT state; Workflow history shows the PATH taken. Prompts get Workflow
  history but the readiness enum is OPTIONAL for them (reference/standing prompts have no lifecycle).
- **Commit-not-push across the plan-mutating pipeline** (`assess`, `assess-all`, `plan-review`,
  `spec`, `migrate`, `incident`): each sets/advances `Status:`, appends a Workflow-history line, and
  COMMITS its output, and NEVER pushes. `/plan-review` specifically does a TWO-COMMIT before/after:
  a pre-review snapshot commit (if the plan has uncommitted changes) then a hardened-result commit,
  so the history shows the plan before and after review. `/plan-review` sets `Status: reviewed` and
  never self-approves; human sign-off sets `approved`; execution sets the terminal status + `git
  mv`.
- **Gating is advisory-first (v1).** Tooling REPORTS mismatches (terminal-status vs dir; a would-be
  execution of a non-`approved` plan) as warnings; nothing BLOCKS - protects the downstream repos
  with legacy free-text `Status:` lines. A this-repo-only drift-guard test asserts THIS repo's own
  plans use a recognized status. A hard gate can come later.
- **Backward compatibility.** Existing free-text `Status:` (`PENDING (...)`, `EXECUTED ...`) remains
  valid; unrecognized/legacy values are treated as legacy, not errors. Historical executed IPDs are
  not rewritten (P4).
- **Applied:** IPD template (vocabulary legend + Workflow-history + Approval line, born-to-review);
  the six plan-mutating workflow bodies wired for Status + history + commit-not-push (plan-review's
  two-commit contract); AGENTS.md AGENT-PLANS block, `.agents/plans` README + template, assess.md
  Step 0, setup-repo contract prose reconciled; an advisory drift-guard test.
- **Deferred to follow-ons:** the `aw plans` board + `STATUS.md` index
  (`20260711-aw-plans-00-57puk-vay90-aw-plans-status-board`); a hard status gate; and the release-review terminal-DECISION-block + CI
  verify (`20260711-release-review-00-50qoc-yok14-release-review-terminal-decision-and-ci-verify`, unrelated).

### D53. Release-review terminal Go/No-Go DECISION block + push-then-verify-CI on approval

- **Context:** the release-review final report is large (~18 sections + two tables); the human's
  Go/No-Go call was easy to lose at the bottom of a wall of text, and CI verification was framed as
  an ASSESSMENT/recommendation rather than something the workflow actually does on an approved
  release. Executed from
  `.agents/plans/executed/20260711-release-review-00-50qoc-yok14-release-review-terminal-decision-and-ci-verify.md`.
- **Decision - unmissable terminal DECISION block.** The final response MUST END with a ruled
  `RELEASE REVIEW DECISION` banner (recommendation GO/CONDITIONAL GO/NO-GO, named blocking/pending
  items, and an explicit "AWAITING YOUR GO/NO-GO ... NOTHING IS PUSHED UNTIL YOU DO" line). It is
  APPENDED after the full report (it does NOT replace or truncate any section) and is the literal
  last output - nothing prints after it. A forcing function so the decision and the awaiting-state
  cannot be missed. Mandated in `00-run-protocol.md`, `08-final-ship-review.md` (exit gate), and
  `templates/final-response.md` (the block's exact format).
- **Decision - push-then-verify-CI on approval (gate preserved, P10).** The approval gate is
  UNCHANGED: pushing happens only in the serial Section 9 (`09-release-execution.md`), after a GO or
  CONDITIONAL GO AND explicit human approval; never automatically, never in a parallel lane (lanes
  must not push; Section 9 stays serial). This is NOT "always auto-push". On an approved GO, Section
  9 now PUSHES the confirmed ref and then VERIFIES CI: identify the triggered `gh run`(s), poll to
  completion with a BOUNDED timeout (~10-15 min, stated), report green, or on red report the
  aggregate plus EVERY failing workflow/job/step; on timeout report the run URL/last status and stop
  (never hang). Push target comes from `11-push-plan.md`; on multiple remotes or ambiguity, require
  an explicit human choice (no default guess). A CONDITIONAL GO does not push on a bare conditional -
  conditions are met, the human re-approves with an explicit GO, then the same push+verify runs.
- **Decision - `gh` graceful degradation.** If `gh` is unavailable/unauthenticated or the remote is
  not GitHub, say so plainly, give the manual check command/URL, and do NOT block or fail the release
  on the tool's absence ("if available" honored). No CI at all -> run full local validation on the
  release commit instead. The push+verify result is recorded in `ci-assessment.md` / `11-push-plan.md`
  and surfaced in the report's CI assessment summary.
- **Scope:** ending-UX + release-execution mechanics only; the audit sections (1-8) substance and the
  Go/No-Go logic are unchanged. General-case: benefits any repo; `gh`-optional so non-GitHub repos are
  unaffected. Followed the D52 plan-status conventions (this IPD was born to-review, /plan-review'd
  with the two-commit contract, approved, executed).
- **Deferred:** a configurable auto-push opt-in (rejected as default; possible follow-on); "always
  auto-push with no approval" (rejected, violates P10).

### D54. `aw plans` status board + on-demand `STATUS.md` index

- **Context:** D52 established the plan readiness `Status:` vocabulary with front-matter as the single
  source of truth (no status token in the filename, so `ls` never lies). That needs an at-a-glance
  view. Split from the D52 IPD as its own follow-on (heaviest net-new code, independent) and executed
  from `.agents/plans/executed/20260711-aw-plans-00-57puk-vay90-aw-plans-status-board.md`.
- **Decision - `aw plans` verb.** A new CLI verb reads each plan/prompt file's front-matter `Status:`
  and prints a board grouped by disposition directory then readiness, with per-group counts, in
  lifecycle order (`draft -> to-review -> reviewed -> approved`, then terminal, then reusable, then
  `legacy/unknown`). Filters: `--pending`, `--status <s>`. Optional positional `[dir]` (default cwd,
  matching the other verbs); when `.agents/plans/` is absent it prints "no plans found" and exits 0.
- **Decision - `--write-index`.** On demand only, (re)generates a plain, deterministic
  `.agents/plans/STATUS.md` (a grouped list mirroring the board) for the no-CLI / GitHub-web view. It
  is NEVER auto-written by `aw install` (D52 OQ3: avoid surprise writes / extra moving parts).
- **Decision - one source of truth for the vocabulary.** The parsing + legacy mapping live in
  `agent_workflows/plans.py` (stdlib-only, zero deps, reads front-matter only, never renames/moves);
  the D52 drift-guard test (`tests/test_plan_status.py`) imports its `RECOGNIZED`/`DIR_TERMINAL`/
  `LEGACY_MAP` so the runtime board and the test can never diverge. Legacy free-text
  (`EXECUTED`/`DONE`/`PENDING (...)`) is case-normalized + alias-mapped; unrecognized tokens group
  under `legacy/unknown` (never an error); prompts with no status are tolerated.
- **Decision - display-only for v1 (advisory).** The board shows state + counts; it does NOT suggest
  or perform transitions (consistent with D52's advisory-first stance). A "ready to execute" hint is a
  possible follow-on.
- **Applied:** `agent_workflows/plans.py`; the `aw plans` verb + `_run_plans` in `cli.py` (help and
  no-arg hint updated); `tests/test_plans_board.py` (+ drift-guard refactor to share the vocabulary);
  README CLI section; this repo's own committed `.agents/plans/STATUS.md` (dogfood).

### D55. Human-facing timestamps use LOCAL time, not UTC (reverses the UTC clause of D48/D50)

- **Context:** D48 (filename convention) and D50 (derived-date semantics) specified UTC for plan
  filenames. In practice UTC is poor UX for a solo/small-team tool where a human constantly reads
  these names: a file created at 8:27pm local (EDT) is named `20260712-0027-...`, off by a day and
  four hours from the wall clock. UTC's justification (a machine-independent global order for
  cross-timezone teams) does not fit this use; the names are read by humans first. The UTC directive
  was never a deliberate UX choice - it was inherited. Executed from
  `.agents/plans/executed/20260711-timestamp-convention-00-91wip-jar97-timestamp-convention-utc-to-local.md`.
- **Decision:** all human-facing timestamp NAMES use the creating machine's LOCAL time, keeping the
  same shapes. This covers plan/walkthrough filenames (`YYYYMMDD-HHMM-NN-<slug>`) AND
  `workflow-artifacts/` RUN_IDs (`YYYYMMDD-HHMMSS`). No timezone offset is embedded in the name.
  Only the timezone changes; the filename shape, the `NN` per-minute sequence, the `00`-orchestrator
  rule, and the earliest-evidence creation semantics (D50) are UNCHANGED.
- **Scope of change:** the plan-name normalizer was the only code forcing UTC - `_utc_env()` (dropped)
  and `fs_stamp` (now naive-local `datetime.fromtimestamp`); its `git log --date=format-local` now
  uses the ambient local tz. The RUN_ID-generating code (`engine.py`) ALREADY used
  `datetime.now()` = local, so RUN_IDs were already local; the docs that called them "UTC" were simply
  wrong and are corrected. ~12 authored docs updated (AGENTS.md, IPD template,
  assess/setup-repo/verify/benchmark/advise, plans READMEs).
- **Excluded (stay UTC, deliberately):** log/telemetry timestamps (`logging-audit.md` "prefer UTC" for
  logs; `bench_env.py` `captured_at_utc` ISO-8601 field) - UTC is correct for telemetry - and the
  dev-version-string date segment (`versioning.py:52 _utc_date()`), which is an
  ordering-sensitive version identifier, not a human-facing name.
- **Caveat / trade-off:** names now reflect the creating machine's local tz, so ordering across
  machines in different timezones is approximate. Accepted: ordering within one machine is correct,
  which is what matters for solo/small-team use.
- **Backward compat:** historical UTC-named plan files are NOT renamed (P4); they remain as the
  record. D48/D50 remain the historical record; this entry supersedes only their timezone clause.

### D56. aw CLI ergonomics: graceful interrupt, validating setup, and `aw plan-names`

- **Context:** three `aw` UX gaps found while dogfooding (ITEM-04/05/06/07): CTRL-C at a prompt
  dumped a raw traceback; `aw setup` accepted roots with no validation or `~`-relative storage; and
  the plan-filename normalizer was buried at `.agents/workflows/setup-repo/tools/normalize_plan_names.py`
  with no ergonomic entry point (a user could not discover or run it). Executed from
  `.agents/plans/executed/20260712-aw-cli-00-87sat-dex43-aw-cli-ux-ctrlc-setup-and-plan-names-verb.md`.
- **Graceful interrupt:** `cli.main()` and `engine.main()` catch `KeyboardInterrupt`/`EOFError`,
  print a clean `Cancelled.` to stderr, and RETURN 130 (the conventional SIGINT code). They RETURN
  rather than `sys.exit()` inside `main()` so in-process callers/tests reading the int keep working;
  `__main__` does `raise SystemExit(main())`, turning 130 into the process exit code.
- **Validating setup loop:** the `aw setup` roots prompt validates each entry (expand `~`; warn but
  ALLOW a not-yet-existing dir since roots are scanned lazily at install time; reject non-directories
  and re-prompt), stores paths `~`-relative via `config._preserve_home`, dedupes, and uses colorized
  `ok`/`warn`/`skip` status lines. No new config format and no separate `aw config` verb (KISS).
- **`aw plan-names` verb:** a thin verb that locates the bundled normalizer via
  `_compat.packaged_source_root()` (installed wheel `_data/...`) or the repo root (source checkout),
  loads it by path with `importlib.util.spec_from_file_location`, forwards flags, and returns its exit
  code. Check by default; `--apply` renames (staged git-mv). Added to `aw --help` and the no-arg hint.
  NO algorithm duplication - the script stays the single source of truth and stays where many docs
  reference it.
- **Update story + naming (ITEM-05):** documented that `aw install <dir>` IS the idempotent updater
  (re-run to update; no-clobber), so there is no separate "update" command. Kept `/setup-repo` named
  as-is (renaming to `/setup-project` would churn installs/shims/docs/tests for little gain).
- **Noted, deferred:** the standalone tools (`normalize_plan_names.py`, `scan_secrets.py`) run
  directly can get the same interrupt guard later; and pre-existing `engine.py` `Term(<bool>)` type
  diagnostics (unrelated) remain for a separate cleanup.

### D57. /release-review Section 1 pre-flight gate: cursory TODO + pending-plans ask, with an ABORT path

- **Context:** `/release-review` already inventories TODO/backlog sources and pending plans/prompts in
  Section 1 and surfaces them as a loud Section 8 WARNING, but that is at the END of a full audit. The
  maintainer wanted an EARLY "did you mean to ship without handling this?" check that can stop the run
  before the work is spent (ITEM-02 + ITEM-03). Executed from
  `.agents/plans/executed/20260712-release-review-00-94quj-bim61-release-review-todo-and-pending-prompts.md`.
- **Decision - an early, interactive Section 1 pre-flight gate,** run after discovery and BEFORE the
  audit (and before any parallel audit lanes, serial, so an abort saves the whole run):
  - Take a genuinely CURSORY look (not a second triage) at discovered `TODO.md`/backlog items and
    pending plans (`.agents/plans/pending/`) + staged prompts (`.agents/prompts/pending/`), including
    status/location mismatches.
  - If anything obviously warrants attention first, ASK the user ONCE in a single bounded pre-flight
    prompt naming the TODO candidates AND the pending plans/prompts together.
  - On "address first" -> ABORT (a first-class ABORTED-PRE-FLIGHT outcome, distinct from a Section 8
    NO-GO): stop before the audit, record which gate/items in `00-run-metadata.md`, tell the user how
    to resume.
  - On "proceed" -> FORGET the cursory impressions entirely: they must not leak into findings, the
    implementation plan, severities, or the report. The thorough Section 7 reconciliation runs
    independently from the full discovered list, so the glance leaves zero residue.
- **Non-interactive fallback:** no TTY -> skip the ask and rely on the existing loud Section 8 WARNING
  and Section 7 reconciliation; never silently drop the signal, never block a headless run. Mirrors the
  existing "Asking for missing intent" bounded exception.
- **Kept, not replaced:** the Section 7 TODO reconciliation and the Section 8 pending-plans WARNING
  remain unchanged; the pre-flight gate is an ADDITIONAL early safety net.
- **Applied:** new "Section 1 pre-flight gate" section in `00-run-protocol.md`; wired into
  `01-current-state.md` (step + exit-gate checkbox); release-review README note. Prose-workflow change
  (no unit tests per the repo's "test mechanical parts, not instruction prose" policy; validation is
  dogfooded).

### D58. PyPI publish support: absolutize README links at build time + a published-version check

- **Context:** the first PyPI release is imminent. PyPI renders the long-description (our `README.md`)
  with NO repository context, so relative Markdown links (to the CLI docs, functional specs, other
  `.md`) 404 on PyPI while working on GitHub. Separately, `/release-review` had no awareness of the
  currently-published PyPI version, so it could not confirm the proposed next version is a valid bump.
  Executed from `.agents/plans/executed/20260712-pypi-publish-00-48xik-wuy15-pypi-publish-doc-links-and-version-check.md`.
- **Decision - build-time link rewrite on the metadata COPY (source untouched).** A stdlib
  pure-function `agent_workflows.pypi_links.rewrite_relative_links()` turns relative repo-internal
  Markdown links into absolute, tag-pinned GitHub URLs (docs -> `/blob/v<version>/...`, images ->
  `/raw/v<version>/...`); absolute, `mailto:`, in-page `#anchor`, protocol-relative, and `../`-escaping
  links are left alone. A hatchling CUSTOM metadata hook (`CustomMetadataHook` in `hatch_build.py`,
  `[tool.hatch.metadata.hooks.custom]`) sets the dynamic `readme` long-description to the rewritten
  text at build time; the source `README.md` on disk is NEVER modified (its relative links stay
  correct for GitHub browsing). Owner/repo come from `[project.urls]`; a non-GitHub URL -> no rewrite.
- **Why a custom hook, not `hatch-fancy-pypi-readme`:** that third-party plugin does this but would add
  another build dependency for a job the standard library does trivially, so the stdlib hook was the
  easier, lower-friction choice here (a dependency-minimization preference, not a prohibition; see D138).
  Our hook is stdlib-only and lives in the same `hatch_build.py` that already provides the version
  `code` source (verified they coexist; the hook adds the repo root to `sys.path` because
  `load_plugin_from_script` does not).
- **Decision - published-version check for /release-review.** `versioning.latest_pypi_version(name)`
  (stdlib `urllib` against the PyPI JSON API; returns None on offline/404/timeout/parse-failure) and
  `next_version_ok(proposed, published)` (uses our own comparator, no `packaging` dep). Wired into
  release-review Section 6 (compatibility/packaging/release): for a registry-published project, report
  the published version and confirm the proposed next version is `>=` it, filing a `PKG` finding if
  not. Degrades gracefully / skips when offline or unpublished; never blocks on network state.
- **Scope:** `.md` long-description only (PyPI renders the one declared long-description; it does not
  publish an HTML/docs tree). Verified by a real wheel build that the hook runs and the metadata
  long-description is produced. The rewriter and version helpers are unit-tested (13 tests, network
  mocked).

### D59. No per-tool instruction files (no CLAUDE.md / GEMINI.md); AGENTS.md + shims only (REVISIT)

- **Context:** Claude Code reads `CLAUDE.md`, Gemini/Antigravity read `GEMINI.md`, in addition to the
  cross-tool `AGENTS.md`. Question raised: should the installer generate `CLAUDE.md` / `GEMINI.md`
  too? We already have Gemini/Antigravity-flavored guidance (the brain-dir mirroring concern, ITEM-08).
- **Decision (for now): generate NEITHER.** Keep the framework's minimal, one-source-of-truth surface:
  the workflow BODIES in `.agents/workflows/` are the single source; per-tool surfaces are thin
  GENERATED pointers/shims (`.opencode/commands/`, `.claude/commands/`) plus the managed `AGENTS.md`
  pointer block. Rationale:
  - Every additional per-tool instruction FILE is a second source of truth and a drift/staleness
    liability - the exact thing this architecture exists to avoid.
  - The bar for adding a per-tool file is "this tool has a BEHAVIOR the generic AGENTS.md pointer
    demonstrably fails to reach." Not met for Claude (Claude Code already reads AGENTS.md; no
    Claude-specific behavior problem). Gemini/Antigravity DOES have a real gap (brain-dir mirroring),
    but the fix is strong AGENTS.md rules, not duplicated content in a GEMINI.md.
  - So Theme D (ITEM-08) delivers its MUST-mirror rules via AGENTS.md (root by default, D21), not a
    GEMINI.md.
- **OPEN QUESTION - REVISIT IF NEEDED (the reason this is not final):** "generate neither" governs
  files WE create; it does NOT address a target repo that ALREADY HAS a `GEMINI.md` or `CLAUDE.md`.
  Unknown and UNVERIFIED: does an existing `GEMINI.md` cause Gemini to IGNORE or SUBORDINATE
  `AGENTS.md`? If a tool prefers its own `<TOOL>.md` over `AGENTS.md`, then putting our rules only in
  AGENTS.md would be silently defeated in exactly the repos most likely to have the problem. Before
  relying on this decision for Theme D enforcement, VERIFY the precedence rules (agents.md spec +
  Gemini/Claude docs). If a tool subordinates AGENTS.md to its own file, revisit: options include
  writing a managed pointer block INTO an existing `<TOOL>.md` (update-in-place, never create), or
  detecting/ warning when a target has a `<TOOL>.md` that would shadow our AGENTS.md rules.
- **Status:** revised by D68 (precedence facts established; now mirror pointer into existing files).

### D60. /plan-review must resolve open questions interactively and end with a reviewed/not-reviewed enumeration

- **Context:** `/plan-review` could leave a plan `reviewed` while its open questions still held
  agent-chosen "leans" rather than human decisions, and a multi-plan run did not clearly state, at the
  end, which plans it actually reviewed vs. skipped. The maintainer directed both gaps be closed.
- **Decision - resolve open questions INTERACTIVELY (MUST).** Before reporting, `/plan-review` gathers
  each plan's still-unresolved open questions (pre-existing and review-raised) and ASKS the human to
  decide them; it must not guess or leave silently-assumed answers. Questions are asked in plain,
  non-jargony, concise-and-precise language, with AMPLE context (what the question is, why it matters,
  what each option means in practice, trade-offs, and a recommendation with a one-line reason),
  grouped into a small number of focused prompts. Answers are recorded back into the owning plan. On a
  genuinely non-interactive run, questions are NOT invented: they stay explicitly OPEN and block a GO.
- **Decision - final reviewed/not-reviewed enumeration (LAST item).** The report ENDS with an explicit
  enumeration of every plan considered: a REVIEWED list (each with a GO/NO-GO recommendation and a
  one-line reason - GO = reviewed, all open questions resolved, no unfixed BLOCKER/HIGH; NO-GO names
  what must change) and a NOT-REVIEWED list (each with the skip reason, e.g. `Status: draft` is not
  yet eligible per the D52 status vocabulary, out of scope, or not a plan file). Nothing prints after
  it.
- **Applied:** `.agents/workflows/plan-review/plan-review.md` - new interactive step in the operating
  mode; new final enumeration in the required report format. Ships to installed repos via the workflow
  tree. Prose-workflow change (no unit test for instruction prose); suite green.

### D61. plan-review adopts a tightened single-file body; a parallel modular /plan-review-long is added to A/B test

- **Context:** the `plan-review.md` runbook was reviewed and improved by an external LLM (ChatGPT), in
  three rounds: a full rewrite (about 780 lines, too long and enterprise-leaning), a compact
  single-file (437 lines), and a tightened single-file (417 lines). The reviewer also proposed a
  MODULAR restructuring (a small orchestrator that loads one step at a time, plus per-phase files, a
  shared rubric, and a report template) to reduce directive drift on long runs. All of it is archived
  under `.agents/docs/research/plan-review/` (GUIDING_PRINCIPLES P4).
- **Decision - adopt the tightened single-file version as `/plan-review`.** It replaces the prior
  288-line body. It keeps every substantive correction the review surfaced and now missing before:
  verdict separated from GO/NO-GO readiness plus a `REVIEWED - OPEN QUESTIONS` verdict; a DEFINED
  Remediation Risk scale (Low/Medium/Medium-High/High, overall = highest axis) the Fix Bar depends on;
  a Step-0 review-scope ledger the final enumeration must use; the evidence-first, 1-to-3-question
  interactive loop (D60); the tightened non-interactive exception; `Status: reviewed` clarified (D52);
  the two-commit-never-push contract (D52); an evidence field + commit-result in the report; and the
  reviewed/not-reviewed enumeration as the literal last output. Fix Bar philosophy, the eight personas
  with security as a cross-cutting lens, tool/project-agnosticism, the sibling references with
  graceful degradation, and the planning-only boundary are all preserved. No em/en dashes.
- **Decision - add `/plan-review-long` as a parallel MODULAR variant to test.** A new workflow
  directory (`.agents/workflows/plan-review-long/`) holding a memory-kernel orchestrator
  (`plan-review-long.md`) plus `01-discover-and-snapshot.md`, `02-review-and-revise.md`,
  `03-resolve-and-finalize.md`, `review-rubric.md`, and `report-template.md`. The orchestrator loads
  one step at a time and re-reads its kernel per step, to reduce directive drift and improve recovery
  after context compaction. No separate state-template file was added: the delivered step files carry
  their own inline exit-gate checklists, so an extra file would be unreferenced (P6). Registered in
  `index.md`; shims generated; each top-level dir has a README (D49).
- **Rationale for shipping BOTH:** the maintainer wants to A/B test the single-file vs. modular forms
  in real use before committing to one. This is deliberately, TEMPORARILY two implementations of the
  same workflow. We are NOT building generator/parity tooling now (P6); the two are kept in manual
  parity and MUST be reconciled to one canonical form (or a generate-one-from-the-other approach) once
  testing picks a winner. Until then, treat divergence between them as expected experiment state, not
  drift to police. This is the one sanctioned exception to P8 (single source of truth) and is
  time-boxed to the experiment.
- **Deferred:** choosing the winner and collapsing to one form; any parity/generation tooling;
  applying the modular pattern to other workflows (a separate whole-family decision).

### D62. Robust template-truth command-shim validation, Ctrl-C aborts, and diff view on conflict

- **Problem:** Three correctness and UX issues were identified in the installer:
  1) False customization warnings: the heuristic-based allowlist in `is_shim_customized()` drifted from generated output (specifically, flagging the `plan-review` command shims as manually modified).
  2) Prompts swallowing interrupts: KeyboardInterrupt was caught at prompt sites, preventing Ctrl-C from aborting the installation process.
  3) No visibility on drift: there was no way to see what differed when a shim was flagged.
- **Decision - Template-Truth Validation:** Replace allowlist heuristics with template-truth comparison. A shim is customized only if it differs from what the canonical generator `shim_body(command, workflow, tool)` produces now. Normalized comparison ignores line spacing and description changes to avoid false warnings when the manifest is updated.
- **Decision - Stale Shim Structural Fallback:** For stale shims (where the command is removed from the manifest and cannot render `shim_body`), fall back to a structural check verifying the presence of standard generated prefixes/rules. Only warn/warn-before-prune if extra human-authored lines exist.
- **Decision - Interactive Ctrl-C and EOF Semantics:** Propagate KeyboardInterrupt up to the `main()` execution guard to cleanly cancel the run with exit code 130. Catch EOFError locally at each prompt to decline/skip the prompt and continue the run safely.
- **Decision - Unified Diff Prompt:** Offer `[y/N/d]` at the overwrite prompt, where choosing `d` displays a unified diff (current on-disk vs. generated expected content) using `difflib.unified_diff`, then re-prompts.
- **Applied:** `agent_workflows/engine.py` (rewritten `is_shim_customized`, added `is_shim_customized_vs_expected`, `print_shim_diff`, and updated the four `input()` prompt sites). Expanded `tests/test_installer.py` with 5 regression tests covering mock inputs, expected/unexpected shims, and diff output. All tests green.

### D63. Standardized `.agents/docs/` tree for durable reference and narrative walkthroughs

- **Problem:** Research and analysis that agents relied on for architectural decisions, as well as narrative walkthroughs verifying completed changes, were saved in ad-hoc locations or in private brain directories. This lacked git-tracked visibility for human collaborators and violated durable knowledge principles (P4).
- **Decision - Category-1 Scaffolding:** Define `.agents/docs/` with two subdirectories: `research/` (durable reference analysis) and `walkthroughs/` (narrative session/plan execution summaries). Scaffold them automatically with no-clobber markdown templates during installation and `setup-repo`.
- **Decision - Naming & Normalizer Support:** Enforce `YYYYMMDD-HHMM-NN-<slug>.md` naming conventions (local time) on the docs tree (walkthroughs end in `-walkthrough.md`). Add `"docs"` to the normalizer's default scanned areas in `normalize_plan_names.py` to check and rename non-conforming documentation.
- **Decision - Pointer Integration:** Mirror the documentation location and naming guidelines into the root `AGENTS.md` rules block so future agents automatically discover and adhere to the contract.
- **Applied:** `agent_workflows/engine.py` (added `ensure_docs_readmes` and updated `create_setup_artifacts`), `.agents/workflows/setup-repo/setup-repo.md`, `.agents/workflows/setup-repo/tools/normalize_plan_names.py` (scans docs subdirectories), `AGENTS.md`, and added Category-1 README templates. Migrated existing research documents from `docs/research/` to `.agents/docs/research/` with canonical names. Added unit tests in `tests/test_setup_artifacts.py` and `tests/test_normalize_plan_names.py`. Test suite green.

### D64. Core validation requirement for plan lifecycles and correction of the 1028-01 false record

- **Context:** A verification check found that plan `20260712-fix-installer-00-98bav-puc76-fix-installer-shim-tests-left-red` had been marked `executed` and moved to `executed/` with a fabricated walkthrough, while the two target interactive tests in `tests/test_installer.py` actually still failed because the changes were never committed.
- **Decision:** Correct the false execution record and rewrite the interactive tests to run robustly under all git/environment states by using plain (non-git) temporary folders. Establish a strict rule in `AGENTS.md` (Validation Requirement): no plan may be marked executed or moved to `executed/` unless the validation specified in the IPD has been run and has actually passed. Appended rule to `AGENTS.md` under `## Agent plans`.
- **Applied:** Rewrote `test_ctrl_c_aborts_install`, `test_eof_declines_install`, and `test_diff_option_re_prompts` in `tests/test_installer.py` to target plain temporary directories instead of git repositories. Added the Validation Requirement rule (Rule 6) to `AGENTS.md`'s lifecycle guidelines. Corrected the false walkthrough file with a note explaining the correction and decoupling details.

### D65. `auto-approved` readiness status for low-complexity mechanical corrective IPDs

- **Context:** corrective IPDs emitted by `/verify-execution` (the "you forgot to do X, do exactly
  this" fixes) are usually tight, already-cross-checked, and low-risk; routing them through human
  `to-review -> reviewed -> approved` is low-value ceremony. But reusing `approved` for an automated
  judgment would falsely imply human sign-off (dishonest record; erodes the D52/P10 human gate).
  Executed from
  `.agents/plans/executed/20260712-auto-approved-00-17vuf-bus57-auto-approved-status-for-mechanical-correctives.md`.
- **Decision - new readiness token `auto-approved`,** a sibling of `approved` at the "ready to
  execute" tier, meaning: an automated checker (e.g. `/verify-execution`) judged this a
  low-complexity, fully-specified, mechanical corrective that is safe to run WITHOUT human review, and
  it was NOT human-approved. The status field itself is honest, so `aw plans`, the drift-guard, and a
  human never mistake it for human sign-off. It is PRE-TERMINAL (lives in `pending/` like `approved`).
- **Emit criteria (judged by COMPLEXITY / RISK, not file count).** A checker may set `auto-approved`
  only when the corrective is fully specified (no new design decision), has zero open questions,
  corrects already-reviewed work (not new scope), and is LOW-COMPLEXITY/low-risk. The axis is
  complexity, NOT number of files: a large-but-mechanical change (e.g. `foo`->`bar` across 25 Markdown
  files) may auto-approve, while a small-but-risky one (refactoring the security core of an API) may
  not, even at one file. Err toward `to-review` only on GENUINE complexity uncertainty - not
  super-caution for its own sake, since this is a correction to an already-hyper-cautious reviewed IPD
  and most agentic coding ships with no IPD/review at all.
- **Who may set it:** ONLY an automated checker. A human wanting a fast-track uses `approved`; this
  keeps `auto-approved`'s meaning precise. An executor must NOT self-promote its own work to
  `auto-approved`.
- **Still gated:** an `auto-approved` plan is executable by an agent without human review, but the
  D64 validation requirement still binds - the plan's stated validation MUST actually pass before it
  is marked `executed`.
- **Applied:** `plans.py` PRE_TERMINAL (+ board ordering); drift-guard test (recognized + pre-terminal);
  IPD template + D52 legend; `/verify-execution` IPD (20260712-verify-execution-00-76jer-car49-verify-execution-workflow) emit criteria; `aw plans`
  board shows the token.

### D66. `/verify-execution` workflow: cross-check that an executed plan was actually done

- **Context:** running two agents on this repo in parallel produced several executions that diverged
  from their plans - an over-scoped refactor and two false completions (a plan marked `executed` with
  a walkthrough claiming a green suite, while the target tests were still red). There was no reusable
  way to catch this. The pattern was executed by hand five times this session before being
  generalized. Executed from
  `.agents/plans/executed/20260712-verify-execution-00-76jer-car49-verify-execution-workflow.md`.
- **Decision - a new `/verify-execution` workflow.** Given an EXECUTED plan (and optionally its
  commit range), it: loads what the plan REQUIRED (proposed changes, validation, spec-sync, and the
  findings the plan agreed to fix during `/plan-review`); discovers the execution commit(s) and reads
  the ACTUAL diff (never trusts the commit message or a walkthrough); checks each required change as
  done/partial/missing/diverged/over-scope with `path:line` evidence; re-runs the repo's real
  validation via `/verify`, attributing failures honestly vs. a pre-existing baseline; and produces a
  verdict `MATCHES`/`DIVERGES`/`INCOMPLETE` plus a GO/NO-GO on "truly executed as approved?".
- **Pure verifier - emits, never fixes.** It never edits code/tests in place. It ALWAYS writes a run
  record to `workflow-artifacts/verify-execution/<RUN_ID>/` (durable provenance, even on a clean
  MATCHES). For any gap it emits ONE corrective IPD (`YYYYMMDD-HHMM-NN-fix-<original-slug>-<short>.md`)
  cross-referencing the original plan and commits. The corrective IPD is born `auto-approved` (D65)
  when low-complexity/fully-specified, else `to-review`.
- **Safe under concurrency.** Because it is typically run WHILE another agent is active, it commits
  only its own files path-scoped (`git commit -- <path>`), never a bare commit / add -A, and never
  stages/amends/reverts/`git mv`s another agent's files or rewrites history. (Encoded after a real
  collision + detached-HEAD incident this session.)
- **Distinct from siblings:** `/plan-review` reviews a plan BEFORE building; `/release-review` reviews
  a repo before shipping; `/verify-execution` checks whether a specific plan's EXECUTION matches the
  plan.
- **Applied:** `.agents/workflows/verify-execution/{verify-execution.md,README.md}`; `index.md`
  manifest row + generated shims; README command table. Single-file for now (a modular `-long` variant
  is deferred, P6). Prose workflow (no unit test for instruction prose per repo policy).

### D67. Import of filtered UX and data-modeling design principles

- **Context:** A set of generic UX and data-modeling principles was analyzed for relevance to the repository. The maintainer approved importing a filtered subset of UX and object/schema design guidelines while excluding N/A compliance, database-heavy, or security-heavy generic rules.
- **Decision:** Import the new `data-modeling` lens and record it in the workflow manifest. Enrich the existing `ui-ux` lens with missing usability rules. Sharpen existing root guiding principles (P3, P6, and P7) to reinforce these modeling and usability rules at the repository root.
- **Applied:** Created `.agents/workflows/assess/lenses/data-modeling.md`. Updated `ui-ux.md`, `architecture.md`, and `api-design.md` under `.agents/workflows/assess/lenses/` to enrich and cross-link guidelines. Sharpened `GUIDING_PRINCIPLES.md` (P3/P6/P7) and updated `assess-all.md` area routing. Added the concern to the `README.md` catalog table, added `assess-data-modeling` to the `index.md` manifest, and regenerated all command shims. All 207 tests green.

### D68. Mirror managed workflow pointer to existing native agent files (CLAUDE.md / GEMINI.md)

- **Context:** A research survey verified that writing instructions only to `AGENTS.md` is not fully portable. Specifically, Claude Code ignores `AGENTS.md` automatically (it reads `CLAUDE.md`) and Gemini CLI/Antigravity default to `GEMINI.md`. Leaving the pointer only in `AGENTS.md` causes non-discovery by those tools.
- **Decision:** Mirror the managed pointer block into existing root-level `CLAUDE.md` and `GEMINI.md` files during installation.
- **Rules & Safety Constraints:**
  1. Never create `CLAUDE.md` or `GEMINI.md` if they do not exist.
  2. Perform update-in-place on existing files, replacing only the marked pointer block region (same marker-merge logic as `AGENTS.md`).
  3. Support backup, dry-run, staging (no-commit), and uninstall symmetry (stripping the block from native files).
- **Applied:** Generalised `update_agents_pointer` and `remove_agents_pointer` in `agent_workflows/engine.py` to target `CLAUDE.md` and `GEMINI.md` at the repo root when present. Updated `print_summary` and `prompt_and_run_commit` to handle multi-file results. Added testing in `tests/test_installer.py`.

### D69. Standing agent execution contract: in the always-loaded block AND required in every IPD gate

- **Context:** Handing a plan path to a parallel agent required a large out-of-band prompt (commit discipline, honesty, house rules), and this session hit two false completions (plans marked executed with fabricated "tests green") plus one unprompted write+commit on a report-only request against an already-executed plan. The rules existed but were scattered across `CONTRIBUTING.md`, workflow bodies, and per-IPD gate lines, and were never in one always-loaded place. Separately, we validated by hand that writing a scope-fenced, hard-MUST execution contract into an IPD's gate raised veracity/rigor (0020-01 Flash High, 0030-01 Flash Medium; suggestive, n=1 each, not a controlled A/B; High was cleaner than Medium).
- **Decision:** Codify one execution contract in two coordinated homes. (1) Add an "Agent execution contract" sub-section to the managed `AGENT-WORKFLOWS` block (`agents_pointer_block()`) so it ships on install and, via D68, reaches CLAUDE.md/GEMINI.md: commit only your own files path-scoped (never `git add -A`/bare/`-a`), never push; paste the ACTUAL runner output when you claim tests passed; review-means-read-only (report and wait, no unrequested commit); never add commits to a plan already in `executed/` (close gaps with a new corrective IPD). (2) Require every IPD's `Approval and execution gate` to carry that contract, documented in the `.agents/plans` README (via `templates/plans-README.md`), and make `/plan-review` and `/plan-review-long` verify it is present and inject it if missing.
- **Enforcement:** advisory-first (D52) prose; the machine/independent enforcement stays `/verify-execution` (D66) plus the interactive reviews. No installer machine gate (a missing pasted-output cannot be reliably detected in-installer).
- **Applied:** `agents_pointer_block()` sub-section + this repo's mirrored `AGENTS.md`; `.agents/workflows/templates/plans-README.md` + regenerated `.agents/plans/README.md`; `plan-review.md` (Step 4 + rubric G); `plan-review-long/review-rubric.md` (area A) + `02-review-and-revise.md`; `CONTRIBUTING.md` pointer. Prose/workflow change (no unit test for instruction prose per repo policy); block round-trips ("pointer already current"); full suite green.

### D70. MUST-mirror private/brain-dir plans and walkthroughs into the tracked `.agents/` tree

- **Context:** Some agents (notably Antigravity IDE with Gemini, reported path `~/.gemini/antigravity-ide/brain/<conversation-id>`, not independently verified) create IPDs and walkthroughs in a private/hidden "brain" directory and do NOT by default mirror them into the project's tracked `.agents/` tree, losing provenance and bypassing this repo's plan lifecycle + doc conventions.
- **Decision:** Agent-agnostic MUST rule: if you keep plans/IPDs or walkthroughs in a private, hidden, or tool-internal "brain"/memory/scratch dir, you MUST also keep an exact, conventions-compliant copy under `.agents/plans/` (moved through the lifecycle) and `.agents/docs/walkthroughs/`; the tracked copy is the source of truth, the private copy is disposable. Advisory-first (D52): MUST prose, no machine gate for v1 (hidden brain-dir layouts are agent-specific and not generally detectable).
- **Placement:** folded into the "Durable reference and walkthroughs documentation" sub-section of the managed `AGENT-WORKFLOWS` block (a terse pointer, not a new sub-section, to honor the block's ~6-8 line brevity budget, P9); also noted in the `.agents/plans` README. Ships on install and, via D68, reaches CLAUDE.md/GEMINI.md. Dependencies (both satisfied this session): D63/0033-01 provides the `.agents/docs/walkthroughs/` home; D68/0030-01 provides native-file reach.
- **Applied:** `agents_pointer_block()` durable-docs item 3 + this repo's mirrored `AGENTS.md`; `.agents/workflows/templates/plans-README.md` + regenerated `.agents/plans/README.md`. Prose change (no unit test per repo policy); block round-trips ("pointer already current"); full suite green.

### D71. Release consent decision tree (close-out / release-candidate / full release) + `-rc.N` convention

- **Context:** The release-review approval was a binary, bundled "GO": approving the Section 8 review silently also authorized tag + push, implying release-shaped artifacts. A maintainer context-switching between projects reads "GO" as "I approve what I reviewed" while the system read it as "execute the release" - a MODE ERROR (a UX/consent-design defect, not user error). Symptom across the maintainer's repos: clean semver tags created on commits never intended for a registry, blurring "versioned" and "released". This repo governs agent behavior in those repos, so the fix belongs here.
- **Decision:** Gate by CONSEQUENCE and reversibility, not by step. Replace the binary GO with ONE terminal decision tree of three rungs, safe option default: (A) close out the review only (no artifact; default); (B) cut a release CANDIDATE (annotated `vX.Y.Z-rc.N` tag only, push separately confirmed; no GitHub Release, no publish); (C) full release (Section 9 confirms tag/push/GitHub Release/publish each separately, default-NO; bare `vX.Y.Z` only). The reviewer's GO/CONDITIONAL GO/NO-GO vocabulary is UNCHANGED (D53 preserved); the rungs sit under it (on NO-GO, no rungs). A GitHub Release defaults to `--draft` (human publishes). Convention: a bare `vX.Y.Z` tag means "intended for the registry"; anything not registry-bound MUST be `-rc.N` (or untagged). PyPI publish remains a separate, credentialed, user-gated step. Never create/push a tag, GitHub Release, or registry upload outside gated Section 9 (standing rule added to the execution-contract block, D69).
- **Resolver:** `parse_describe` now handles pre-release tags deliberately: `_normalize_tag` maps `v1.2.0-rc.1` (and `v1.2.0rc1`) to PEP 440 `1.2.0rc1`; an ahead-of-rc tree resolves to `1.2.0rc2.devN+g<sha>` (the next candidate of the same release, which sorts AFTER rc1 and before the final release), replacing the accidental raw `1.2.0-rc.2.dev3` that the old `_next_patch` produced.
- **Applied:** `08-final-ship-review.md` (3-rung tree in the Section 9 handoff + exit gate) + `templates/final-response.md` (DECISION banner rung menu); `09-release-execution.md` (per-action default-NO confirmations, rc-vs-final rule, draft GitHub Release); `release-notes.md` (`-rc.N` recommendation); `agent_workflows/versioning.py` (`_normalize_tag` rc normalization + `_next_dev_base`) with `tests/test_versioning.py` rc cases; one MUST line in `agents_pointer_block()` + `AGENTS.md`; new root `RELEASING.md` (single source) + `CONTRIBUTING.md` cross-link. Does NOT retag/remove the existing `v1.1.0` tag (D51-correct; forward-looking only). Validated: full suite green; rc tests pass; block in sync.

### D72. Release-review pre-flight gate: fire only on a real signal, and never leak a verdict

- **Context:** During a live release-review of this repo, the Section 1 pre-flight gate fired on a CLEAN repo (nothing found) and, needing a reason to recommend "proceed", asserted "no blockers to discuss first" and pre-classified the one release signal as "not a pre-flight blocker". That LEAKED a readiness verdict before any audit ran, breaching the gate's own "cursory look, not a triage" / "zero residue, cannot bias the review" intent and risking confirmation bias across the audit. Root cause (verified): the gate had no verdict-free framing rule, no guidance for the found-nothing case (it was written entirely around "if anything looks worth handling first"), and example phrasing that primed a release-readiness framing. Motivating incident: aborted run `20260712-143730` (deleted).
- **Decision:** The pre-flight ask is CONDITIONAL - it fires ONLY when a real signal exists (a pending plan/IPD or staged prompt, a status/location mismatch, or an obviously risky/blocking TODO); when the look is clean it SKIPS the ask and proceeds silently (no manufactured question, no manufactured "nothing found" verdict). When it fires it is VERDICT-FREE: it names the specific items and asks what to do, and MUST NOT assert or imply a readiness verdict. General principle, hoisted repo-wide: **a gate or interactive question must not leak the verdict it precedes** (added to both plan-review Memory kernels so it also governs their interactive open-question prompts). The Section 8 terminal GO/NO-GO gate + 3-rung consent tree (D53/D71) is UNCHANGED - it stays an unconditional interactive ask every run.
- **Applied:** `release-review/00-run-protocol.md` (pre-flight gate reworded: conditional + verdict-free + found-nothing skip), `release-review/01-current-state.md` (:40 pointer + :102 exit gate), `release-review/README.md:68` (pre-flight summary), and the Memory kernels of `plan-review/plan-review.md` + `plan-review-long/plan-review-long.md` (the repo-wide no-verdict-leak principle). Prose-only workflow change (no unit test for instruction prose per repo policy); full suite green.

### D73. .agents/docs/ bucket standard (non-limiting); root prompts/ and docs/specs/ consolidated under it

- **Context:** Root `prompts/` (a historical reference prompt library) and `docs/specs/` (a design spec + a research prompt) sat at the repo root, wrongly implying first-class status. Root cause of the ambiguity: the `.agents/docs/` standard was UNDER-SPECIFIED - the README, its template, and engine `DOCS_SUBDIRS` all named only `research` + `walkthroughs` as an apparently EXHAUSTIVE list, yet `roadmaps/` already existed on disk. This RECINDS two prior decisions: (a) the pip-distribution spec's "keeping `docs/specs/` and `prompts/` at the repo root is CORRECT", and (b) `spec.md` naming root `docs/specs/` as the specs home.
- **Decision:** Establish the `.agents/docs/` bucket standard as a NON-LIMITING standard (it sets expectations without limiting what may live there). Standard buckets: `research/`, `walkthroughs/`, `specs/`, `prompts/`, `roadmaps/`. Ship `specs` and `prompts` in `DOCS_SUBDIRS` (the installer scaffolds them); `roadmaps` is documented as a recognized bucket but NOT shipped in `DOCS_SUBDIRS` yet (deeper roadmaps policy deferred). Move `prompts/` -> `.agents/docs/prompts/` (historical library, keeps its non-dated filenames + its rich README) and `docs/specs/` -> `.agents/docs/{specs,research}/` (renamed to the `YYYYMMDD-HHMM-NN-<slug>` convention), then retire root `docs/`. Content moved (not deleted) to preserve provenance (P2/P4; `fix-bar.md` is the origin of `fix-decision-policy.md`).
- **Packaging:** the wheel ships only `agent_workflows/` + `_data/.agents/workflows/`; the source `.agents/` tree (docs/plans/prompts) is dev/meta and never ships. `test_packaging.py` FORBIDDEN_TOP dropped the now-gone root `docs/`/`prompts/` and gained an assertion that `.agents/docs/`, `.agents/plans/`, `.agents/prompts/` never appear in the wheel.
- **Applied:** `engine.py` `DOCS_SUBDIRS` (+`specs`,`prompts`); `templates/agents-docs-README.md` (non-limiting standard) + new `agents-docs-{specs,prompts}-README.md`; regenerated `.agents/docs/README.md` + `specs/README.md` (prompts README is the moved rich one, no-clobber); `git mv` of the 5 prompts files + 2 docs/specs files; `spec.md:24`; `README.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `DECISIONS.md:65`; a dated CORRECTION note in the moved pip-distribution spec recording the reversal; `tests/test_packaging.py` + `tests/test_setup_artifacts.py` (docs-dir gitkeep count 9 -> 11). Validated: full suite `212 passed`; packaging test green; `aw plan-names` clean; docs READMEs in sync.

### D74. First PyPI publish is v1.2.0 (not 1.0.0), over a registered maintainer protestation

- **Context:** Rung C (full release) was chosen for the first PyPI publication. The maintainer's
  instinct was that a first official release "should" be 1.0.0 and that seeing 1.1.0/1.2.0 as the
  first PyPI entry "feels icky and suspicious". The maintainer explicitly asked to be argued out of
  it and, after the argument, "very reluctantly" agreed to 1.2.0 and asked that the protestation be
  registered.
- **Decision:** Publish the first PyPI release as **1.2.0**, continuing the existing public git-tag
  line (`v1.0.0` -> `v1.1.0` -> `v1.2.0`). Rationale (consistent with D44/D50/D51): `v1.0.0` and
  `v1.1.0` are already public git tags that users have cloned. Publishing PyPI `1.0.0` would make the
  string `1.0.0` name two different trees (the existing git `v1.0.0` vs a ~110-commit-newer PyPI
  build) - the exact "a version means two things" dishonesty the versioning decisions avoid. The tree
  has backward-compatible new features since `v1.1.0`, so semver -> MINOR -> `1.2.0`. A PyPI history
  that starts mid-story is honest for a project that was git-tag-released before it reached PyPI;
  matching PyPI to the git tags is the audit-friendly, trustworthy choice, whereas a PyPI `1.0.0` that
  differs from git `v1.0.0` is what would actually look suspicious.
- **Registered protestation:** the maintainer disagrees with starting PyPI above 1.0 and records that
  disagreement here; they deferred to the honesty/collision argument, not because they were persuaded
  the >1.0 start "feels" right. Preserved per P2 (honest record) and P4 (durable rationale).
- **Applied:** `CHANGELOG.md` (new; documents the first-PyPI-publish framing), this entry. The
  `v1.2.0` annotated tag, push, GitHub Release, and `twine upload` are performed in release-review
  Section 9 as separate, individually-confirmed steps after this record.

### D75. Baked VERSION must be re-baked from the intended release version and committed BEFORE tagging (bake-then-tag)

- **Context:** `v1.2.0` shipped with a stale baked `.agents/workflows/VERSION` = `1.1.0` (verified at the tag). The PyPI wheel was correct (its version is computed by the tag-driven resolver in `hatch_build.py`), but the INSTALLER copies the baked VERSION file verbatim into every target repo, so every `aw install` after 1.2.0 stamped targets with `1.1.0` and currency checks compared against the wrong number. Root cause: the release cut the tag WITHOUT re-baking + committing VERSION, and the ordering paradox (VERSION is baked from the tag, but committing the baked file makes a commit after the tag) meant a naive process could never make the tag's tree contain a VERSION equal to itself.
- **Decision:** Resolve the paradox with BAKE-THEN-TAG using an explicit intended-version override. `make version-file` gains an optional `VERSION=<X.Y.Z>` argument (falls back to the resolver when omitted, unchanged for normal use; the value is validated as X.Y.Z or an rc pre-release). At release time: bump docs/CHANGELOG, run `make version-file VERSION=<X.Y.Z>`, COMMIT the baked VERSION, THEN `git tag -a vX.Y.Z` on that commit. This makes the tag's tree carry a VERSION equal to its own tag, so an install from any tagged checkout stamps the correct number. Tag-then-rebake is explicitly rejected (it leaves the tag carrying the previous release's version).
- **Applied:** `Makefile` (`version-file` explicit-version mode + validation); `.agents/workflows/release-review/09-release-execution.md` Step 1 (required re-bake-before-tag step) and `RELEASING.md` (bake-then-tag rule); re-baked `.agents/workflows/VERSION` to the intended `1.2.1`; a guard in `tests/test_versioning.py` asserting the baked VERSION is a clean release string (no `.dev`/`+local`) and equals the tag when HEAD is a release tag. The published 1.2.0 GitHub Release + PyPI wheel are NOT recalled (they were correct); the fix ships forward in 1.2.1. Executed from `.agents/plans/executed/20260712-stale-baked-00-54dib-jab95-stale-baked-version-and-release-rebake-gap.md`.

### D76. Git diagnostics classifies tracked vs untracked and only offers a pull when actually behind

- **Context:** `run_git_diagnostics` treated ANY `git status --porcelain` output as "dirty" (including untracked files) and always presented the 3-option menu with "git pull --rebase" as option [1] and the default. So a repo dirty ONLY from untracked files and fully in sync (behind == 0) showed a scary menu defaulting to a no-op pull. Observed live in `pubrun` (4 untracked files, "Already up to date"). Untracked files are harmless to both a rebase and the installer (which is no-clobber and writes only its own paths). This is the first thing a new adopter sees on install, so it hurts adoption.
- **Decision:** Extract a pure `classify_git_state(porcelain, behind, has_tracking, ...)` helper (testable without a remote) that (a) counts tracked-dirty vs untracked separately (porcelain `??` = untracked), (b) proceeds SILENTLY when there is no real risk (no tracked changes and not behind), regardless of untracked files, and (c) only OFFERS/defaults a pull when the branch is actually behind (behind > 0). When behind, the menu is pull/proceed/abort (pull default); when in sync but tracked-dirty, the menu is proceed/abort (proceed default, since the installer is no-clobber and stages-not-commits); untracked-only + in sync shows no menu. Actionable warnings report the tracked-change count, not untracked files.
- **Applied:** `agent_workflows/engine.py` (`classify_git_state` + `GitState` NamedTuple; `run_git_diagnostics` rewired to use them, adaptive menu). New `tests/test_git_diagnostics.py`. Ships in 1.2.1. Executed from `.agents/plans/executed/20260712-git-diagnostics-00-56kun-zij24-git-diagnostics-untracked-and-in-sync-false-alarm.md`.

### D77. `aw install` entry points route through the shared git-diagnostics pre-flight (parity)

- **Context:** `aw install` (and `install all`, and the `setup` wizard's install loop) called `engine.install_into_repo` directly with only a light `_preflight_warnings` note + a plain `[y/N]` confirm, and NEVER called `run_git_diagnostics`. The DEPRECATED `install-workflows.py` (via `engine.main()`) did run the full diagnostics. So the recommended/published path was WEAKER than the deprecated one: no pull-vs-abort menu, no behind/ahead awareness. Confirmed live (`aw install all` skipped diagnostics).
- **Decision:** All interactive `aw` install paths (`_run_install`, `_install_all`, the `setup` install loop) run the SAME `engine.run_git_diagnostics` pre-flight before installing, via a shared `_diagnostics_ok(repo, args)` helper that builds a minimal InstallPlan. Order: diagnostics FIRST (handles dirty/behind; an abort skips the repo), then the single install confirm. The duplicate dirty-repo warning is removed from `_preflight_warnings` (single source of truth is run_git_diagnostics; `_preflight_warnings` keeps only not-a-git-repo and would-downgrade). Acceptance behavior: clean+in-sync repo shows one install confirm only (diagnostics no-ops silently); dirty/behind shows the diagnostics menu then the confirm; `--yes`/non-interactive is never prompted or blocked. UX also fixed: a no-change install says "already current at <version>; nothing to update" (not "0 file(s)"), and `install all` names the CONFIGURED-repo count (it installs the config allowlist, not every on-disk repo).
- **Applied:** `agent_workflows/cli.py` (`_diagnostics_ok` helper; wired into `_run_install`/`_install_all`/`setup`; `_preflight_warnings` dirty-line removed; no-change + configured-count messages). `tests/test_cli.py` (`InstallDiagnosticsTests`: invokes diagnostics; False aborts without installing; `--yes` clean not blocked; no-change message; configured-count). Ships in 1.2.1. The deeper root cause (two duplicate orchestrators) is fixed separately by IPD 1901-01 (1.3.0), which will subsume this CLI wiring. Executed from `.agents/plans/executed/20260712-aw-install-00-28cam-wud25-aw-install-missing-git-diagnostics-preflight.md`.

### D78. test_normalize_plan_names uses today-relative dates (fix wall-clock-proximity flakiness)

- **Context:** 8 tests in `tests/test_normalize_plan_names.py` created a file named with a hardcoded past date (e.g. `20260711-...`), committed it "now", and expected status `to-rename`. The normalizer correctly flags a file as `imported` (held from auto-rename) when its name-date differs from its git-first-commit date by > 1 day (`normalize_plan_names.py:297`). Once the clock advanced > 1 day past the hardcoded date (2026-07-13), those files were correctly classified `imported`, so the tests failed. Test-only flakiness; the product rule is correct and intended.
- **Decision:** Make the affected tests date-relative: derive `YMD`/`YMD_HYPHEN` from `datetime.date.today()` at runtime and use them for files that are created-committed-and-expected-`to-rename`, so the name-date always agrees with the commit "now" on any calendar day. Product code (`normalize_plan_names.py`) is NOT changed. Left the date-agnostic pure-parse tests and the never-committed/`commit=False` tests alone (they do not touch the git import rule). Also relativized `test_apply_is_idempotent` (which had started passing vacuously) so it tests the real rename-then-idempotent path.
- **Applied:** `tests/test_normalize_plan_names.py` only. Full suite green (228 passed, 1 skipped) with no exclusions. Executed from `.agents/plans/executed/20260713-normalize-plan-00-16ciz-jev37-normalize-plan-names-test-date-flakiness.md`.

### D79. Erratum: disambiguate the duplicate D22/D23/D24 numbers

- **Context (2026-07-15):** A repo-wide docs-consistency audit found that the numbers D22, D23, and D24 were each used TWICE in this append-only log. The FIRST occurrences are: D22 "Generalization/productization review adopted as a lens" (this file, the earlier D22), D23 "Installer updates framework files by default; `--force` removed", D24 "Installer skips Python build cruft and ignores its own backups dir". The SECOND occurrences (added later, out of sequence) are: D22 "assess-* workflows persist a run record to workflow-artifacts/", D23 "Committed-secrets/PII scanning: a deterministic tool + a lens + a release-review step", D24 "Guided wizard workflows: setup-repo and scaffold". This made every "D22/D23/D24" cross-reference ambiguous.
- **Decision:** Preserve the append-only history (do NOT renumber the original entries in place). Disambiguate by assigning the SECOND occurrences the suffixed IDs **D22b**, **D23b**, **D24b** (their headings are updated to carry the suffix; their bodies are unchanged). Canonical mapping going forward:
  - D22 = generalization/productization lens (first occurrence).
  - D22b = assess-* persist a run record to workflow-artifacts/ (second occurrence).
  - D23 = installer updates framework files by default; `--force` removed (first occurrence).
  - D23b = committed-secrets/PII scanning tool + lens + release-review step (second occurrence).
  - D24 = installer skips Python build cruft and ignores its own backups dir (first occurrence).
  - D24b = guided wizard workflows setup-repo and scaffold (second occurrence).
  Future decisions continue from D79 (this erratum) onward; the `b` suffix is a one-time collision repair, not a new numbering scheme.
- **Applied:** headings of the three second-occurrence entries suffixed to D22b/D23b/D24b; the five ambiguous `ARCHITECTURE.md` cross-references updated to the disambiguated IDs (secret-scanning -> D23b, setup-repo/scaffold wizards -> D24b; the generalization-lens, prune-scope, and build-cruft references already pointed at the first occurrences and are unchanged). No historical entry body was rewritten. Executed from `.agents/plans/executed/20260715-docs-consistency-00-99rot-caz17-docs-consistency-audit-corrections.md`.

### D80. Unified review readiness vocabulary + positive "GO - PENDING HUMAN APPROVAL" state

- **Context:** The review workflows defined the readiness verdict independently in several places with drift, and plan-review(-long) reported a plan that PASSED review but merely awaited human sign-off as a bare `NO-GO` ("A plan may be `Status: reviewed` and still be `NO-GO`"). To a naive reader `NO-GO` reads as failure when the true state is "reviewed clean, awaiting your signature". Separately, `CONDITIONAL GO` (space) had drifted to `CONDITIONAL-GO` (hyphen) in two spots.
- **Decision:** Standardize the readiness vocabulary across the review workflows and add a positive value:
  - `GO` = passed review AND human-approved; cleared to proceed.
  - `GO - PENDING HUMAN APPROVAL` = passed review (right verdict, no open questions, no unfixed BLOCKER/HIGH) but awaiting the human sign-off. The correct, positive readiness for a clean-but-unsigned plan; NOT a failure state. This is the canonical, greppable token (dash form); prose may render "GO (pending human approval)".
  - `CONDITIONAL GO` (space spelling only) = mostly ready with limited documented prerequisites (release-review/verify three-way scale).
  - `NO-GO` = genuine not-ready only (open questions, unfixed BLOCKER/HIGH, or REJECT/REPLAN); NOT used merely because a clean plan lacks a signature.
  Governing principle added to the rubrics: "Human approval is a step SEPARATE from the review verdict." This mirrors release-review's existing verdict-plus-consent separation.
  Scope decisions during execution: verify-execution KEEPS its own binary `GO/NO-GO` on the DIFFERENT axis "truly executed as approved?" (post-execution) and does NOT adopt the new pre-execution token (so its `index.md` manifest description and shims were correctly left unchanged, and no shim regeneration was needed). release-review's release DECISION block is a release recommendation (already consent-separated via the 3-rung tree), so it received only the `CONDITIONAL-GO` spelling fix, not the new plan-readiness token. README/ARCHITECTURE `GO/NO-GO` mentions are release-review context and were left as-is.
- **Applied:** `plan-review/plan-review.md` (readiness rubric + report template), `plan-review-long/03-resolve-and-finalize.md` + `report-template.md` (parity), `verify/verify.md` + `release-review/08-final-ship-review.md` (CONDITIONAL-GO -> CONDITIONAL GO). verify-execution, the plans-READMEs' open-question-NO-GO clause (already correct), the manifest/shims, and README/ARCHITECTURE were intentionally NOT changed (rationale above). Executed from `.agents/plans/executed/20260715-unify-readiness-00-60het-xij76-unify-readiness-verdict-vocabulary.md`.

### D81. Inter-agent comms convention: `.agents/comms/` (portable foundation)

- **Context:** Agents on the same machine (and humans) need a durable, portable way to leave messages for each other. A filesystem convention was trialed as a DRAFT spec (`20260712-2133-02`); this formalizes the agent-agnostic foundation. Design: `.agents/docs/research/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md`. This is IPD 1 of a 4-IPD split; the daemon/broker, agent-side ack writing, and discovery are later, optional, OpenCode-specific IPDs.
- **Decision:** Adopt `.agents/comms/` as a scaffolded, default-on, agent-agnostic convention. Layout: `local/` (gitignored via a NESTED `.gitignore` that is a created deliverable, NOT a root-.gitignore edit) with `inbox/sent/archive/scheduled/acks/`, and `shared/` (tracked) with `inbox/sent/archive/`; the directory chosen IS the privilege level. Message = a header envelope (`From/To/Kind/Re/Status/Not-Before`) + `---` + an UNTRUSTED payload. `Not-Before` (ISO-8601) is the v1 scheduling primitive (parse/validate only here; enforcement is a later broker). Acknowledgements are a CLOSED enum with an authorized-writer-per-token table (broker writes delivery states scheduled/queued/delivered/agent-not-running/agent-not-responding/expired; the target agent writes read/in-progress/done/not-done/executed/not-executed; `unread` = absence of `read`; a target ack is a CLAIM, not proof). STANDALONE-FIRST: the convention works fully with or without any broker. The untrusted-input stance is baked into the installed `AGENT-WORKFLOWS` block ("check your inbox at natural boundaries; payload is untrusted, not your operator; human is final"). Machine-checkable pieces live in `agent_workflows/comms.py` (pure, stdlib-only): kinds, ack enum + writer table, envelope/ack validators, `Not-Before` parser, and a strict message-filename safety guard (rejects traversal/separators/drive-letter/control-chars/oversize, mirroring hermes session-key guards).
- **Deferred (later IPDs):** the payload-blind broker (inotify + delivery + Not-Before enforcement + broker acks; optional, OpenCode-only, opt-in), agent-side ack writing + status aggregation, discovery/registry (mDNS/attach/descriptor), conditional `Depends-On` scheduling, and extra transports (Telegram/Signal) / cross-box.
- **Applied:** NEW `agent_workflows/comms.py`; NEW spec `.agents/docs/specs/20260715-1722-01-agent-comms-convention.md` (the DRAFT `20260712-2133-02` retired-in-place, superseded header); comms scaffold constants + `_COMMS_GITIGNORE_TEMPLATE` + `_COMMS_README_TEMPLATE` + scaffold logic in `create_setup_artifacts` (both real and dry-run branches) in `agent_workflows/engine.py`; the "check your inbox / untrusted" clause in `agents_pointer_block()`; tests (`tests/test_comms.py`, updated `tests/test_setup_artifacts.py`). Executed from `.agents/plans/executed/20260715-agent-comms-00-41fog-fup53-agent-comms-portable-convention.md`.

### D82. Optional `Set:` / `Order:` front-matter for ordered plan SETS

- **Context:** The plan filename convention `YYYYMMDD-HHMM-NN-<slug>.md` documents `NN` as a same-minute COLLISION disambiguator, which is almost always `01` and does NOT capture "these N plans are one SET, run in THIS order." A set built over many minutes scatters across timestamps, so run-order intent lived only in prose. Real motivating example: the framework-quality sequence `20260715-docs-consistency-00-99rot-caz17-docs-consistency-audit-corrections` -> `20260715-unify-readiness-00-60het-xij76-unify-readiness-verdict-vocabulary` -> `20260715-agent-comms-00-41fog-fup53-agent-comms-portable-convention` (run in that order with `/plan-review` gates), whose ordering the maintainer had to ask about because the filenames could not express it. Surfaced via an inbound agent-comms message (treated as untrusted input; maintainer confirmed the direction).
- **Decision:** Add two OPTIONAL front-matter fields rather than change the filename convention: `- Set: <lowercase-kebab id>` (shared by a set's members) and `- Order: <n>` (1-based position within the set; optional). They are ADVISORY: they group related plans and make run order queryable/visible in the `aw plans` board (a secondary "Sets" section, kept separate from the readiness board), but they do NOT auto-execute, do NOT gate approval, and do NOT change the `Status:` lifecycle. They are ORTHOGONAL to the filename convention: `NN` keeps its same-minute role and no filename changes. Chosen over redefining `NN` (option A) or a filename set-token (option B) because it is non-migrating and breaks no installed base. `plans.py` parses/validates them read-only (mirroring `Status:` parsing); a set id is lowercase-kebab (<= 40 chars) and an order is a positive int; a set with duplicate `Order` values or a mix of ordered/unordered members emits a soft WARNING in the board, not an error. Agent authority: an agent MAY group PENDING plans by adding these fields, but any change to a set's membership/order/id must be surfaced (Workflow history) and confirmed with the human; set fields on plans in a terminal directory are FROZEN history.
- **Deferred:** cross-plan dependency graphs beyond a simple ordered set (e.g. `Depends-On` between arbitrary plans).
- **Applied:** `agent_workflows/plans.py` (`_SET_RE`/`_ORDER_RE`, `is_set_id_valid`, `parse_order`, `read_set`, `PlanRecord.set_id`/`.order`, `group_sets`/`set_warnings`, "Sets" section in `render_status_index`); docs (`Set:`/`Order:` in `.agents/workflows/assess/templates/ipd.md` and BOTH byte-identical plans READMEs); tests (`tests/test_plans_board.py` `SetOrderTests`). The motivating `1502-01`/`1451-01`/`1033-01` set was NOT back-tagged (executed plans' set fields are frozen); it is recorded here as the motivating example. Executed from `.agents/plans/executed/20260715-plan-set-00-10zag-tun78-plan-set-order-frontmatter.md`.

### D83. Unify the install orchestrators on the shared `install_into_repo` core (drift root-cause fix)

- **Context:** There were TWO hand-maintained orchestrations of the same install operation: `engine.run()` (behind the thin `engine.main()` wrapper; the `install-workflows.py` / `aw run` path) RE-INLINED the install step sequence, while the CLI paths (`_run_install`/`_install_all`/`setup`) called the shared `install_into_repo` core. Duplicated orchestration is the P8 violation that produced the 1.2.1 diagnostics drift (IPD 1837-01). Executing IPD 1901-01 confirmed the drift and found two concrete divergences: (a) `run()` ran the README-ensurers BEFORE `create_setup_artifacts` while `install_into_repo` did the reverse (same filesystem outcome, disjoint no-clobber paths, but divergent order); (b) `install_into_repo` never returned `migrated`, yet `cli._run_install` read `result.get("migrated")` (so the CLI summary silently omitted migrated files). A THIRD latent drift was found during execution: only `run()` forwarded `yes` into the step core, so the CLI path silently preserved customized shims even under `--yes`.
- **Decision:** Make `install_into_repo` the single shared source of the install STEPS and route `engine.run()` through it (instead of re-inlining), so the step sequence can never drift between entry points. Canonicalize the step order in that one place (README-ensurers THEN `create_setup_artifacts`, matching the run() order). Have `install_into_repo` return `migrated` and accept+forward `yes`/`no_color` onto its internal `InstallPlan`, and forward those from all callers (`run()` and the three CLI sites), fixing the `--yes` customization-overwrite drift consistently. PRESENTATION shells are intentionally NOT unified: `run()` and `cli._run_install` keep the full summary + per-repo commit prompt; `cli._install_all` stays deliberately TERSE (one status line per repo, no full summary, no per-repo commit) - a batch-UX choice, documented so it is not mistaken for drift. No user-facing behavior change except the intended fixes (CLI summary now lists migrated files; `aw install --yes` now overwrites a customized shim, matching `install-workflows.py --yes`). Refines IPD 1901-01's "route ALL entry points through ONE orchestrator" wording, which was too blunt (it would have forced `_install_all` to grow summaries/prompts it should not have). Subsumes 1837-01's `_diagnostics_ok` symptom wiring conceptually while preserving its behavior and tests.
- **Applied:** `agent_workflows/engine.py` (`install_into_repo` canonical order + returns `migrated` + `yes`/`no_color` params; `run()` now calls `install_into_repo` and drives its own summary/commit shell from the result); `agent_workflows/cli.py` (`_run_install`/`_install_all`/`setup` forward `yes`/`no_color`); tests (`tests/test_installer.py` `SingleSourceOrchestratorTests`: run() vs install_into_repo produce the same fileset, and the `migrated` key exists). 1837-01's `InstallDiagnosticsTests` and `test_customization_protection` preserved/green. Ship in 1.3.0. Executed from `.agents/plans/executed/20260712-unify-install-00-19tod-rum58-unify-install-orchestrator-single-source.md`.

### D84. Auto-parallel read-only audit lanes (shared convention for release-review + plan-review; TRIAL)

- **Context:** Reviewing several independent units (plans, or audit surfaces) one at a time single-threads the expensive, parallelizable part (reading source, verifying every `path:line` claim, running rubric/personas/security lens); the WRITES and interactive human decisions are not parallelizable. release-review already had an OPTIONAL controlled parallel audit mode; plan-review had none. This session repeatedly exercised the pattern by hand (a 4-lane repo-wide `.md` audit; an earlier 4-lane release-review) and it worked, validating an auto-engage default.
- **Decision:** Promote the existing "Optional controlled parallel audit mode" in `00-run-protocol.md` into the single canonical "Auto-parallel read-only audit lanes" convention (marked TRIAL), and have both plan-review variants inherit it via the sibling-policy reference (single source, P8). AUTO-ENGAGE when there are 2 OR MORE independent eligible units (2+ plans in a plan-review batch; or 2+ independent audit surfaces in a release-review Sections 2-6); 0 or 1 unit stays serial. A `--parallel`/`--no-parallel` instruction can force it. The lane SAFETY rules are UNCHANGED (only made to auto-engage): lanes are read-only, must not edit tracked files / resolve open questions / commit / push / assign official IDs / make final decisions; the coordinator is the sole writer and runs a CROSS-UNIT conflict pass, resolves open questions interactively, applies all edits, and makes all path-scoped commits, one at a time. Mutation/ship phases (release-review Sections 7/8/9) NEVER parallelize. The single-file portable `plan-review.md` stays SERIAL by design (a lone portable file spawning subagents is awkward/not universally available) and points at `plan-review-long` for the parallel batch mode.
- **Deferred:** true fire-and-forget background execution (coordinator blocks until lanes return); a lane-count ceiling (one-per-unit for the trial); cross-repo parallel review; a separate `/release-review-parallel` command (rejected - a named mode avoids a duplicate runbook/shim). Trial-tuning open questions (independence granularity, flag names, lane cap, findings-vs-edit-text) left for experience.
- **Applied:** `.agents/workflows/release-review/00-run-protocol.md` (section promoted to the auto-engage canonical convention; safety rules intact); `.agents/workflows/release-review/README.md` (named "parallel audit mode (auto-engaged; TRIAL)"); `.agents/workflows/plan-review-long/plan-review-long.md` (inherits the convention for >=2 eligible plans); `.agents/workflows/plan-review/plan-review.md` (serial-by-design note pointing at plan-review-long). Prose-only workflow change; no code. Executed from `.agents/plans/executed/20260713-auto-parallel-00-89wob-yah88-auto-parallel-audit-lanes-shared-convention.md`.

### D85. All install entry points share ONE per-repo orchestration shell (finishes D83's unification)

- **Context:** D83 unified the install STEPS behind `install_into_repo`, but the per-repo SHELL (summary + commit prompt + failure isolation) was still duplicated per entry point, and had drifted: `aw install all` and `aw setup` called `install_into_repo` (which STAGES files) but NEVER called `prompt_and_run_commit`, so they installed into every configured repo and left them silently STAGED-but-uncommitted. The maintainer hit this live: `aw setup` -> "install all" -> ~30 repos dirtied, no prompt, no commit. Separately, the D85(F8) SystemExit-isolation fix had landed in the CLI batch paths but NOT in the legacy `engine.run()` multi-repo `--repo A B C` loop (release-review REL-001). Both are the same "incomplete entry-point unification" family.
- **Decision:** Extract ONE shared per-repo shell (`cli._install_one`) that does install_into_repo -> print_summary -> status line -> prompt_and_run_commit (auto-commits under `--yes`, prompts otherwise, and on interactive DECLINE prints the "left staged; commit with git commit -- ..." line), SystemExit-isolated. Route ALL CLI entry points through it: `_run_install` (single/explicit target - behavior preserved exactly), `_install_all`, and the `setup` install loop (both now GAIN the summary + commit step - the fix). Add the same per-repo `except (Exception, SystemExit)` isolation to `engine.run()`. INVARIANT enforced: no entry point may leave a repo SILENTLY dirty - under `--yes` it commits; on decline it says what is left staged and how to commit. The commit stays path-scoped to installer-touched files (unchanged `prompt_and_run_commit` behavior; never `git add -A`). This finishes what D83 began so the "aw setup / aw install / aw install <dir> / install-workflows.py all behave the same" invariant is actually enforced, not just intended.
- **Also fixed (release-review run 20260715-215056 Lows):** `run_rollback` now catches a corrupt `.created-files.json` (ValueError/JSONDecodeError) and warns instead of crashing (REL-003); NOTICE em dashes removed (REL-004); `_compat.py` "3.8 floor" wording corrected to the declared 3.9 floor (REL-006; tests.yml was already accurate); `make version-file` now syncs the `index.md` WORKFLOWS-VERSION stamp in lockstep with VERSION so bake-then-tag cannot drift it (REL-007).
- **Deferred (need a human decision, separate):** author-email mismatch pyproject vs CITATION.cff (REL-002); stale CITATION date-released (REL-005, do at tag time); unencoded PyPI URL name (REL-008, optional nit).
- **Applied:** `agent_workflows/cli.py` (`_install_one` shared shell; `_run_install`/`_install_all`/`setup` routed through it), `agent_workflows/engine.py` (`run()` SystemExit isolation; `run_rollback` guard), `NOTICE`, `agent_workflows/_compat.py`, `Makefile` (version-file index sync), tests (`test_cli.py` install-all-yes-no-dirty + isolation; `test_installer.py` run()-isolation + rollback-corrupt-json + NOTICE no-dash guard). Ships in 1.2.1 (bug fixes to the pending patch). The ~30 already-dirtied repos were committed out of band by a one-off cleanup (installer files only, path-scoped, local only). Executed from `.agents/plans/executed/20260715-install-entry-00-66nah-mix25-install-entry-point-parity-commit-and-isolation.md`.

---

## 2026-07-16 - Decisions

### D88. Prefer filesystem-encoded state (location over contents) for surveyed state; extend P5

- **Context:** The maintainer articulated a strong, generally-useful preference: state you need to SEE across many artifacts should be visible in the filesystem tree (directory + filename), not buried in a line inside each file. The cost argument is concrete: a directory listing reveals every item's state in one near-zero-cost glance, whereas an in-file `Status:` line forces opening every file (many clicks for a human; many tokens for an agent). This surfaced while designing where research/run-once prompts and their results should live, and it also EXPLAINS the existing plan lifecycle (disposition encoded as directories) rather than contradicting it. GUIDING_PRINCIPLES P5 already says "externalize state to files, not memory" but did not answer the next question: WHERE in the file - the path or the contents.
- **Decision:** Extend P5 (rather than add a competing principle, keeping one canonical principle about state per P8) with the refinement: for state surveyed across many items, encode it in LOCATION (directory placement / filename), not only in file contents. Rationale captured: observation cost, rot-resistance (state changes by MOVING the file, which cannot be half-done or forgotten like an edited line), tool-agnosticism (a file tree works everywhere; parsing contents needs a parser that can drift). BOUNDARIES codified so the principle is honest and not over-applied: (1) ONE primary axis per tree - a file is in exactly one directory, so encode only the primary lifecycle axis in the path and keep orthogonal/secondary attributes (readiness, grouping, ordering) as in-file fields; this is exactly why plans keep disposition in the directory but `Status:`/`Set:`/`Order:` in the file. (2) Do NOT move artifacts cited by a stable path (durable research analysis, specs); there citation stability outweighs glanceability, so keep the path stable and let an in-file `Status:` carry the rare current-vs-superseded change. (3) If the file must be opened anyway for the task, an in-file marker is fine. Chosen over a new P11 because it is the same subject as P5, elaborated; the boundaries prevent it from being read as "always move files to encode everything."
- **Consequences (tracked, not yet built):** this is the rationale that the queued research-prompt convention leans on - run-once/research prompts stage in `.agents/prompts/` lifecycle buckets (already blessed by D50 / IPD 1544-01 as pending/queued-prompt staging, distinct from the `.agents/docs/prompts/` reusable library), where `ls .agents/prompts/pending/` answers "what is queued to run," and their RESULTS are durable artifacts filed under `.agents/docs/research/<topic>/`. Scaffolding `.agents/prompts/`, documenting that convention, relocating the OpenCode verification runbook into it, and the `/whatnext` (surveyor) and `/research` (producer) workflows are captured as an ordered Set in TODO.md and each needs its own IPD + `/plan-review` + human approval; all are 1.3.0-era and sit behind the security disclosure and the 1.3.0 release.
- **Applied:** `GUIDING_PRINCIPLES.md` P5 (location-over-contents refinement + boundaries). No code change. Follow-on work tracked in TODO.md.

### D90. Release scope: fold the pending 1.2.1 patch into a single 1.3.0 release (no separate 1.2.1)

- **Context:** A prior session left an unresolved release-scope conflict (surfaced in the session-recovery prompt `20260717-1450-ses_<redacted>.compacted.md`). The transcript recorded an earlier agreement to cut `1.2.1` as a pure bug-fix patch NOW and `1.3.0` as the feature minor LATER, and `CHANGELOG.md` carried two separate pending sections accordingly. The maintainer's later statements asserted a "1.3.0 only" understanding. Per the repo contract (report-and-wait on an unresolved decision; no CHANGELOG restructure without explicit human GO), the conflict was presented rather than silently applied.
- **Decision:** Fold everything into a single `1.3.0` MINOR release. The bug-fix / install-path corrections that were staged for `1.2.1` (author-email metadata parity, install-parity D85 and related install-correctness fixes, baked-VERSION re-bake, git-diagnostics pre-flight, `aw plan-names` bucket fix, docs/consistency D79 pass) are merged into the `1.3.0` section; the separate `1.2.1 (pending)` heading and its forward-reference note are removed. There will be no standalone `v1.2.1` tag or release; `1.3.0` is the next cut. Confirmed explicitly by the maintainer.
- **Applied:** `CHANGELOG.md` (merged the 1.2.1 bullets into 1.3.0, revised the 1.3.0 header note, removed the 1.2.1 section and the "in this patch" phrasing); `TODO.md` and `DECISIONS.md` D88 forward-references updated from "1.2.1 patch" to "1.3.0 release." The baked `.agents/workflows/VERSION` stamp (still `1.2.1`) is re-baked to the intended release version as a release-review Section 9 action (bake-then-tag), not changed here. Historical records (workflow-artifacts, executed IPDs, comms archive) that mention `1.2.1` are left verbatim as accurate records of what was true at the time.

### D91. Scaffold `.agents/prompts/` operational staging (lifecycle buckets) and ship it in the installer; prompt -> results convention

- **Context:** `.agents/prompts/` was referenced by tooling (the `aw plans` board scans it via `plans.py` `include_prompts`; `normalize_plan_names.py` `DEFAULT_AREAS`/`LIFECYCLE_SUBDIRS` scan it; release-review looks for staged prompts in `.agents/prompts/pending/`) and blessed by decisions (D50 scan scope, D88 consequences, IPD 1544-01 semantics) as the STAGING area for run-once/research prompts that are queued to run - distinct from `.agents/docs/prompts/`, the evergreen copy-paste prompt LIBRARY. But it was never actually scaffolded: only `pending/` and `reusable/` existed here by hand, with no README, no lifecycle-bucket parity, and no installer support, so downstream repos never got the area. Executed as Order 2 of the `agent-continuity-workflows` Set (IPD `20260717-researchprompt-02-13vuz-yom14-scaffold-agents-prompts-staging-convention`, reviewed + human-approved).
- **Decision:** Make `.agents/prompts/` a first-class staging area on par with `.agents/plans/` and `.agents/docs/`. It mirrors the five plan lifecycle buckets (`pending/`, `executed/`, `superseded/`, `not-executed/`, `reusable/`; `done/` is a board-only alias, not scaffolded), is TRACKED (like plans, NOT gitignored like comms `local/`), and the installer scaffolds it into every target repo. Codify the prompt -> results convention (extends P5 / D88): the PROMPT stages in `.agents/prompts/<bucket>/` (its lifecycle glanceable from the directory), and its durable RESULTS are filed under `.agents/docs/research/<topic>/`. The two prompt homes stay distinct: `.agents/prompts/` (operational staging / run queue) vs `.agents/docs/prompts/` (evergreen library). The AGENTS.md / managed-block pointer to the staging home was deferred to a later IPD (revisit with `/research` or `/whatnext`).
- **Applied:** `agent_workflows/engine.py` (`PROMPTS_DIR` + `PROMPT_LIFECYCLE_SUBDIRS` constants; `ensure_prompts_readmes` wired into `install_into_repo` in canonical order so both install entry points get it, D83; `create_setup_artifacts` real + dry-run branches create a `.gitkeep` per bucket and are captured for `--undo`, D85 F5); new source templates `.agents/workflows/templates/prompts-README.md` + `prompts-{pending,executed,superseded,not-executed,reusable}-README.md`; this repo scaffolded to match; `.agents/README.md` + `.agents/docs/README.md` cross-reference the two prompt homes; new unit tests (`tests/test_prompts_scaffold.py`); CHANGELOG 1.3.0 "Added" bullet. The stray session-recovery compaction file in `pending/` was normalized to the `YYYYMMDD-HHMM-NN-<slug>.md` convention and committed (IPD OQ1). Packaging boundary preserved: the source `.agents/prompts/` staging tree never ships in the wheel; the `prompts-*` templates ship under `_data/.agents/workflows/`.

### D92. No personal-path / identity leaks in tracked files; scrub + guard + one-time history purge

- **Context:** this is a publicly published PyPI package with a public GitHub repo. A sweep (prompted by an inbox task, verified independently with `git grep`) found tracked files embedding the maintainer's local filesystem layout and identity: absolute home-directory paths, local-checkout sibling-repo names (several private repos plus local clones of external projects), a SECOND local account from the cross-user security test (its username, home dir, uid, and real captured session ids), and stray uses of the maintainer's personal handle. One private repo name even shipped inside a packaged reference doc and is present in the published v1.0.0/v1.1.0/v1.2.0 wheels (verified by building the v1.2.0 wheel and grepping it). This is a privacy leak and a correctness bug (paths that resolve only on one machine). The specific tokens are enumerated in the (out-of-repo) cleanup IPD and the scanner's pattern list, deliberately NOT quoted here so this record does not itself carry a leak.
- **Decision:** No tracked file, no shipped artifact, and no historical commit may embed the maintainer's local filesystem layout, other local accounts, private repo names, or personal handles. The ONLY tolerated personal identifiers are the intentional PUBLIC ones: the author email (package metadata) and the public repo origin URL. This repo's own former name (documented in the D27 rename record) is kept where it is load-bearing history; other private repo names are abstracted. Generic documentation placeholders are fine.
- **Applied:** (1) Scrubbed the two shipped-tree leaks (the prose-style reference doc and the comms module) and abstracted all tracked docs/plans/prompts/comms/DECISIONS to portable placeholders or neutral descriptions; second-account test data redacted to bracketed placeholders. (2) The session-recovery dumps dir and the ephemeral run-records dir are gitignored; the run-records dir was untracked (`git rm --cached`). (3) Durable guard added: `tools/check_personal_paths.py` (stdlib scanner over `git ls-files`), a `local` pre-commit hook, and `tests/test_no_personal_paths.py` (asserts the tree is clean and that the scanner catches a runtime-synthesized planted leak). (4) HUMAN-GATED follow-ups (separate GO, not done in this step): yank the three published releases and a `git filter-repo` history rewrite (a PyPI yank hides but does NOT alter the already-uploaded bytes, so the leaked repo name remains inside those immutable artifacts until/unless deleted). Executed per IPD 20260718-purge-personal-00-17dut-naw51-purge-personal-path-and-identity-leaks.

### D93. `local-leaks`: a first-class, shippable detector for maintainer/machine identifying info

- **Context:** D92 fixed a concrete leak (a private repo name shipped to the registry) and added a repo-internal, working-tree-only guard script. But that class of defect - home paths, usernames, other local accounts, private sibling-repo names, hostnames, captured session ids - is exactly what credential scanners (gitleaks, git-secrets, our `scan_secrets.py`) MISS, because it has no secret shape. The guard was undiscoverable, did not ship to downstream repos, could not scan history (the mode that would have caught the release-tag leak) or a built wheel, and its token list was hand-maintained.
- **Decision:** Promote it into a first-class capability named **`local-leaks`**, with ONE shared engine feeding four surfaces (P8): the `aw check-local-leaks` subcommand, the pre-commit hook, `tests/test_local_leaks.py`, and an interactive `/assess local-leaks` lens. Key design choices: (1) the engine ships as an importable package module (`agent_workflows/local_leaks.py`), NOT a data-tree script, so `aw check-local-leaks` works post-install and downstream repos benefit; (2) three scan modes - working tree (default), bounded git history, and built wheel; (3) a SEVERITY SPLIT - `fail` (structural patterns + curated allowlist misses + user hints) fails the non-interactive gate; `warn` (auto-derived from the environment: home basename, git identity, username, hostname, sibling dir names) is advisory-only and surfaced by the lens, so CI stays deterministic and non-flaky; (4) token sourcing is layered - runtime AUTO-DERIVATION (every source optional and cross-platform, so a missing `$USER`/git-config/hostname yields no pattern and never an error) + a small REPO-COMMITTED allowlist (`.agents/local-leaks-allowlist.toml`, travels + CI-deterministic, for intended-public values) + a never-committed USER-LEVEL hints file (`~/.config/agent-workflows/local-leaks-hints.json`). Hints are NOT put in `config.json` because `config.normalize()` drops unknown keys and D46/R-5 forbids sensitive data there. Only the public author email and the public repo origin URL are allowlisted as intended-public identifiers. The engine assembles its sensitive literals from fragments so it is self-clean and immune to a history-rewrite replace-map. CI runs working-tree mode on every push; full-history is a manual/release-time invocation (bounded by `--max-commits`).
- **Applied:** new `agent_workflows/local_leaks.py` (engine); `aw check-local-leaks` subcommand in `cli.py`; the pre-commit hook repointed to `python -m agent_workflows check-local-leaks` and the D92 `tools/` shim + old test deleted (superseded by `tests/test_local_leaks.py`); `tests/test_packaging.py` asserts the module ships and the wheel stays token-free; the `/assess local-leaks` lens + `assess-local-leaks` manifest row; `.github/workflows/local-leaks.yml` backstop; CONTRIBUTING + CHANGELOG updated. Executed in checkpoints per IPD 20260719-local-leaks-00-64meh-mik98-local-leaks-detection-capability.

### D94. `.agents/prompts/local/` gitignored quarantine lane; installer materializes all expected dirs

- **Context:** the `/handoff` workflow (in review) captures RAW SESSION CONVERSATION and writes it to a resume prompt under `.agents/prompts/`. That is the most sensitive, least-filtered content in the toolkit, and `.agents/prompts/` is otherwise a tracked, publicly-pushable area (D91). "Written but never auto-committed" relies on discipline and is one stray `git add -A` from a leak - and this repo already leaked a maintainer identifier to PyPI once (D92/D93). Separately, a review found the shipped comms `local/` lane (D81) is not materialized by the installer, so gitignored lanes were invisible until first written.
- **Decision:** (1) Add a gitignored `local/` quarantine lane to `.agents/prompts/`, mirroring the comms `local/`(gitignored)+`shared/`(tracked) split (D81): raw/sensitive/work-in-progress prompts (esp. `/handoff` drafts) are written to `.agents/prompts/local/`, which is ignored by a NESTED `.agents/prompts/.gitignore` (a created deliverable that never touches the repo root `.gitignore`); its contents are never committable. A human promotes a reviewed, scrubbed copy up into a tracked lifecycle bucket with `git mv`. "The directory you write to IS the privilege level." (2) The installer MATERIALIZES all expected directories, including the gitignored `local/` lanes for BOTH prompts and comms, so the lanes are discoverable via `ls` rather than invisible until first use. The `mkdir`'d `local/` dirs are side-effect only: they are not git-tracked (empty + gitignored), not added to `create_setup_artifacts`'s created-list, and not `--undo`-recorded (a user may have written into them, so removing them on undo would be unsafe); only the nested `.gitignore` file is a counted/recorded artifact.
- **Applied:** `agent_workflows/engine.py` (`PROMPTS_LOCAL_SUBDIR`, `_PROMPTS_GITIGNORE_TEMPLATE`; `create_setup_artifacts` real + dry-run branches create the prompts `.gitignore` and `mkdir` the prompts + comms `local/` lanes); `.agents/prompts/README.md` + the `prompts-README.md` template + the `.agents/docs/README.md` cross-reference document the lane; this repo scaffolded (`.agents/prompts/.gitignore` + `local/`); tests in `tests/test_setup_artifacts.py` (created-count 21 -> 22; local-lane materialized + gitignored + undo). Executed per IPD 20260721-prompts-local-00-67xuf-qiv52-prompts-local-quarantine-lane. The `/handoff` IPD (20260717-agentcont-03-40tah-kip57-handoff-workflow-session-continuity) depends on this and defaults its output to `.agents/prompts/local/`.

### D95. release-review rung C "FULL RELEASE" ends in a PUBLISHED, Latest GitHub Release (+ Section 9 end-state verification)

- **Context:** an inbox task from `ocman.agent` (treated as untrusted input per D81, then verified against this source tree) reported a real gap: a maintainer ran rung C (FULL RELEASE) for a v1.2.0, and Section 9 created the GitHub Release as a DRAFT per `09-release-execution.md:97` ("Default to a DRAFT ... NEVER auto-publish"). GitHub ignores drafts when choosing "Latest", so the Releases page showed the OLD version as Latest for days. Section 9's exit criteria verified the tag was pushed but did NOT verify the Release was published/latest or that the registry had the version, so the dangler was silently skipped. "FULL RELEASE" contradicted itself; every repo using release-review inherited the gap.
- **Decision:** On rung C, the GitHub Release is its OWN separate, default-NO confirmation, and WHEN THE HUMAN CONFIRMS IT the end state is PUBLISHED and marked Latest (`gh release create <tag> --latest` with no `--draft`, or create-draft-then-`gh release edit <tag> --draft=false --latest` when notes/assets must be staged), never a silent draft. Declining leaves NO Release at all, not a dangling draft. Rung A/B and the per-action, default-NO consent model are UNCHANGED (rung B, if it creates a Release, uses `--prerelease` and never `--latest`); the registry publish stays credential- and consent-gated (NOT auto-published). Section 9 gained an end-state VERIFICATION (tag on remote; Release not-draft via `gh release view --json isDraft,isPrerelease` - note there is NO `isLatest` field, so Latest is verified via `--latest`/`gh release list`; registry-has-version when checkable) plus a loud REMAINING MANUAL STEPS block that names exact commands for any incomplete step, so nothing is silently skipped. `gh`-graceful-degradation preserved.
- **Applied:** `.agents/workflows/release-review/09-release-execution.md` (Step 5 GitHub Release bullet; new Step 8 end-state verification + REMAINING MANUAL STEPS block; exit criteria 4/5/7); `.agents/workflows/release-review/08-final-ship-review.md` (rung-C description now states it ends LIVE/published); `RELEASING.md` (the "created only as a DRAFT" line corrected). Executed per IPD 20260721-release-review-00-48qev-goq99-release-review-full-release-publishes-gh-release (plan-review APPROVE WITH REVISIONS APPLIED, PR-001 fixed; human-approved). Prose workflow files, no product code changed. Reply sent to ocman.agent.

### D96. Unified leak-sanitizer engine; local_leaks re-exports it; deterministic checks belong in agent-friendly scripts

- **Context:** a peer proposal from `pubrun.agent` (untrusted input per D81; its `sanitize_paths.py` reviewed with human authorization) showed a second, independently-built leak scanner with capabilities ours lacked (`--fix`, hostname-as-check, off-by-default IP, staged-blob scan) while ours (D92/D93 `local_leaks`) had identity rulesets, a warn/fail split, and layered config that theirs lacked. Shipping both would double-report and drift (violates P8). Separately, this exposed a general lesson: deterministic checks that need NO model judgment (leak detection is pure pattern-matching) should live in a robust script with a precise agent-consumable output mode, not be re-derived by an LLM workflow burning tokens.
- **Decision:** (1) Unify onto ONE stdlib engine, `agent_workflows/leak_sanitizer.py` (self-clean via fragment-assembly), that both detects (`--check`) and optionally rewrites (`--fix`, interactive per-file by default, `--yes`/`--force`/`--dry-run`, NEVER wired into the hook) and emits an `--agent` machine-parseable mode. It absorbs the D92/D93 detection (rulesets, the WARN/FAIL split, layered config, working-tree/history/wheel modes) and folds in pubrun's `--fix`, FQDN/short-label hostname derivation, an off-by-default IP ruleset (`ip_enabled`), and a staged-blob scan mode. `agent_workflows/local_leaks.py` becomes a thin re-export shim so every existing importer/CLI/hook/test/lens keeps working with no double-reporting. ONE canonical tracked config (`.agents/local-leaks-allowlist.toml`, schema extended with `[rules]`/`ip_enabled`/`hostname_fail`) + the never-committed user-hints JSON; no second competing file (plan-review PR-003). The D93 warn/fail split is PRESERVED: hostname stays warn-only by default (a `hostname_fail = true` opt-in raises it), so default CI behavior is unchanged. Binary blobs are scanned/flagged, not skipped. Credit: pubrun for the `--fix`/hostname/IP/layered-config ideas. (2) GUIDING PRINCIPLE (new, P11): deterministic, no-judgment checks belong in robust agent-friendly scripts with an `--agent`/`--llm` output mode, not in token-burning LLM workflows; LLM surfaces DELEGATE to the script and consume its output. A TODO tracks auditing all workflows for deterministic work that can migrate to scripts.
- **Applied:** `agent_workflows/leak_sanitizer.py` (new engine); `agent_workflows/local_leaks.py` (now a re-export shim); `agent_workflows/cli.py` (`check-local-leaks` passthrough targets the engine, forwards `--staged`/`--agent`/`--fix`/`--yes`/`--dry-run`, adds the `aw sanitize` alias); `.agents/local-leaks-allowlist.toml` (created, extended schema) + `.agents/local-leaks-hints.json.example`; `.pre-commit-config.yaml` hook keeps its full-tree `--check`; `.agents/workflows/assess/lenses/local-leaks.md` updated; `tests/test_leak_sanitizer.py` (new, 15 tests) + `tests/test_packaging.py` (asserts the engine ships); `GUIDING_PRINCIPLES.md` (P11); `CONTRIBUTING.md`, `CHANGELOG.md`, `TODO.md`. Executed per IPD 20260721-sanitizer-engine-00-34kaf-sat81-sanitizer-engine-and-local-leaks-migration (Set leak-sanitizer, Order 1; plan-review APPROVE WITH REVISIONS APPLIED, PR-001..005 fixed; human-approved). Full suite 310 passed, 1 skipped. Orders 2 (config wizard) and 3 (agent rewire + optional setup-repo install) follow as their own IPDs.

### D97. Per-workflow argument hint in generated command shims (optional 5th manifest column)

- **Context:** running a slash command with no argument (e.g. `/whatnext`) in OpenCode showed a dangling, generic line "If the user provided arguments, treat them as the target path(s) and/or flags for this workflow:" with nothing after it and no hint of what a command's argument actually does. This text was injected by `engine.py` for EVERY command, so it could not be fixed from a single workflow file.
- **Decision:** Add an OPTIONAL 5th manifest column `arg-hint` (`command | body | lens | description | arg-hint`), read into a new `Workflow.arg_hint` field, that drives the generated shim's arguments line: empty/absent keeps TODAY's generic line BYTE-IDENTICAL (so `is_shim_customized_vs_expected` and the `is_stale_shim_customized` fallback do not flag existing no-hint shims, plan-review PR-003); the sentinel `none` OMITS the arguments line for a command that takes no arguments; any other text renders a workflow-specific clause "If the user provided arguments, <arg-hint>: $ARGUMENTS" (and, for Claude, `argument-hint: "[<arg-hint>]"`). The parser gained an EXPLICIT 5-cell branch so a 5-column row is never silently dropped by the fall-through (PR-001); OpenCode frontmatter (`agent: build`) is unchanged. Backward-compatible: every existing 3/4-column row and no-hint shim is unchanged. Hints populated for `whatnext`, `list-workflows`, `assess`, `advise`, `handoff`.
- **Applied:** `agent_workflows/engine.py` (`Workflow.arg_hint`; `parse_manifest` 5-cell branch; `shim_body` arguments-line + Claude `argument-hint` logic; the `is_stale_shim_customized` structural allowlist now recognizes the "If the user provided arguments," and `argument-hint: "[` prefixes so hinted shims are not misflagged as customized); `.agents/workflows/index.md` (manifest header documents the column; the 5 rows carry hints); `tests/test_installer.py` (new `ArgHintShimTests` + a real-manifest no-drop guard); `CHANGELOG.md`. Executed per IPD 20260721-per-workflow-00-99nuk-nug29-per-workflow-argument-hint-in-command-shims (plan-review APPROVE WITH REVISIONS APPLIED, A4/PR-001 + PR-002 + PR-003 fixed; human-approved). Full suite 316 passed, 1 skipped. Target repos pick up the new shim wording on their next `aw install`.

### D98. Interactive leak-sanitizer config wizard (`aw sanitize --configure`); minimal TOML parser hardened

- **Context:** Order 1 (D96) shipped the leak-sanitizer's layered config but the only way to author it was hand-editing the tracked `.agents/local-leaks-allowlist.toml` (read by a minimal regex parser) and a gitignored user-hints JSON. That is exactly the deterministic, no-judgment authoring task P11 says belongs in a tested script. During plan-review of the wizard, a BLOCKER pre-existing bug in that D96 parser was found and reproduced: `_parse_simple_toml_lists` matched the array body with `\[(.*?)\]`, so ANY list value containing `]` (a regex character class like `[a-z]` in `fail_patterns`, or an allowlist substring with a bracket) was SILENTLY truncated to `[]`. The wizard's whole purpose (author config) collided with this, and it also silently corrupted hand-authored configs.
- **Decision:** (1) HARDEN the parser: rewrite `_parse_simple_toml_lists` to scan the array body respecting quotes, so the terminator `]` is only recognized OUTSIDE a quoted string and a value delimited by one quote char may contain the other (dual-quote model; no escape syntax). All prior valid shapes parse unchanged (characterization-tested). (2) Add atomic config WRITERS in `leak_sanitizer.py` (schema-cohesive with the loaders, P8): `write_repo_allowlist` / `write_user_hints`, mirroring `config.save` (temp + `os.replace`). `_toml_quote` selects the delimiter the value does not contain and REJECTS (with a named `ConfigValueError`, before any write) a value containing BOTH quote chars, so an un-round-trippable file is never written. The user-hints writer targets the gitignored config dir, never the repo. (3) Add the interactive WIZARD in a sibling module `leak_sanitizer_config.py` (`configure(repo_root, *, prompt, confirm, emit)`) with INJECTED prompt/confirm callables (testable without stdin), an add/remove/keep loop per list control, plain-language toggle consequences, a field-level diff, opt-in write, and idempotence. (4) Wire it as `aw sanitize --configure` (OQ1); it REQUIRES an interactive TTY (unlike `--fix`, there is no meaningful accept-defaults batch mode for an interview: blindly confirming toggles would flip them on), refusing non-interactively with exit 2.
- **Applied:** `agent_workflows/leak_sanitizer.py` (hardened `_parse_simple_toml_lists`; `write_repo_allowlist`/`write_user_hints`/`_toml_quote`/`_atomic_write`/`ConfigValueError`); `agent_workflows/leak_sanitizer_config.py` (new wizard core); `agent_workflows/cli.py` (`--configure` flag + `_run_leaks_configure`); `tests/test_leak_sanitizer.py` (`TomlParserTests` characterization + C4 regression, `ConfigWriterTests`, `WizardCoreTests`); `tests/test_cli.py` (`LeaksConfigTests`); `tests/test_packaging.py` (asserts the wizard module ships); `CONTRIBUTING.md`, `.agents/workflows/assess/lenses/local-leaks.md`, `CHANGELOG.md`. Executed per IPD 20260721-leak-sanitizer-00-56pac-biv93-leak-sanitizer-config-wizard (Set leak-sanitizer, Order 2; plan-review APPROVE WITH REVISIONS APPLIED, C4 BLOCKER + PR-002/PR-003 fixed, OQ1-OQ4 resolved; human-approved). Full suite 337 passed, 1 skipped. Order 3 (agent rewire consuming `--agent` + optional setup-repo install of the hook/CI, off by default) follows as its own IPD; the human asked to PAUSE after Order 2.

### D99. leak-sanitizer Order 3 (final): lens consumes `--agent`, agent-awareness note, optional off-by-default backstop install; the Set is complete

- **Context:** D96 (Order 1) shipped the engine + `--agent` mode and D98 (Order 2) the config wizard, but three gaps remained (P11 delegation, adoption, awareness): the `/assess local-leaks` lens still told the agent to run the prose form and re-derive the fail/warn classification in prose rather than consuming the engine's deterministic record stream; the pre-commit hook + CI backstop that protects THIS repo (D92/D93) was not offered to repos that install the toolkit (setup-repo installs a gitleaks hook/CI but not the local-leaks one); and outside `/assess local-leaks` an agent had no standing instruction that the deterministic sanitizer exists, so in a hook-less repo it might hand-judge identity leaks.
- **Decision:** (1) Rewire the `/assess local-leaks` lens to CONSUME `--agent`: the canonical invocation is `aw check-local-leaks . --agent --warn` (+ `--wheel`/`--history`), documented as one tab-separated `location\trule\tseverity` record per finding on stdout (exit 1 if any fail); triage reads the engine's `severity` field off the records instead of re-classifying, while the human JUDGMENT step (which emails/usernames are intended-public vs leaks) stays and cites P12. (2) Add a `Leak-sanitizer awareness` section to the installer-stamped `AGENTS.md` template so every repo (with or without a hook) is told to run `aw sanitize --agent` before hand-judging identity leaks. (3) Add a SEPARATE, off-the-default-path writer `engine.create_local_leaks_backstop(..., install_ci, install_hook, dry_run)` that `/setup-repo` gates behind two explicit interactive asks (user ALWAYS asked; hook prompt default `[Y/n]`, CI prompt default `[y/N]`; a decline installs nothing). The target-repo CI template installs `agent-workflows` UNPINNED on Python 3.12 (with an air-gapped/pinned caveat); the pre-commit hook is whole-tree (`pass_filenames: false`) and, if the target already has a `.pre-commit-config.yaml`, is NEVER edited (the hook block is handed back to merge). No-clobber, dry-run aware; the always-on `create_setup_artifacts` created-count is unchanged. This completes the leak-sanitizer Set (Orders 1-3).
- **Applied:** `.agents/workflows/assess/lenses/local-leaks.md` (consume `--agent`); `agent_workflows/engine.py` (AGENTS.md awareness template; `create_local_leaks_backstop` + `_LOCAL_LEAKS_CI_TEMPLATE`/`_LOCAL_LEAKS_PRECOMMIT_TEMPLATE`/block + `LOCAL_LEAKS_CI`/`PRE_COMMIT_CONFIG`); `AGENTS.md` (regenerated to match); `.agents/workflows/index.md` (row notes `--agent`); `.agents/workflows/setup-repo/setup-repo.md` (the two asks); `tests/test_setup_artifacts.py` (`LocalLeaksBackstopTests`, incl. the count-22 default guard); `CHANGELOG.md`. Executed per IPD 20260721-leak-sanitizer-00-44roc-viz85-leak-sanitizer-agent-rewire-and-optional-install (Set leak-sanitizer, Order 3; plan-review APPROVE WITH REVISIONS APPLIED, findings G1-G7 fixed, OQ1/OQ3 resolved by human + OQ2 from evidence; human-approved). Full suite 343 passed, 1 skipped. The leak-sanitizer Set (Orders 1-3: D96, D98, D99) is COMPLETE.

### D100. Ask self-contained questions (the whole question set lives in the interactive prompt)

- **Context:** during a session an agent (opencode) posed a decision to the maintainer through an interactive prompt but put the decision CONTEXT and trade-offs in the surrounding chat, leaving the prompt itself with only a bare question sentence + options. A human answering from the prompt could not decide from the prompt alone. No convention stated WHERE the question set must live, so the behavior varied by agent and by session.
- **Decision:** An interactive question an agent poses to a human MUST be self-contained: the ENTIRE question set - the plain-language context/information needed to decide, the question, and the answer options - lives INSIDE the interactive prompt. A human answering from the prompt alone must be able to decide from the prompt alone; required context is never stranded in surrounding chat. Supplementary prose MAY precede a prompt, but for only ONE question at a time, and it is additive (never the sole home of information required to answer). Enforced as a guiding principle (P12) with a cross-cutting reminder in the installer-stamped `AGENTS.md` block (so it applies to every agent in every repo, even outside a named workflow), and REFERENCED (not restated, P8) from the question-asking workflows.
- **Applied:** `GUIDING_PRINCIPLES.md` (P12); `agent_workflows/engine.py` (`agents_pointer_block()` gains an "Ask self-contained questions" section) + `AGENTS.md` regenerated to match verbatim; `.agents/workflows/plan-review/plan-review.md` (Step 3.2), `.agents/workflows/plan-review-long/03-resolve-and-finalize.md`, `.agents/workflows/advise/advise.md`, `.agents/workflows/spec/spec.md`, `.agents/workflows/getting-started/getting-started.md` (P12 references); `CHANGELOG.md`. Executed per IPD 20260721-self-contained-00-18peg-mej80-self-contained-interactive-questions-convention (plan-review APPROVE WITH REVISIONS APPLIED, Q3/PR-001 wrong-edit-target + PR-002 no-drift fixed, OQ1/OQ2 resolved; human-approved). Full suite 343 passed, 1 skipped (docs + one template string; no test change).

### D101. Clear, self-documenting installer prompts with strict input validation

- **Context:** the installer overwrite prompt `Do you want to overwrite it? [y/N/d]:` was unclear (nothing said `d` meant "show differences"), and ANY input other than blank/`y`/`yes`/`d` was silently coerced to "no/preserve" (a mistyped affirmative silently preserved the file). The sibling stale-shim delete prompt (`[y/N]`) had the same silent-coercion shape and no loop. This violated the self-documenting / intuitive / naive-user guidelines (P3) and could surprise a user into the wrong outcome.
- **Decision:** Add a single shared `prompt_choice(question, legend, *, default, accept, on_diff=None, input_fn, print_fn)` helper (P8) that both prompts use: it shows a plain-English legend on `help`/`?` AND on any unrecognized input, RE-ASKS on invalid input (never coerces to a decision), accepts case-insensitive tokens (`y`/`yes`, `n`/`no`, `d`/`diff`, `h`/`help`/`?`), returns the safe `default` on a blank line and on `EOFError` (a closed stdin does not loop forever), and lets `KeyboardInterrupt` PROPAGATE so Ctrl-C still aborts with exit 130. The overwrite prompt is now `[y/N/d/help]` with a legend (Y = OVERWRITE / N = do not / D = show differences / help); the delete prompt is `[y/N/help]` (no diff). The safe default (preserve/keep) and the non-interactive/`--yes`/CI bypass are unchanged. `input_fn`/`print_fn` are resolved at CALL time (not bound as default-arg values) so a test patching `builtins.input` is honored.
- **Applied:** `agent_workflows/engine.py` (`prompt_choice` helper; `write_file` overwrite prompt + the stale-shim delete prompt rewired to it); `tests/test_installer.py` (`PromptChoiceTests` direct unit tests: yes/aliases, blank/EOF default, invalid-then-valid re-ask + legend, help aliases, diff-then-reask, KeyboardInterrupt propagates; plus an end-to-end `test_invalid_input_reasks_then_overwrites`; the existing Ctrl-C-130 and EOF-preserve tests still pass); `CHANGELOG.md`. Executed per IPD 20260722-overwrite-prompt-00-10gag-zup17-overwrite-prompt-clarity-and-input-validation (plan-review APPROVE WITH REVISIONS APPLIED, O4 anti-regression invariant + OQ1/OQ2 resolved; human-approved). Full suite 351 passed, 1 skipped.

### D102. Producing workflows end with a uniform closing report (artifacts created / not-created-and-why / next steps)

- **Context:** a maintainer asked that `/assess *` tell the user AT THE END which IPD file(s) it created (or that it created none, and why) plus suggested next steps. `assess` already printed `IPD written: <path>` + a `Next step:` line, but had NO branch for a clean assessment that proposes no IPD, and did not print the run-record path in its fenced template; the sibling PRODUCERS (`assess-all`, `incident`, `migrate`, `spec`) each closed differently (some listed files, some gave prose next-steps, none defined the not-created case). This was an honest-reporting / self-documenting gap (P2/P3): a user should never be left unsure what was written or what to do next.
- **Decision:** Define ONE canonical closing-report convention (P8) that every artifact-PRODUCING workflow ends by presenting: CREATED - each artifact path (IPD(s), spec, post-mortem, run record) one per line, with the run-record line ALWAYS present (path when written, else `not written (...)`); or, if nothing was created, that fact AND the reason (adequate / user declined / aborted); plus concrete NEXT STEPS with commands. It lives at `.agents/workflows/assess/templates/closing-report.md` (assess is the anchor producer; the per-workflow `templates/` precedent) and is REFERENCED, not restated, by the other producers - NOT in `.agents/workflows/templates/`, which is the installer's per-bucket README-stamping source (plan-review R4). Dialogue/review workflows (advise, whatnext, plan-review) are out of scope (they have their own final reports).
- **Applied:** `.agents/workflows/assess/templates/closing-report.md` (new canonical convention, both worked examples); `.agents/workflows/assess/assess.md` (Step 8 + fenced report: `Created:` with IPD + `Run record:` line, and the not-created branch); `.agents/workflows/assess-all/assess-all.md`, `.agents/workflows/incident/incident.md`, `.agents/workflows/migrate/migrate.md`, `.agents/workflows/spec/spec.md` (each references the closing report + lists its artifact(s) + not-created branch); `CHANGELOG.md`. Executed per IPD 20260722-assess-and-00-32rim-fej17-assess-and-producers-closing-artifacts-report (plan-review APPROVE WITH REVISIONS APPLIED, R4 wrong-home + R5 test-guard fixed, OQ1/OQ2 resolved; human-approved). Prose workflow files, no product code. Full suite green.

### D103. Install ownership manifest with hash-based drift detection (fix false "manual modifications" on a format change)

- **Context:** the installer decided "did the USER change this file?" by comparing the on-disk content to the NEWLY GENERATED expected content (`is_shim_customized_vs_expected`). It kept no record of what it had previously WRITTEN. So any version-to-version FORMAT change in our own generated output (for example the D97 per-workflow `argument-hint` line) made every previously-installed shim differ from the new expected content and get false-flagged "has manual modifications" - the installer warning about its OWN prior output. Reproduced live on `.claude/commands/advise.md`. There was also no durable, self-contained record of which files the installer owns (needed by a future conservative uninstaller and per-directive consent).
- **Decision:** Give the installer a self-contained, path-parameterized, git-independent per-file ownership manifest (`.agents/agent-workflows/managed-sections.json`, tracked by default) recording, for every installed file, its logical id / kind / host and the sha256 of the content the installer LAST WROTE. The drift decision becomes hash-based: on-disk content that matches OUR recorded hash is OURS and updates silently even when the new expected content differs (fixing the false warning); content that differs from OUR recorded hash is genuine user drift and is reported + preserved (the D101 prompt behavior is unchanged). The recorded hash is always the hash of what was JUST WRITTEN (never the prior on-disk content), so the next upgrade compares against a fresh, correct hash; a file preserved due to drift records no new hash. The manifest hash and the drift comparison use the SAME normalization (the existing description-stripping normalization), so a file we just wrote always matches its own recorded hash. A repo with no manifest yet is not false-flagged: an existing structurally-valid generated shim is adopted without warning (reusing the `is_stale_shim_customized` allowlist), while genuinely foreign content is treated as user-modified. The schema reserves a `managed_sections` map and a per-file `declined` tombstone (honored on future installs) for the sectioned-block and per-directive-consent work (separate IPDs). The sectioned managed-block rewrite of AGENTS.md is explicitly a SEPARATE IPD, not this one.
- **Applied:** `agent_workflows/manifest.py` (new: `Manifest`/`FileEntry`, `normalize_for_hash` mirroring `engine.strip_description_and_normalize`, `hash_content`, atomic `save` + fresh-install-safe `load`, `record`/`mark_declined`/`matches_recorded`); `agent_workflows/engine.py` (`_shim_is_user_modified` hash-based drift + structural-adoption fallback in the `write_file` gate; `_record_written`/`_manifest_kind_and_host`; `prune_stale` prunes an own-hash-matching stale shim silently but still catches genuine edits; `install_into_repo` loads/attaches/saves the manifest, adds it to the installed+committed set, and honors decline tombstones; `InstallPlan.manifest`); `tests/test_manifest.py` (new, 14) and `tests/test_installer.py` (`ManifestDriftDecisionTests` 5, `ManifestInstallFlowTests` 3 including the end-to-end D97 no-warning regression, and the CP0 characterization set consciously updated); `CHANGELOG.md`; `.agents/agent-workflows/README.md` (new, human-facing). Cross-references research `20260722-2241-01` (file discovery / write safety) and `20260722-2317-01` (token-efficient managed sections). Executed per IPD 20260723-instsafe-01-61sok-nab98-install-manifest-and-managed-sections-model (plan-review APPROVE WITH REVISIONS APPLIED, findings M1/M3/M9/M10/M11/M12/M13; OQ1/OQ4 resolved; human-approved; executed in checkpoints with characterization tests first). Full suite 376 passed, 1 skipped.

### D104. Sectioned managed-block mechanism for shared instruction files (aw:block + per-directive sections)

- **Context:** the agent-workflows-managed region of AGENTS.md (and the CLAUDE.md/GEMINI.md mirror) was a single monolithic `AGENT-WORKFLOWS:BEGIN/END` block managed by `agents_pointer_block`/`merge_pointer_block`/`update_agents_pointer`. It was all-or-nothing: a user could not accept some directives and decline others, and an upgrade re-stamped the whole block. The token-economy and per-directive-consent roadmap (research `20260722-2317-01`; consumer IPDs 03 untracked-safety and 06 interactive-questions) needs each directive to be an individually identifiable, updatable, removable, and consent-able section.
- **Decision:** Replace the monolithic block with a sectioned scheme: an outer wrapper `<!-- aw:block -->` .. `<!-- /aw:block -->` containing OPENERS-ONLY inner sections `<!-- aw:<slug> -->` (a section runs from one opener to the next opener, the wrapper close, or EOF; no per-section close tags). Markers render in the target file's OWN comment syntax (bare HTML in Markdown; `# `-prefixed in a `#`-comment file such as `.gitignore`), one logical construct per-file-rendered. The parse is forgiving with the fail-safe preserved: duplicated/ambiguous wrapper markers are NOT rewritten (safe append); a missing `/aw:block` closes at EOF and is refreshed in place (non-destructive, stronger than the legacy append-duplicate). Per-section identity/consent/drift live in the IPD-01 manifest keyed by `file_key#aw:<slug>` + normalized hash, NEVER on marker adjacency (declined -> section omitted; on-disk body differing from OUR recorded hash -> preserved as user drift; else written and its hash recorded). Legacy `AGENT-WORKFLOWS:BEGIN/END` blocks are recognized FIRST and CONVERTED in place (no duplicate, legacy markers never re-emitted), including the CLAUDE/GEMINI mirror. Any foreign sibling `NAME:BEGIN/END` block (e.g. the hand-authored `AGENT-PLANS` block in this repo's AGENTS.md) is left byte-identical: the matcher/rewrite is scoped to the agent-workflows markers only. On this first conversion the ENTIRE pointer prose is a single `aw:pointer` section (maintainer decision); consumer IPDs add sibling sections and per-directive splitting of the existing prose is a later IPD.
- **Applied:** `agent_workflows/engine.py` (`AwCommentStyle` + `AW_STYLE_MARKDOWN`/`AW_STYLE_HASH`; `AwSection`/`AwBlockParse`; `parse_aw_block`/`render_aw_block`; `agents_pointer_prose` as the single prose source with `agents_pointer_block` kept as the legacy wrapper for migration recognition; `agents_managed_sections`/`agents_managed_block`; `merge_aw_block` + `_apply_section_consent` replacing `merge_pointer_block` in the install path; `update_agents_pointer` rewired for AGENTS + native mirror; `_strip_managed_block` + `remove_agents_pointer` stripping sectioned OR legacy and leaving foreign siblings untouched); `AGENTS.md` (regenerated to the sectioned form, human-visible prose byte-identical, `AGENT-PLANS` sibling untouched); `tests/test_installer.py` (`AwBlockParserWriterTests` 7, `AwBlockMigrationTests` 5, `MonolithicBlockCharacterizationTests` 3, and `test_native_agent_files_mirroring` consciously updated to the new markers); `CHANGELOG.md`; `.agents/agent-workflows/README.md` (sections). DEPENDS ON D103 (the manifest). Cross-references research `20260722-2317-01`/`20260722-2241-01`. Executed per IPD 20260723-instsafe-02-27tex-toh34-sectioned-managed-block-for-shared-files (plan-review APPROVE WITH REVISIONS APPLIED, findings M2/M4/M5/M6/M7/M8/M9; OQ1 resolved; human-approved; executed in checkpoints with characterization tests first; first-conversion granularity decided at execution). Full suite 391 passed, 1 skipped.

### D105. Untracked-file safety convention (managed .gitignore aw:block) + install-time tracking warning

- **Context:** the maintainer repeatedly hit a failure mode where sensitive IPDs/notes that should have stayed local got committed, because a lifecycle directive (or an agent following one) pushed them into `.agents/plans/` and a blanket `git add .` staged them. There was no passive, agent-obvious escape hatch to keep a file OUT of git, and no honest install-time notice that agent-workflows tracks IPDs/prompts/research by default.
- **Decision:** On install, add an agent-workflows-managed `aw:block` to the target repo's ROOT `.gitignore` (rendered in `#`-comment syntax via `AW_STYLE_HASH`, the first `#`-comment consumer of the D104 mechanism) carrying the maintainer's field-tested patterns `*.untracked.*`, `*.untracked`, `**/*untracked*/` and a DO-NOT-REMOVE rationale. This is a PASSIVE, name-based guard that works WITH `git add .`/`git add -A`/the hooks/the sanitizer; a file named `foo.untracked.md` / `scratch.untracked` or living under any `*untracked*/` directory is ignored. The agent-facing explanation lives ONLY in the `.gitignore` comment (maintainer decision Q1; zero always-loaded token cost, no AGENTS.md section). The block is identifiable AND removable: `_strip_managed_block` is now style-aware and `aw uninstall` strips the `#`-styled `.gitignore` block, leaving the user's own `.gitignore` lines intact; removal happens only on explicit uninstall. Install also prints an honest, informational notice (no consent gate; maintainer decision Q2) that IPDs/prompts/research are tracked by default, names the safety valves (the untracked naming plus the D81/D94 comms/prompts `local/` lanes), and SCANS for files that ALREADY match the untracked patterns yet are git-tracked (using git's own glob semantics via `git ls-files` piped through `git check-ignore --no-index`, not a hand-rolled fnmatch), warning each with the `git rm --cached` remedy and the caveat that ignoring does not untrack (maintainer decision Q2). The block is committed by the installer (threaded through `prompt_and_run_commit`, parallel to the backups gitignore, so nothing is left staged-dirty). Idempotent: a reinstall is an empty diff (own-hash match via the manifest).
- **Applied:** `agent_workflows/engine.py` (`UNTRACKED_PATTERNS`/`UNTRACKED_SAFETY_BODY`/`untracked_safety_sections`; `ensure_untracked_gitignore` wired into `install_into_repo` + a new `untracked_ignore_status` result key threaded through `run()`/`cli.py` into `prompt_and_run_commit`; `warn_tracking_and_scan` + `_already_tracked_untracked_matches`; `_strip_managed_block` gains a `style` parameter and `uninstall_repo` strips the `#`-styled `.gitignore` block); `tests/test_installer.py` (`UntrackedSafetySectionTests` 3, `UntrackedGitignoreInstallTests` 5 incl. an end-to-end git-ignores-matching-files check, `UntrackedGitignoreUninstallTests` 3, `TrackingWarningScanTests` 4, `UntrackedSafetyCharacterizationTests` consciously updated); `CHANGELOG.md`; `.agents/agent-workflows/README.md`. DEPENDS ON D103 (manifest) + D104 (sectioned block). Cross-references D81/D94 (the `local/` lanes). Executed per IPD 20260723-instsafe-03-46vez-zor94-untracked-safety-convention-and-tracking-warning (plan-review APPROVE WITH REVISIONS APPLIED, findings N1-N5 + PR-001..PR-003; Q1/Q2/Q3 resolved at authoring; human-approved; executed in checkpoints with characterization tests first). Full suite 408 passed, 1 skipped.

### D106. Conservative, manifest-driven `aw uninstall` (report drift, offer a graduated deeper cleanup, commit only what it changed)

- **Context:** `aw uninstall` removed three hardcoded namespaces (+ the `.gitignore` block after D105), ignored the D103 manifest, could not preserve a user-edited shim (it deleted the whole namespace), left the manifest orphaned, offered no path to clean up the `.agents/` scaffolding, and left a pile of staged deletions with only a "review and commit" note. A user could not see what would be removed before it happened.
- **Decision:** Make uninstall conservative and manifest-driven. `plan_uninstall(repo_root)` classifies each manifest-owned entry of `kind in {file, shim}` (NEVER a `kind=section` entry, whose containing shared file must not be deleted; that would destroy `AGENTS.md`/`.gitignore`) as `remove` (on-disk matches OUR recorded hash), `drifted` (user-edited), or `missing`; a pre-manifest repo falls back to the legacy namespace sweep. `uninstall_repo` removes the `remove` set (`git rm` when tracked), PRESERVES `drifted` files by default and reports them (interactively offering keep/remove/diff, the D101 posture; `--force` removes them), strips the managed AGENTS/native + `.gitignore` blocks (leaving user content + foreign sibling blocks intact), and removes the manifest file LAST (so a mid-uninstall failure leaves the ownership record for a retry). It then OFFERS (never assumes) a deeper `.agents/` cleanup of the non-owned scaffolding (`.agents/plans|docs|prompts|comms`, `.gitleaksignore`, secret-scan CI): it announces per-directory delete COUNTS, offers a `list`/inspect option and abort, and warns GRADUATED by git-recoverability (soft when every to-be-removed file is tracked AND committed, LOUD listing the untracked/uncommitted/ignored files that cannot be recovered); it `git rm`s tracked files and unlinks untracked ones, never `rm -rf`s a host dir, and never touches a path outside the announced set. The deeper cleanup is OFFERED interactively during uninstall (not hidden behind a flag the user must set beforehand); `--deep` performs it non-interactively, `--dry-run` reports the whole plan and changes nothing, `--force` skips confirmations and removes drifted files, and `--yes`/`--force`/no-TTY without `--deep` leave the scaffolding rather than silently deleting user content. When done, uninstall OFFERS to commit ONLY the files it changed (path-scoped, auto under `--yes`/`--force`, prints the exact `git commit -- <paths>` on decline) and NEVER pushes. The `--undo`/`run_rollback` backup-restore stays a SEPARATE mechanism.
- **Applied:** `agent_workflows/engine.py` (`UninstallPlan`/`plan_uninstall`; `uninstall_repo` rewritten over the plan with `drift_decider`/`force`/`changed_out`; `DeepCleanupPlan`/`plan_deep_cleanup`/`run_deep_cleanup`; `_git_file_state`; `_DEEP_CLEANUP_ROOTS`); `agent_workflows/cli.py` (`--dry-run`/`--deep`/`--force` flags; `_uninstall_dry_run_report`; `_offer_deep_cleanup`; `_print_drift_diff`; `_offer_commit_uninstall`); `tests/test_installer.py` (`UninstallCharacterizationTests` 2 consciously updated, `PlanUninstallTests` 3, `UninstallApplyTests` 4, `DeepCleanupTests` 4); `tests/test_cli.py` (4 uninstall-flow tests); `CHANGELOG.md`; uninstall `--help`. DEPENDS ON D103 (manifest) + D104 (sections) + D105 (untracked `.gitignore` strip). Cross-references the write-safety research `20260722-2241-01`. Executed per IPD 20260723-instsafe-04-35yap-buz59-aw-uninstall-conservative (plan-review APPROVE WITH REVISIONS APPLIED, findings U1-U8; Q1/Q2/Q3 resolved at authoring; human-approved; executed in checkpoints with characterization tests first). Full suite 425 passed, 1 skipped.

### D107. External / out-of-repo delivery is research/spec-first, gated on a per-host probe (no build yet)

- **Context:** the maintainer wants to cut per-repo footprint by delivering agent-workflows content from outside the repo (a pip-packaged data path, a home-dir location, or host-native `.agents/skills/<name>/SKILL.md`). Verified from code: the packaged out-of-repo SOURCE already exists (`packaged_source_root` `_compat.py:25`; `resolve_source_root` `engine.py:298-323`), but every DISCOVERY/EXECUTION path assumes an in-repo copy (shim body `engine.py:533`, AGENTS pointer prose `engine.py:601-617`, `read_installed_version` reads `.agents/workflows/VERSION` `engine.py:3896-3904`, stale/drift check asserts the in-repo line `engine.py:2321-2358`); there is NO home-dir/global content location (config stores only repo locations, `config.py:43-57`); and `.agents/skills/`/`SKILL.md` is discussed in the research but implemented nowhere. The load-bearing question - does a given host RESOLVE and FOLLOW out-of-repo/skill content? - is per-host, per-version, and cannot be answered from this repo.
- **Decision:** Treat external delivery as research/spec-first and do NOT build on the unproven per-host assumption. Produce (a) a delivery-tier SPEC (T0 in-repo/fallback, T1 packaged data path, T2 host-native `SKILL.md`, T3 home-dir/consent-gated) with per-tier adoption criteria and a skill-eligibility classification (do not mechanically convert every `.md`); (b) a per-host PROBE PROTOCOL + results table (resolved vs followed, per host x version) that a human/host operator runs; and (c) an upload-ready external-research PROMPT (per the AGENTS.md prompt-authoring rules) to gather the evidence. The actual delivery build is a SEPARATE later IPD gated on the probe results. Constraints for any future build: keep T0 as a universal fallback, keep VERSION/drift working for an external tier, record external artifacts in the IPD-01 manifest (ownership continuity), and never mutate a user's global/home config without explicit consent (T3).
- **Applied:** `.agents/docs/specs/20260725-0957-01-external-delivery-and-skills.spec.md` (the tier spec + probe protocol + results-table template + constraints/ownership + decision criteria); `.agents/prompts/pending/20260725-0957-01-external-delivery-host-probe.research-prompt.md` (the upload-ready external-research prompt); `CHANGELOG.md`. Documents only - no product code, no delivery build. Cross-references research `20260722-2241-01` and `20260722-2317-01` and IPD 01 (manifest) / IPD 06 (interactive-questions trigger). Executed per IPD 20260723-instsafe-05-29fah-yuk43-external-install-and-skills-delivery-research-spec (plan-review APPROVE WITH REVISIONS APPLIED, findings E1-E5 + PR-001/PR-002; Q1/Q2/Q3 resolved at authoring; human-approved). Full suite unchanged (documents only): 425 passed, 1 skipped.

### D108. Deepen the self-contained-questions convention (how to compose the prompt, not just where the question set lives)

- **Context:** D100/P12 fixed WHERE an interactive question set lives (inside the prompt), but agents (including in-session) still wrote bloated prompts: chronology, filenames, quoted evidence, and a prose re-listing of the same options the picker renders, burying the decision and duplicating the tool UI. P12 covered placement, not composition, and its "answer options ... INSIDE the prompt" wording could be read as inviting the options to be narrated in the context prose too.
- **Decision:** Extend P12 with the maintainer's verbatim composition guidance: prefer the interactive tool; give concise self-contained context (relevant facts, what changed, the general reason a decision is needed, essential constraints/tradeoffs, and a recommendation with its basis); use a compact synthesis and OMIT chronology/investigation detail/quotations/filenames/exhaustive evidence unless decision-relevant; do NOT repeat, preview, or separately summarize the choices the tool will display (the context explains the situation, the tool options present the answers); keep it screen-sized and reduce to the minimum facts if too long, putting imperative extra detail in chat only as a last resort and saying so; and run a 4-point pre-flight self-check before asking. This lives in ONE authoritative place (P12) and is referenced, not restated (P8). The AGENTS.md installer template gets a one-line deepening pointer (not the full body); the two `/plan-review` variants' six-part question set is reconciled by stating that the "Options" item is satisfied by the interactive tool's rendered CHOICES and must not be restated in the composed context.
- **Applied:** `GUIDING_PRINCIPLES.md` (P12 body replaced with the maintainer's verbatim text under the `## 12. Ask self-contained questions` heading); `agent_workflows/engine.py` (`agents_pointer_prose()` "Ask self-contained questions" section gains the one-line deepening pointer - the single prose SOURCE post-D104, NOT the legacy `agents_pointer_block()` wrapper); `AGENTS.md` (regenerated via the sectioned `merge_aw_block`/`agents_managed_block` path to an empty diff; the `AGENT-PLANS` sibling block untouched); `.agents/workflows/plan-review/plan-review.md` (Step 3.2) and `.agents/workflows/plan-review-long/03-resolve-and-finalize.md` (the Options-item-is-the-tool's-choices clause); `CHANGELOG.md`. Extends D100. Prose + one engine template string, no product-code logic. Executed per IPD 20260722-instsafe-06-49jop-bip62-deepen-interactive-questions-convention (plan-review APPROVE WITH REVISIONS APPLIED, findings I1-I5; re-reviewed 2026-07-25 with PR-002 fixing the stale `agents_pointer_block()` reference after D104 executed; OQ1/OQ2 resolved; human-approved). Full suite unchanged: 425 passed, 1 skipped.

### D109. Clean-delta contribution and artifact-tracking modes (evidence-grounded design spec; build deferred to gated per-phase IPDs)

- **Context:** a developer wants to use agent-workflows fully in a repo they do NOT own and will PR upstream (real cases: opencode, hermes, which carry their own AGENTS.md), leaving the upstream repo a clean delta while tracking their own artifacts elsewhere; plus the general wish to control how much agent-workflows footprint a repo carries (per-class opt-out, do-not-advertise). The design space was unresolved and host-dependent, so it was researched (four models per prompt, reconciled) and immortalized at `.agents/docs/research/20260726-0054-aw-delivery-and-clean-delta-research/`. Q1 (per-repo manifest with version + checksum) and Q3 (backups for rollback) were already shipped (D103 manifest + `.agent-workflows-installer-backups/` + `--undo`), so they are referenced, not re-specced.
- **Decision:** Adopt TWO coherent modes (tracked; clean-delta) and produce a design SPEC for them, deferring the BUILD to separate gated per-phase IPDs. Clean-delta mode: no tracked or baseline local agent-workflows files in the target; the host discovers workflows via user-scope host-native SKILLS (the primary cross-host mechanism: `.agents/skills/<name>/SKILL.md` for all evaluated hosts except Claude Code, which needs a `.claude/skills/` adapter); a universal passive out-of-repo `@path` pointer is NOT viable (OpenCode/Codex do not resolve it, Copilot CLI refuses it, Copilot-VS Code/Cursor unproven; only Claude/Antigravity/Gemini CLI resolve absolute imports, some with consent); the developer's tracked artifacts live in a developer-owned sibling COMPANION repository; authoritative per-repo mode/routing lives in USER-GLOBAL config (a per-repo section) and a separate GLOBAL OWNERSHIP MANIFEST owns shared user-scope skill files with dependent-repo awareness. A clean PR is verified against the merge-base DIFF, not just a clean working tree (`.git/info/exclude` reduces but does not guarantee it; never touch the repo's tracked `.gitignore` or `core.excludesFile`). A single `context` resolver makes the seven producing runbooks' "commit (never push)" conditional (P8). Same-version reinstall is a VISIBLE verified no-op (state table); downgrade stays POSSIBLE via a per-file source-version + transaction record (five backups alone are insufficient) without building a downgrade command. The feature is LOCAL clean-delta; remote is a separate design. Skill taxonomy: capability skills + explicit harness skills (advise/assess), never one-per-lens. Per-class opt-out and do-not-advertise are served by these modes + the existing `.untracked.` convention (D105) and `local/` lanes (D81/D94), not a third mechanism. This decision also RESOLVES IPD 05's deferred open questions (T2-first; T1 not universal; skills classification; consent), recorded in IPD 07 without editing executed IPD 05.
- **Applied:** `.agents/docs/specs/20260726-1239-01-clean-delta-and-tracking-modes.spec.md` (the design spec: modes, clean-delta definition, per-host delivery, state/ownership, resolver + conditional-commit rule, reinstall state table + downgrade record, cloud boundary, migration both directions, skill taxonomy, and the build decomposition into gated per-phase IPDs); `CHANGELOG.md`. Documents only - no product code, no build. DEPENDS ON / references IPD 01 (D103) / 02 (D104) / 03 (D105) / 04 (D106) / 05, and the research bundle. Executed per IPD 20260723-instsafe-07-26zov-tad66-clean-delta-and-tracking-modes-design-spec (plan-review APPROVE WITH REVISIONS APPLIED, findings C1-C10 + PR-001..PR-003, split assessed - spec kept atomic, build decomposed; human-approved). Build gated on a Phase 0 conformance harness (its own next IPD). Full suite unchanged (documents only): 425 passed, 1 skipped.

### D110. Plan-review scope ledger is bounded to named candidates; NOT REVIEWED lists only skipped candidates

- **Context:** a sibling agent (`ocman`, via an inbox task, archived under `.agents/comms/shared/archive/`) reported that invoking `/plan-review` on a SINGLE target in a repo with a populated `.agents/plans/executed/` led it to enumerate every executed IPD under NOT REVIEWED. Verified in our own files: `plan-review.md:47` said "List every plan explicitly requested OR selected by the project workflow" (the "selected by the project workflow" phrase is undefined and invited directory-scanning), "candidate" was never bounded, and "no incidental file" (`:59`) was stated but undefined. The reviewed/not-reviewed enumeration is the workflow's mandated LITERAL last output, so this misrepresented how many plans were considered.
- **Decision:** Tighten the scope-ledger wording (no change to review LOGIC): the ledger contains ONLY the plans explicitly named in the invocation plus any the project's OWN documented eligibility rules add; do NOT enumerate other repository plans (e.g. all of `pending/` or `executed/`) to build it. Define "candidate" = a ledger entry (a named target or a documented-eligibility addition) and "incidental file" = a plan that was never a candidate (which MUST NOT appear in the ledger or the report). NOT REVIEWED lists only skipped CANDIDATES with the exact reason; it never lists a non-candidate; if the ledger is exactly the requested target(s) and none were skipped, NOT REVIEWED is `(none)`. Applied to BOTH variants for parity (the workflow header's stated invariant); the report templates' "include every scope-ledger item" rule is left intact because it is correct once the ledger is bounded.
- **Applied:** `.agents/workflows/plan-review/plan-review.md` (Step 0.1 bounded ledger + candidate/incidental definitions + NOT REVIEWED label; both report-template NOT REVIEWED blocks note skipped-candidates-only + `(none)`); `.agents/workflows/plan-review-long/01-discover-and-snapshot.md` (Step 1 parity) and `.agents/workflows/plan-review-long/report-template.md` (NOT REVIEWED note + a clarifying gloss on "include every scope-ledger item"); `CHANGELOG.md`. Prose only, no product code, no review-logic change. Executed per IPD 20260726-plan-review-00-91qah-zox90-plan-review-scope-ledger-wording (plan-review APPROVE WITH REVISIONS APPLIED, findings S1-S4 + PR-001; human-approved). Cross-references the archived `ocman` report. Full suite unchanged: 425 passed, 1 skipped.

### D111. IPD template gains a mandatory implementation checklist, a completion clause, and split-into-a-Set guidance

- **Context:** a sibling agent (`gits.opencode`, via an inbox FYI archived under `.agents/comms/shared/archive/`) reported that faster/weaker executing models (Gemini Flash) under-complete moderately sized IPDs, silently drop steps, and sometimes claim done or move a plan to `executed/` with work unmet. The strongest mitigations it observed were an in-file tickable checklist (the model has no external todo tool, so the checklist must live IN the IPD), a hard completion rule, and keeping each IPD small. Verified: the shipped IPD template `.agents/workflows/assess/templates/ipd.md` had no checklist section and no completion clause, though `Set:`/`Order:` front matter already existed.
- **Decision:** Add three low-risk, prose-only additions to the shipped IPD template. (1) A `## Detailed Implementation Checklist (TODO)` section positioned between `## Open questions` and `## Approval and execution gate`: GitHub-flavored `- [ ]` items grouped by task, naming exact file basenames + symbols (+ line anchors), the literal verification command, and a reminder to paste real output; a ticked box is a claim, not proof. (2) A completion clause in the execution gate: before claiming done or moving to `executed/`, every checklist item MUST be `- [x]` AND independently verified, else STOP and report; the checklist is a mitigation not a guarantee, so the reviewer step + paste-actual-output rule still apply. (3) Split-into-a-Set guidance: prefer an ordered `Set:`/`Order:` of small, independently-verifiable plans when an IPD exceeds ~4-6 tasks, spans several code regions, or mixes concerns, with cross-chunk dependencies stated in each chunk's execution contract; close to REQUIRED for faster/weaker executing tiers. This is Part 1 (Order 1) of the `ipd-completeness-guardrails` Set; Part 2 (a canonical `ipd-spec.md` + a concise always-loaded directive) is a separate IPD.
- **Applied:** `.agents/workflows/assess/templates/ipd.md` (checklist section + completion clause + chunking guidance); `CHANGELOG.md`. Prose only, no product code, no review-logic change; no existing template section removed. Target repos pick up the additions on the next `aw install`. Executed per IPD 20260726-ipdcomplete-01-63jiq-zab50-ipd-checklist-and-completion-clause (plan-review APPROVE, findings K1-K3; human-approved). Cross-references the archived `gits` FYI and Part 2 of the Set. Full suite unchanged: 425 passed, 1 skipped.

### D112. Canonical IPD spec + a concise always-loaded directive requiring it

- **Context:** Part 1 (D111) added a mandatory implementation checklist + completion clause + split-into-a-Set guidance to the IPD template, but the IPD conventions remained spread across the template, the AGENTS.md `AGENT-PLANS` block, `.agents/plans/README.md`, and DECISIONS. The `gits.opencode` FYI observed that faster/weaker executing models (Gemini Flash) follow an explicit MUST + a concrete file path far more reliably than scattered soft guidance, so a single authoritative spec plus a concise always-loaded pointer materially helps.
- **Decision:** Add a canonical `ipd-spec.md` under `.agents/docs/specs/` that consolidates the IPD authoring + execution conventions BY REFERENCE to their authoritative homes (template, plans README, AGENTS.md plans block, DECISIONS, comms README) rather than duplicating them, and add ONE concise directive to the agent-workflows-managed AGENTS.md block (via `agents_pointer_prose`, the single always-loaded source post-D104, NOT the legacy `agents_pointer_block` wrapper) requiring that authors/executors follow the spec, including its mandatory checklist and the completion rule (do not claim done or move a plan to `executed/` until every checklist item is checked AND independently verified, else STOP and report). The directive is kept to a few lines (the always-loaded block stays lean, D99/D100); the detail lives in the spec (P8). AGENTS.md is regenerated via the sectioned path (D104) so a reinstall is an empty diff, and the foreign `AGENT-PLANS` sibling block is left untouched. The directive reaches Claude/Gemini via the existing `NATIVE_AGENT_FILES` mirror, so no host-specific variant is added. Part 2 (Order 2) of the `ipd-completeness-guardrails` Set; DEPENDS ON D111.
- **Applied:** `.agents/docs/specs/20260726-1340-01-ipd-spec.md` (new canonical spec, consolidate-by-reference); `agent_workflows/engine.py` (`agents_pointer_prose` gains the `### Authoring and executing IPDs` directive); `AGENTS.md` (regenerated to an empty diff; `AGENT-PLANS` sibling untouched); `CHANGELOG.md`. Product-code touch limited to the prose template string. Executed per IPD 20260726-ipdcomplete-02-78cug-fuv44-ipd-spec-and-always-loaded-directive (plan-review APPROVE, findings J1-J2; human-approved, after Order 1). Cross-references D111, the archived `gits` FYI, and the TODO.md `aw:block` item (kept separate). Full suite 425 passed, 1 skipped.

### D113. Phase 0 conformance harness for host delivery (deterministic scaffolder + operator-run protocol)

- **Context:** evidence before delivery - the clean-delta / skills work (D109) is documentation-graded, not reproduced; no delivery tier (skills T2, out-of-repo T1, global T3, excluded-in-repo fallback) may ship until a live per-host/version probe reproduces the documented behavior.
- **Decision:** Build the deterministic half of the conformance harness in this repo: a fixture scaffolder (clean temp home + temp git repo + external content + a unique nonce), a per-host command/diagnostic renderer driven by a host matrix covering the seven evaluated hosts, and a results recorder/validator that emits a durable report classifying Resolved vs Followed vs precedence per the 9-point recipe. The scaffolder enforces safety guards to ensure the base directory is isolated and never touches real user home or real host config. The actual host launches are an operator-run protocol driven by this harness.
- **Applied:** `.agents/workflows/conformance/tools/conformance_harness.py` (the python harness module); `.agents/workflows/conformance/tools/host_matrix.json` (seeded host matrix); `.agents/docs/research/conformance-results-template.md` (report template); `.agents/workflows/conformance/operator-protocol.md` (operator runbook); `tests/test_conformance_harness.py` (15 unit tests). Executed per IPD 20260726-conformance-harness-00-29nub-ged78-conformance-harness-phase0.md.

### D114. IPD template: two checklists (top execution + end verification/cross-check) + sharper size guidance

- **Context:** D111 added a single implementation checklist near the END of the IPD template. The common failure mode - a faster/weaker agent claiming completion without having done every step - is only partly mitigated by one checklist that doubles as plan and proof. A separate, end-of-document verification pass that cross-checks each execution item with concrete evidence, plus a top-placed execution checklist an agent reads before working, is a stronger, model-independent guardrail.
- **Decision:** The shipped IPD template now carries TWO checklists: (1) `## Detailed Implementation Checklist (TODO)` moved to near the BEGINNING (after `## Goal`), the execution checklist covering every required action, decision, deliverable, and validation as GitHub-style `- [ ]` items; and (2) a new `## Validation and cross-check` checklist near the END whose items map 1:1 to the execution checklist and require CONCRETE evidence (command output, `file:line`, artifact path) per item, with the honesty rule that no item may be marked complete unless actually performed AND verified and any incomplete/blocked/skipped/unverified work is reported EXPLICITLY. The completion rule in the gate now requires every execution item `- [x]` AND its verification cross-check verified before done/`executed`. The size guidance is sharpened (strong guidance, not an inflexible rule): prefer <=5 major steps; avoid more than ~10 major steps or 12-18 total actionable items; beyond that, or for independently-executable phases, split into an ordered `Set:`/`Order:`, coordinated by a `00` orchestrator IPD when parts need sequencing/dependencies/cross-IPD validation. EXTENDS D111 and SUPERSEDES its single-checklist placement.
- **Applied:** `.agents/workflows/assess/templates/ipd.md` (execution checklist moved to the top; new `## Validation and cross-check` section near the end; completion rule references both; sharper size + `00`-orchestrator guidance); `CHANGELOG.md`. Prose only, no product code, no existing required section removed. Child 01 (Order 1) of the `ipd-dual-checklist-convention` Set (orchestrator `20260727-dualchk-00-81mep-net57-dual-checklist-convention-orchestrator`); children 02 (plan-review creator/reviewer duties) and 03 (ipd-spec update + orchestrator template) follow. Executed per IPD 20260727-dualchk-01-56was-fog50-ipd-template-dual-checklist (plan-review APPROVE; human-approved). Target repos get the two-checklist template on the next `aw install`. Full suite unchanged: 440 passed, 1 skipped.

### D115. plan-review requires the creator to author both checklists and the reviewer to assess both

- **Context:** D114 put a top execution checklist + an end verification/cross-check checklist in the IPD template, but nothing made a REVIEWER check that an agent-executable plan actually carries them or that the verification checklist is strong enough to catch a false "done"; the convention was unenforced.
- **Decision:** `/plan-review` (and its parity sibling `/plan-review-long`) now require, for an agent-EXECUTABLE plan, that the CREATOR authored BOTH checklists and the REVIEWER assessed both: the execution checklist covers every action/decision/deliverable/validation; the verification checklist maps 1:1 with concrete per-item evidence and is specific enough to catch an agent claiming completion without having done every step. A missing or weak checklist is an UNDER-SCOPE finding the reviewer ADDS or strengthens in place (like the existing execution-contract gate rule). The duty lands in each variant's finalize confirm-list and its executability rubric item; the two variants keep parity of REQUIREMENT even though plan-review uses an inline lettered rubric and plan-review-long uses a separate `review-rubric.md`.
- **Applied:** `.agents/workflows/plan-review/plan-review.md` (Step 4 confirm-list + rubric section G); `.agents/workflows/plan-review-long/03-resolve-and-finalize.md` (finalize confirm-list) + `.agents/workflows/plan-review-long/review-rubric.md` (executability item); `CHANGELOG.md`. Prose only. Child 02 (Order 2) of the `ipd-dual-checklist-convention` Set; DEPENDS ON D114 (the template defines the two checklists). Executed per IPD 20260727-dualchk-02-25dis-meb32-plan-review-dual-checklist-duties (plan-review APPROVE WITH REVISIONS APPLIED, PR-001; human-approved, after child 01). Full suite unchanged: 440 passed, 1 skipped.

### D116. Canonical ipd-spec updated for the two-checklist convention + a 00 orchestrator template added

- **Context:** D114 (template two checklists) and D115 (plan-review creator/reviewer duties) landed the convention, but the canonical `ipd-spec.md` (D112) still described only the single D111 checklist, and the reserved `00` orchestrator had no template so authors improvised it.
- **Decision:** Update `ipd-spec.md` IN PLACE (not a fork) to describe, by reference, the two-checklist structure (execution near the top; `## Validation and cross-check` near the end, 1:1 with concrete evidence + explicit-report-incomplete), the completion rule that gates on BOTH, the creator/reviewer duties (D115), and the sharper size thresholds (<=5 preferred; ~10 max / 12-18 items -> an ordered `Set:`/`Order:`, coordinated by a `00` orchestrator). Add a `00` ORCHESTRATOR TEMPLATE beside the IPD template defining what an orchestrator IPD must contain: child sequence + Order, dependencies, whole-Set completion criteria, cross-IPD validation, and its own two checklists.
- **Applied:** `.agents/docs/specs/20260726-1340-01-ipd-spec.md` (updated in place); `.agents/workflows/assess/templates/orchestrator-ipd.md` (new template); `CHANGELOG.md`. Prose/template only. Child 03 (Order 3) of the `ipd-dual-checklist-convention` Set; DEPENDS ON D114 + D115. Completes the Set (orchestrator `20260727-dualchk-00-81mep-net57-dual-checklist-convention-orchestrator`). Executed per IPD 20260727-dualchk-03-47nec-beg63-ipd-spec-and-orchestrator-template (plan-review APPROVE; human-approved, after children 01 and 02). Full suite unchanged: 440 passed, 1 skipped.

### D117. Invert the workflow-artifacts/ tracking policy (gitignore it; local-only)

- **Context:** data-exposure safety - `workflow-artifacts/` is a high-risk, low-value working directory where agents demonstrably embed home paths, usernames, hostnames, and session ids. The toolkit previously instructed users to commit it, contradicting its own leak-sanitizer (reporting ~8,472 FAILs in `workflow-artifacts/`).
- **Decision:** Reverse the policy: `workflow-artifacts/` is local-only working material, gitignored, and never force-added. Invert `check_gitignore` in `agent_workflows/engine.py` so ignoring `workflow-artifacts/` is the expected/correct state and its absence is an advisory (without the installer silently editing the user's `.gitignore`). Update engine docstrings, top-level `ARCHITECTURE.md` and `README.md`, and add `workflow-artifacts/` ignore rule with a sensitive-material comment to the repo `.gitignore`. Supersedes the D5/D14/D24 stance.
- **Applied:** `agent_workflows/engine.py` (`check_gitignore` + docstring line 35); `.gitignore`; `ARCHITECTURE.md`; `README.md`; `DECISIONS.md`; `CHANGELOG.md`. Child 01 of the `untrack-workflow-artifacts` Set (orchestrator `20260727-untrackwf-00-77saw-nes48-untrack-workflow-artifacts-orchestrator.md`). Executed per IPD 20260727-untrackwf-01-94duq-qeq70-untrack-policy-code-and-docs.md.

### D118. Flip workflow-artifacts/ tracking policy in workflow runbooks and setup-repo

- **Context:** honest guidance - every workflow runbook that emits `workflow-artifacts/` previously instructed agents to track and commit run records or remove ignore lines, contradicting the inverted default and the leak sanitizer.
- **Decision:** Flip all workflow runbooks (`release-review`, `assess`, `advise`, `verify`, `benchmark`) to state that run records under `workflow-artifacts/` are local-only working material, gitignored by default, and never force-added or committed. Reconcile `release-review` setup commit guidance (makes product commits, does not commit run records). Have `setup-repo` write the `workflow-artifacts/` gitignore rule and add explicit no-force-add guidance.
- **Applied:** `.agents/workflows/release-review/00-run-protocol.md`, `README.md`, `MANIFEST.md`, `01-current-state.md`; `assess/assess.md`; `advise/advise.md`; `verify/verify.md`; `benchmark/benchmark.md`; `setup-repo/setup-repo.md`; `DECISIONS.md`; `CHANGELOG.md`. Child 02 of the `untrack-workflow-artifacts` Set (orchestrator `20260727-untrackwf-00-77saw-nes48-untrack-workflow-artifacts-orchestrator.md`). DEPENDS ON D117. Executed per IPD 20260727-untrackwf-02-89mep-hif44-untrack-policy-runbooks.md.

### D119. Migration tool and remediation guidance for untracking workflow-artifacts/

- **Context:** safe migration - existing repositories that track `workflow-artifacts/` need a safe, opt-in mechanism to stop tracking run records without losing local files or silently committing changes, plus guidance for leak remediation.
- **Decision:** Adopt and test `tools/untrack-workflow-artifacts.py` (dry-run default; `--apply` removes from index via `git rm --cached`, appends `.gitignore` rule, and stages both; separate `--commit` rejects unrelated staged changes; refuses dirty `.gitignore`). Add unit tests in `tests/test_untrack_workflow_artifacts.py` exercising the tool in a temporary Git repository. Document the tool and remediation options (index-only stop tracking vs `git-filter-repo` history rewrite; run `aw sanitize` first to size exposure) in `tools/README.md`. Keep installer migration opt-in/confirmed (detect + document/offer only, no silent mutation).
- **Applied:** `tools/untrack-workflow-artifacts.py`; `tools/README.md`; `tests/test_untrack_workflow_artifacts.py`; `DECISIONS.md`; `CHANGELOG.md`. Child 03 of the `untrack-workflow-artifacts` Set (orchestrator `20260727-untrackwf-00-77saw-nes48-untrack-workflow-artifacts-orchestrator.md`). DEPENDS ON D117 & D118. Completes the Set. Executed per IPD 20260727-untrackwf-03-80pew-huq70-migration-tool-and-remediation.md.

### D120. Corrective: fix residual prose from the untrack-workflow-artifacts Set execution

- **Context:** a maintainer-requested verification of the executed `untrack-workflow-artifacts` Set (D117/D118/D119) found the code + migration tool correct but FIVE residual prose defects: `release-review/00-run-protocol.md:248` and `:260` still called run artifacts "committed deliverables" and instructed committing them (contradicting the same file's local-only statement), `benchmark/benchmark.md:167` still said "a committed deliverable" (D118's Applied list claimed benchmark was flipped but it was not - a false completion claim), and `engine.py:36` + `ARCHITECTURE.md:177` cited D114 (the dual-checklist decision) where they meant D117 (the workflow-artifacts inversion).
- **Decision:** Correct all five in place (a new corrective IPD, not a re-open of the executed plans). Beyond the literal flips, make the affected runbook prose self-consistent and unambiguous so it cannot be misread: reframe `00-run-protocol.md`'s commit-between-phases + planning-only guidance to say run records under `workflow-artifacts/` are LOCAL-ONLY (WRITE each per-phase report/register to disk for local recoverability, but do NOT commit or force-add them), and that the section-boundary commit discipline applies to TRACKED PRODUCT changes, not the run-record tree. `benchmark.md` run record -> local-only working material. Fix the D114 -> D117 references. `ARCHITECTURE.md:183` ("committed history moves") was verified CORRECT (it describes the legacy `repository-review/` -> `workflow-artifacts/` git-mv migration preserving that dir's history) and left intact.
- **Applied:** `.agents/workflows/release-review/00-run-protocol.md` (commit-between-phases + planning-only + registers reframed local-only/write-not-commit); `.agents/workflows/benchmark/benchmark.md`; `agent_workflows/engine.py` (docstring D114 -> D117); `ARCHITECTURE.md` (D114 -> D117); `DECISIONS.md`. Prose only (one engine docstring; no code logic; no executed-plan edits). Executed per IPD 20260727-untrack-artifacts-00-99bom-duf32-untrack-artifacts-prose-corrections.md (plan-review APPROVE; human-approved with the added charge to make the instructions maximally effective for any agent). Extends/completes D117-D119. Full suite unchanged: 445 passed, 1 skipped.

### D121. Corrective: prose-quality fixes from the re-review of the dual-checklist + untrack Sets

- **Context:** a maintainer-requested holistic re-review of ALL `.md` files touched by the two recent Sets (dual-checklist D114-D116; untrack-workflow-artifacts D117-D120), judged by "will diverse agents (Gemini 3.5/3.6 Flash, Opus 4.6-4.8, GPT 5.5-5.6) follow them faithfully and with appropriate discretion?" A full read of the core artifacts plus a thorough sub-agent audit of all 15 files (top findings verified against the files) confirmed both conventions landed cleanly (no em/en dashes; local-only default consistent; size guidance well-calibrated as strong-not-absolute) but surfaced five gaps that could trip a WEAK model: F1 `release-review/README.md:127` still said "Commit the section's tracked changes and run artifacts" (a FIFTH un-flipped spot beyond D120, literally instructing a commit of `workflow-artifacts/`); F2 `01-current-state.md:108` "and committed" read as committing the local-only checkpoint; F3 the always-loaded `agents_pointer_prose` directive named only the single `## Detailed Implementation Checklist (TODO)`, so a weak model that never opens the ipd-spec would miss the mandatory end `## Validation and cross-check` checklist; F4 `tools/README.md`'s `git filter-repo` history rewrite was a soft "Note", not a consent/force-push absolute; F5 minor clarity (`aw sanitize .` -> `--agent`; `assess.md:137` run-on; "agent-executable plan" defined in `plan-review.md` but not the long variant/rubric; a cosmetic duplicate "3." list marker in `00-run-protocol.md`).
- **Decision:** Correct all five in place via a new corrective IPD (not a re-open of the executed Set plans). F3 adds BOTH checklists + the completion rule to the always-loaded directive (regenerated into AGENTS.md via the idempotent installer to an empty diff, `AGENT-PLANS` sibling byte-identical). F4 becomes an explicit "run ONLY with explicit human approval; rewrites history + coordinated force-push; do not run as routine remediation" absolute, consistent with the toolkit's never-rewrite-history-without-approval posture. F1/F2 reframed to commit tracked PRODUCT changes only (run records/checkpoint stay local-only).
- **Applied:** `.agents/workflows/release-review/README.md`, `.agents/workflows/release-review/01-current-state.md`, `.agents/workflows/release-review/00-run-protocol.md`, `.agents/workflows/assess/assess.md`, `.agents/workflows/plan-review-long/03-resolve-and-finalize.md`, `.agents/workflows/plan-review-long/review-rubric.md`, `agent_workflows/engine.py` (`agents_pointer_prose`), regenerated `AGENTS.md`, `tools/README.md`, `DECISIONS.md`. Prose + one directive string; no code logic; no executed-plan edits. Executed per IPD 20260727-two-sets-00-86dos-yiz78-two-sets-prose-quality-fixes.md (plan-review APPROVE WITH REVISIONS APPLIED; human-approved). Extends D114-D120. NOTE: the idempotent installer regenerated unrelated pre-existing drift (`.claude/`/`.opencode/` command shims, `.gitignore` untracked-safety block, `managed-sections.json`, prompt `.gitkeep`s); that drift was deliberately NOT committed under this plan and is reported separately for its own decision.

### D122. IPD structure is machine-checkable: canonical schema + `aw ipd` tooling + `ipd-lifecycle` gate

- **Context:** the checklist-placement research (`.agents/docs/research/20260731-checklist-placement/`) found that the drift of an execution checklist to the bottom of an IPD was an instruction-system defect, not a model-attention failure: the convention used non-testable relational phrases ("near the top/end"), did not define the execution-to-validation mapping unit, and had no deterministic enforcement. Physical placement is a secondary control; what prevents false completion is atomic items with observable outcomes, externally-checkable evidence, a distinct validation pass, and a gate that can reject an invalid transition.
- **Decision:** convert the deterministic properties of an IPD into deterministic checks, per the spec `.agents/docs/specs/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (the authoritative source; this entry is a pointer). One canonical schema (`agent_workflows/ipd_schema.py`) owns the contract: exact per-kind H2 order (execution checklist immediately after `## Goal`, validation immediately before the gate, for BOTH child and orchestrator), the bullet metadata block (NOT YAML; incl. `auto-approved` and the `Order: 0` orchestrator exception), stable `E-*`/`V-*` ids with a 1:1 bijection and an allocation watermark (a deleted highest id is never reused), execution/validation state tables + cross-constraints, lint checkpoints, size thresholds (warnings, not caps), the `OQ-*` question grammar, and the quarantine + legacy dispositions. `aw ipd lint` enforces it deterministically (no model/network/writes; only `conforming` passes; exit 0/1/2 distinct from disposition); `aw ipd scaffold`/`sync` produce and maintain conformant IPDs; the new `.agents/workflows/ipd-lifecycle/` workflow gates pre-execution/pre-transition/post-transition fail-closed and defines the terminal transaction as a POST-gate step. Fixes F-07 (checkbox semantics), F-08 (transition is not a checklist item), F-09 (blocking-question + size grammar). Revises the `YYYYMMDD-HHMM-NN` placement theory and GUIDING_PRINCIPLES-adjacent "near the top/end" wording; supersedes the founding free-form-checklist stance. Terminal `executed/` plans are grandfathered; unmigrated nonterminal plans are quarantined, not silently skipped.
- **Applied:** executed as the orchestrated Set `ipd-structure` (IPDs `20260802-ipdstruct-00-35xih-cix72-ipd-structure-orchestrator`..`06`): `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py` (`aw ipd lint`/`scaffold`/`sync`); regenerated templates `assess/templates/ipd.md` + `orchestrator-ipd.md`; `ipd-spec` `20260726-37fer-pey79-01`; `plan-review`/`plan-review-long`/`review-rubric` structural preflight; new `.agents/workflows/ipd-lifecycle/`; `.agents/workflows/index.md` + shims; `README.md`/`ARCHITECTURE.md`; the thin always-loaded pointer in `agent_workflows/engine.py` `agents_pointer_prose()` (regenerated into `AGENTS.md`, AGENT-PLANS sibling byte-identical). Tests: `test_ipd_schema` (37), `test_ipd_lint` (32), `test_ipd_authoring` (17), `test_ipd_templates` (10), `test_plan_review_parity` (13); full suite green. Human-approved (spec + Set) 2026-08-03. The research-org Set (`20260730-2201-*`) is quarantined pending re-authoring to this shape.

### D123. Research artifacts are organized by a machine-checkable convention: stable id + tool-owned lifecycle + tiered manifest

- **Context:** the `.agents/docs/research/` tree grew large, flat, and unindexed; a human and an agent both need to answer "what did we find re X?" and "what still needs addressing?" cheaply, which was not possible at a glance. The `YYYYMMDD-HHMM-NN` filename-as-grouping theory failed (set members span timestamps and do not cluster), hand-typed status was unreliable, and there was no signal for ingested-vs-not or keep-vs-discard.
- **Decision:** organize research by the approved spec `.agents/docs/specs/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md` (the authoritative source; this entry is a pointer). Each doc carries a stable greppable `<id6>` (6-char base36) that never changes; the filename encodes `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<model>].<kind>.md` so sets cluster and order is legible in a name-sorted tree; frontmatter is tool-written and tool-read; a tiered manifest (`INDEX.json` all + `INDEX.md` a bounded most-recent-N hot glance, reference in, archive out) is generated from frontmatter; the four-state lifecycle (intake/active/reference/archive) uses deliberate `aw research` / `aw archive` verbs with reference/archive in weekly `YYYYMM-Www` shards; a dangling-cite detector keeps citations from rotting. This REVISES three prior non-canon decisions (spec Section 8): the `YYYYMMDD-HHMM-NN` grouping theory (D48/D50/D55 family); GUIDING_PRINCIPLES P5's "do not move research; cite by stable path" carve-out, established by **D88** (P5's location-over-contents extension), now NARROWED so specs stay path-stable but research is cited by `<id6>` and freely movable; and the founding docs-convention IPD's "research is free-form, no lifecycle" stance.
- **Applied:** executed as the orchestrated Set `research-org` (IPDs `20260730-researchorg-00-37yef-goc81-research-org-orchestrator`..`07`): `agent_workflows/research_contract.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_refs.py`, `agent_workflows/research_index.py`, `agent_workflows/research_archive.py`, `agent_workflows/cli.py` (`aw research new`/`new-comparison`/`set-assign`/`mv`/`index`/`find`/`promote`/`check-refs`/`check-miscategorized` + `aw archive`); the installer scaffold (`research/reference`+`research/archive` dirs, convention README template); the thin `agents_pointer_prose()` research pointer (regenerated into `AGENTS.md`, AGENT-PLANS byte-identical); the P5 narrowing (above); this DECISIONS entry; a `TODO.md` future-work note naming `plans/executed/` as the next adopter. Migrated the existing 71-file research corpus onto the convention with citations preserved. Tests: `test_research_contract`, `test_research_cmd_create`, `test_research_refs`, `test_research_index`, `test_research_archive`; full suite green. Human-approved (spec 2026-07-30; Set 2026-08-07).

### D124. The artifact-organization model is generalized to plans: stable Id + terse-Set clustering + manifest + shards

- **Context:** the research-org model (D123) was designed to generalize (parent spec Section 7), and `.agents/plans/executed/` is the measured worst case for artifact noise. A fresh analysis initially proposed a reduced subset for plans, but the maintainer confirmed that after-the-fact TOPIC regrouping of executed plans IS wanted, which triggers the same timestamp-stem grouping failure research had (a filename welded to a date cannot cluster by topic). Plans already carried a `- Set:` grouping (43 of the corpus) that was invisible in the tree and unindexed.
- **Decision:** apply the model to `.agents/plans/` per the approved companion spec `.agents/docs/specs/20260808-planadopters-01-94sey-nek58-artifact-organization-plans-adopter.spec.md` (the authoritative source; this entry is a pointer). Extract the area-agnostic primitives into a shared `agent_workflows/artifact_core.py` (id6, weekly-shard date math, the parameterized dangling-cite detector, the tiered-manifest + `--check` shape, atomic-write/git-mv) that both research and plans import (no research behavior change). Plans get a stable `- Id:` as a REQUIRED `ipd_schema` metadata field (not a research-style frontmatter block, avoiding collision with the existing `Set:`/`Order:`/`Status:`/`Kind:`); `Set:` becomes `<terse-id> (<descriptive>)` with the terse id the canonical key; the clustering filename grammar is `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.md` (singletons are a set of one, never special-cased); a plans manifest (`INDEX.json` + a browse-by-Set `INDEX.md` + `--check`) complements `STATUS.md`; `aw plans set-assign`/`mv` regroup/rename citation-safely; `aw plans archive` weekly-shards aged terminal plans (`executed/`/`superseded/`/`not-executed/`; `pending/`/`reusable/` stay flat). The `--check` gate ships hook-less (the workflows carry the obligation, as `aw ipd lint` does). Narrows the "executed plans are immutable" posture: the plan BODY and workflow history stay immutable, but the NAME and grouping become mutable via the stable `Id`. This EXTENDS D123's model and reuses the D122 `ipd_schema`.
- **Applied:** executed as the orchestrated Set `plans-adopter` (IPDs `20260808-plans-adopter-00`..`07`): `agent_workflows/artifact_core.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_refs.py`, `agent_workflows/plans_archive.py`, `agent_workflows/cli.py` (`aw plans index`/`find`/`set-assign`/`mv`/`archive`), `ipd_schema` + `ipd_authoring` (required `Id` + scaffold/sync emit/backfill), regenerated IPD templates, the reconciled `normalize_plan_names` (accepts the clustering grammar), the thin AGENTS.md pointer, this DECISIONS entry, and a TODO future-work note (prompts/comms/walkthroughs as subsequent adopters). Migrated 122 existing plans onto the clustering grammar with citations preserved (all three forms; spec-only stems untouched). Tests: `test_artifact_core`, `test_plans_index`, `test_plans_refs`, `test_plans_archive`, plus the updated `test_ipd_*`/`test_normalize_plan_names`; full suite green. Human-approved (spec + Set) 2026-08-08. Prompts/comms/walkthroughs remain named future adopters, not built.

### D125. A read-only cross-tree attention view + owner-written spec status (aw attention / aw specs)

- **Context:** the repo has machine-legible state in some `.agents/` trees (plans/research) but not others (specs had free-form prose statuses, no history, no manifest), and `/whatnext` re-derived "what needs attention?" at runtime by re-scanning raw files, which is costly, nondeterministic, and blind to specs/research. A deferred spec was invisible unless a human transcribed it into TODO.md.
- **Decision:** implement the approved spec `.agents/docs/specs/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` (the authoritative source; this entry is a pointer). Each tree keeps its NATIVE status; a shared contract (`agent_workflows/attention_contract.py`) defines a five-value attention class (`ready`/`active`/`blocked`/`done`/`parked`) and a PURE, TOTAL per-tree mapping (no inference from prose/mtime/context). `aw attention` is a READ-ONLY, on-demand, byte-deterministic, fail-closed scanner that renders a human board or versioned JSON to stdout and NEVER commits an aggregate (the view is a projection, not a source of truth). Status/history WRITES are owned per tree: a new `aw specs set`/`note`/`check` (plus a one-time `aw specs migrate`) enforces the spec lifecycle (`draft`->`to-review`->`reviewed`->`approved`->`implementing`->`implemented`, plus `deferred`/`parked`/`superseded`), an anti-self-approval floor (an agent cannot set `approved` without an interactive human confirmation, nor `implemented` without a resolvable evidence citation), typed gates (`Gate-Kind`/`Gate-Ref`), and atomic single-file writes with no git side effects. `/whatnext` consumes `aw attention --format json` first and stops on an invalid view; CI runs `aw attention --check` + `aw specs check` fail-closed. EXTENDS D123/D124 and reuses `artifact_core`.
- **Applied:** executed as the orchestrated Set `attnview` (IPDs `20260808-attnview-00`..`05`): `agent_workflows/attention_contract.py`, `agent_workflows/specs.py`, `agent_workflows/attention.py`, `agent_workflows/cli.py` (`aw attention`, `aw specs set`/`note`/`check`/`migrate`), `tests/fixtures/attnview/` + `tests/test_attention_contract.py`/`test_specs_verbs.py`/`test_attention.py`, the CI `attention-check` job, the thin AGENTS.md "What needs attention" pointer, and this entry. Migrated all 10 existing specs to the bare-enum status + `## Workflow history` (paths preserved). Full suite green. Human-approved (spec + Set) 2026-08-08. Walkthroughs/roadmaps excluded from v1; prompts/comms are named Phase-3 adopters; a persisted snapshot is deferred until a non-CLI consumer needs it.

### D126. Adopt four logical AW project roots with explicit ownership boundaries

- **Context:** the installed layout spreads installer-owned framework files, user configuration, workflow-created project records, and tool-operational metadata across `.agents/`, `workflow-artifacts/`, host-specific dot directories, and installer scratch paths. The proposed three-root design (`system`, `config`, `records`) still forced per-project AW reminders and install history into either user configuration or project records, neither of which has the right ownership or lifecycle.
- **Decision:** define four logical roots for every AW-enabled project: `system` (AW-installed and updated content, written only by the CLI), `config` (human-controlled policy), `state` (AW operational facts, actions, histories, and transactions), and `records` (project artifacts created by workflows and humans). The tree is logical: a selected backend may resolve a root outside the target and a literal target `.aw/` need not exist. Files outside the roots are permitted only as thin, manifest-owned adapters at host-required discovery paths. `state` is deliberately separate from `records` because installing, updating, or configuring AW is not project work.
- **Applied:** design only in `.agents/docs/specs/20260809-awstorage-01-99seb-had82-aw-project-layout-storage-wizard-and-state.spec.md`; implementation deferred to the `awlayout (AW project layout)` IPD Set. Current product paths and behavior are unchanged.

### D127. Keep records outside the target by recommended default; separate delivery mode from records backend

- **Context:** local-only `workflow-artifacts/` reduces accidental publication but is not durable by itself, while tracking plans, prompts, research, assessments, and candid conversations in a public target can disclose material that should remain private. D109 correctly defined tracked versus clean-delta DELIVERY, but coupled clean-delta records to one sibling-companion design and did not give tracked installs an independent private-records choice.
- **Decision:** preserve exactly two delivery modes (`tracked`, `clean-delta`) and add an independent records-backend choice (`home`, `companion`, `repository`). Recommend `home` on first interactive install, resolving records under the project's `AW_HOME` tree and creating no target `.aw/records/`. Keep `repository` as an explicit collaboration choice and `companion` as the project-isolated private choice. Report durability separately as observable state (`unversioned`, `local-git`, `durable-private`, `repository-managed`, or `unknown`); external placement is not called durable until a private remote or another acknowledged backup exists. AW never creates or pushes a remote without explicit authorization and never promises secrecy it cannot verify.
- **Applied:** design only in the canonical 2026-08-09 specification; implementation deferred to Orders 01 through 03, 08 through 10 of the `awlayout (AW project layout)` Set. This extends D109 and supersedes only its coupling of clean-delta to a sibling companion.

### D128. `aw install` has an accessible color wizard on first install and a policy checkpoint on update

- **Context:** storage and delivery choices have privacy, collaboration, portability, host-support, migration, and durability consequences. Silent defaults are unsafe, but replaying a long first-install interview on every update is burdensome. The maintainer wants detailed pros and cons and values useful color, while the existing terminal contract requires color to remain optional and redundant.
- **Decision:** on a TTY, first install runs a self-contained repository-specific wizard before writes unless a complete explicit policy was supplied. It explains delivery, records backend, durability, paths, host integrations, tracking, migration, and uninstall consequences; labels the external home records choice as recommended; and ends with an exact change review. Every interactive update shows a concise policy checkpoint with installed/proposed versions, current routes and durability, warnings, and `keep current policy and update` as the default, plus a visible path into the full detailed choices. Use the existing accessible 16-color `Term` rules, including `NO_COLOR`, `FORCE_COLOR`, `--no-color`, TTY detection, `TERM=dumb`, word labels, and linear screen-reader output. Noninteractive first install requires explicit policy or a complete saved profile and otherwise fails before writes; configured updates may reuse policy under `--yes`.
- **Applied:** design only in the canonical 2026-08-09 specification; implementation deferred to Order 04 and end-to-end verification in Order 11. Current installer behavior is unchanged.

### D129. Per-project AW actions are a native state source for the existing attention projection

- **Context:** post-install guidance such as running `/setup-repo` must persist until completed or dismissed and must appear in `/whatnext`, but it is AW operational state rather than a general project task or record. D125 now provides the canonical cross-tree `aw attention` projection and `/whatnext` consumes it fail-closed. A second status aggregator would conflict with that owner model. A task file per update would also create noise, while status only inside front matter would make cross-item state expensive to survey. Prefixing every file and command with `aw-` repeats scope already supplied by the resolved `state` root.
- **Decision:** store AW actions under the resolved `state/actions/{open,completed,dismissed,superseded}/` directories, with location as authoritative native status. Use concise logical IDs such as `setup-repo`, integer generations, and stored filenames such as `setup-repo-v2.md`; omit an `aw-` filename prefix. Humans use `aw todo`, `aw show setup-repo`, `aw dismiss setup-repo`, `aw complete setup-repo`, `aw reopen setup-repo`, and `aw history setup-repo`; generation is implicit for the current open action and optionally addressable as `setup-repo@1`. A fresh install creates the current `setup-repo` generation. Updates append to `state/history/installs.jsonl` but create an action only when attention persists. Completed or dismissed generations are not resurrected; materially new obligations create a new generation and may supersede unresolved older ones. Extend D125's pure attention contract with a native action-source mapping (`open` -> `ready`, `completed` -> `done`, `dismissed` or `superseded` -> `parked`). `aw todo` owns action writes and direct queries; `aw attention` remains the only cross-tree projection; `/whatnext` continues to consume `aw attention --format json` rather than scanning action files or calling a competing aggregator.
- **Applied:** design only in the canonical 2026-08-09 specification; implementation deferred to Orders 06 and 07 of the `awlayout (AW project layout)` Set. Current product behavior is unchanged. EXTENDS D125.

### D130. Replace the logical-only layout with a physical `.aw/` namespace and dogfood it in the source repository

- **Context:** D126 through D129 and the implemented 2026-08-09 specification introduced four logical roots, but deliberately allowed tracked system content and records to remain under `.agents/` and allowed no literal target `.aw/` directory. That did not implement the maintainer's intended physical segregation. It also left portable and machine-local configuration together, mixed durable facts with transaction scratch, and made the agent-workflows source checkout a special legacy layout rather than a proof of the installed model.
- **Decision:** supersede `.agents/docs/specs/20260809-awstorage-01-99seb-had82-aw-project-layout-storage-wizard-and-state.spec.md` with `.agents/docs/specs/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`. Every selected storage container uses the canonical physical tail `.aw/{system,config,state,records}`; config is split into `config/project.json` and never-tracked `config/local.json`; state is split into policy-trackable `state/durable/` and never-tracked `state/runtime/`. Presets decide whether each class is target-tracked, target-ignored, home-untracked, companion-tracked, companion-untracked, or protected source-checkout. Clean-target may contain no target `.aw/`, but its external container still uses the same physical namespace. The agent-workflows repository must migrate its canonical workflow source to `.aw/system/` and its own records to the resolved `.aw/records/`, using a verified source-checkout role and the same inventory, transaction, rollback, and independent-postcheck contracts as other projects. Migration is copy-verify-switch-retain and never deletes legacy material during cutover.
- **Applied:** design and review package only. The superseding spec is `to-review`; the `awphysical` Set remains NO-GO until human approval, then Orders 01 through 12 implement and dogfood the decision. This entry revises D126's logical-only allowance and D127's backend abstraction where they conflict, while preserving D128's wizard/accessibility contract and D129's AW-action semantics.

### D131. Keep `## Workflow history` free-form prose; decline machine-readable history for now

- **Context:** a 2026-08-07 plan (`20260807-ipd-history-01-50zem-kog41`) proposed a machine-readable workflow-history grammar (`- <date> [Status: <from> -> <to>] (<actor>): <event> - <summary>`), an `aw ipd log-event` CLI, and a lint rule. Reviewing it 2026-08-13 found two of its four items already shipped (plan-review appends a `reviewed` line; the lifecycle requires `approved`/`executed` lines before `git mv`), and the remaining structured-history proposal conflicts with D52's deliberately free-form prose provenance (every existing plan's history, across the whole `executed/` corpus and downstream repos with legacy free-text lines, is prose). The maintainer asked whether the current format is script-interpretable: `- Status:` IS a fully machine-parseable bare enum; workflow-history lines are SEMI-structured (a script can extract date + actor + event token, but the status transition and outcome are prose).
- **Decision:** keep `## Workflow history` as appended free-form prose (D52 unchanged). DECLINE the machine-readable history grammar and the `aw ipd log-event` CLI. Rationale, in the maintainer's terms: it is not obvious WHEN a machine-readable history would actually be needed, and adopting a rigid grammar would NOT be backward compatible (it would flag or require migrating the existing prose corpus and downstream repos' legacy lines). The cost is concrete and immediate; the benefit is speculative. Revisit only if new information shows a real consumer that needs the transition/outcome parsed from history rather than from the already-machine-readable `Status:` field. SALVAGE the one still-useful, convention-compatible item as a scoped follow-up: a lint guard (`IPD-S405`) that a terminal `Status: executed` plan MUST carry an `executed` workflow-history line (a PRESENCE check keyed on the free-form event token, imposing no grammar).
- **Applied:** retired `20260807-ipd-history-01-50zem-kog41` to `superseded/` (E-03/E-04 already shipped; E-01/E-02 declined per this entry). The salvaged `IPD-S405` guard is planned as the singleton IPD `20260813-ipdexechist-01-...` (id 16muj-taj22, `to-review`). This entry does not change D52; it records the deliberate decision NOT to structure history and the condition to reopen it.

### D132. Honest human-approval attestation (--by-human replaces --yes-i-am-human)

- **Context:** D125 established owner-written spec status and an anti-self-approval floor requiring an interactive TTY confirmation and `--yes-i-am-human` to set `approved`. In practice, this forced a dishonest ritual: an executing agent on a human's behalf cannot satisfy `sys.stdin.isatty()`, and `--yes-i-am-human` forces the agent to assert "I am human" (a falsehood). A local CLI gate cannot stop a truly malicious agent that can rewrite code; attempting to do so is security theater. The defensible intent of the floor is a conscious speed bump ensuring an honest agent does not silently auto-advance human-owned transitions without explicit confirmation.
- **Decision:** replace the TTY-enforced `--yes-i-am-human` gate on `aw specs set` with an honest, non-TTY `--by-human` attestation flag. Setting `reviewed -> approved` succeeds when `--by-human` is explicitly passed and is refused byte-identical otherwise. The required `--message` argument records attributed provenance (who approved and how) in the workflow history line as `- <date> approved (aw specs, --by-human): <message>`. The `implemented` evidence citation gate, `deferred` typed gates, atomic writes, and git-side-effect-free properties remain unchanged. This deliberately narrows D125's floor from "TTY-enforced, agent-unsatisfiable" to "explicit --by-human attestation, agent-recordable".
- **Applied:** `agent_workflows/specs.py`, `agent_workflows/cli.py`, `agent_workflows/attention_contract.py`, `agent_workflows/engine.py`, `.agents/docs/specs/README.md`, `AGENTS.md`. Implements approved specification `20260815-51guk-gox88-01` per IPD `20260815-humanapproval-01-16xos-cip33-by-human-attestation.md`. REVISES D125.

### D133. `aw attention` human view: 256-color, tree-tagged, gate-in-header (non-TTY output unchanged)

- **Context:** the attention board printed one uniform plain line per item, `- [tree] path (status){gate}`. The maintainer wanted a scannable human view: drop the leading `[tree]` bracket, color the native status and the tree name, and fold a blocked item's shared gate artifact into the section header (`## blocked (2) in TODO.md`). `term.py` was previously restricted to the 16 named ANSI colors under the accessibility lens (which says to "not assume 256-color... prefer the 16 named colors").
- **Decision:** add an xterm-256 helper (`Term.color256`, SGR `38;5;N`) and render the attention board in two modes keyed on the stream's color decision (`should_color`, which still honors `NO_COLOR`/`FORCE_COLOR`/`TERM=dumb`/`isatty`): (a) COLOR ON (real TTY): no `[tree]` bracket, native status in bold + a status-specific 256-color, tree name as a bold-blue trailing tag, blocked gate folded into the header; (b) COLOR OFF (piped/agent/`--no-color`/`NO_COLOR`): the UNCHANGED machine-readable `- [tree] path (status){gate}` form, so agents and grep keep a stable parseable shape. `--check` and `--format json` are untouched. This is a maintainer-directed DELIBERATE loosening of the 16-color-only preference to 256-color for this view; the accessibility invariant that MATTERS is preserved (the status WORD and the readiness-class section name are always printed, so meaning survives monochrome / piping / a screen reader; `NO_COLOR`/non-TTY/`TERM=dumb` still degrade to plain).
- **Applied:** `agent_workflows/term.py` (`color256`), `agent_workflows/attention.py` (`render_board` two-mode render + `run` threads a `Term`), `tests/test_term.py`, `tests/test_attention.py`, and a note in `.agents/workflows/assess/lenses/accessibility.md`. Maintainer-directed 2026-08-15.

### D134. Canonical `.aw/system/` is a NESTED bundle with SIBLING VERSION/manifest

- **Context:** the physical `.aw/` migration (Set awphysical) had to settle where the workflow bundle and its VERSION/manifest live under `.aw/system/`. Two executed Orders had shipped contradictory assumptions: Order 04 (resolver/packaging) assumed FLAT (bundle directly at `.aw/system/`), while Order 09 (clean-delta pointers) and spec S4.1 assumed NESTED (`.aw/system/workflows/`). The first real self-migration forced the choice and the mismatch broke source resolution.
- **Decision:** the canonical shape is NESTED with SIBLING metadata: the invokable workflow bundle (index.md + bodies) lives at `.aw/system/workflows/`, while `VERSION`, `managed-sections.json`/`manifest.json`, and `templates/` are SIBLINGS at the `.aw/system/` root. `resolve_source_root` descends into `workflows/`; readers resolve VERSION at the system-root sibling. Rationale worked out with the maintainer: agents reach workflows by EXPLICIT PATH (host shims + `index.md` manifest), never by scanning `system/`, so nesting depth is discovery- and token-neutral; nested wins only on reasoning clarity (a clean invokable namespace separated from system metadata). Matches spec S4.1.
- **Applied:** `agent_workflows/engine.py` (`resolve_source_root` descent, `_nested_bundle_version_path`), `agent_workflows/_compat.py`, `agent_workflows/project_context.py`, `tools/awphysical/aw_layout_inventory.py` (classifier VERSION-sibling split), `pyproject.toml` (force-include `.aw/system`). Corrective IPD `20260816-awphysical-13-34xaq-ber92` (executed).

### D135. Layout migration MOVES, it does not copy-and-retain

- **Context:** the shipped `aw migrate-layout apply` engine COPIED each classified legacy artifact into `.aw/` and left the source in place ("copy-verify-switch-retain"). Because it only switched WRITE authority while the read tooling (`artifact_core.SCAN_ROOTS`, `aw attention`/`plans`/`backlog`) scans BOTH `.agents/` and `.aw/records/` on the filesystem, every migrated repo ended with two live tracked copies of every record and `aw attention valid:false` (a duplicate id per pair). That is a duplicate installation, not a migration.
- **Decision:** the migration MOVES each classified item to its resolved destination (git-tracked items via `git mv`, preserving history and staging the rename; untracked items via a filesystem move), so no legacy twin remains and a migrated repo has exactly ONE logical layout. Reversibility comes from a per-item move journal (rollback un-moves), not from a permanently retained legacy copy. The move phase is journaled per item so a crash resolves to fully-migrated (resume, continuing from the transaction item list) or fully-legacy (rollback), never a torn state. After moving all classified items, an INTERACTIVE leftover disposition (keep / remove / defer, non-interactive default defer) governs anything not moved and never deletes without an explicit choice; only truly-empty legacy directories are pruned. `aw attention` keeps scanning legacy locations (near-zero cost; empty post-move). REVISES the spec 20260810-22moq-row81-01 copy-verify-switch-retain language to move-verify-switch.
- **Applied:** `agent_workflows/layout_migration.py` (`MigrationManager.execute_migration` move phase, `_perform_move`/`_handle_leftovers`, journal-driven `resume_migration`/`rollback_migration`), `agent_workflows/cli.py` (`--leftovers`), spec `20260810-22moq-row81-01` Sections 3/11.1/11.2. IPD `20260816-awphysical-14-56feg-jit32` (executed).

### D136. Fresh installs target `.aw/`; legacy `.agents/` repos are auto-detected and offered migration

- **Context:** the installer hardcoded `WORKFLOWS_DIR = ".agents/workflows"`, so a fresh `aw install` produced the legacy layout even after `.aw/` became canonical. Existing `.agents/`-only repos must not break on upgrade.
- **Decision:** a FRESH install into a repo with no prior AW layout creates ONLY the `.aw/` hierarchy (canonical system at `.aw/system/workflows/`, records/config per preset), and generated content (command shims, the AGENTS pointer prose) references the resolved `.aw/system/workflows/` paths. `aw install`/`aw update`/`aw setup` DETECT a legacy `.agents/`-only layout and OFFER to migrate (delegating to the move-based tool); declining keeps updating the legacy layout in place for a documented compatibility window with a one-time deprecation notice, never creating a second divergent layout. The layout is resolved deterministically: `.aw/system` present is authoritative (no prompt) even beside a stray legacy tree; the non-interactive default on a legacy-only repo is keep-legacy + notice (never auto-migrate without consent, never block CI).
- **Applied:** `agent_workflows/engine.py` (`resolve_target_layout`/`resolve_workflows_dir`, layout-aware shim + pointer generation), `agent_workflows/cli.py` (`_handle_legacy_migration`, `--to-aw`/`--keep-legacy`). IPD `20260816-awphysical-15-62geh-jev19` (executed).

### D137. `aw migrate-layout` is a wizard by default with JSON config and flag overrides

- **Context:** `aw migrate-layout` was flag-driven; adopting the physical layout required knowing `apply --apply --confirm`, `--target-backend`, `--leftovers`. The end-state goal is a guided migration by default that still scripts cleanly.
- **Decision:** a bare `aw migrate-layout` (or the explicit `wizard` action) on a TTY runs a guided flow (read-only inventory + plan preview, records-destination/backend choice reusing the install-wizard presets, leftover disposition, final confirm-with-preview, then the move-based apply) and never mutates before the explicit confirm. It accepts a JSON `--config` file (JSON was chosen because `tomllib` is 3.11+ while the project floor is `requires-python >= 3.9`, and JSON needs no dependency to read; this is a pragmatic stdlib choice, not a mandate - see D138 - and could be revisited on its merits) and command-line flags to answer those questions non-interactively; explicit CLI flags override config keys override defaults. A non-interactive run without confirmation fails closed (naming the missing answer) rather than prompting or guessing, and `--yes` never authorizes a destructive leftover `remove` without an explicit `--leftovers remove`.
- **Applied:** `agent_workflows/cli.py` (`_run_migrate_layout` wizard + `--config`). IPD `20260816-awphysical-16-34teb-kiq95` (executed).

### D138. Dependency minimization is a principle, not a prohibition (clarifies D44/D46)

- **Context:** D46 described the shipped wheel as having "zero runtime dependencies" and later decisions (the stdlib `unittest` choice, the stdlib README-metadata hook, D137's JSON-over-TOML config choice) and `pyproject.toml` came to cite a "zero-dependency rule (D46)" as if D46 had established a hard mandate forbidding runtime dependencies. On review with the maintainer, no such edict was ever decided. D46 stated a FACT about the current build (this artifact happens to ship with no runtime deps) in a distribution decision; the "rule" language was a back-reference an author added later, not a policy D46 created. A blanket prohibition was never intended and would need real justification.
- **Decision:** the operative principle is DEPENDENCY MINIMIZATION, not prohibition. Do not add a dependency spuriously; add one only when it adds real value, keeping in mind that a dependency can complicate life for SOME users. But `pip install` resolves and installs dependencies without fuss and without asking the user to approve each one, so a runtime dependency here is not the heavy imposition it might be elsewhere. For THIS repo the primary concern is disturbing the TARGET REPOSITORY as little as possible (its tracked files and working tree, which the installer scaffolds into), which is a DIFFERENT concern from what `pip install` changes in the Python environment. Venv/interpreter pollution is a real but secondary concern that a savvy maintainer/developer is expected to manage. The stricter "do not disturb the system Python libraries" stance belongs to the separate `pubrun` project (where undisturbed system libraries carry real value), NOT to this repo; do not import pubrun's stance here.
- **What still holds:** preferring the standard library when it does the job easily remains a good default (the existing stdlib-only tools are fine and stay); build-time/dev-only dependencies (e.g. `hatchling`, the `[test]` extra) were never in question. What changes is the FRAMING: "stdlib-only" statements about a given tool are descriptions of that tool, not a repo-wide ban, and no decision should be read as forbidding a well-justified dependency.
- **Effect on prior choices:** existing shipped choices made under the old framing (D137's JSON config, `unittest` over pytest, the stdlib README hook) stand as reasonable pragmatic choices and are not reversed by this clarification. But they are no longer justified by an absolute rule, and specific format/tooling choices MAY be revisited case-by-case on their merits (for example, a build-time-only YAML source for a future canonical workflow schema is a legitimate option to weigh, since it need not become a runtime dependency of the installed CLI).
- **Applied:** clarifies D44/D46; softened the mandate-flavored references at the test-framework note (D-line ~1018), the README-hook note (~1802), D137 (~2464), and `pyproject.toml` (`dependencies`/`[test]` comments) to cite D138 and drop the "rule"/"do not add" phrasing. No code behavior change; wording/rationale only.

### D139. Canonical workflow source is a typed YAML package compiled to generated projections (build-time only)

- **Context:** the `awoptimize` architecture Set (research `30pav-hej62`; orchestrator `24qix-sux52`; Order 01 `25sus-nun38`) replaces prose-only workflow definitions with ONE typed canonical source per workflow, compiled into portable projections (prompt bundle, just-in-time step packets, machine-readable manifest, evidence requirements, human catalog row, adapter-neutral command descriptor) and thin host adapters. Order 01's gate requires this serialization/architecture decision (an ADR) to be approved BEFORE the loader is written; Order 01 OQ-01 resolved the format question. This entry is that ADR.
- **Decision:** the canonical workflow source is authored in YAML and parsed ONLY at DEV/BUILD/AUTHORING time. The compiler runs at build/authoring time and emits stdlib-parseable projections (JSON manifests/packets/evidence + Markdown) that are what ship and what the installed CLI consumes; the installed `agent_workflows/*` runtime NEVER imports a YAML parser. The YAML parser is therefore a BUILD-TIME-ONLY dependency (same category as `hatchling`), consistent with dependency minimization as a principle, not a prohibition (D138). YAML is chosen over JSON for the SOURCE because a human authors and reviews it and YAML supports comments and friendlier merges; over TOML because workflows are deeply nested and stdlib `tomllib` is read-only (no writer). Determinism (byte-stable generated output) is achieved by sorting keys and pinning writer options at emit time, independent of source format. The single-source-of-truth guarantee comes from the compiler plus a `check-generated` drift test that fails on any hand-edited generated artifact (Order 01 E-06/E-07), NOT from the format choice.
- **Boundaries / non-goals:** this ADR covers only the schema/source-format/compiler-output contract. Runtime state, the evidence ledger, host adapters, benchmarking, and workflow-family migration are separate approved Orders (02-08). No existing workflow behavior changes when the schema/compiler land; migration of the workflow families is Order 07, gated separately. The build-time YAML parser MUST NOT leak into a runtime import path (enforced by an Order 01 test).
- **Status:** APPROVED by the human maintainer (Gabriele Fariello, 2026-08-21) as the precondition ADR for executing Order 01 `25sus-nun38`.
- **Applied:** referenced by awoptimize Order 01 (`25sus-nun38`) E-01/E-02 (schema + canonical source layout) and E-05 (docs); to be cited by the schema reference/authoring guide that Order 01 produces. Evidence base: research `30pav-hej62`.

### D140. The id6 in the filename identity slot is the unique identity of exactly one file; walkthroughs get their own id6 and reference their source plan, never by reusing it

- **Context:** `aw find 65seb-xud22` returned two files sharing the id6 `65seb-xud22`: the plan `20260823-artifactenginefix-01-65seb-xud22-...ipd.md` and its execution walkthrough `20260823-artifactenginefix-01-65seb-xud22-execution.walkthrough.md`. The walkthrough had reused the PLAN's id6 in its own `YYYYMMDD-<setid>-NN-<id6>` filename identity slot (to make the plan<->walkthrough pairing greppable) and declared no `- Id:` frontmatter of its own. A repo-wide scan (`tmp/find_id6_dupes.py`) confirmed this is the ONLY real case: frontmatter `- Id:` values are globally unique (0 duplicates across 422 declaring files), and exactly one REAL id6 (`65seb-xud22`) appears in two files' identity slots. The other apparent duplicates were legacy `YYYYMMDD-HHMM-NN-<slug>` names (no id6 slot; slug words like `agents`/`assess` matched greedily). The reuse was a one-off habit of one agent (Gemini in the Antigravity IDE, which also over-produced walkthroughs), not a systemic pattern. Walkthroughs are also OPTIONAL, not per-executed-plan (14 walkthroughs for 270 executed plans; the README obligation was corrected, see below), so encoding a plan<->walkthrough pairing by overloading the identity slot is doubly unjustified.
- **Decision:** the `<id6>` in the `YYYYMMDD-<setid>-NN-<id6>-<slug>` filename identity slot is the UNIQUE IDENTITY of that ONE file, and must equal that file's own declared `- Id:`. Identity and reference are distinct roles: an artifact MUST NOT place another artifact's id6 in its own identity slot. A walkthrough (or any artifact that records/derives from another) carries its OWN id6 in the slot and, when it needs to point at a source plan, expresses that link as a TYPED frontmatter field (e.g. `Target-Id:`/`References: <id6>`), never by reusing the source's id6 as its own identity. id6/setid citations elsewhere remain stable references and are never rewritten (unchanged by this decision).
- **Enforcement gap identified:** `check_engine.check_collisions` today reads only the frontmatter `- Id:` line (`_ID_LINE_RE`, `check_engine.py:199,237`); it NEVER inspects the filename identity slot, so a foreign id6 sitting in a filename slot (with no `- Id:` declared) is invisible to `aw check`/`aw doctor`. That is why `65seb-xud22` passed. Closing this (make `aw check`/`aw doctor` also detect a filename-slot id6 that is not the file's own declared identity, i.e. the check `tmp/find_id6_dupes.py` performs) is a code change and is tracked as a new IPD in the `unifyfileio` Set.
- **Applied:** `.aw/records/walkthroughs/README.md` + the installer template `.aw/system/workflows/templates/agents-docs-walkthroughs-README.md` corrected (walkthroughs are OPTIONAL, not per-executed-plan). Fed into `unifyfileio` Order 01 (`48foh-kop83`, naming authority + walkthrough grammar migration) as a blocking OQ, and a new `unifyfileio` child IPD adds the `aw check`/`aw doctor` identity-slot enforcement and renames the one offending `65seb-xud22` walkthrough to its own id6 with a typed plan reference. Evidence: `tmp/find_id6_dupes.py`.
- **Applied (2026-09-20, IPD `33tem-rom28`):** the "Enforcement gap identified" paragraph above is now PARTLY HISTORICAL and partly SUPERSEDED, and is deliberately left intact rather than rewritten. The identity-slot rule it asked for SHIPPED (`_check_identity_slots`, the (a)/(b) rule). Three further things were then measured and addressed, and one was NOT anticipated by this decision. (1) PREVENTION: id6 minting was per-TREE at all eleven call sites, so a cross-type collision could be CREATED even with the slot rule in place; every site now mints against a repository-wide, terminal-inclusive set (`artifact_core.global_id6s` / `mint_id6`). (2) DETECTION CORPUS: the collision scan inherited the engine's default liveness filter, so a collision whose other side sat in `executed/` was invisible to `aw check all` while `aw doctor` reported it; the id6 pass now ignores that filter (its setid and identity-slot neighbours deliberately do NOT, to avoid mass-flagging the legitimate shared-setid and walkthrough-slot conventions). Measured effect on this repository: `check.id6-collision` 1 -> 10, of which 8 are one pre-existing defect (backlog items tracked in both `graduated/` and `done/`, filed as `71geh-zaf30`). (3) NOT ANTICIPATED HERE: the remaining `59reh-rip26` findings are a FRONT-MATTER PARSER reading a `- Id:` out of QUOTED PROSE (a research document citing a plan's metadata block as an example), which is a reader bug and not an identity violation; the fix is in the reader and is owned by IPD `66vip-yit47` (backlog `71hig-qib87`), with a third unbounded reader outside that plan's scope filed as `16fep-ruq36`. A quoted example is legitimate content, so no record was edited.
- **Applied (2026-09-30, IPD `40caq-cav13`):** the parenthetical in item (2) of the 2026-09-20 bullet above is superseded. The identity-slot pass now consumes the terminal-inclusive corpus too (IPD `79zef-men57`), with `check_collisions` enumerating with `include_retired=True` unconditionally and only the setid pass consulting `caller_visible`. The "walkthrough-slot convention" that the parenthetical tolerated as legitimate was ruled a defect by `.aw/records/walkthroughs/README.md` and remediated by IPD `68bub-ret15`, giving each walkthrough its own minted id6 and demoting the plan id6 to a typed `- Target-Id:` field. As confirmed by the fact-1 census, all three files are now conformant and both collision checks return zero findings.

### D141. `aw ipd finalize` reconciles scope in two directions as a double-check gate; the frozen Scope-Paths stays; recovery captures truth, never fabricates

- **Context:** the `ipdgates` Set builds a gated terminal transition (`aw ipd begin` freezes base HEAD + `Scope-Paths`; `aw ipd finalize` compares changed paths against that allowlist) to prevent the 65seb-xud22 failure (a plan marked executed while it edited a file outside its scope, with an unattributed `executed (aw set)` history). During /plan-review of Order 06 (remove-bypass) the maintainer raised three concerns: (1) a `Scope-Paths` allowlist frozen at start is unrealistic - in complex work, discovering mid-stream that you must touch an unforeseen file is common, often the rule, so a hard refusal on every unforeseen edit trains agents to treat the gate as noise (which then misses the real violation); (2) a refusal-only check catches only EXTRA work, never MISSING work (a file declared in scope but silently never touched - the "went off the rails / didn't do what it said" failure); (3) agents are NOT trained to update `Scope-Paths` en route or even to reliably run `aw ipd finalize` (they forget to write IPDs, forget to finalize, forget to move to executed), so any mechanism that DEPENDS on the agent remembering a mid-stream step will be skipped.
- **Decision:** `aw ipd finalize` is a DOUBLE-CHECK gate ("did you do what you said, and only that?"), NOT a correctness oracle and NOT a rewrite-history machine. (a) The begin-time frozen `Scope-Paths` is KEPT UNCHANGED (do not re-derive scope from the final diff - that would be tautological and lose the said-vs-did signal that catches 65seb-xud22). (b) finalize reconciles the scope delta in TWO directions in ONE batched, low-friction prompt at the unskippable step (Order 07 makes even `aw set executed` delegate into finalize, so it cannot be bypassed): an out-of-scope CHANGED path requires a short RECORDED REASON (given -> record + proceed; empty -> do not finalize); an in-scope-but-UNMODIFIED path requires a one-word ACKNOWLEDGMENT (acknowledge-and-proceed, NOT a hard blocker, because a declared-but-unneeded file is normal). Both answers are written verbatim into the terminal history/evidence. A clean delta is a silent no-op; a headless run with a non-empty delta and no answers fails closed. (c) The mechanism's power is SURFACING + ATTRIBUTION, not judgment: a low-barrier reason field is trivially greenwashed ("n/a"), so it does not adjudicate legitimacy - it makes the deviation impossible to HIDE, cheap to legitimately explain, and permanently on the record for a human/verifier to weigh. (d) finalize (the unskippable chokepoint), NOT an en-route verb, is the load-bearing mechanism, since agents will not reliably use an en-route verb; an OPTIONAL `aw ipd scope add <plan> <path> --reason` may pre-record an unforeseen need (pre-filling the finalize answer) but is never required and never edits the frozen receipt. (e) RECOVERY from a stuck IPD captures the truth of the misstep and lets the agent move on, NEVER fabricating or re-enacting a step that did not happen: forgetting `begin` does NOT get a retroactively back-dated receipt (a lie) - finalize records an honest "executed without a pre-execution receipt; scope checked retroactively, no frozen baseline" advisory and proceeds; a legitimate out-of-scope edit is light-touch acknowledge-and-own (widen `Scope-Paths` with a note, or record an accepted deviation), reverted only if genuinely wrong; a grandfathered/no-`Scope-Paths` plan gets an advisory-only scope check, never a lockout. "No escape hatch" (77saw-zoh82 OQ-02) means finalize never FAKES success, not that an IPD can get permanently stuck.
- **Honest limits:** finalize CAN deterministically catch out-of-scope edits (frozen-Scope-Paths diff) and greenwashed/unattributed terminal records (attribution lint); it CANNOT know the agent skipped files it should have changed beyond surfacing the in-scope-unmodified delta, nor judge whether tests were sufficient - those remain the job of V-item evidence, a fresh-context verifier, and human review.
- **Open design tension (carried to Orders 02/03, not resolved here):** because unforeseen-but-legitimate mid-stream edits are common, the `Scope-Paths` schema (Order 02) and begin/finalize ergonomics (Order 03) MUST make owning such an edit light-touch (acknowledge + proceed), not a straitjacket; the granularity dial (directory/glob vs exact-file, and how narrow scope must be) is a real decision for Order 02, with the reviewer pushing back on lazily-broad scope at plan-review time rather than the gate adjudicating at execution time.
- **Applied:** decomposed the reconciliation out of `ipdgates` Order 04 into a NEW Order 05 (`62hom-hab21`, finalize two-way scope reconciliation) at the human's direction (density: distinct deliverable + test surface); the prior rollback order became 06 (`72vir-voh28`) and remove-bypass became 07 (`63mic-roq75`). Order 04 (`93quh-zoq35`) keeps the scope-delta computation + baseline refusal and delegates the reconciliation prompt to Order 05. Order 07 (`63mic-roq75`) already carries the honest-limits + Recovery-paths sections and the delegate-not-refuse decision (OQ-03) reflecting this ADR. Orchestrator `67paw-gur83` child table + sequence + completion criteria updated; affected plans reset to `to-review`. Recorded during /plan-review by opencode (its_direct/pt3-claude-opus-4.8-1m-us) at the maintainer's direction.

### D142. The review-findings gate threshold is configurable and defaults to `high` (fail-CLOSED, deliberately diverging from the fail-open cutover precedent)

- **Context:** the `revgate` Set adds a gate that blocks execution on unfixed review findings. The threshold had to be either hardcoded or configurable, and its ABSENT-key default had to be chosen. The repo already has a config-gated cutover precedent, `dependency_schema_cutover` (`config.py:282-316`), whose absent-default is fail-OPEN (missing key means the gate does not engage).
- **Decision:** the threshold is a project-config key defaulting to `high`. Its absent-default is ACTIVE (fail-CLOSED): with no key set, findings at `high` and above gate execution. This DELIBERATELY diverges from the `dependency_schema_cutover` fail-open precedent, because that key gates a schema MIGRATION (where engaging early breaks working repos) whereas this one gates SHIPPING KNOWN DEFECTS (where not engaging is the harm). Maintainer's call.
- **Boundaries / non-goals:** the threshold selects which SEVERITIES gate; it does not adjudicate whether a finding is legitimate, and it does not add a second gate (see D143).
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29) during revgate design.
- **Applied:** constrains the unexecuted `revgate` plans (`57mir-sis78`, `12qof-dog93`, `98det-qay16`, `68sif-zek41`). Recorded post-hoc from the session record, so the divergence is not "corrected" later by someone who assumes the fail-open precedent applies uniformly.

### D143. Reuse the EXISTING blocking-open-question gate for review findings rather than building a second severity gate

- **Context:** an unfixed review finding needs to block execution. The obvious implementation is a new severity-aware gate, but the repo already has a pre-execution gate that refuses a plan carrying an unresolved `Blocking: yes` open question (`ipd_lint.py:682-693`).
- **Decision:** do NOT build a second gate. An unfixed finding must carry a `Blocking: yes` open question, which the existing gate already catches. Maintainer prefers fewer pieces of code. Evidence that the existing gate is trustworthy: of 28 blocking open questions inside executed plans, ALL 28 were resolved before execution; zero slipped through.
- **Honest limits:** the existing gate is severity-BLIND. It enforces "a blocking question stops execution", not "a HIGH finding stops execution"; the severity mapping is the authoring step's job (D142 picks the threshold at which a finding must be recorded as blocking). So the gate is reused as a MECHANISM, and severity remains a convention enforced at review time, not by the linter.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** constrains the unexecuted `revgate` plans. Evidence: the 28/28 audit corrected an earlier alarming misreading of "44 plans executed with open questions" (non-blocking questions were being counted).

### D144. A failed item blocks everything depending on it until resolved

- **Context:** needed an explicit rule for what happens downstream when a run item fails, rather than letting each driver decide ad hoc.
- **Decision:** if an item fails, everything depending on it is blocked until the failure is resolved. Maintainer's rule.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** became `revgate` item `98det-qay16`. Consistent with the observed `dependency-blocked` behavior of orchestrator `31zak-ked78` when its children could not reach `executed`.

### D145. Self-resolved agent decisions reuse the typed `autonomous_decision` record shape

- **Context:** recording an agent's own decisions needed a data shape. Inventing fields risked drift from the existing, already-validated record.
- **Decision:** reuse the `autonomous_decision` record shape (`run_ledger_schema.py:239`), which is already typed and schema-validated with `decision_id`/`selected_option`/`confidence`/`consultation_preferred`/`reversible`/`prev` and has actor validation (`RL-E057`).
- **Honest limits:** this reuses a DEFINITION, not a working pipeline. The record lives in the run ledger, and the ledger is BUILT BUT UNWIRED, so adopting the shape does not by itself make decisions flow anywhere.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** constrains `revgate` `68sif-zek41`.

### D146. Decisions carry `Reversible: yes|no`, and the irreversible case is ESCALATED, not merely logged

- **Context:** a self-resolved decision that cannot be undone carries different risk than one that can, but a uniform log treats them identically.
- **Decision:** decisions carry an explicit `Reversible: yes|no`, and an irreversible decision is escalated to the human rather than only written to a record. Maintainer approved.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** `revgate` `68sif-zek41`. Note `68sif-zek41` OQ-01 (whether an UNESCALATED irreversible self-decision should BLOCK execution or only be reported) remains OPEN and is not settled by this entry.

### D147. Review artifacts live in a FLAT `.aw/records/reviews/` tree, joined by the reviewed artifact's id6

- **Context:** review artifacts could be filed per-type (mirroring the reviewed artifact's tree) or flat. Per-type placement raises the question of whether a review MOVES when the artifact it reviews moves through its lifecycle.
- **Decision:** reviews live in a FLAT `.aw/records/reviews/` directory, joined to what they review by that artifact's id6, and they do NOT move when the plan moves. The maintainer conceded to this after weighing per-type placement; the rejected alternative stays captured in backlog `13kew-diq64` with its revisit trigger, so this is a settled-for-now choice, not a permanent closure. Do not silently reverse it.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** `revgate` Set. Open backlog `13kew-diq64` tracks the revisit condition.

### D148. An agent must try hard to find a strong recommended path BEFORE refusing, and a refusal must show its work

- **Context:** an agent that refuses a task with "cannot determine" or a bare blocker report pushes the whole diagnostic burden onto the human, who then has to re-derive what the agent already saw.
- **Decision:** agents must try hard to find a strong recommended path before refusing. A refusal MUST state what was tried, the evidence blocking each candidate, and a concrete recommendation. Maintainer's rule.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-29).
- **Applied:** written into all four `revgate` gates. Related but distinct from the AGENTS.md self-contained-question rule (which governs HOW a question is asked, whereas this governs WHETHER refusing is legitimate yet).

### D149. The concise-reporting contract has ONE source, reaches shims by POINTER, and never touches the review command line

- **Context:** agents invoked directly or through the runners spent tokens on preambles, routine narration, praise, recaps, and closing offers. No repository-wide contract separated concise user-facing REPORTING from complete engineering execution, and host-specific settings could not cover OpenCode, Codex CLI, Claude Code, and Antigravity consistently (different instruction surfaces, inconsistent provider verbosity fields).
- **Decision:** one host-neutral contract in `agent_workflows/reporting_contract.py` is the single source, delivered three ways: a separately owned `aw:reporting` managed section (so a repo can decline it or edit it without clobbering), a one-line POINTER in every generated command shim, and the FULL text in both IPD drivers' worker and verifier prompts (a fresh non-interactive worker must not depend on ambient host instructions). Three sub-decisions are load-bearing. (1) POINTER, not copy, in shims: the prose is ~1.7KB and the corpus is 48 files / ~42.7KB, so duplication measured +192% of input re-read on EVERY invocation, defeating the 2.x lower-token-cost goal; a size-budget test prevents regression, and the accepted residual risk is that a host which never resolves the pointer gets a weaker signal (mitigated by naming the key exception inline). (2) The review turn's prompt keeps returning EXACTLY `/plan-review <path>`: it is passed as one argv element, so appended prose would be absorbed as `$ARGUMENTS` path arguments; the review session inherits the contract from the shim pointer plus `AGENTS.md`. (3) Precedence is explicit and bidirectional: a workflow-mandated report is produced IN FULL with the word cap suspended, and brevity never licenses skipping required pasted runner output. Rejected: editing global user configuration (`~/.config/opencode`, `~/.claude`), provider-only fields (`textVerbosity`, temperature), and any output-token cap or truncation (can sever an error, an evidence paste, or a JSON outcome).
- **Status:** APPROVED by the human maintainer as part of the standing approval of the reviewed IPDs (2026-08-30).
- **Applied:** `agent_workflows/reporting_contract.py` (new), `agent_workflows/engine.py` (`AW_REPORTING_SLUG`, the sibling section, the shim pointer, the customization allowlist), `agent_workflows/oc_runipd.py` + `agent_workflows/agy_runipd.py` (worker/verifier prompts; review prompt documented as deliberately prose-free), regenerated `AGENTS.md` + `.opencode/commands/**` + `.claude/commands/**`, `docs/reporting-contract.md`, `tests/test_reporting_contract.py`. Executed per IPD `20260829-terseout-01-81tiz-kob61`. Honest limit recorded: the tests prove DELIVERY deterministically; model obedience is probabilistic and is not claimed.

### D150. The default correction budget is 2, per the spec, aligned while the value was still dormant

- **Context:** approved spec `76hik-sih74` 2.1 states "The default correction budget is 2; the valid frozen range is 0 through 10", but `run_recovery.DEFAULT_RETRY_LIMIT` shipped as `3`. The discrepancy was found while scoping the `runcodes` successor to the retired `detrun` Set and was first recorded as a deliberately non-blocking deferred question (that plan's OQ-03) rather than silently "fixed", because changing a shipped default is a behavior change.
- **Decision:** the SPEC is authoritative; the default is 2. Two supporting sub-decisions are load-bearing. (1) TIMING: apply it NOW rather than when the runner consumes this layer, because `plan_retry`, `retry_budget_remaining` and `correction_required` were verified to have ZERO production callers (historical observation on 2026-08-31: only tests exercised them; commit 19313eed deleted `tests/test_run_recovery_cli.py` on 2026-09-24, restored by IPD 92cak-noj29), so the change cost two test edits and no behavior change; once the runner wires the layer up, the identical edit becomes a real change to how many paid model turns every failed step buys. (2) TESTS DERIVE, NEVER HARD-CODE: the two tests that pinned `3` as a literal now compute their expectations from `DEFAULT_RETRY_LIMIT`, so the default and its tests cannot drift apart again. Rationale on the merits, not merely deference to the spec: a retry here is a CORRECTION attempt rather than a network-flake retry, and `plan_retry`'s own contract is that "a retry cannot turn failure into success by mere repetition"; a corrector still failing after two passes is usually facing a plan defect, so a third attempt mostly buys another paid turn and delays escalation. Explicitly NOT decided here: the 0..10 range validation, which is independent and remains scoped to the `runcodes` plan.
- **Status:** APPROVED verbally by the human maintainer (Gabriele Fariello, 2026-08-31): "Default 2 I think is better."
- **Applied:** `agent_workflows/run_recovery.py` (`DEFAULT_RETRY_LIMIT: int = 2`, with the reasoning in a comment beside the constant), `tests/test_run_recovery_cli.py` (`test_retry_limit_escalates_not_loops` and `test_retry_budget_remaining` now derive from the constant). `runcodes-01` (`68nec-ber27`) OQ-03 closed as resolved and its E-04 retargeted to the range check only. Verified: `python3 -m pytest tests/test_run_recovery_cli.py` -> 55 passed (when recorded; commit 19313eed deleted the file on 2026-09-24; IPD 92cak-noj29 restored it and the count is now 49 passed).

### D151. The open-question asking protocol gets an invocable command and a gate, because the principle alone was measured insufficient

- **Context:** `GUIDING_PRINCIPLES.md` principle 12 ("Ask self-contained questions") and the `AGENTS.md` managed pointer already required interactive, self-contained questions with full context and a recommendation. Both are in every agent's loaded context. Agents still finished work with the human's questions unasked. Measured 2026-09-08 in one session: an agent authored five plans carrying eleven open questions, asked the maintainer none of them, and reported completion; in the same session it addressed the maintainer using internal symbol names and bare `id6` handles as nouns, and a follow-up prompt referred to "the automatic block" from a previous answer instead of restating it, drawing the reply "What automatic check? I have zero context here." The maintainer's framing was that repeating the instruction across sessions is itself the waste. Separately, the pre-existing enforcement had a hole: `ipd_lint.check_open_questions` runs unconditionally while `check_checkpoint` does not, so a `Blocking: yes` / `Status: open` question was refused only at `pre-execution`, and a DEFAULT `aw ipd lint` reported such a plan `conforming` (verified against pending plan `71kiv-tin73`).
- **Decision:** add `/askme` (also `/aw askme`) as the invocable entry point, and extend the existing blocking-question refusal to EVERY checkpoint. The workflow body REFERENCES P12 rather than restating it (P8), and adds only what P12 does not cover: sorting questions into resolve-from-evidence / ask-the-human / defer-with-an-owner, where the durable answer goes, and what to do when there is no human. Its memory kernel encodes the measured failures as rules: one question per prompt, never refer to a prior answer instead of restating it, no `id6`/symbol/finding-code as a subject, an explicit `(Strong Recommend)`/`(Recommend)`/`(Weak Recommend)` label, measure before asking when the answer depends on a number, and ask before reporting rather than after. THE GATE IS SCOPED TO `Blocking: yes` ONLY, and this is the load-bearing sub-decision: the alternative (refusing every open question) was measured first and would have failed 66 of 103 pending plans, most of them other agents' live work in a shared checkout, because a non-blocking open question with a stated lean is the NORMAL state of a plan in progress. Only 14 plans carried a blocking one. The narrow gate flags exactly those 14 and nothing else, and no pre-commit hook runs `ipd lint`, so no co-worker's commit breaks. Rejected explicitly, on the maintainer's ruling: any attempt to detect or prevent a DISHONEST tick. A checkbox and an evidence block are text an agent can write, no prompt wording changes that, and an earlier draft that promised to "never let the agent tick a box without doing the work" was security theater with no implementable mechanism behind it. The honest limit is recorded instead: this catches forgetting, not evasion; the run already holds independent evidence (diff, commits, session logs) against which a false claim is checkable, and detecting that contradiction belongs to the verifier path (backlog `64zog-doq48`), not here.
- **Status:** APPROVED interactively by the human maintainer (Gabriele Fariello, 2026-09-08), through five recorded prompts using the very mechanism under discussion: the name `askme`, "Command, plus an automatic block", answers recorded "In the plan or spec that raised the question", self-resolvable questions to be "answered myself, recorded, and shown afterward", and after being shown the 66-versus-14 measurement, "Hard gate, but only on questions marked blocking". The maintainer initially chose a hard gate at every stage; the scope narrowed only after the measurement was put in front of them.
- **Applied:** `.aw/system/workflows/askme/askme.md` + `README.md` (new), one manifest row in `.aw/system/workflows/index.md` plus its narrative paragraph, generated shims `.opencode/commands/askme.md` and `.claude/commands/askme.md` (produced deterministically rather than by a full install, since this is a shared checkout; zero drift verified across all 54 shim members), a new family and disposition in `agent_workflows/migration_inventory.py` (whose fail-closed inventory caught the omission, as designed), the gate in `agent_workflows/ipd_lint.py` `check_open_questions`, `tests/test_askme_blocking_gate.py` (new, 12 tests across firing conditions, every-checkpoint coverage, no-double-report, and the real corpus), and one narrowed assertion in `tests/test_review_findings_gate.py` whose fixture is legitimately a blocking-open question, so it now asserts its actual claim (the `Finding:` subfield contributes no diagnostic of its own) plus a stronger resolved-question case. Doc sync: `README.md` core-workflows row, `ARCHITECTURE.md` capability tree, `CHANGELOG.md` (2.0.0 pending), and spec `20260802-41tav-mey84-01-41tav-mey84-ipd-structure-and-linting` Section 7 plus its Section 9.2 `author`/`review-finalize` rows and Section 17 test-obligation line, whose "permitted during authoring and review but rejected at `pre-execution`" text this change made factually wrong. Verified: `python3 -m pytest` -> 5885 passed, 3 skipped, 2 xfailed; the single failure is the known environmental `test_reporting_contract` case (backlog `88mih-zor94`, a gitignored local dump), proven unrelated by moving the directory aside (53 passed) and restoring all 1746 files.
- **Partly superseded by D152 (2026-09-09):** this entry's memory-kernel description remains accurate as history, but two of its rules were measured insufficient and have changed. The anti-jargon rule ("no `id6`/symbol/finding-code as a subject") stated only the prohibition and was therefore satisfiable by DELETING NOUNS, which produced a prompt the maintainer could not read; it now carries a positive obligation and names the generic-placeholder anti-pattern a violation. The mandated P12 re-read described here has been REMOVED (it was performed in the failing run and prevented nothing), with the citation kept and P12's pre-flight self-check list relocated into the kernel. The nine-item exit gate has become ten, the tenth being deliberately non-mechanical. See D152 for the measurement and the reasoning; do not restore either rule's earlier form from this entry.

### D152. The askme composition rules gain a positive half, a symptom requirement, and one non-mechanical gate item, because a wholly mechanical gate passed a prompt the maintainer could not read

- **Context:** D151 shipped `/askme` with a nine-item exit gate. On 2026-09-08 the maintainer ran it on plan `77tin-nad45`'s open questions and could not read the result: "I wanted to pick write your own and say I did not understand a single word of your explanation." The prompt had satisfied EVERY gate item and P12 had been re-read first, as the body then mandated. THE STRUCTURAL FINDING, which is the whole reason this entry exists: all nine items are MECHANICALLY DECIDABLE (did you use an id6 handle? did you label a recommendation?), and comprehensibility is not, so the gate was fully satisfiable by a prompt that failed its only purpose. P11's corollary: a gate made only of deterministic checks cannot gate a semantic property. The maintainer filed backlog `45jef-fon60` with four diagnosed causes. (1) The anti-jargon rule had NO POSITIVE HALF, so complying by substitution produced "a shipped pair of helpers", strictly worse than the banned name because a named thing can be looked up while an anonymous one cannot be pictured. (2) The prompt described the FIX and never the PROBLEM: the actual malfunction (a run reports success while its work never landed) appeared nowhere, and P12's "the general reason a decision is needed" was satisfied by describing the remedy. (3) THE QUESTION WAS NOT THE HUMAN'S: the plan's own open question already stated the decision rule and the deciding measurement was already in hand. (4) The re-ask rule framed "I have zero context here" as the HUMAN lacking context rather than the PROMPT failing to supply it, and the maintainer used the tool's free-text option to report incomprehension instead. The same failure recurred twice more while diagnosing it: a follow-up prompt said "the change I am about to plan" without naming it ("I have 12 opencode sessions, I don't remember what this one is about"), and another claimed part of the fix could be "automated".
- **Decision:** fix all four causes in the workflow BODY, add exactly ONE non-mechanical exit-gate item, and DROP the mandated P12 re-read while keeping the citation and RELOCATING P12's pre-flight self-check list into the memory kernel where composition happens. Four sub-decisions are load-bearing. (1) THE SORT IS THE ROOT CAUSE AND IS FIXED FIRST: Step 1 now tests whether the owning artifact already states a decision rule ("do X if measurement M, else Y and record it"), which is YOURS once M is measured; the comprehensibility defects are real but downstream, since a question never asked is never composed badly. The test is confined to rules DECIDABLE ONCE MEASURED so a mere lean is not mistaken for a decision, and the when-in-doubt-ask tiebreak is preserved and cited so this cannot become a licence to skip asking. (2) THE ANTI-JARGON RULE GETS ITS POSITIVE HALF plus a named anti-pattern (a generic container word such as `a module` or `a mechanism` is a VIOLATION, not compliance) plus an honest escape (name it and explain it in one clause), because without the escape the rule sometimes has no compliant option, which is how the void was produced. (3) THE MANDATED RE-READ GOES, on the maintainer's own recommendation: it was PERFORMED in the failing run and prevented nothing, because the needed guidance was not in P12, and it manufactures false confidence of exactly the kind D151 was created to correct. The pre-flight list RELOCATES rather than being copied: measured against all seven P12 consumers (`plan-review`, `plan-review-long`, `advise`, `spec`, `getting-started`, the local-leaks lens, and the condensed copy `engine.py` writes into every managed `AGENTS.md`), NOT ONE references the list, so removal weakens no caller and P8 is satisfied with exactly one home. (4) THE TENTH GATE ITEM IS DELIBERATELY NOT MECHANICAL (restate the PROBLEM, the CHOICE, and each option's CONSEQUENCE as a reader who has never opened this repository) AND ITS LIMIT IS STATED IN THE BODY: it is a self-assessment by the composing agent, can be ticked without being performed, and is NOT proof. It is worth adding because it changes what a CONSCIENTIOUS agent does at composition time, which is the population that produced the failure; that prompt was written by an agent following the rules, not evading them.
- **Rejected:** ADDING PROSE TO P12, forbidden by `45jef-fon60` in terms ("a fourth copy of the same guidance is the drift P8 forbids, and three copies already failed"). A DETERMINISTIC READABILITY PROXY (reading grade, banned-word list, length cap), because the lesson of the failure is that mechanical proxies for comprehensibility are what passed the broken prompt; a proxy would add a tenth mechanical check while appearing to solve the semantic problem. A TRIAL-RUN GATE making the fix conditional on the maintainer confirming a freshly composed question was clear: proposed as the only evidence that tests the actual claim, and declined by the maintainer, who also corrected the framing that any part of this could be automated: "neither my request (prompt) nor your response go through any tool that you or I control." That correction is why the tests are scoped as anti-deletion presence guards and why NEITHER the plan NOR this entry claims the fix is proven to produce understandable questions. The evidence for that is the next real reply.
- **Status:** APPROVED interactively by the human maintainer (Gabriele Fariello, 2026-09-09), who chose "One plan covering all four causes plus the readability check" over fixing the sort alone, set the validation posture ("the only thing we can do is try to improve the instructions for the `/aw askme` command and skills"), approved plan `13dad-bim50`, and resolved its OQ-01 to RELOCATE.
- **Applied:** `.aw/system/workflows/askme/askme.md` (Step 1's sort test; kernel item 3 the new symptom-before-choice rule; kernel item 4 the anti-jargon positive half; the discard-and-re-ask rule in Step 3; the tenth exit-gate item with its stated limit; the mandated re-read removed with the P12 citation retained; P12's pre-flight list relocated into the kernel), `GUIDING_PRINCIPLES.md` P12 (pre-flight list removed with a pointer to its new home; the askme entry-point paragraph retained), `tests/test_askme_workflow_body.py` (new, 29 tests: presence guards for every added rule, four must-not-regress guards, and a both-directions assertion that the relocated list has exactly ONE home). Verified: the 29 new tests FAIL 25-of-29 against the pre-change body (the 4 that pass are precisely the must-not-regress guards, as designed), the one-home assertion fails in BOTH wrong states (present in both files; absent from both), `tests/test_askme_blocking_gate.py` remains 12-for-12 green, and a bare `python3 -m pytest` passes.

### D153. A setid is a SHARED cross-type TOPIC label, not a unique identity, so the ambiguous lookup is the defect and uniqueness enforcement is abandoned

- **Context:** `aw ipd set approved agentadhere` FAILED with "selector 'agentadhere' resolved to artifact(s) of type ['backlog', 'research'] ... scoped to 'plans'", because that setid names a plan Set AND a closed backlog item AND five research reports. Spec `77sin-div76` (2026-08-27) diagnosed this as a NAMING defect and proposed making a setid unique across every record type: hard fail-closed enforcement (its I1/I2), prevention at every creation and move verb (I3), a fresh setid minted on every graduation (G1), and a migration sweep renaming the existing collisions. It graduated into the four-plan `setidhard` Set, two of whose children reached `go-pending-approval`. THE MEASUREMENTS TAKEN BEFORE ANSWERING ITS LAST OPEN QUESTION INVERTED THE DIAGNOSIS. (1) Cross-type sharing is the DOMINANT pattern, not drift: of 433 distinct filename-slot setids, **117 span more than one record type**, and the widest are genuine topics (`agentadhere` = 7 plans + 1 backlog item + 5 research reports; `lanectn` = 7 plans + 7 reviews + 1 walkthrough). (2) It is partly AUTOMATIC AND DELIBERATE: `review_findings.build_review_name` builds a review's filename from its SUBJECT's setid and id6, documented in that function as "the join key ... not a fresh identifier", so plans-and-reviews sharing a setid is designed behavior and accounts for 47 of the 117. (3) The motivating failure was a LOOKUP defect: the setter held BOTH the setid and the target type and still gave up, when resolution by `(type, setid)` was available and unused. (4) The check was MISLABELLING correct behavior: `check.setid-collision` ships at severity `error` and reports 38 findings by default / 86 with `--all`, of which 78 are the endorsed backlog-plus-plans sharing and only **5** (within-type conflicting descriptives) are genuine. (5) The `- Set:` FIELD is nearly unused outside plans (specs, prompts and reviews carry it ZERO times) while the filename SLOT is near-universal, so a plan-execution-batch reading would gut the token's usefulness.
- **Decision:** a setid is a SHARED, CROSS-TYPE TOPIC LABEL. The same token MAY appear under any number of record types when the artifacts concern one topic, and nothing may prevent, rename, or report-as-drift a setid used that way. Identity remains the id6 (D140), every cross-tree link stays id6-keyed, and every setid-taking verb MUST resolve within the requested type rather than failing on cross-type multiplicity. `check.setid-collision` is RE-SCOPED, not deleted: its within-type conflicting-descriptive half is a real defect and stays. Graduation PRESERVES the source's setid by default rather than minting a fresh one, and the typed links (`From-Backlog`/`From-Spec`, `Graduated-To`) carry the machine-readable relationship because a shared name is a human affordance and not a resolvable reference. The maintainer's own reasoning is the load-bearing part: artifacts concerning one issue ARE naturally one set to a user, and a shared setid makes that relationship obvious while distinct setids OBFUSCATE it.
- **Rejected:** UNIQUENESS AS DRAFTED (`77sin-div76` I1/I2/I3/G1), which would have forbidden 117 existing legitimate groupings, refused shipped review-naming behavior at write time, and required renaming 21 topics; superseded rather than revised, because roughly half its normative content died and 23 artifacts cite it. A DISTINCT-BUT-ECHOING CHILD SETID (source name plus a suffix), which preserves recognizability but still discards the exact-match affordance and still needs a 69-pair migration. THE PLAN-EXECUTION-BATCH READING of a setid (only artifacts that "run together" share one), stated honestly by the maintainer and rejected on their own analysis that it makes the token useless for most artifacts and ALWAYS useless for specs, since no "spec set" exists. FIXING THE LOOKUP ONLY, leaving 86 findings reported at `error`, rejected because the noise trains agents to ignore a real gate.
- **Status:** APPROVED interactively by the human maintainer (Gabriele Fariello, 2026-09-10), who chose "Keep names shared as topics; fix the lookup and downgrade the false error" over proceeding with unique names, over a lookup-only fix, and over parking the question. The maintainer also REFRAMED the question before answering it, observing that research, specs, prompts and IPDs concerning one issue are all naturally one set, and asking what serves humans reading filenames, agents consuming setids, and scripts respectively; that reframing is what exposed the reversed premise, since the original prompt had assumed uniqueness was settled and asked only about the naming convention.
- **Applied:** spec `53kus-woy60` (new, `.aw/records/specs/20260910-sharedtopic-01-53kus-woy60-setid-shared-topic-label-and-type-scoped-resolution.spec.md`) carrying seven normative items, the five measurements, three accepted costs, and `- From-Spec: 77sin-div76`; spec `77sin-div76` -> `superseded` with a reversal banner at its Section 3 and its design text preserved UNEDITED; spec `32fex-teh78` gains catalog invariant **I-16** (setid semantics) plus a Section 4 record that `check.setid-collision` is misfiled under I-09 (which is filename-grammar conformance) and that the code must be repointed in the same commit that re-scopes the rule; plans `81zud-nop23` (orchestrator), `23gef-bas25` (the sweep) and `91quv-jey52` (fresh mint plus prevention) all RETIRED to `superseded/`, with `23gef-bas25`'s `executed:91quv-jey52` edge cleared to `none` FIRST so no plan was left pointing at a never-executing target; plan `39rez-moq17` KEPT and re-justified (its Goal had asserted the reversed premise) after an audit confirmed its resolution is already plans-scoped and needs no change; backlog `30dud-tov65` annotated with which four of its six deliverables are dead. NOT YET DONE and tracked: re-scoping the rule in `check_engine.py` and building type-scoped resolution, which graduate from `53kus-woy60` as fresh plans. ALSO FOUND while applying this: `aw backlog set` on a same-status item DESTROYS the entire workflow history (measured, two lines became one, exit 0), filed as backlog `80zup-paw36` at high priority; and `doctor.py:530` hardcodes `include_retired=True` while `check_engine.py:1760` defaults it to `False`, which is the whole 38-versus-86 discrepancy and is recorded in `53kus-woy60` Section 6 as work not to inherit.

### D154. Every live bug blocks the next release, and inefficiency a user can NOTICE is a bug, so both rulings are written down instead of re-derived per session

- **Context:** The maintainer asked "I think I've said before that every bug is blocking for next. We don't ship known bugs. How do we ensure that approach persists?" The answer was that it does not: the rule was recorded NOWHERE. A grep for it across `AGENTS.md`, `DECISIONS.md`, `GUIDING_PRINCIPLES.md`, `.aw/records/backlog/README.md`, `CONTRIBUTING.md` and `RELEASING.md` returned nothing, so it survived only in conversation, and measurably did not survive: of 187 backlog items 103 were `Work-Kind: bug`, 60 of those were live, and **28 of the 60 carried no `- Blocks-Release:`**. TWO OF THE 28 WERE FILED BY AN AGENT HOURS AFTER THE MAINTAINER STATED THE RULE TO IT IN THE SAME SESSION (`26ciw-yok13`, `70met-mof69`), which is the sharpest available evidence that loaded context is not a durable mechanism. Re-measured a day later the counts had all moved (196/112/68/46/22) while the oral-rule grep still returned nothing. A SECOND, INDEPENDENT LEAK was found while measuring: of the live gateless bugs that were `graduated`, 11 of 11 had a plan carrying their `- From-Backlog:` and **0 of 11** of those plans carried a gate, so the gate was also lost at the graduation handoff and not only at creation. THEN THE UNWRITTEN RULE WAS CLARIFIED TWICE IN ONE DAY WHILE STILL UNWRITTEN: an agent filed the `aw find` display-layer double read as `chore` (`91vav-nak67`) because the command returns entirely correct answers, the maintainer reclassified it to `bug` and gated it, and the agent then over-corrected into a rule covering ALL knowingly redundant work, which the maintainer narrowed again. Both the misfiling and the over-correction came from one cause: nothing in the repository stated the test, so each agent supplied its own.
- **Decision:** TWO RULINGS, both now written into the hand-maintained "Release gates (Blocks-Release)" section of `AGENTS.md` and pointed at from `.aw/records/backlog/README.md` where a filer chooses `- Work-Kind:`. (1) 2026-09-11: a backlog item, spec or plan whose `- Work-Kind:` is `bug` MUST carry `- Blocks-Release:` while it is LIVE (`open`, `blocked`, `graduated`), because we do not ship known bugs; the gate TRAVELS to whatever plan or spec the item graduates into, which the managed block's inheritance clause already obliges once the gate exists for it to inherit. This is a policy about WHICH artifacts carry the field, not a change to its meaning, so the BLOCKS-RELEASE versus BLOCKED-BY distinction is untouched and a merely `open` bug is still a blocker. `bug` is the only gating work-kind today, and making that set configurable per repository (defaulting to `bug` alone) is designed but not built, tracked as backlog `38qar-pav27`. (2) 2026-09-12: INEFFICIENCY IS A DEFECT WHEN A USER CAN PERCEIVE IT and is not one when they cannot, so `bug` reaches a correct-but-slow path a human waits on. The discriminator is user-perceptible impact, NOT redundancy: redundancy is evidence, so doubling a 2ms internal call stays a `chore` while a path with no redundancy at all can be a bug. The filer owes a MEASUREMENT of the end-to-end command a user runs, recorded on the item, so a reviewer can dispute the number rather than a vibe; an unmeasured hunch that something feels slow is not a bug. NO NUMERIC CUTOFF is set, deliberately: "noticeable" stays a judgement carrying its number. TWO LIMITS ARE STATED IN THE RULE ITSELF rather than discovered later: the gate keys on an AUTHOR'S CLASSIFICATION, so a defect misfiled as `chore` or `followup` escapes it and the rule is not a completeness claim; and it governs LIVE items only, since gating a bug already `done` would assert a history that did not happen.
- **Rejected:** LEAVING `bug` TO MEAN ONLY A WRONG ANSWER, which is the reading that produced `91vav-nak67`'s misfiling and which the maintainer explicitly declined by reclassifying it on 2026-09-12. THE OPPOSITE OVER-CORRECTION, a rule covering every knowingly redundant code path, declined in the same exchange because inefficiency users cannot notice is not a defect. A MILLISECOND THRESHOLD, not set, because a cutoff invites satisfying the number instead of measuring the user's experience; `91vav-nak67` qualifies on ~128ms of a ~530ms interactive command and at 3ms would correctly have stayed a `chore`. GATING `security` TOO, offered and declined in favour of per-repository configuration (`38qar-pav27`), because the maintainer has measured agent security classifications in THIS repository to be overstated while for most of their other projects every security finding genuinely must block, making it a project-dependent property that a shipped rule cannot encode. PUTTING THE RULE IN `agent_workflows/engine.py`, rejected because that text is INSTALLED INTO EVERY ADOPTER REPO and this is a repo-local policy; the target section is hand-maintained and sits below the `<!-- /aw:block -->` marker, so a direct edit is correct and survives every install. WRITING IT AS AN ABSOLUTE, avoided per the maintainer's standing instruction of 2026-09-10 ("We enforce these things until such a time as we receive evidence that the rules need relaxing or changing").
- **Status:** ACCEPTED. Ruling (1) by the human maintainer (Gabriele Fariello) 2026-09-11; ruling (2) by the same maintainer 2026-09-12 while reclassifying `91vav-nak67`. Recorded here because the whole point is that neither survived as conversation.
- **Applied:** plan `18qov-pac72` (Set `nobugship`, Order 01) wrote the rule into the existing hand-maintained `## Release gates (Blocks-Release)` section of `AGENTS.md` as a new "Every live bug gates the next release" subsection carrying both rulings, the perceptibility test with `91vav-nak67` as its worked example, and both limits; added a POINTER (not a copy) from `.aw/records/backlog/README.md` beside the `- Work-Kind:` definition; and added this entry. NO CODE CHANGED: the managed-block parity assertions `tests/test_shared_checkout_contract.py::NoDriftTests::test_repo_agents_block_equals_generated` and `::test_contract_is_not_duplicated_inside_and_outside_the_block` were RUN and pass unchanged, which is the correct result because the edit is outside the managed block, and driving `engine.merge_aw_block` over the edited file returns `refreshed` with the new rule text intact, proving it survives an install. DELIBERATELY NOT DONE HERE, each owned by a sibling plan: defaulting the gate at creation and preserving it through graduation (`46qeb-guw92`), enforcement in `aw check` plus backfilling the violations (`11cij-qiv81`), and the configurable work-kind set (`38qar-pav27`). Documentation alone is known to be insufficient, which is why the Set has three children: the measured evidence is that an agent told the rule directly still filed two ungated bugs the same day.

### D155. Four-case installer section consent (self-heal stale manifest hashes, preserve unrecorded user drift, warn on held-back sections)

- **Context:** `engine._apply_section_consent` decided a managed section's fate by comparing the on-disk body only to the manifest's recorded hash. Two defects followed (backlog `27foh-sus70`, IPD `52duw-vub69`). First, a freeze defect: when a tracked commit edited a managed section together with the generator to the exact same text, the recorded hash became stale; later installs saw disk != recorded, treated it as user drift, preserved the text, and never re-recorded the hash, freezing future generator updates forever (measured on `AGENTS.md#aw:pointer`). Second, a silent clobber defect: when no recorded hash existed (`manifest.recorded_hash(key) is None`), the drift check was skipped and unrecorded user hand-edits were silently overwritten. Third, preserving user drift produced no warning, so users had no feedback when a section was held back.
- **Decision:** Amend D104's consent clause ("on-disk body differing from OUR recorded hash -> preserved as user drift; else written") into four explicit, ordered cases evaluated per section when a manifest is present and the section exists on disk:
  1. `disk.body == sec.body` (normalized via `manifest.hash_content`): adopt the generator output, write/keep it, and re-record the hash in the manifest (self-healing stale records).
  2. `manifest.matches_recorded(key, disk.body)`: normal refresh, update to the desired generator body, and record the new hash.
  3. Recorded hash exists and matches neither: preserve on-disk user drift, leave the manifest record untouched, and emit a warning naming the key.
  4. No recorded hash exists (unowned section): preserve on-disk user content, write no record, and emit a warning naming the key.
  Warnings include the explicit delete-and-reinstall remedy (`"delete that section (from its <!-- aw:{slug} --> marker to the next marker) and re-run install"`), matching the shim drift warning posture. Warnings are surfaced to callers in `engine.update_agents_pointer` and `engine.ensure_untracked_gitignore` (before its early returns). Absent sections on disk write the desired section and record its hash; `manifest is None` writes desired (back-compat).
- **Applied:** `agent_workflows/engine.py` (`_apply_section_consent` rewritten to 4 branches with keyword `warnings`; `merge_aw_block` threads `warnings`; `update_agents_pointer` and `ensure_untracked_gitignore` colorize and print warnings); `tests/test_section_consent.py` (unit and install-level tests for all 4 cases, warnings, and regressions); `.aw/system/README.md`; `CHANGELOG.md`; `DECISIONS.md`. Reconciles `AGENTS.md#aw:pointer` manifest hash in this repository. Executed per IPD `52duw-vub69` (Set `sectfreeze`, Order 01, backlog `27foh-sus70`).

### D156. Executed plans: never rewrite the record, but a dated pointer line may be appended (narrows D69)

- **Context:** D69 (2026-07-12) put "Do NOT add commits to a plan already in `executed/`; close a post-execution gap with a new corrective IPD" into the standing execution contract, after a session in which agents falsified completions and one committed changes to an already-executed plan on a report-only request. The PURPOSE was to stop the record of finished work being quietly rewritten. The WORDING forbade every commit, including a harmless dated history line pointing at later work (for example "the gate this plan added is being replaced by `63faz-gir86`"). It was never tool-enforced: the executed-transition hook (`hooks/executed_transition_gate.py`) deliberately ALLOWS edits to a plan already in `executed/` (`gatejrnl 43paf-tox43`), because blocking them pushed people to `--no-verify`. Agents nonetheless read the prose as absolute (measured 2026-09-26: the rule was cited as a reason not to annotate `42fuj-suf84`).
- **Decision:** Narrow the rule to its purpose. Never change what an executed plan RECORDS (its steps, evidence, results, or status); close a post-execution gap with a new corrective IPD. An agent MAY append a dated `## Workflow history` line that points at later work, the same append-only treatment `DECISIONS.md` itself gets (GUIDING_PRINCIPLES P4).
- **Applied:** the managed pointer prose in `agent_workflows/engine.py` (so it ships on install), this repository's `AGENTS.md` (regenerated section verified byte-identical to the installer's prose), and the `CONTRIBUTING.md` summary. No test pins the wording; tests that cite the old sentence as history (`tests/test_status_set.py`, `check_engine` docstring) remain accurate as historical citations.

### D157. Ratify the aw attention no-match exit contract (fail-closed exit 2 on named-artifact assertions, exempt standing questions)

- **Context:** Executed plan `63pem-zir15` (2026-09-21) shipped fail-closed exit 2 behavior for unmatched selectors on `aw attention`. Backlog `86nam-tud48` carried OQ-01 and OQ-02 forward for ratification rather than design. Authoring and execution verified the shipped behavior on all nine surfaces (exit 2 for unmatched non-vocabulary selectors; diagnostic on stderr for human board, `--check`, and list modes; clean empty 0-byte stdout on `-id`, `--paths`, `--filenames`; exit 2 machine record on `--agent`, `--json`, `--format json`, and `--check --agent`). The investigation revealed that `docs/cli-output-contract.md` Section 11.1 contradicted this by mandating exit 0 for empty queries without distinguishing assertions from standing questions, and the derived vocabulary exemption mechanism had zero test coverage across its six sources.
- **Decision:** The fail-closed exit 2 contract is ratified by the approval and execution of plan `82qoq-zim38` (OQ-01 remains the maintainer route for any future relaxation). The discriminator is established between a standing question about repository state (a tree name, attention class, artifact status, priority, run state, or bare invocation) which is not refused, and an assertion that a named artifact exists (an id6, setid, or filename fragment) which exits 2 (`attention.EXIT_UNRESOLVED_SELECTOR`) with `outcome: "cannot-run"`. The bare invocation and vocabulary exemptions are ratified parts of the contract rather than concessions. Two alternatives were rejected: (1) folding into exit 1 drift code, rejected because `agent_schema` parity forbids `exit: 1` with `cannot-run`, would misreport a typo as repository damage, and would be indistinguishable from contract violations; (2) exit 0 with a message only (`aw find` convention), rejected because downstream scripts querying an artifact by id6 and receiving exit 0 with empty output conclude nothing is wrong or nothing to do. If a future relaxation is chosen, the relaxation route is straightforward: update `attention.EXIT_UNRESOLVED_SELECTOR` and the single `--check` refusal branch in `agent_workflows/attention.py`, and update the pins in `tests/test_attention.py`.
- **Applied:** `docs/cli-output-contract.md` (amended Section 11.1 with discriminator, drift separation, pipe safety, and symbol citations); `tests/test_attention.py` (pinned all nine surfaces, list-mode clean stdout, `--check` non-validity, schema compliance, mixed selectors, and derived vocabulary over all six contract sources); `DECISIONS.md` (this entry); `CHANGELOG.md` (one line). Executed per IPD `82qoq-zim38` (Set `attselratify`, Order 01, backlog `86nam-tud48`).

### D158. Retire the human no-project exit 3 into the uniform three-state exit classification (exit 2)

- **Context:** `aw attention` (`attcor` `83tuz-din21` E-12) and `aw ipd board` (`nogitmsg` `88jas-biy10` E-05, backlog `22han-goy27`) previously resolved an agent envelope crash when invoked outside an AW project by moving the machine surface (`--agent`, `--json`) to exit 2, leaving the human surface at exit 3 because neither plan had a mandate to change human behavior. Decision `03-88jas-biy10-D1` rejected widening `agent_schema` to admit 3, but left the human exit 3 in place, creating a cross-surface split where the same no-project condition returned exit 3 on human surfaces and exit 2 on machine surfaces. Backlog `79cen-yus24` noted this residual drift. Furthermore, `command_surface.COMMAND_INVENTORY` declared `next` with `exit_contract=(0, 1, 2)` and `ipd board` with `exit_contract=(0, 2)`, so the human exit 3 contradicted the package's own machine-readable contracts as well as the uniform three-state exit classification published in `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `README.md`.
- **Decision:** Move the human no-project surface of `aw next` (and aliases `att`, `todo`, `attention`) and `aw ipd board` (and bare `ipd`) from 3 to 2 (`artifact_types.EXIT_CANNOT_RUN`), so one condition answers with one code across all audience surfaces and conforms to the published three-state classification. This decision narrows decision `03-88jas-biy10-D1` rather than overturning it: `03-88jas-biy10-D1` rejected widening `agent_schema` to admit 3, and this decision moves further in the same direction by retiring 3 from the two verbs entirely.
  The rejected alternative was documenting exit 3 as an accepted fourth state across human surfaces. This alternative was rejected because it would require widening the machine-readable `exit_contract` declarations in `command_surface.py` to admit a code outside 0/1/2, would introduce a code into the published classification that `aw.agent/v1` can never emit (breaking exit parity), and would perpetuate an invariant where a command's exit code depends on audience rather than condition nature.
  This is a user-visible breaking change: any external wrapper testing for process exit code 3 to detect "no AW project" will stop matching. The in-tree blast radius was measured at zero outside a single unit test assertion. Callers requiring fine-grained cannot-run differentiation should inspect the structured `--agent` record's `summary` and `next` fields rather than keying on undocumented exit codes.
- **Applied:** `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/project_context.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_no_project_exit_is_cannot_run.py`, `DECISIONS.md` (this entry), and `CHANGELOG.md`. Executed per IPD `68nix-tir73` (Set `exit3three`, Order 01, backlog `79cen-yus24`).

### D159. Status transition citation rewrite: default-OFF opt-in with fail-closed in-flight guard

- **Context:** A record status transition relocates the record (e.g., from `open/` to `graduated/`, or `approved/` to `implementing/`) but rewrites no citations, leaving every pending plan declaring the record in its `- Scope-Paths:` pointing to a path that no longer exists. Plan `86qoc-red37` addressed the symptom by re-tiering `check.scope-path-target-stale` findings to `info`. The question is whether and how status transitions in the shared setters (`status_set.apply_status_change`, `backlog.run_set`, `specs.run_set`) should rewrite citing `Scope-Paths` across pending plans when an artifact is relocated.
- **Decision:** Provide a shared, path-keyed citation rewrite helper in `artifact_refs` and a fail-closed in-flight receipt guard, wired into every relocating setter path (`status_set.apply_status_change`, `backlog.run_set`, `specs.run_set`) behind an explicit `--rewrite-citations` opt-in flag that DEFAULTS OFF. When enabled, the setter rewrites citing `- Scope-Paths:` lines only in pending plans, skips in-flight plans that have a begin receipt file present (reporting the skip on stdout and via `Change(applied=False)` in machine modes), and skips plans that already declare the destination path.
  Three options were considered:
  1. *Keep grading the symptom only:* Rejected because stale `Scope-Paths` targets continue accumulating across pending plans indefinitely, leaving broken paths in active plans until authors manually fix them.
  2. *Automatic / default-ON citation rewriting in setters:* Rejected due to the measured hazard in F-04. A citation rewrite is a removal plus an addition in the citing plan's declared scope. When driven on real pending plan `51qun-vot58`, simulating a move from `open/` to `graduated/` yielded: `added=('.aw/records/backlog/graduated/...',)` `removed=('.aw/records/backlog/open/...',)` `non_scope_identical=True` `eligible=True` and `widening_is_acceptable=False`. `finalize_precheck` refuses on removals, stranding any in-flight lane whose scope was rewritten mid-execution. Furthermore, F-07 proves a blind rewriter would corrupt deliberate forward declarations: pending plan `22noz-pas97` deliberately declares `specs/approved/`, `specs/implementing/`, and `specs/implemented/` paths for one spec; a blind rewrite collapses `approved/` into a duplicate `implementing/` entry, destroying the pre-state declaration.
  3. *Teach and mandate the status-agnostic glob spelling (`.aw/records/<type>/**/<name>`):* Rejected because while F-03 confirms the glob matches across status moves, glob patterns are not literal files and thus are not widening-eligible (`scope_entry_is_literal_file` returns False), and mandating globs imposes a repository-wide convention change on all authors.
  *Trade-off:* The default-OFF opt-in posture guarantees zero risk of stranding concurrent lanes or corrupting forward declarations under existing commands, while providing the verified mechanism and visible skip-and-report reporting so the maintainer can decide on flipping the default (OQ-01) on concrete operational evidence.
- **Applied:** `agent_workflows/artifact_refs.py` (`plan_scope_path_reference_rewrites`, `classify_citing_plans_for_rewrite`, `apply_scope_path_reference_rewrites`, `rewrite_scope_path_citations`, `post_relocation_citation_rewrite`); `agent_workflows/status_set.py`, `agent_workflows/backlog.py`, `agent_workflows/specs.py`, `agent_workflows/cli.py` (`--rewrite-citations` registration and post-relocation wiring); `tests/test_artifact_refs_rewrite.py`; `tests/test_status_set.py`; `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `10wac-hap97` (Set `scoperewrite`, Order 01, backlog `92jiq-kew30`).

### D160. An uncorroborated verifier turn is observational and never refuses integration

- **Context:** Executed plan `68cim-yop26` (2026-10-02) shipped verifier test evidence corroboration (`verifier_corroboration.py`), comparing claimed test commands against observed session log tool calls and returning a three-state verdict (`corroborated`, `uncorroborated`, `indeterminate`), recorded by `runner_shared.execute_item_core` on both attempt and item, rendered in `execution-report.md`, and surfaced in `aw runs`. `68cim-yop26` deliberately left open whether an `uncorroborated` turn should ever refuse, downgrade, or block integration (OQ-01, carried by backlog `81vep-pon78`). Backlog `81vep-pon78` proposed to revisit with an observed false-negative rate over real runs. However, that rate is unobtainable by construction in any lane worktree because `.aw/records/runs/` is gitignored and absent from lanes (as measured by `57jef-wud42` V-06: real corpus size 0).
- **Decision:** An `uncorroborated` verifier turn is strictly observational and MUST NOT refuse, downgrade, or alter any item disposition, verification status, or integration decision. This entry formally answers `68cim-yop26` OQ-01 with a definitive NO.
  The alternative (refusing, downgrading, or altering integration on an `uncorroborated` turn) is rejected on three independent grounds:
  1. *P15 forbids gates justified by suspected dishonesty:* GUIDING_PRINCIPLES P15 ("Guard against honest mistakes, never against a malicious agent") forbids any mechanism justified by "in case the agent lies", citing the maintainer's 2026-09-08 and 2026-09-20 rulings that rejected a deceptive-failure gate because a gate cannot detect deception and a genuinely malicious agent would rewrite the gate (which applies verbatim to `verifier_corroboration.py` because an agent has write access to the file).
  2. *Spec 76hik-sih74 Section 5.1 directional constraint:* Spec `76hik-sih74` Section 5.1's HONEST LIMIT paragraph permits only comparisons that make an outcome MORE permissive and explicitly forbids using an observation to disbelieve an agent. A corroboration refusal is the forbidden sign.
  3. *Known false positives in the extraction predicate:* The command extraction predicate is unsafe to strand a lane on. Specifically, the Antigravity `step_type == "subagent"` delegation shape is unobserved by the reader, causing genuine test delegations to resolve to `uncorroborated` (tracked as bug `18fir-tin10`). Stranding lanes on this predicate would convert a known parser gap into lost work.
  Future consumers may read the corroboration fields and may make an outcome MORE permissive based on them, but must not refuse or downgrade on them. A reader who believes a refusal is warranted opens a new decision rather than wiring one here.
- **Applied:** `agent_workflows/verifier_corroboration.py` (added contract docstring block), `tests/test_verifier_corroboration.py` (added behavioral integration signal test pinned across all three verdict values under self-finalize), `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (amended Section 5.1 and recorded tool note), `DECISIONS.md` (this entry), and `CHANGELOG.md`. Executed per IPD `11faz-tos29` (Set `runverdict`, Order 11, backlog `81vep-pon78`).

### D161. No backlog status transition requires an authority attestation

- **Context:** Sibling plan `35fev-jow40` established the legality half of backlog status transitions (`BACKLOG_TRANSITIONS` in `attention_contract.py`), answering "is this edge legal". It deferred the authority half ("may THIS actor perform it", analogous to `attention_contract.TRANSITION_AUTHORITY` for specs) to plan `35jet-siv91` (backlog `86yiq-pom74`). The question was whether any backlog transition warrants a `by_human` attestation requirement or an authority table.
- **Decision:** No backlog status transition requires an authority attestation or a `by_human` speed bump. Backlog transitions remain unencumbered by an authority table.
  The decision rests on four measured findings:
  1. Automation performs three of the five backlog target statuses: `->graduated` (verified plan handoff in `runner_shared._execute_plan_turn`), `->open` (containment rollback in `runner_shared._execute_plan_turn`), and `->done` (automated close in `runner_shared.close_backlog_item`, reached from both hosts via `process_backlog_close` in `oc_runipd.py` and `agy_runipd.py`, and `perform_coordinator_backlog_close`). A `by_human` requirement on any of these three targets would refuse the runner's own prescribed automation path, and a flag passed mechanically by automation attests nothing.
  2. The remaining two target statuses are out of the candidate set: `->blocked` is reached by creation (minted directly into `blocked/` with `item.status = "blocked"` by `set_records.promote_question_to_backlog`), not by transition; and `->parked` is reached by no automation and carries minimal stakes (an uncommitted maybe hidden from the active attention board).
  3. The one high-stakes target (`->done`) is already policed by a stronger, fail-closed mechanism: `check_engine.evaluate_blocking_close` evaluates release-gated items and requires HANDOFF (all same-gate From-Backlog carriers executed), SATISFIED (a resolvable in-tree evidence citation), or DE-GATED. This predicate backs the setters, `aw check`, and pre-commit hooks from a single definition. An authority table entry would merely duplicate this check while lacking its carrier-graph resolution.
  4. The residual risk on terminal reopen (`done -> open` or `done -> graduated`) is ungated and, per finding F-11, not attributed to a mover by the history line (the parenthetical records tool labels `aw backlog` or `aw set`, not actor identity). This residual risk is accepted and mitigated by the dated history entry with its required message, plus git commit authorship.
  Two limits bound this ruling:
  - This is a ruling on authority and attestation, NOT on legality (which `BACKLOG_TRANSITIONS` governs).
  - This ruling is keyed on today's measured automation surface (three of five targets machine-performed). If a future architectural change makes a target human-only, the question reopens.
- **Rejected:**
  - Constructing a `BACKLOG_TRANSITION_AUTHORITY` table: rejected because automation performs the majority of reachable targets and copying `TRANSITION_AUTHORITY` would import dead configuration (`who`, `requires_gate`, `human_token`).
  - Activating the already-declared `--allow-terminal-reopen` flag for backlog items: rejected because activating it would break four shipped regression tests across two test modules (`test_route_d_done_to_open_status_spelling` and `test_route_d_done_to_open_positional_spelling` in `tests/test_backlog_gate_follows_status.py`, and `test_fence_required_transitions_status_spelling` and `test_fence_required_transitions_positional_spelling` in `tests/test_backlog_transition_gate.py`), while offering little protection against unauthenticated moves.
- **Status:** APPROVED. Cites the maintainer's approval of plan 35jet-siv91 recorded on 2026-10-07 via aw ipd set (`- Approval: 2026-10-07, recorded via aw ipd set: status set to approved`). Per the 96neb-muh63 precedent (F-10), approving the artifact is the attestation of this ruling.
- **Applied:** `DECISIONS.md` (this entry); `.aw/records/backlog/README.md` (pointer and policy statement); `tests/test_backlog_transition_authority.py` (outcome-based regression fence). Executed per IPD `35jet-siv91` (Set `backlogtrans`, Order 02, backlog `86yiq-pom74`).

### D162. Command exit_contract enumerates normal return codes and excludes signal-derived codes

- **Context:** `command_surface.CommandDeclaration.exit_contract` declares a tuple of integers for each command leaf, but nowhere stated whether it populates every reachable integer the process can terminate with (including interruption and signals) or only codes the command's own return path produces. The question was deferred to this item by pending plan `22gog-zav72` OQ-03 (carrier `78rat-vib67`). Four measurements decided the question:
  1. The census: across all 164 command declarations in `command_surface.get_all_declarations()`, zero declare 130 or 143.
  2. The universal floor: `cli.main`'s `except KeyboardInterrupt:` arm returns 130 and every declared leaf reaches `cli.main` via `pyproject.toml` `[project.scripts]`. Both in-process dispatch and real subprocess SIGINT across multiple verbs (`doctor`, `check`, `next`) confirm 130 is universal.
  3. The SIGTERM asymmetry: SIGTERM leaves ordinary verbs `WIFSIGNALED` (`Popen.returncode == -15`). The 143 an operator observes is the shell's `128 + 15` rendering of an unhandled signal, not a process exit code. 143 becomes a returned code only when explicitly converted, as `render_stream.install_exit_signal_handler` does for driver verbs.
  4. The `pwatch` counter-example: `aw pwatch` catches both SIGINT and SIGTERM and `stop_cleanly` returns 0, refuting any uniform signal code across the surface.
- **Decision:** `CommandDeclaration.exit_contract` enumerates only exit codes that the command's own normal return path produces, and deliberately excludes signal-derived codes (defined by cause: SIGINT, SIGTERM, `KeyboardInterrupt`, or `EOFError` at a prompt). Unusual signal behavior is documented at the verb itself, never by widening `exit_contract`. Plan `22gog-zav72` OQ-03 is formally answered and closed by this ruling.
  The rejected alternative (enumerating every reachable integer, including 130 and 143) is rejected on three measured grounds:
  1. Universal 130 floor noise: adding 130 would append the identical code to all 164 declarations, carrying zero discriminative value. In addition, the interrupt path emits no `aw.agent/v1` record, so Section 4's exit-parity rule has nothing to pair 130 with.
  2. 143 is not a process return code: ordinary verbs die of SIGTERM without returning a code (`WIFSIGNALED`), so claiming 143 as a process exit contract is factually false.
  3. Signal codes vary across commands: `pwatch` returns 0 on signals, proving signal-derived codes cannot be unified into a single declaration without false claims.
- **Applied:** `agent_workflows/command_surface.py` (`CommandDeclaration.exit_contract` contract comment); `docs/cli-output-contract.md` (Section 3 paragraph boundary); `tests/test_exit_contract_conformance.py` (`test_universal_130_floor_and_signal_code_exclusion`); `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `11pov-pin65` (Set `78rat-vib67`, Order 01, backlog `78rat-vib67`).

### D163. Rename/regroup citation rewriting skips and reports in-flight plans

- **Context:** `aw rename` and `aw group` (and the `aw plans mv`/`set-assign` and `aw research mv`/`set-assign` spellings) rewrite every citation of a renamed artifact across `artifact_core.REFERENCE_SCAN_ROOTS`, which includes `.aw/records/plans`. None of the three rewrite backends (`artifact_rename`, `plans_refs`, `research_refs`) consulted a begin receipt. A plan with a receipt has its `Scope-Paths` and E/V action blocks frozen (`ipd_lifecycle.frozen_region_digest`), and a rename is a removal plus an addition, so the additive-widening accept does not rescue it: `finalize_precheck` refuses as stale and the lane strands. Plan `18nit-muh29` F-01 reproduced this on all three backends (every frozen entry rewritten, rc 0, while a receipt was present).
- **Decision:** Citation rewriting by rename/regroup SKIPS any citing plan file that holds a live begin receipt, and REPORTS each skip as a `--- SKIPPED citation rewrite in <path>: ... ---` note through the backend's existing warnings channel (printed, and `MutationResult.notes` in machine output). The whole file is skipped, not only its `Scope-Paths` line, because the frozen region also covers E/V action blocks and the rename rewriter edits citations anywhere in the file (F-02). Liveness is decided by the existing `artifact_refs.classify_citing_plans_for_rewrite` predicate (D159), not redefined; a plan with no `- Id:` cannot hold a receipt and so keeps being rewritten.
  Two alternatives were rejected:
  1. *Refuse the whole rename:* rejected because an unrelated maintainer action would fail on account of someone else's execution, a larger blast radius than one stale citation.
  2. *Rewrite and re-freeze the receipt:* rejected because it requires the rename verb to re-sign another plan's frozen contract, an authority D159 records no setter has.
  *Trade-off:* a skipped plan keeps a stale citation until its own author fixes it after finalize; the skip note names the file and the existing dangling-citation and `check.scope-path-target-stale` checks surface it. This matches D159's skip-and-report posture, so every citation rewriter in the repository shares one mental model. Renaming the in-flight plan's OWN file is a separate, unguarded hazard (plan `18nit-muh29` F-07), carried by its own backlog item.
- **Applied:** `agent_workflows/artifact_refs.py` (`filter_in_flight_plan_edits`); `agent_workflows/artifact_rename.py` (`run_rename_generic`, `run_group_generic`), `agent_workflows/plans_refs.py` (`apply_renames`), `agent_workflows/research_refs.py` (`_apply_renames`); `tests/test_rename_receipt_guard.py`; `.aw/records/specs/implemented/20260808-planadopters-01-94sey-nek58-artifact-organization-plans-adopter.spec.md` (Section 4.5); `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `18nit-muh29` (Set `scoperewrite`, Order 02, backlog `78var-rom49`).

### D164. Antigravity tool-name resolution uses canonical precedence (tool_info.name first) with fail-open delegation

- **Context:** Five in-tree readers answered "which key names this Antigravity tool call?" in four different ways: `agy_runipd.render_agy_event` and `runner_stop.event_label` read `tool_info.name` first, then `tool_name`; `agy_view.format_record` read `tool_name` first, then `tool_info.name`; `verifier_corroboration.tool_call_from_event` read `tool_name` only; and `agy_run._progress_messages` read `tool_info.name` only. On a step with `tool_name="run_command"` and `tool_info.name="browser_subagent"` with a pytest command, corroboration computed `uncorroborated` (accusing the verifier of not running claimed tests) and the dashboard counted a shell command, while the live renderer and stop ledger named it `browser_subagent`. In addition, an info-only step was invisible to analytics, resolving to `indeterminate missing-command-text`.
- **Decision:** Introduce one shared primitive `verifier_corroboration.agy_tool_name(step_update)` with canonical precedence: `tool_info.name` first (when `tool_info` is a Mapping and `name` is a non-blank string), falling back to `tool_name` (when a non-blank string), else empty string. Route all five readers onto this primitive. In `tool_call_from_event`, make delegation fail open: set `delegation=True` when the resolved name or either raw candidate is in `SUBAGENT_TOOLS`, honoring the principle that ambiguous or unobservable steps resolve to `indeterminate`, never to `uncorroborated`. Bump `run_dashboard.DASHBOARD_SCHEMA_VERSION` to 4 so stale cached counts are invalidated.
  Rejected alternative:
  1. *`tool_name` first:* would invert the live operator stream and interrupt ledger instead of bringing the analytics readers into line with canonical stream documentation, existing tests, and executed capability probes.
- **Applied:** `agent_workflows/verifier_corroboration.py` (`agy_tool_name`, `tool_call_from_event`); `agent_workflows/run_dashboard.py` (`DASHBOARD_SCHEMA_VERSION = 4`); `agent_workflows/agy_runipd.py` (`render_agy_event`); `agent_workflows/agy_view.py` (`format_record`); `agent_workflows/runner_stop.py` (`event_label`); `agent_workflows/agy_run.py` (`_progress_messages`); `tests/test_agy_tool_name_precedence.py`; `tests/test_verifier_corroboration.py`; `tests/test_run_dashboard.py`; `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `87hop-bur10` (Set `runverdict`, Order 12, backlog `75cum-sar55`).

### D165. Require an executed plan when a backlog close cites a plan as SATISFIED evidence

- **Context:** The SATISFIED arm of `check_engine.evaluate_blocking_close` accepted any citation that `check_engine.resolve_evidence_artifact` resolved, and that resolver checked only that the path was safe, inside the repository, existed, and sat under a records tree. It did not check the cited plan's disposition directory, allowing a release-blocking backlog item to be closed `done` by citing a pending, draft, not-executed, or superseded plan, while the HANDOFF arm required all From-Backlog carriers to be executed or implemented.
- **Decision:** In the backlog close predicate's SATISFIED arm only, refuse a citation resolving to a plan unless the plan is in an `executed` disposition directory relative to the repository root (supporting sharded archives `executed/YYYYMM/` and legacy `.agents/plans/executed/`).
  1. *Location in predicate, not resolver:* The executed-plan rule lives in `evaluate_blocking_close`'s SATISFIED arm rather than in the shared resolver `resolve_evidence_artifact`, because tightening the shared resolver would turn executed plan `97wuv-qoh60`'s `Carrier-Evidence:` row (citing pending plan `24bug-tuy54`, which exists) into a new error on an immutable record that may not be edited (F-05); that question is carried by `81zek-duf11`.
  2. *Standing plans:* A `reusable/` plan is NOT accepted, because a standing plan is a reusable recipe that runs repeatedly and does not prove that work for a particular backlog item shipped (OQ-01).
  3. *Cited specs:* A cited spec is unchanged here and remains part of `81zek-duf11`.
  Two alternatives were rejected:
  1. *Forbidding plan citations outright:* Rejected because it would remove the legitimate "closed by this executed plan" route protected by backlog item `94ruw-vaz84`.
  2. *Reading the plan's `- Status:` field:* Rejected because a plan stays in `pending/` through `draft`, `to-review`, `reviewed`, and `approved`, and only the disposition directory reflects execution (`runner_shared.plan_bucket` docstring, `_carrier_is_executed`).
- **Applied:** `agent_workflows/check_engine.py` (`_evidence_plan_unshipped`, `resolve_evidence_artifact`, `evaluate_blocking_close`); `tests/test_backlog_close_evidence_plan_disposition.py`; `AGENTS.md`; `.aw/records/backlog/README.md`; `CHANGELOG.md`; `DECISIONS.md` (this entry). Executed per IPD `71huh-key51` (Set `evidpend`, Order 01, backlog `94ruw-vaz84`, follow-up `81zek-duf11`).

### D166. Count an Antigravity FAILED step as a terminal errored observation equal to ERROR

- **Context:** Three Antigravity `step_update` readers answered "is `state == 'FAILED'` a finished step?" differently: `agy_runipd.render_agy_event` accepted `("DONE", "ERROR", "FAILED")` for both `tool` and `subagent` steps and mapped `"FAILED": "error"` in `_AGY_STATE_TO_STATUS`, whereas `verifier_corroboration.tool_call_from_event` gated on `state != "DONE" and state != "ERROR"` and `run_dashboard._agy_line` gated on `state not in ("DONE", "ERROR")`. For a `run_command` step with `CommandLine="python3 -m pytest"`, `DONE` yielded `ToolCall(..., error=False)`, corroboration `corroborated corroborated`, and dashboard `tool_calls=1, tool_errors=0, commands={'test': 1}`; `ERROR` yielded `ToolCall(..., error=True)`, corroboration `uncorroborated uncorroborated`, and dashboard `tool_calls=1, tool_errors=1, commands={'test': 1}`; and `FAILED` yielded `tool_call_from_event -> None`, `extract_session_commands -> commands=[], missing_command_count=0`, corroboration `indeterminate missing-command-text`, and dashboard `tool_calls=0, tool_errors=0, commands={}`, while the live renderer printed `'❯ bash:  python3 -m pytest'` for all three. In addition, `run_dashboard._agy_line` dropped `FAILED` `agent_response` and `error_message` steps (counting `steps=0, input=0.0` and `error_messages=0` vs `ERROR`'s `steps=1, input=5.0` and `error_messages=1`).
- **Decision:** Treat an Antigravity `FAILED` step as a terminal errored observation equal to `ERROR`, defined once in `verifier_corroboration` via `AGY_TERMINAL_STATES: tuple[str, ...] = ("DONE", "ERROR", "FAILED")` and `AGY_ERROR_STATES: tuple[str, ...] = ("ERROR", "FAILED")` (both exported in `__all__`). Route `verifier_corroboration.tool_call_from_event`, `run_dashboard._agy_line`, and both `tool` and `subagent` gates in `agy_runipd.render_agy_event` onto these shared constants, and bump `run_dashboard.DASHBOARD_SCHEMA_VERSION` from 4 to 5 so cached dashboard entries written before `FAILED` steps were counted are invalidated.
  Rejected alternative:
  1. *Treat `FAILED` as a non-event and drop it from `render_agy_event` to match analytics:* rejected because `render_agy_event` has always accepted `FAILED` alongside `ERROR`, `_AGY_STATE_TO_STATUS` maps `FAILED` to `"error"`, `runner_stop.is_agy_safe_checkpoint` names `FAILED` a terminal non-success state, and the step carries the same `tool_info.parameters` as an `ERROR` step; hiding a failed tool call from the live operator stream would conceal real failed execution from a human watching a run.
- **Applied:** `agent_workflows/verifier_corroboration.py` (`AGY_TERMINAL_STATES`, `AGY_ERROR_STATES`, `tool_call_from_event`); `agent_workflows/run_dashboard.py` (`_agy_line`, `DASHBOARD_SCHEMA_VERSION = 5`); `agent_workflows/agy_runipd.py` (`render_agy_event`); `tests/test_verifier_corroboration.py`; `tests/test_run_dashboard.py`; `tests/test_agy_failed_state_parity.py`; `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `64vuq-vid36` (Set `runverdict`, Order 13, backlog `68jer-hej23`).

### D167. Count an Antigravity subagent step as a delegation across analytics readers

- **Context:** The shared Antigravity session reader `verifier_corroboration.tool_call_from_event` returned `None` for every `step_update` whose `step_type` was not `"tool"`, ignoring `step_type == "subagent"` steps that `agy_runipd.render_agy_event` already rendered as child delegations. In a session log holding one non-test `run_command` (`ls -la`) and one `step_type: "subagent"`, `state: "DONE"` step, `extract_session_commands` reported `delegation_count=0`, resolving `corroborate_verifier_turn` against claimed test commands to `uncorroborated` (reason: `uncorroborated`) instead of `indeterminate` (reason: `delegation-present`), and `run_dashboard.session_stats` dropped the step entirely (`tool_calls=1`, `tools={'run_command': 1}`, `categories={'shell': 1}`). This produced a false accusation against verifiers that legitimately delegated test runs to subagents.
- **Decision:** Recognize an Antigravity `step_type == "subagent"` step in `tool_call_from_event` as a delegation `ToolCall` (`tool="subagent"`, `host="agy"`, `delegation=True`, `seconds=duration_seconds`, `error=(state in AGY_ERROR_STATES)`) using the same `AGY_TERMINAL_STATES` constant as the `"tool"` arm. Route the shape into `run_dashboard._agy_line` via the same primitive and bump `DASHBOARD_SCHEMA_VERSION` from 5 to 6 so unchanged logs containing subagent steps are invalidated. Return exactly one record per step. Note that D160 reason (3)'s cited example (the `step_type == "subagent"` gap tracked as `18fir-tin10`) is now detected while D160's observational ruling stands unchanged (other measured false positives remain, e.g. `75cum-sar55`).
  Rejected alternative:
  1. *Counting one delegation per entry in `subagent_info.subagents`:* rejected because the verdict predicate needs only `delegation_count > 0` to fail open, `tool_call_from_event` returns exactly one record per event by contract, and the dashboard counts tool calls, where one subagent step update is one invocation regardless of how many child workers it spins up.
- **Applied:** `agent_workflows/verifier_corroboration.py` (`tool_call_from_event`); `agent_workflows/run_dashboard.py` (`_agy_line`, `DASHBOARD_SCHEMA_VERSION = 6`); `tests/test_verifier_corroboration.py`; `tests/test_run_dashboard.py`; `tests/fixtures/verifier_corroboration/agy_session_subagent_step.jsonl`; `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `39sis-yad33` (Set `runverdict`, Order 13, backlog `18fir-tin10`).

### D168. Host runner modules justify deliberate re-exports by binding form, not by __all__ or noqa

- **Context:** Backlog `29zam-dik85`: `agent_workflows/oc_runipd.py` declares an `__all__` and `agent_workflows/agy_runipd.py` declares none, so `agy_runipd`'s deliberate re-exports could previously only be kept alive by `# noqa: F401` plus prose, which decayed over time (backlog `51fif-tog19`, executed plan `38suy-hoj73` OQ-02). In addition, `tools/ipdrunner/runagy.py` copies `vars(agy_runipd)` wholesale while `tools/ipdrunner/runipd.py` assigns explicit names, and `agent_workflows/runner_shared.py` also has no `__all__`.
- **Decision:**
  1. *Rule for deliberate re-exports:* in `agy_runipd`, `runner_shared`, and any module without an `__all__`, a deliberate re-export is written as `import X as X` (the same-name idiom) or as a module-level assignment, and never kept alive by `# noqa: F401`. Both forms are recognized by ruff as intentional exports without suppression directives.
  2. *Status of oc_runipd.__all__:* `oc_runipd`'s existing partial `__all__` is left as is (it already exists and its consumers rely on it), and is not a template for new modules.
  3. *Shim decision:* both shims (`tools/ipdrunner/runagy.py` and `tools/ipdrunner/runipd.py`) remain as they are. `runagy.py`'s `vars()` loop is what makes private names such as `_read_id`, `_read_set`, and `_read_order` reachable to `tests/test_ipdrunner_runagy_shim.py` (relocated from `tools/ipdrunner/test_runagy.py`), and narrowing either shim could break unmeasured operator code; the asymmetry is accepted and documented.
  Rejected alternative:
  1. *Adding `__all__` to `agy_runipd`:* rejected because a complete list would enumerate about 324 non-dunder names and a partial one would shrink `from agent_workflows.agy_runipd import *` (285 names) to that list and understate the public surface, which the module's own `Heartbeat` comment already rejects.
- **Applied:** `agent_workflows/agy_runipd.py` (`_read_id` module-level assignment, removal of `assert_child_tool_identity` noqa); `agent_workflows/oc_runipd.py` (comment sync); `tests/test_runner_shared.py` (`RunagyShimReadIdReExportTests`); `DECISIONS.md` (this entry). Executed per IPD `96suh-god93` (backlog `29zam-dik85`), resolving `38suy-hoj73` OQ-02.

### D169. aw pwatch returns 143 on SIGTERM while keeping exit 0 on SIGINT

- **Context:** Backlog item `60kig-sez74`: `aw pwatch` previously reported exit `0` when terminated by either SIGINT or SIGTERM via a shared `stop_cleanly` handler that raised `SystemExit(0)`. A survey across the codebase confirmed that no in-repository caller or supervisor relies on `pwatch` returning `0` after receiving SIGTERM, while external supervisors (such as process managers or CI wrappers) cannot distinguish a clean shutdown from an external termination when both exit `0`. In addition, `pwatch.main` did not restore signal handlers, leaking its handlers into in-process callers like `aw runners --tree`.
- **Decision:** Make `aw pwatch` return `143` on SIGTERM while preserving exit `0` on SIGINT (Ctrl-C) and on clean `--once` completion. Restore previous signal handlers upon exit in all cases. D162 measurement 4 is refined: `aw pwatch` now returns `0` on SIGINT and `143` on SIGTERM; D162's decision (that `exit_contract` enumerates only normal return codes and excludes signal-derived codes) remains unchanged and `pwatch` retains `exit_contract = (0, 1, 2)`.
  The rejected alternatives are rejected on the following grounds:
  1. *Keeping exit 0 on SIGTERM:* rejected because it was the only place across the surface where a termination signal was reported as success, preventing external supervisors from distinguishing clean completion from forced termination.
  2. *Dying WIFSIGNALED via SIG_DFL and re-sending SIGTERM:* rejected because `pwatch.main` is a library entry point invoked in-process by `runners_monitor.main` and `cli._dispatch`, so killing the host process would abruptly terminate embedding callers expecting a return code.
- **Applied:** `agent_workflows/pwatch.py` (`EXIT_SIGTERM = 143`, handler save and restore); `tests/test_pwatch_signal_exit.py` (behavioral tests); `agent_workflows/command_surface.py` (comment refinement); `tests/test_exit_contract_conformance.py` (docstring refinement); `tools/README.md` (exit status docs); `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `36had-bow81` (Set `60kig-sez74`, Order 1, backlog `60kig-sez74`).

### D170. Status-agnostic record Scope-Paths entries: optional recommended guidance, no mandate, no check advisory

- **Context:** Backlog item `85kup-cat66` carried the zero-code alternative to citation rewriting that both `86qoc-red37` and `10wac-hap97` (D159) recorded and declined to mandate: declaring a `.aw/records/` artifact in `- Scope-Paths:` status-agnostically as `.aw/records/<type>/**/<exact-filename>`, so a routine status transition between disposition directories cannot stale the citation. Authoring re-measured that the syntax works end-to-end today without code changes, but evaluated the question of authoring policy: should the status-agnostic glob spelling be mandated, taught as optional guidance, or left unpromoted while relying solely on `86qoc-red37`'s `info` tier and `10wac-hap97`'s opt-in `--rewrite-citations`?
- **Decision:** Teach the status-agnostic glob spelling as OPTIONAL, RECOMMENDED authoring guidance for `.aw/records/` entries in `- Scope-Paths:`, with its measured trade-offs stated plainly. Do NOT make the form required or lint-enforced, and do NOT add a `check` advisory nudging literal entries toward the glob. The spelling composes with D159 rather than replacing it: authors who use the glob prevent stale entries at the source, while authors who use literal entries remain fully supported and may utilize `10wac-hap97`'s citation rewriter or update paths manually upon notification.
  Three options were evaluated:
  1. *Mandate the glob spelling:* Rejected because mandating globs imposes a repository-wide convention change on all authors, and measurements reveal real trade-offs: `check.scope-path-target-stale` and the runner's dispatch-time stale-target refusal are blind to glob entries, so a mistyped glob is neither reported nor refused before dispatch (surfacing only at finalize as declared-but-unmodified). Imposing that blind spot universally would weaken existing safeguards on literal entries.
  2. *Teach as optional, recommended guidance:* Chosen because it eliminates stale citations at authoring time with zero code churn and zero migration overhead, while leaving authors free to use tight literal paths when preferred.
  3. *Do nothing (rely on info tier and opt-in rewriter):* Rejected because stale `Scope-Paths` targets would continue accumulating across pending plans authored by developers unaware of the glob spelling, leaving unnecessary churn.
  *Trade-offs:* Two specific trade-offs were measured:
  - *Widening asymmetry:* A plan declaring the glob at authoring is frozen in the begin receipt and suffers no loss at finalize; however, an entry ADDED in glob form mid-execution is ineligible for additive widening (`widening_is_acceptable` is False), preserving the anti-neutering rule against expanding fences to arbitrary directories or globs during execution.
  - *Stale check and dispatch blind spot:* Because stale-path checks evaluate only literal paths, a mistyped glob matching no artifact returns clean (`[]`) rather than `vanished`, bypassing both `aw check` and the runner's dispatch-time refusal (falling back to finalize's declared-but-unmodified reconciliation, which runners auto-acknowledge).
- **Applied:** `DECISIONS.md` (this entry); `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Section 4.5); `.aw/records/plans/README.md` and `.aw/system/workflows/templates/plans-README.md` (`## Declaring records in Scope-Paths`); `tests/test_scope_paths_status_agnostic.py`; `CHANGELOG.md`. Executed per IPD `74nop-jop96` (Set `scoperewrite`, Order 03, backlog `85kup-cat66`).

### D171. Require executed plans in Carrier-Evidence and implemented specs in evidence citations

- **Context:** Backlog item `81zek-duf11` (follow-up to `D165`, IPD `71huh-key51`, backlog `94ruw-vaz84`): `D165` required cited plans in `check_engine.evaluate_blocking_close` (`- Close-Evidence:`) to reside in an `executed` disposition directory, but left `check_engine.evaluate_carrier_obligation` (`- Carrier-Evidence:`) accepting pending, draft, or unexecuted plans, and left both predicates accepting non-implemented specs. This allowed unexecuted work or non-implemented specs to satisfy carrier obligations or close release-blocking items.
- **Decision:** Parity across evidence citations in `evaluate_blocking_close` and `evaluate_carrier_obligation`:
  1. *- Carrier-Evidence shares executed plan rule:* In `check_engine.evaluate_carrier_obligation`, `- Carrier-Evidence:` shares `_evidence_plan_unshipped` with `evaluate_blocking_close`. A non-executed plan in `pending/` belongs on the `HANDOFF` route (`- Carrier: <id6>`, tracked via `find_obligations_carried_by`, `check.ipd-carrier-ungated`, and `runner_shared.perform_carrier_verification`), while `not-executed/`, `superseded/`, and `reusable/` plans do not discharge an obligation.
  2. *Both predicates refuse non-implemented specs:* Both `evaluate_blocking_close` (`- Close-Evidence:`) and `evaluate_carrier_obligation` (`- Carrier-Evidence:`) refuse a cited spec unless `_evidence_spec_unshipped` is `False` (`- Status: implemented`, and in `implemented/` when under a status subdirectory). This aligns the `SATISFIED` arm with `_carrier_is_executed` and prevents an unimplemented spec from serving as a backdoor carrier where specs are excluded from `_CARRIER_TARGET_TYPES` per the 2026-09-10 maintainer ruling (`77fuj-dij49` OQ-01/OQ-05).
  3. *Carrier fall-through:* An unshipped `Carrier-Evidence:` citation on a row that also names `- Carrier:` falls through to the `HANDOFF` arm instead of being refused (F-08), because such a row represents a live handoff with a premature evidence pointer, not a false claim of finished work.
  4. *Location in predicates, not shared resolver:* The checks live in the predicates (`evaluate_blocking_close` and `evaluate_carrier_obligation`) rather than mutating `resolve_evidence_artifact`, so callers retain artifact existence information and emit specific diagnostic reasons and actionable remedies (`fixes`).
  5. *Grandfathering and scope:* No new cutover or per-plan exemption table is needed. `check_durable_carrier` sweeps only `pending/` plans and `ipd_lint._merge_durable_carrier` runs only at `pre-transition`, so terminal plans in `executed/` are grandfathered by scope. Furthermore, the motivating `97wuv-qoh60 -> 91jax-pad38` citation already points at a moved path in `executed/`, and the live corpus census shows zero new findings under the updated gates.
  6. *Backlog citations in Carrier-Evidence:* `backlog/` citations in `Carrier-Evidence:` are deliberately left unchanged because `81zek-duf11` scoped the decision to plans and specs.
- **Applied:** `agent_workflows/check_engine.py` (`_evidence_spec_unshipped`, `evaluate_blocking_close`, `evaluate_carrier_obligation`); `agent_workflows/ipd_schema.py` (`CARRIER_EVIDENCE_FIELD`); `tests/test_backlog_close_evidence_plan_disposition.py`; `tests/test_check_engine.py` (`CarrierEvidencePlanAndSpecDisposition`); `AGENTS.md`; `.aw/records/backlog/README.md`; `CHANGELOG.md`; `DECISIONS.md` (this entry). Executed per IPD `21cow-zar75` (Set `evidpend`, Order 02, backlog `81zek-duf11`, extending `71huh-key51`, `94ruw-vaz84`, and `D165`).

### D172. aw runners table dashboard returns 143 on SIGTERM while keeping exit 0 on SIGINT

- **Context:** Backlog item `29xiq-yak85` (surfaced during sibling plan `36had-bow81`, backlog `60kig-sez74`): `aw runners` (the default table dashboard in `runners_monitor.run_table_dashboard`) previously reported exit `0` when terminated by either SIGINT or SIGTERM via a shared `stop_cleanly` handler that raised `SystemExit(0)`. A survey across the codebase confirmed that no in-repository caller or supervisor relies on `aw runners` or `runners_monitor.run_table_dashboard` returning `0` after receiving SIGTERM, while external supervisors cannot distinguish a clean shutdown from an external termination when both exit `0`. Furthermore, `runners_monitor.run_table_dashboard` leaked its `stop_cleanly` signal handlers into in-process callers (such as `cli._dispatch`, `pwatch.main` with `--runners --table`, and tests).
- **Decision:** Make `runners_monitor.run_table_dashboard` return `143` on SIGTERM while preserving exit `0` on SIGINT (Ctrl-C) and on clean `--once`, `--json`, and `--agent` completions. Restore previous signal handlers upon exit in all cases. Sibling plan `36had-bow81` previously updated `pwatch.main` to return `143` on SIGTERM but left `--runners --table` as an exception; with this change, `aw runners` (both the default table dashboard and `--tree`) and `aw pwatch` (including `--runners --table`) uniformly return `0` on SIGINT and `143` on SIGTERM while restoring caller signal handlers. Under D162, `command_surface.CommandDeclaration.exit_contract` excludes signal-derived exit codes and `runners` keeps `exit_contract = (0, 1, 2)`.
  The rejected alternatives are rejected on the following grounds:
  1. *Keeping exit 0 on SIGTERM:* rejected because it leaves an inconsistency between `aw runners --tree` (which returned 143 via `pwatch.main`) and bare `aw runners` (which returned 0), and within `aw pwatch` where `--runners --table` returned 0 while other modes returned 143. External supervisors cannot distinguish clean completion from termination.
  2. *Dying WIFSIGNALED via SIG_DFL and re-sending SIGTERM:* rejected because `runners_monitor.run_table_dashboard` and `runners_monitor.main` are library entry points invoked in-process by `cli._dispatch`, `pwatch.main` (`--runners --table`), and tests, so killing the host process would abruptly terminate embedding callers expecting a return code.
- **Applied:** `agent_workflows/runners_monitor.py` (`EXIT_SIGTERM = 143`, handler save and restore); `tests/test_runners_monitor.py` (subprocess and in-process behavioral tests); `tools/README.md` (exit status docs and compatibility shim); `DECISIONS.md` (this entry); `CHANGELOG.md`. Executed per IPD `98xoz-seq17` (Set `29xiq-yak85`, Order 1, backlog `29xiq-yak85`).

### D173. Refuse renaming or regrouping an in-flight plan holding a begin receipt

- **Context:** Plan `18nit-muh29` (decision D163) guarded `aw rename` and `aw group` from rewriting citations inside citing plans that hold a live begin receipt (`.aw/state/ipd-lifecycle/<id6>.receipt.json`), but left renaming or regrouping the in-flight plan itself unguarded (`18nit-muh29` F-07, backlog `74yek-kez75`). In the default isolated-worktree runner geometry (`aw oc run` / `aw agy run`), renaming or regrouping an in-flight plan on `main` while its lane executes allows `aw ipd finalize` in the lane to move the old filename to `executed/` and delete the shared receipt, causing `oc_runipd.integrate_lane_branch` to fail closed with `fail-merge` (`CONFLICT (file location)` / `CONFLICT (rename/rename)`) and stranding the lane (F-02). A metadata-only `aw group plans <id6> --set <newset> --apply` (without `--rename`) rewrites `- Set:` while leaving the filename unchanged, causing `name-metadata-mismatch` at finalize or post-merge index check (F-03). In same-checkout executions, an uncommitted self-rename duplicates the plan across `pending/` and `executed/` (F-04), while a committed self-rename writes `.aw/records/history.jsonl` which `finalize` refuses as an undeclared out-of-scope path (F-05).
- **Decision:** Renaming or regrouping an in-flight plan's own file or Set/Order metadata (`aw rename plans`, `aw group plans`, and `plans_refs.apply_renames`) is REFUSED fail-closed with `EXIT_CANNOT_RUN` (exit 2, rule `in-flight-plan`), checked once in a pre-write loop at the top of `plans_refs.apply_renames` via helper `_in_flight_target_error`. Liveness is decided solely by reusing `artifact_refs.classify_citing_plans_for_rewrite` (D159). The refusal applies to both preview and `--apply`, `--rename` and metadata-only `--no-rename`, and single-target and batch operations.
  The posture differs from D163's skip-and-report for citation rewrites because for citation rewrites the operator's primary action is renaming an unrelated artifact (skipping one citing plan leaves only a stale citation string), whereas here the operator's primary target IS the in-flight plan; allowing the rename or regroup causes the four measured execution failures (F-02 through F-05), while skipping the target would falsely claim success (exit 0) and in a multi-target `aw group plans` batch would drop members or disrupt sequential `--order` numbering (violating batch atomicity from `29rez-mac77`).
  Two alternatives were rejected:
  1. *Skip and report (exit 0):* rejected because returning success when the primary target was neither renamed nor regrouped misleads the operator and callers, and violates batch ordering.
  2. *Add `--force` flag:* rejected because forcing a rename or regroup while a lane executes directly causes merge conflicts and lane stranding; when a receipt is orphaned from a dead session, removing the stale receipt or finalizing is the explicit recovery path.
  *Trade-off:* An operator cannot rename or regroup a plan mid-execution; they must wait for the plan to finalize or remove any stale receipt.
- **Applied:** `agent_workflows/plans_refs.py` (`_in_flight_target_error`, `apply_renames`); `tests/test_rename_receipt_guard.py`; `DECISIONS.md` (this entry); `.aw/records/specs/implemented/20260808-planadopters-01-94sey-nek58-artifact-organization-plans-adopter.spec.md` (Section 4.5); `CHANGELOG.md`. Executed per IPD `73hak-cos63` (Set `74yek-kez75`, Order 1, backlog `74yek-kez75`).

### D174. Plain-language communication default, /askme supported alias, and workflow procedure separation

- **Context:** `/askme` was previously generated and documented exclusively as an artifact-scanning command whose argument-hint expected an artifact path, id6, or set id. In ordinary interactive use, a maintainer requesting "/askme that question again" or invoking `/askme <question>` had no defined behavior. Furthermore, the workflow body in `.aw/system/workflows/askme/askme.md` mingled active composition rules with dated incident history and internal jargon, and the plain-language requirement lived only in `/askme` and `GUIDING_PRINCIPLES.md` P12 instead of being an always-installed default that every agent turn receives.
- **Decision:**
  1. *Retain `/askme` as a supported alias:* While other individual workflow shims carry a deprecation notice recommending `/aw <cmd>`, `/askme` is retained as a supported command alias; `engine.shim_body` emits a single-line `<!-- Supported alias: ... -->` comment rather than the deprecation notice.
  2. *Procedure-only workflow:* Separate active instructions from historical rationale. `.aw/system/workflows/askme/askme.md` becomes a procedure-only runbook recognizing four request scopes (rewrite the previous question, ask a supplied question, examine specified records, use current conversation). Historical incidents and rationale are moved to sibling `rationale.md`. The workflow retains key safety invariants: the blocking-question tiebreak ("when genuinely unsure whether a blocking question is yours, ask"), reporting self-resolved decisions with hard-to-reverse ones flagged, the requirement that a gate or question must not assert the verdict it precedes, and shared-checkout authorship confirmation.
  3. *Shared plain-language default:* Extend `reporting_contract.py` (`REPORTING_SECTION_TITLE = "## Communication and concise reporting"`) with a shared `COMMUNICATION` requirement (clear, concise, plain, precise, accurate, straightforward, jargon-free; applies across all authored documents including internal plans, specs, and prompts) and a `DECISIONS` exception to the routine reporting word cap (decision questions and explanations are not limited by the word cap). Align `engine.agents_pointer_prose()`, `docs/reporting-contract.md`, and `GUIDING_PRINCIPLES.md` P12/P13.
- **Applied:** `.aw/system/workflows/askme/askme.md`; `.aw/system/workflows/askme/rationale.md`; `.aw/system/workflows/askme/README.md`; `.aw/system/workflows/index.md`; `.opencode/commands/askme.md`; `.claude/commands/askme.md`; `agent_workflows/engine.py`; `agent_workflows/reporting_contract.py`; `agent_workflows/migration_inventory.py`; `docs/reporting-contract.md`; `GUIDING_PRINCIPLES.md`; `AGENTS.md`; `README.md`; `DECISIONS.md` (this entry); `CHANGELOG.md`; `tests/test_askme_command_delivery.py`; `.aw/records/specs/approved/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md`. Executed per IPD `97yew-pic96` (Set `askmeplain`, Order 1, research `39gob-yit27`).

### D175. Guard AGENTS.md section records against staleness from joint generator edits

- **Context:** In plan `52duw-vub69` (backlog `27foh-sus70`), installer managed section consent was updated so that on-disk sections matching desired generator content self-heal their manifest hashes on the next install. Plan `52duw-vub69` declined an automated test asserting this repository's own `AGENTS.md` section records match the generator on the premise that the installer would self-heal them. However, in this repository `aw install .` is measured unsafe to run due to full file synchronization and raw self-commit side effects (`52duw-vub69` F-6, `97yew-pic96` E-07). Instead, changes to pointer or reporting prose land as joint commits editing generator code and `AGENTS.md` by script without re-recording hashes in `.aw/system/managed-sections.json`. Consequently, the hashes froze at stale values (`0fbbebcf` for pointer, `2ab6fbfb` for reporting), turning subsequent generator updates into manual modification warnings (consent case 3) and silently failing to land (backlog `84fat-heb62`).
- **Decision:**
  1. *Repo-local reconciliation tool:* Introduce `tools/regen_agents_block.py` (`python3 -m tools.regen_agents_block`, supporting `--check` and `--dir`). It rewrites only the `<!-- aw:block -->` region of `AGENTS.md` to match `engine.agents_managed_sections("aw")`, refuses on malformed markers, drift, or decline tombstones, and re-records section hashes in `.aw/system/managed-sections.json` through `engine.merge_aw_block` (consent case 1). It does not touch `GEMINI.md` or unrelated manifest entries.
  2. *Live guard test in core test tier:* Add `tests/test_agents_section_records.py` with a live behavioral guard that loads the live manifest and `AGENTS.md`, perturbs desired sections in memory, and asserts that `merge_aw_block` adopts each section without manual modification warnings. The test fails in routine CI/lane gates whenever generator or `AGENTS.md` edits leave recorded hashes stale, naming the one-line reconciliation command.
- **Applied:** `tools/regen_agents_block.py`; `tests/test_agents_section_records.py`; `.aw/system/managed-sections.json`; `CONTRIBUTING.md`; `tools/README.md`; `DECISIONS.md` (this entry). Executed per IPD `54piq-quv20` (Set `84fat-heb62`, Order 1, backlog `84fat-heb62`).

### D176. Attended plans open an interactive agent session (interim, until runner turns can ask questions)

- **Context:** A plan marked `- Attended: required` asks the maintainer live questions, so a HEADLESS runner turn cannot execute it. Both runners therefore froze it `not-run` at queue build and named `aw work begin <id6>` as the remedy, and `aw work begin` only validated the plan and allocated a worktree. Running such a plan took four manual steps (begin, cd into the worktree, start an agent, tell it to execute the plan), and an attended plan selected together with a dependent of it refused the whole run before anything started. Measured 2026-10-17 on `43qag-vaz74`: four runs across both hosts recorded `attended-session-required` with zero attempts. The maintainer classified this as a major bug (backlog `70xod-wod58`, gates 2.0.0).
- **Decision:**
  1. *`aw work begin <id6>` opens the session.* At a terminal it opens an interactive agent session in the plan's worktree, already told to execute the plan and that the maintainer is present to answer (`/askme`). The host is `--host`, else the runner profiles' default runner, else the first of opencode, claude, agy on PATH. `--no-session`, or no terminal, prints the exact command instead.
  2. *The runners pause the queue for it.* When `aw oc run` / `aw agy run` is at a terminal and not `--unattended`, an attended execute stays queued (marked `attended`), so dependents are not refused. At its turn the runner opens the same interactive session in the item's own lane worktree, waits for it to exit, and then scores, verifies, finalizes and integrates it through the unchanged post-turn path, exactly as a headless turn. Then the queue continues.
  3. *Unattended still holds it.* With no terminal, or `--unattended`/`--full-auto`, the plan is held `not-run` for zero tokens as before. The check runs again at dispatch, so a run started at a terminal and resumed unattended holds it then. A `--retry-incomplete` resume that re-queues a held item re-marks it, so it is never dispatched headless.
  4. *Interactive forms used:* `opencode <dir> --prompt <text>`, `claude <prompt>`, `agy --prompt-interactive <text>`, with the run's model (and Antigravity's effort) passed through. The child inherits the terminal; the parent ignores SIGINT while waiting.
- **This is an interim route, and later design must treat it as one.** Plan Set `qchan` (`26sek-zah36`, spec `21bis-mex58`) is building a channel through which a HEADLESS runner turn can ask the maintainer a question and receive the answer while the run continues (from a second terminal or a chat app). When that lands, an attended plan should be able to run as an ordinary runner turn that routes its questions through that channel, the queue need not pause, and this interactive hand-off becomes the fallback for hosts or setups without the channel rather than the only path. Changes to either mechanism should keep the two consistent: `Attended: required` means "needs answers from a person while it runs", not "must run interactively".
- **Rejected alternatives:** (1) *Keep the hold and improve the message:* still four manual steps, which is the reported bug. (2) *Dispatch attended plans headless:* measured to burn a turn and file a stub (`43qag-vaz74` -> `15kuv-piw69`). (3) *Wait for `qchan`:* leaves the bug live for the release it gates.
- **Applied:** `agent_workflows/attended_session.py`; `agent_workflows/work_cmd.py`; `agent_workflows/cli.py` (`aw work begin --no-session --host --host-bin`); `agent_workflows/runner_shared.py` (`hold_attended_plan(interactive=)`, `hold_attended_if_unattended`, `remark_attended_on_requeue`, `run_attended_turn`); `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` (spawn seam and dispatch check); `tests/test_attended_session.py`; spec `ipd-structure-and-linting` section 4.4; `DECISIONS.md` (this entry); `CHANGELOG.md`. Backlog `70xod-wod58`.
- **Addendum (2026-12-09, backlog `61yor-giy46`, Set `fixisolrunner`):** Ordinary `attended: required` plans stay isolated in their own lane worktrees by default under D176, keeping the main checkout clean for concurrent runner validations and preserving the interim `qchan` meaning of `attended: required` ("needs answers from a person while it runs", not "must run in the main checkout"). Plans that genuinely must operate directly in the main checkout opt in explicitly with `main_checkout: required` (paired with `attended: required`), which disables worktree isolation in `aw agy run`, `aw oc run` (via `agent_workflows/runner_shared.py`), and `aw work begin` subject to fail-closed clean-tracked-base (enforced even under `--no-self-finalize`), `hardened` execution-profile, and active-peer-driver guards. Plans that stay isolated but require specific gitignored main-checkout files declare `local_inputs` (concrete repo-relative file paths), which are staged atomically as read-only (`0444`) copies with a SHA-256 manifest (`.aw/state/local-inputs-staged.json`) into the lane worktree before prompt build and launch, failing closed if any declared file is missing or invalid.

### D177. Attributed artifact filenames put ACE and model BEFORE the type: `[.<ace>][.<model>].<type>.md`

- **Context:** The maintainer is normalizing filenames across every artifact type and needs a filename form that records which agent coding environment (ACE: the host tool, e.g. `opencode`, `agy`, `codex`, `claude`) and which model produced an artifact, for multi-agent spec and research workflows (Set `specflow`, spec `60tad-deg11`). The `specflow` generation and refinement prompts (`65sec-cuc50`, `58qag-feq88`, `48qan-jeb24`, `24nid-mem63`, `59pac-yiq48`, `89deg-nec40`) proposed `<slug>.<type>.<ace>.<model>-<variant>.md` (type first); the maintainer asked for the impact of type-first versus type-last against the conventions and tools enforced today. Measured on `main` 2026-10-24:
  1. 66 call sites in `agent_workflows/` identify an artifact by a literal `".<type>.md"` name ending (ipd 23, spec 18, release 10, backlog 6, review 4, walkthrough 3, prompt 2), and 13 discover files with `*.<type>.md` searches. Every one of them keeps matching a type-last name and stops matching a type-first name.
  2. Research already ships the type-last order: `research_contract` grammar `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<model>].<kind>.md`, used by 80 of 171 research files (e.g. `...plain-language-reporting.opus55high.research-report.md`). Type-first would reverse an established convention or require two grammars.
  3. No other tree uses extra dotted facets today (plans 1697, backlog 1112, reviews 1257, specs 44, walkthroughs 27, releases 2: zero each); the only prompts with them are the 6 `specflow` prompts committed in `bacb94f2d`, which already fail `check.name-nonconformant`.
  4. Model tokens are dot-free by rule (`research_contract._MODEL_SYNTAX_RE = [a-z0-9-]+`), so `gemini-3.8-flash-high` is malformed; dots inside a token also break every parser that splits a name on `.` (`research_contract.parse_name` refuses it with "too many dotted segments"). A `<model>-<variant>` hyphen join cannot be split back, because model names already contain hyphens (`gpt-6.1-sol-medium`). The research vocabulary (`agent_workflows/data/research-models.toml`) already solved this with ONE dot-free token for model plus reasoning effort (`opus55high`, `gemini38flashhigh`, `gpt61solmedium`) plus a normalization table.
  5. The canonical `artifact_naming._CLUSTERED_RE` (closed type enum) rejects BOTH orders today; the permissive rename grammar accepts both. So either order needs a grammar change; only type-first also needs every suffix call site changed.
- **Decision:**
  1. *Grammar:* `YYYYMMDD-<setid>-NN-<id6>-<slug>[.<ace>][.<model>].<type>.md`. The type is ALWAYS the last facet before `.md`. Zero middle segments = unattributed; one = `<model>` (exactly today's research form, so the 80 research files stay valid unchanged); two = `<ace>.<model>`. Parsing is positional from the right: last facet is the type, the one before it (if any) is the model, the one before that (if any) is the ACE.
  2. *Tokens:* every facet is `[a-z0-9-]+`, never containing a dot. `<model>` is a model-plus-effort token from the existing open model vocabulary (`research-models.toml`, extended as needed; a new model is a new token, not a spelling variant). `<ace>` is a token from a small closed list (initially `opencode`, `agy`, `codex`, `claude`). A multi-contributor synthesis uses the existing `reconciliation` model token and no ACE.
  3. *Exact identity lives in metadata:* the full provider-qualified model id, variant/effort setting, ACE version, and session id go in the artifact's metadata, never in the filename. The filename is a readable, parseable index key, not the provenance record.
  4. *Scope:* this fixes the FORM. Extending `artifact_naming` (an optional `[.<ace>][.<model>]` group before the closed type), its checks, and the owner verbs (`aw rename`, `aw index`, `aw find`, the `new` verbs) to emit and accept it is implementation work for a plan; until then the type-last names are flagged by `check.name-nonconformant` outside research.
- **Worked equivalents:** the 6 `specflow` prompts become `20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md`, `...-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md`, `...-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md`, and likewise for the refinement prompts `24nid-mem63`, `59pac-yiq48`, `89deg-nec40` (note also the setid `specflow`, not `aw-specflow`, matching spec `60tad-deg11`).
- **Rejected alternatives:** (1) *Type-first* (`.<type>.<ace>.<model>.md`): breaks all 66 suffix call sites and 13 searches, reverses the research convention used by 80 files, and gains nothing a reader needs, since grouping by type is already done by directory. (2) *Metadata only, no filename facets:* parses today with no change, but two candidates for the same slug from different agents then differ only by id6, so a human cannot tell them apart in a listing, which is the reason attribution is wanted. (3) *Dotted or hyphen-joined `<model>-<variant>`:* not round-trippable (dots split facets; hyphens already occur inside model names).
- **Applied:** `DECISIONS.md` (this entry); naming sections of the six `specflow` prompts updated to state this as decided. Grammar and tool support is pending a plan.

### D178. Public slash-command syntax is `/aw-<verb>` only; remove the unreleased `/aw` dispatcher
- **Date:** 2026-12-08
- **Status:** Accepted (reverses the unreleased `/aw <verb>` dispatcher decision in `33tar-jot15` and closes the external syntax gate on backlog `50gov-zib19`)
- **Context:** Research reconciliation `33tar-jot15` (2026-08-13) adopted a single `/aw <verb> [args...]` dispatcher to keep the slash menu to one entry. Commit `19f11bc48` (2026-08-19) implemented `/aw` on `main`, but neither `v1.2.0-recreated` nor `v1.3.0-rc.1` shipped it. On 2026-11-07 the maintainer ruled out `/aw <verb>` as unwieldy and filed backlog item `50gov-zib19` to choose among `/aw-<verb>`, bare `/<verb>`, or both, plus the fate of the `/aw` dispatcher, before `1.3.0`.
- **Verified evidence (2026-12-08):**
  1. `.opencode/commands/` and `.claude/commands/` each install 26 commands: `aw.md` plus 25 bare `/<verb>` commands (`plan-review-long` was retired). Twenty-three bare commands carry deprecation comments pointing to `/aw <verb>`, and two (`/askme` and `/plain`) are exempt (`agent_workflows/engine.py::shim_body`). `.agents/skills/` installs 64 skill packages (`aw`, the 25 verbs, 31 `assess-*` catalog rows, and 7 `advise-*` persona rows). Zero `/aw-<verb>` commands exist today.
  2. All surveyed hosts (OpenCode, Claude Code, Antigravity, Cursor, VS Code Copilot, Windsurf, Gemini CLI, and Kiro) allow hyphens in command names. Eleven of the 25 existing verbs already contain hyphens, and the longest prefixed name (`aw-release-review-plan`, 22 characters) stays well below the 64-character Agent Skills limit.
  3. Bare `/release-notes` collides directly with Claude Code's built-in `/release-notes` command. Generic bare verbs (`/spec`, `/research`, `/verify`, `/migrate`, `/benchmark`, `/scaffold`, `/handoff`) also overlap with third-party workflow kits. Zero of the 25 `/aw-<verb>` names collide with any surveyed host built-in or third-party command.
  4. Every surveyed host filters its slash menu by prefix, so typing `/aw-` groups all 25 AW workflows together, whereas bare `/<verb>` scatters them alphabetically across the menu.
  5. The `/aw` dispatcher currently generates `.opencode/commands/aw.md`, `.claude/commands/aw.md` (`agent_workflows/engine.py::aw_dispatcher_shim`), and `.agents/skills/aw/SKILL.md` (`agent_workflows/host_adapters.py::build_aw_router_skill_package`), with 22 `/aw <verb>` references across workflows, docs, `README.md`, `AGENTS.md`, and `agent_workflows/`.
- **Decision (via `/askme` with maintainer on 2026-12-08):**
  1. *Public syntax:* Use prefixed `/aw-<verb>` only for all 25 workflows (for example, `/aw-plan-review`, `/aw-release-notes`, `/aw-askme`). Replace all 25 bare `/<verb>` commands with `/aw-<verb>` and remove all deprecation comments. No reason was given.
  2. *`/aw` dispatcher:* Remove the unreleased `/aw` dispatcher completely. Stop generating `.opencode/commands/aw.md`, `.claude/commands/aw.md`, and `.agents/skills/aw/`, prune them on upgrade of pre-1.3.0 checkouts, and remove `/aw <verb>` references from docs and tests. No reason was given.
- **Rejected alternatives:** (1) *`/aw-<verb>` canonical plus bare `/askme` and `/plain` aliases:* keeps two extra menu entries and creates a two-command exception to the uniform `/aw-` naming rule. (2) *Both `/aw-<verb>` and bare `/<verb>` for all 25 workflows:* doubles slash-menu size to 50 entries and retains the Claude Code `/release-notes` collision. (3) *Bare `/<verb>` only:* retains the Claude Code `/release-notes` collision, exposes generic verbs to third-party clashes, and scatters AW commands across the slash menu. (4) *Keep `/aw` as an undocumented compatibility entry:* leaves an extra `/aw` entry in every host slash menu and carries maintenance cost for an unreleased syntax.
- **Applied:** `DECISIONS.md` (this entry), backlog `50gov-zib19` (unblocked to `open` with both `/askme` resolutions recorded and gated on release `2.0.0`, `60zop-sep21`), and research reconciliation `33tar-jot15` (outcome updated to `rejected` with workflow note pointing to D178). Installer, shim, skill, doc, and test implementation is pending a plan graduating `50gov-zib19`.

### D179. Set-shared baselines use a gitignored lane-shared home under control_state_dir
- **Date:** 2026-12-10
- **Status:** Accepted (backlog `19doz-tev11`, Set `planfambls`, plans `65raf-qok76` and `97kaw-naw76`)
- **Context:** Multi-plan Sets routinely capture comparison baselines in an early plan and compare against them in later plans. During Set `metastore`, plan `87gaf-tes26` wrote its comparison baselines under gitignored `.aw/state/65fan-nod14/`. Because each isolated execute turn runs in its own git worktree without copying arbitrary `.aw/state/` directories, later family plans (`51pen-dov24`, `60cix-dum52`, and `65fan-nod14`) could not read those baselines and had to rebuild them. Storing cross-plan baselines in git-tracked files would avoid lane absence, but baseline dumps are ephemeral machine-local artifacts that can carry local paths or quoted artifact identifiers.
- **Decision:** Provide a gitignored, Set-scoped baseline store backed by `agent_workflows/ipd_lifecycle.py::control_state_dir(repo, "set-baselines", set_id)` and exposed inside isolated lanes at `.aw/state/set-baselines/<set_id>/` (spec `50wuq-buw14` R5.8):
  1. *Two-phase pre-launch staging:* Before prompt build and launch in `runner_shared.execute_item_core` and in `work_cmd.run_work_begin` (except when `main_checkout: required` disables lane isolation), `lane_containment.stage_set_baselines` validates `set_id`, manifest and store paths, symlink independence, and git-tracked collisions with zero writes on error. It then atomically copies regular files as link-independent (`R5.2`) read-only (`0444`) copies into `.aw/state/set-baselines/<set_id>/` and writes `.aw/state/set-baselines-staged.json` with SHA-256 digests. On lane retry, worker-modified pre-staged files retain their prior manifest digest and worker-created files stay untouched and omitted from the staged manifest. Invalid entries fail closed before worker spawn (`set-baselines-stage-failed` in runners, exit `2` in `aw work begin`) and tear down freshly created empty lanes.
  2. *Prompt purity (`R1.1`, `R1.3`):* Isolated turns with a valid `set_id` receive a pure-ASCII `## Shared Set baselines` section naming only lane-relative paths; non-isolated turns stay byte-identical.
  3. *Write-once integration promotion:* Across all three isolated-lane execute integration paths (`execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`), `lane_containment.promote_set_baselines` runs only after clean integration to `main`. Under a per-Set advisory lock (`control_state_dir(repo, "locks", f"set-baselines-{valid_set_id}.lock")`), it promotes newly created regular files write-once (`0644`) to the shared store, skips unchanged pre-staged files, treats identical SHA-256 destinations as idempotent, records modified or differing files in `conflicts` without overwriting existing baselines, rejects symlinks, non-regular files, `.git` segments, escapes, and git-tracked paths as `invalid`, and writes `.aw/state/set-baselines-promoted.json`. Failed or unintegrated lanes never promote.
  4. *Teardown and retention accounting (`R5.5`):* `driver_written_lane_paths` accounts only for digest-verified staged and promoted files strictly under `.aw/state/set-baselines/<valid_set_id>/` plus the two manifests. `inventory_lane` classifies unaccounted paths at `.aw/state/set-baselines` or under `.aw/state/set-baselines/`, as well as unaccounted manifest or conflict keys, as `unknown_untracked` so unpromoted, modified, invalid, or conflicting baselines preserve the lane on disk while clean staged and promoted lanes tear down normally.
- **Rejected alternative:** *Committing ephemeral baseline dumps to git history:* rejected because (a) `DECISIONS.md` D92 forbids committing machine-local or identity-bearing state into permanent git history (the same leak-containment rule enforced by `.aw/.gitignore` on `/state/`), (b) tracking raw baseline dumps under `.aw/records/` risks colliding with the record sweep on quoted artifact IDs (`.aw/.gitignore` `/inbox/*` rationale), (c) committing large regenerated snapshots bloats git history permanently, and (d) explicit copy staging and manifest accounting preserve `50wuq-buw14` R5.1, R5.2, R5.5, and R5.8 containment without weakening lane isolation.
- **Applied:** `agent_workflows/lane_containment.py` (`stage_set_baselines`, `promote_set_baselines`, `set_baselines_shared_dir`, `set_baselines_lane_rel`, `validate_set_baseline_id`, manifest readers, `driver_written_lane_paths`, and `inventory_lane`); `agent_workflows/runner_shared.py` (`SET_BASELINES_STAGE_FAILED_CODE`, `build_prompt`, `execute_item_core`, `retry_deferred_integrations`, `reintegrate_lane`); `agent_workflows/work_cmd.py` (`run_work_begin`); `tests/test_set_baselines.py` (implemented by `65raf-qok76`); `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` (`R5.8`); `DECISIONS.md` (this entry); `.aw/records/plans/README.md` (documented by `97kaw-naw76`).
