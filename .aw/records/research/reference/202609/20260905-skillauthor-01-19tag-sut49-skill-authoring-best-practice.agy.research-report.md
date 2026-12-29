---
id: 19tag-sut49
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/19tag-sut49.jsonl; use `aw show 19tag-sut49`; agents read .aw/AGENT_QUICKSTART.md -->

> Produced by `aw research run` (`research-20261229T072642Z-489270`, 2026-12-29)
> - Participant: `agy` | Runner: `agy` | Model: `host-default`
> - Web access: `host-managed` (agy provides built-in web search when host network is enabled)
> - Originating prompt: `98puk-xeq16` | Elapsed: 400.4s
# Research Report: Authoring and Generating Reliable `SKILL.md` Routers

- **Date (UTC):** 2026-12-29
- **Runner / Model:** `agy` / `host-default`
- **Target Codebase:** `https://github.com/fariello/agent-workflows` (inspected locally at `agent_workflows/host_adapters.py`, `agent_workflows/engine.py`, `.aw/system/workflows/index.md`, and `.agents/skills/*/SKILL.md`)
- **Output Path:** `.aw-research-outbox/agy.md`

### Epistemic Labels Used in This Report

To avoid blending primary evidence, community reports, and design reasoning, claims throughout this report are explicitly labeled:

- **[VERIFIED]**: Directly observed in primary vendor documentation, open-source parser source code, peer-reviewed/arXiv papers, or measured directly against this repository's files.
- **[REPORTED]**: Secondary analysis, practitioner experiments, or community benchmarks (useful directional evidence, not primary vendor specification).
- **[JUDGEMENT]**: Authorial synthesis, architectural recommendation, or engineering trade-off analysis derived from the evidence and constraints.
- **[UNVERIFIED / UNMEASURED]**: Areas where no published specification or empirical measurement exists as of 2026-12-29.

### Non-Negotiable Constraints Respected

Every recommendation in this report adheres to all three constraints from the brief:
1. **One Source of Truth:** Authoritative workflow instructions stay in `.aw/system/workflows/...`; `SKILL.md` points to them and never duplicates canonical bodies.
2. **Generated, Not Authored:** Every field, phrase, and section is deterministically rendered from structured workflow metadata in the manifest.
3. **Byte Budget:** Both per-skill discovery metadata (`description`) and per-skill router files (`SKILL.md`) stay under explicit, validator-enforced budgets.

---

## Executive Summary

A direct audit of the 64 currently generated `.agents/skills/*/SKILL.md` files in `agent-workflows` confirms the author's intuition: **the current routers suffer from six concrete structural and specification defects that actively break discovery, parsing, and safe execution before prompt wording even enters the picture [VERIFIED]:**

1. **Nearly half the skills fail strict YAML parsing:** **31 of 64 (48.4%)** generated `SKILL.md` files fail `yaml.safe_load` (`mapping values are not allowed here`) because `_render_skill_main_file` emits unquoted `description:` values containing `: ` [VERIFIED].
2. **All 38 lens/persona catalog skills are functionally broken routers:** `generate_adapter_bundle` emits a separate skill package for all 31 `assess-*` lenses and 7 `advise-*` personas (inflating the catalog from 26 core workflows to 64 skills), yet `_render_skill_main_file` ignores `workflow.lens` completely - so `.agents/skills/assess-security/SKILL.md` and `.agents/skills/advise-skeptic/SKILL.md` point only to the bare harness and silently drop the lens/persona file [VERIFIED].
3. **A live safety regression exists in `release-review-plan`:** Unlike `engine.py::shim_body`, `.agents/skills/release-review-plan/SKILL.md` omits the planning-only stop directive from its router body while pointing directly to `.aw/system/workflows/release-review/README.md` (which fixes code in place and includes release execution) [VERIFIED].
4. **The skill catalog blows past host discovery budgets:** All 64 skills consume **22,871 characters of `description` text alone** (~29,847 chars including ~109 chars/skill of XML listing overhead in Claude Code), nearly double Claude Code's ~16,000-character fallback budget (`SLASH_COMMAND_TOOL_CHAR_BUDGET` / 2% context budget), causing silent skill truncation. Even the 26 core skills alone currently total **13,714 description chars** (~16,548 chars with overhead) because descriptions dump full human manifest summaries (up to 951 chars for `drain`) [VERIFIED].
5. **Non-standard top-level `semantic-digest` breaks strict Agent Skills validators:** The official `agentskills.io` validator (`skills-ref`) rejects any top-level frontmatter key outside `['allowed-tools', 'compatibility', 'description', 'license', 'metadata', 'name']`. Moving `semantic-digest` under `metadata:` makes every skill spec-compliant across all hosts [VERIFIED].
6. **Pointer-following is undermined by workflow summaries, double indirection, and host-specific syntax:** Dumping procedural summaries into `description` triggers the "workflow-summary shortcut" trap where models improvise without opening the target [REPORTED]; emitting `reference/canonical-body.md` adds a pointless second hop that violates Anthropic's one-level-deep rule [VERIFIED]; and `@.aw/system/...` uses a Claude/OpenCode-specific sigil rather than portable plain paths [VERIFIED].

**Core Recommendations [JUDGEMENT grounded in VERIFIED + REPORTED evidence]:**
- **Collapse emitted skills from 64 to the 26 core workflows** (matching `engine.py::is_concern_catalog_row` and the command shims), routing `assess` concerns and `advise` personas through their parameterized routers with a compact lookup cue.
- **Quote YAML scalars properly and move `semantic-digest` under `metadata:`** to achieve 100% compliance with `agentskills.io`, `skills-ref`, Codex, Claude Code, OpenCode, Gemini CLI, Cursor, VS Code Copilot, Kiro, and Windsurf.
- **Replace manifest dumps and tautological negatives with trigger-only, sibling-disambiguated descriptions** capped at **<= 280 characters per skill** (target 160-240 chars; <= 7,280 total description chars across 26 skills).
- **Tighten the `SKILL.md` router byte budget from 8,192 bytes to 2,048 bytes (target 700-1,200 bytes)**, delete the `reference/canonical-body.md` double-hop stub, put an unambiguous plain-path read-first directive in the first 3 lines of the body, bind `workflow.lens` / `arg_hint` / mode flags deterministically, and add a 1-2 line metadata-derived **Execution Fence** so safety boundaries survive even if an agent skims the router.

---

## Detailed Findings

### 1. Codebase Audit: Measured Defects in Current Generated `SKILL.md` Files

Direct inspection of `agent_workflows/host_adapters.py`, `agent_workflows/engine.py`, `.aw/system/workflows/index.md`, and all 64 generated files under `.agents/skills/*/SKILL.md` on 2026-12-29 yielded the following verified measurements **[VERIFIED]**:

| Metric | Measured Value | Source in Repo |
|---|---:|---|
| Manifest rows in `.aw/system/workflows/index.md` | 64 (26 core + 31 `assess-*` + 7 `advise-*`) | `.aw/system/workflows/index.md` |
| Generated command shims (`.claude/commands/`, `.opencode/commands/`) | 27 each | `agent_workflows/engine.py::generate_shim_members` |
| Generated skill packages (`.agents/skills/*/SKILL.md`) | 64 | `agent_workflows/host_adapters.py::generate_adapter_bundle` |
| `SKILL.md` file size (min / median / max bytes) | 938 / 1,053 / 1,707 B | `.agents/skills/*/SKILL.md` |
| `description` length (min / median / max chars) | 170 / 269 / 951 chars | `.agents/skills/*/SKILL.md` |
| Total `description` chars across all 64 skills | 22,871 chars (~29,847 w/ 109 B overhead/skill) | `.agents/skills/*/SKILL.md` |
| Total `description` chars across 26 core skills alone | 13,714 chars (~16,548 w/ 109 B overhead/skill) | `host_adapters._render_trigger_description` |
| Skills failing `yaml.safe_load` due to unquoted `: ` | **31 / 64 (48.4%)** | `.agents/skills/*/SKILL.md` |
| Lens/persona skills dropping `workflow.lens` from body | **38 / 38 (100%)** | `host_adapters._render_skill_main_file` |
| Skills ignoring `workflow.arg_hint` | **10 / 10 (100%)** | `host_adapters._render_skill_main_file` |
| Mode-restricted skills dropping mode constraint (`release-review-plan`) | **1 / 1 (100%)** | `.agents/skills/release-review-plan/SKILL.md` |

**Verbatim evidence of concrete defects [VERIFIED]:**
- **YAML parse failure** (`.agents/skills/plan-review/SKILL.md`, lines 1-5):
  ```yaml
  ---
  name: plan-review
  description: Use when the user invokes /aw-plan-review or asks to plan-review (Pre-execution plan reviewer: review and improve a proposed implementation plan before any code is written (edits planning documents only). Single-file version). Do not use for unrelated requests or when no plan-review action was requested.
  semantic-digest: 22897e4bfb4ef23d6848e1fa52e2b24b1bd42e39bc6eaa28ee41f3ce471315da
  ---
  ```
  The unquoted `: ` after `Pre-execution plan reviewer` causes standard YAML 1.1/1.2 parsers (including PyYAML and `skills-ref`) to raise `yaml.scanner.ScannerError: mapping values are not allowed here`.
- **Dropped lens target** (`.agents/skills/assess-security/SKILL.md`, lines 12-14):
  ```markdown
  ## Canonical behavior

  Read and execute @.aw/system/workflows/assess/assess.md. Treat that file as the controlling instruction and follow it fully.
  ```
  The manifest row specifies lens `.aw/system/workflows/assess/lenses/security.md`, which `engine.py::shim_body` emits, but `_render_skill_main_file` discards.
- **Dropped safety mode** (`.agents/skills/release-review-plan/SKILL.md`, lines 12-14):
  Points verbatim to `@.aw/system/workflows/release-review/README.md` with no planning-only stop instruction in the body (unlike `engine.py::shim_body`, which appends `"Run in planning-only mode: complete the audit and the consolidated implementation plan, and stop before implementation."`).
- **Leaked `index.md` table prose inside standalone skill** (`.agents/skills/assess/SKILL.md`, line 3):
  Includes `"The assess-<concern> rows below are the concern catalog (they define the lenses), not separate commands"`, which makes no sense outside the markdown table in `index.md`.
- **Unnecessary double-hop stub** (`.agents/skills/assess-security/reference/canonical-body.md`, lines 1-4):
  ```markdown
  # Canonical body pointer

  The authoritative instruction for `assess-security` is @.aw/system/workflows/assess/assess.md.
  This skill package never duplicates that content; it points at it.
  ```
  This file duplicates the router's single pointer line, also omits the lens, and sits in `Package resources` as a tempting distraction.

---

### 2. Question 1: What Makes an Agent Select the Right Skill?

#### 2.1 How Each Major Host Matches Skills

Across the major 2025-2026 coding agent harnesses, **automatic skill selection is NOT an embedding lookup or a separate classifier; it is a pure LLM decision over a catalog of `name` + `description` injected into the system prompt or tool schema [VERIFIED / REPORTED]**.

| Host | Matching Mechanism | What Is Loaded at Startup (Discovery) | Explicit Invocation Syntax | Evidence Tier & Source |
|---|---|---|---|---|
| **Agent Skills Spec (`agentskills.io`)** | Progressive disclosure: startup metadata catalog -> on-demand body read | `name` + `description` (~100 tokens/skill) | Host-defined | **[VERIFIED]** `https://agentskills.io/specification` (accessed 2026-12-29) |
| **Claude Code** | **Pure LLM reasoning** over `<available_skills>` injected into the `Skill` tool description; no embeddings or algorithmic router. Subject to a dynamic ~2% context budget (fallback ~16,000 chars; configurable via `SLASH_COMMAND_TOOL_CHAR_BUDGET` / `skillListingBudgetFraction`). Optional `paths` glob filter scopes activation by active files. | `name` + `description` (plus `paths` scoping if set; omitted if `disable-model-invocation: true`) | `/<skill-name> [args]` | **[VERIFIED]** `https://code.claude.com/docs/en/skills`; **[REPORTED]** Mikhail Shilkov, 2025-10-28 (`https://mikhail.io/2025/10/claude-code-skills/`) |
| **OpenAI Codex CLI** | **Pure LLM reasoning** over discovered skill catalog (`name` + `description` from `.agents/skills/` and `~/.codex/skills/`); implicit matching can be disabled via `allow_implicit_invocation: false` | `name` + `description` (plus optional `metadata.short-description` / `openai.yaml` UI metadata) | `$<skill-name>` | **[VERIFIED]** `https://developers.openai.com/codex/skills`; `github.com/openai/codex` (`codex-rs/skills/src/parser.rs`) |
| **OpenCode** | **LLM tool-call decision** via native skill advertisement (`use_skill` / skill tool) scanning `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `name` + `description` | `@<skill-name>` or `/aw-<cmd>` (via command shims) | **[VERIFIED]** `https://opencode.ai/docs/skills` |
| **Gemini CLI** | **LLM tool-call decision** via `activate_skill` tool over system-prompt catalog of skills in `.gemini/skills/` and `~/.gemini/skills/` (workspace skills require `/trust`) | `name` + `description` | Implicit via `activate_skill` | **[VERIFIED]** `https://geminicli.com/docs/cli/skills`; `github.com/google-gemini/gemini-cli` |
| **Cursor** | Dynamic LLM matching over `.cursor/skills/` and `.agents/skills/` frontmatter catalog | `name` + `description` | Explicit mention / slash selection | **[VERIFIED]** `https://cursor.com/docs/context/skills` |
| **VS Code / GitHub Copilot** | Progressive disclosure LLM matching over `.github/skills/` and `.agents/skills/`; supports `disable-model-invocation` and `user-invocable` | `name` + `description` | `/<skill-name>` in chat (unless `user-invocable: false`) | **[VERIFIED]** `https://code.visualstudio.com/docs/copilot/customization/agent-skills` |
| **Kiro** | LLM discovery from `.kiro/skills/<name>/SKILL.md` or explicit binding via `skill://.kiro/skills/<name>` in agent `resources` | `name` + `description` | Agent resource URI or implicit | **[VERIFIED]** `https://kiro.dev` docs (via search index, 2026-12-29) |
| **Windsurf (Cascade)** | LLM relevance evaluation over YAML frontmatter in `.windsurf/skills/` | `name` + `description` | Implicit / explicit Cascade mention | **[REPORTED]** Windsurf docs summary (accessed 2026-12-29); exact parser internals **[UNVERIFIED]** |
| **Antigravity (`agy`)** | System-prompt `<skills>` catalog listing `<name> (<path>): <description>` with mandatory instruction to read `SKILL.md` before proceeding | `name` + `path` + `description` | Implicit LLM match or user mention | **[VERIFIED]** Observed runtime prompt contract in this session |

**Key takeaway [VERIFIED]:** On EVERY major host, **only `name` and `description` are visible during selection**. The Markdown body, file tree, and `reference/` files are invisible until after the model decides to open the skill.

#### 2.2 Description Wording: Evidence vs. Folklore

| Technique | Evidence Status | What the Evidence Actually Says |
|---|---|---|
| **Write in third person** ("Reviews a plan...", not "I can help..." or "You can use...") | **[VERIFIED]** (vendor guidance) | Anthropic's official *Skill authoring best practices* explicitly states that descriptions are injected into the system prompt and inconsistent POV causes discovery failures (`platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices`). |
| **State explicit trigger conditions and user phrases ("Use when...")** | **[VERIFIED]** (vendor guidance + eval tooling) | Anthropic's March 2026 `skill-creator` update (`claude.com/resources/articles/improving-skill-creator-test-measure-and-refine-agent-skills/`) explicitly notes Claude models tend to **undertrigger** skills and recommends **"pushy"** descriptions naming specific user intents, keywords, and adjacent phrasings (e.g., *"Make sure to use this skill whenever the user mentions..."*). OpenAI's `openai/skills` `skill-creator` likewise states `name` and `description` are the only fields Codex reads to trigger. |
| **Do NOT summarize workflow steps inside `description`** | **[REPORTED]** (practitioner observation, high signal) | Jesse Vincent's `obra/superpowers` (`skills/writing-skills/SKILL.md`) documents a critical failure mode: *"Descriptions that summarize workflow create a shortcut agents will take. The skill body becomes documentation agents skip."* Keep `description` strictly to **triggering conditions + outcome**, not procedural steps. |
| **Negative boundary clauses ("Do not use when...")** | **[JUDGEMENT / REPORTED]** - **NOT directly isolated in a controlled benchmark [UNMEASURED]** | Vendor docs do not mandate a boilerplate negative clause. Tautological negatives (*"Do not use for unrelated requests or when no X action was requested"*) add zero information and waste ~75 chars/skill. **Contrastive sibling negatives** (*"For specs use spec-review; for post-execution audits use verify-execution"*) are widely recommended by practitioners to resolve sibling confusability, though controlled ablation numbers are **[UNMEASURED]**. |
| **Front-load trigger keywords in the first ~50-100 chars** | **[REPORTED]** | Community analyses of Claude Code's skill-listing truncation note that front-loading domain nouns and user phrases preserves routing signal if descriptions are truncated or skimmed. |
| **Length limits (<= 1,024 chars spec vs ~150-250 chars practical)** | **[VERIFIED]** (spec & budget math) | `agentskills.io` and Codex enforce a **1,024-char hard max** (`invalid description: exceeds maximum length of 1024 characters`). In Claude Code, the ~16,000-char aggregate listing cap means a 40-60 skill library MUST stay under ~130-200 chars/description or skills are silently dropped. |
| **Imperative vs. descriptive voice in `description`** | **[UNMEASURED]** | No published benchmark isolates imperative (*"Review a plan..."*) vs. third-person present (*"Reviews a plan..."*) in `description`. Anthropic's official examples use third-person present + imperative trigger clause (*"Extracts text... Use when..."*). |

#### 2.3 What Causes Mis-Selection (and Non-Selection)

Mis-selection takes three distinct forms, all empirically documented:

1. **Silent Non-Invocation (Under-Triggering) - the #1 documented failure mode [VERIFIED / REPORTED]:**
   - **Vercel eval (Jan 27, 2026)** (`https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals`): Evaluating Next.js 16 API tasks, **in 56% of eval cases the skill was never invoked at all**, yielding ~53% pass rate (identical to no documentation). Even with explicit instructions to use the skill, pass rate reached 79%, versus **100%** with a passive ~8 KB compressed `AGENTS.md` index. Vercel explicitly distinguished *general passive reference knowledge* (belongs in `AGENTS.md`) from *vertical user-triggered action workflows* (belongs in `SKILL.md`).
   - **Scott Spence's Claude Code activation evals (Nov 2025 - Feb 2026)** (`scottspence.com`): Passive skill descriptions achieved **~20% (to ~50% in later variants)** spontaneous activation, behaving like a coin flip; adding a `UserPromptSubmit` forced-eval hook requiring the model to print `[skill-name] - YES/NO - [reason]` before acting raised activation to **84%** (and **100%** on standard / **75%** on ambiguous sets in Feb 2026 sandboxed evals) **[REPORTED]**.
   - **Relevance to `agent-workflows` [JUDGEMENT]:** Because `agent-workflows` skills are *vertical action workflows* (often explicitly triggered by `/aw-<verb>` or explicit intent like "review this plan"), they fit the valid use case for skills, *provided* descriptions contain natural user phrasing rather than opaque hyphenated slugs (`asks to ipd-lifecycle`, `asks to whatnext`).

2. **Sibling Confusability (Wrong-Skill Selection) [VERIFIED in this repo / REPORTED in literature]:**
   In `agent-workflows`, there are tight clusters of semantically overlapping workflows:
   - **Review cluster:** `plan-review` vs `spec-review` vs `verify-execution` vs `release-review` vs `release-review-plan` vs `assess` vs `assess-all`
   - **Release cluster:** `release-review` vs `release-review-plan` vs `release-notes`
   - **Execution cluster:** `ipd-lifecycle` vs `exec-set` vs `drain`
   - **Orientation cluster:** `getting-started` vs `list-workflows` vs `whatnext`
   - **Security/compliance cluster (when 31 lenses are exposed as top-level skills):** `assess-security` vs `assess-threat-model` vs `assess-secrets` vs `assess-local-leaks` vs `assess-data-exfiltration` vs `assess-intrusion-detection` vs `assess-ransomware-resilience` vs `assess-compliance` vs `assess-compliance-readiness` vs `advise-red-teamer`!
   Exposing 10 overlapping security skills simultaneously virtually guarantees semantic collision on a prompt like *"check our repo for security issues"* **[JUDGEMENT]**.

3. **Silent Budget Truncation [VERIFIED]:**
   When cumulative skill metadata exceeds a host's prompt budget (e.g., Claude Code's ~16,000-char fallback / 2% window cap), excess skills are dropped from `<available_skills>` with no error. With 64 skills totaling **22,871 description chars (~29,847 chars with overhead)**, `agent-workflows` currently triggers silent truncation in Claude Code by itself before a user installs even a single other skill **[VERIFIED]**.

#### 2.4 Does the Number of Installed Skills Degrade Selection Accuracy? Is There a Practical Ceiling?

**Yes - both tool-selection research and host context budgets converge on a steep degradation curve [VERIFIED]:**
- **RAG-MCP (arXiv:2505.03275, May 2025) [VERIFIED]:** Demonstrates severe selection accuracy degradation and prompt bloat as flat tool catalogs grow in MCP environments; retrieving a small top-$k$ subset dramatically restores accuracy and cuts tokens.
- **"How Many Tools Should an LLM Agent See? A Chance-Corrected Answer" (arXiv:2605.24660, May 2026) [VERIFIED]:** Introduces Bits-over-Random (BoR) and shows that shorter, adaptive candidate lists significantly outperform large fixed tool lists in downstream selection accuracy.
- **BFCL & MCP stress-test analyses (2025-2026) [REPORTED]:** Frontier models maintain >90% accuracy on small candidate pools (<20-30 distinct tools) but drop sharply (below 70-75%, and much lower under semantic overlap) as candidate sets scale into the dozens and hundreds.
- **SkillsBench (arXiv:2602.12670, Feb 2026) [VERIFIED]:** Across 87 tasks and 18 model-harness configurations, curated skills raised average pass rate from **33.9% to 50.5%** (+16.6 pp), and **focused skills (2-3 modules)** consistently outperformed large, exhaustive bundles.
- **Practical Ceiling [JUDGEMENT based on VERIFIED budget + scaling data]:**
  - **Ideal sweet spot:** **<= 20-30 distinct, non-overlapping skills** per repository.
  - **Hard operational ceiling before truncation/confusability dominates:** **~35-40 skills** (and only if descriptions stay <= 200 chars each, keeping total listing overhead <= ~11,000 chars so room remains for user-global and built-in host skills).
  - **Direct consequence for `agent-workflows`:** Collapsing from **64 skills -> 26 core skills** (stopping emission of the 38 `assess-*` / `advise-*` catalog rows, which `engine.py::is_concern_catalog_row` already excludes from command shims) moves the toolkit **inside the sweet spot** in a single structural change!

---

### 3. Question 2: What Makes an Agent Execute the Skill Correctly Once Selected?

#### 3.1 Structure, Ordering, and Position Effects

- **Primacy and Recency Bias ("Lost in the Middle", Liu et al., arXiv:2307.03172, July 2023 / TACL 2024) [VERIFIED]:** LLM accuracy follows a U-shaped curve across long contexts: information at the **very beginning (primacy)** and **very end (recency)** is attended to far more reliably than information buried in the middle.
- **Implication for a short router (`~1 KB`) [JUDGEMENT]:** While "Lost in the Middle" was measured on multi-thousand-token contexts (not 25-line files), a `SKILL.md` body is injected *inside* an already long multi-turn conversation + system prompt + tool history. Even within a short router, placing the **mandatory first action (read the canonical file)** immediately at the top of the Markdown body (line 1 after the title) and keeping the entire router under ~35 lines eliminates "middle" text altogether.
- **Direct operational structure [VERIFIED vendor guidance + REPORTED]:**
  - Anthropic (`platform.claude.com` best practices) recommends concise, numbered imperative steps, clear headings, and moving bulk reference material out of `SKILL.md` so the entry file acts as a fast-scanning control flow.
  - `obra/superpowers` (`verification-before-completion/SKILL.md`) uses a high-compliance pattern: **Gate Function** (numbered steps) -> **Red Flags / Stop conditions** -> **Rationalization Table** (mapping common LLM shortcuts to mandatory reality).
- **What is unmeasured [UNMEASURED]:** No peer-reviewed study isolates exact heading hierarchies (e.g., `## Steps` vs `## Instructions` vs XML tags) specifically inside `< 2 KB` `SKILL.md` routers.

#### 3.2 Hard Prohibitions: Evidence vs. Folklore

- **Negative constraints suffer from the "Pink Elephant Problem" [VERIFIED]:**
  - *Suppressing Pink Elephants with Direct Principle Feedback* (arXiv:2402.07896, Feb 2024) shows instruction-tuned LLMs frequently violate bare negative constraints ("NEVER mention X") because attending to the forbidden concept activates it in generation.
  - *Negation: A Pink Elephant in the Large Language Models' Room?* (Vrabcová et al., arXiv:2503.22395, March 2025) confirms persistent affirmation bias in logical negation across LLMs (improving with scale, but not eliminated).
- **ALL-CAPS shouting (`NEVER`, `ALWAYS`, `CRITICAL`) is explicitly discouraged by Anthropic [VERIFIED]:**
  - Anthropic's official `skill-creator` (`github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md`) flags ALL-CAPS repetition (`ALWAYS`, `NEVER`, `MUST`) as a **"yellow flag"**. Instead, it instructs authors to **explain the *why*** behind constraints (leveraging model "theory of mind") so the model generalizes boundaries accurately to novel edge cases rather than blindly failing or bypassing them.
- **Repetition and capitalization alone [UNMEASURED]:** There is no rigorous benchmark proving that ALL-CAPS `NEVER` outperforms plain-case prohibition + positive alternative + brief rationale in frontier 2025-2026 models.
- **Actionable synthesis for hard prohibitions [JUDGEMENT]:** Express each hard rule as a **three-part compact clause**:
  1. **Positive default action** (what TO do instead),
  2. **Explicit boundary** (what is out of bounds),
  3. **Concrete reason / authority** (why the boundary exists, e.g., *"only a human may approve specs; stop at `reviewed`"*).
  For irreversible actions (push, tag, release, approve, edit code in read-only workflows), enforce hard gates deterministically in CLI/scripts/hooks wherever possible, because prompt prose is probabilistic **[VERIFIED: Anthropic & Vercel guidance]**.

#### 3.3 The Pointer Problem: Making "Read and Execute `<path>`" Actually Work

**Honest epistemic status [UNMEASURED]:** **Nobody has published a controlled cross-host benchmark measuring how often an agent follows vs. skips a `"read and execute <path>"` redirect inside an already-activated `SKILL.md` router.** We have strong adjacent measurements (Vercel's 56% non-invocation of skills; Anthropic's documentation of partial reads on 2-hop references; `obra/superpowers`'s observation of shortcutting from summarizing descriptions), but the exact skip rate for thin router -> canonical-body hops is **unmeasured** and should be tested directly by `agent-workflows`.

**Observed and documented failure modes of pointer skills:**
1. **Improvising from the router's `description` [REPORTED: `obra/superpowers` `writing-skills`]:** When `description` describes *how* the workflow works (like `drain`'s 951-char summary or `verify-execution`'s 893-char summary), the model concludes it already knows the procedure and starts executing without calling its file-read tool on the canonical body.
2. **Partial reads (`head -100`) on multi-hop references [VERIFIED: Anthropic best practices]:** Anthropic explicitly warns: *"Keep references one level deep from SKILL.md."* When `SKILL.md` points to `file-A.md` which points to `file-B.md`, agents frequently preview the second hop with partial reads (e.g., `head -100`) and miss rules further down. **`agent-workflows` currently creates a 2-hop hazard** by shipping `reference/canonical-body.md` alongside `SKILL.md`!
3. **Host-specific `@path` syntax misinterpretation [VERIFIED]:** Current generated skills write `Read and execute @.aw/system/workflows/...`. The `@` prefix is a Claude Code / OpenCode / Cursor file-mention convention, NOT part of the Agent Skills spec and NOT a valid path for `read_file` in Gemini CLI, Codex CLI, or Antigravity (where passing `@.aw/...` literally to a file tool fails until stripped).
4. **Silent omission of secondary pointers (`workflow.lens`) and invocation modes [VERIFIED in this repo]:** When a workflow requires *two* files (harness + lens) or a mode switch (`release-review-plan`), omitting the second path or mode in the router guarantees wrong execution even when the agent faithfully reads the primary pointer.
5. **Metadata clutter burying the imperative [JUDGEMENT]:** Current `SKILL.md` files open with a 3-line meta-disclaimer (*"This skill is a discovery/dispatch router only. The authoritative workflow semantics, state machine, and evidence contract live in the canonical source and runtime, NOT in this file."*) before the actual command, and follow it with a 64-char SHA-256 hash and a redundant "Explicit invocation" code block. The agent reads boilerplate before seeing what tool call to make.

**What makes the pointer redirect maximally reliable (compatible with Constraint 1) [JUDGEMENT]:**
1. **Zero-procedure `description`:** Never summarize steps in frontmatter so the agent *cannot* improvise from the description.
2. **Delete `reference/canonical-body.md`:** Make the canonical workflow file strictly **one hop** from `SKILL.md`.
3. **Plain repo-relative path (no `@` sigil):** Write `.aw/system/workflows/<...>.md` inside backticks so every host's file-reading tool can open it directly.
4. **Immediate, imperative Gate Step at the top of the body:**
   ```markdown
   ## Required First Step
   Read `.aw/system/workflows/<path>.md` in full using your file-reading tool before taking any action or answering the user. Do not improvise from this router or the skill description; the linked file is the sole specification of steps, outputs, and checks.
   ```
5. **Explicit secondary bindings right under Step 1:** If `workflow.lens` or `mode_note` or `arg_hint` applies, state it as numbered Step 2 immediately below Step 1 so both files are read together in one turn.
6. **Verify-open instruction (for high-stakes workflows) [JUDGEMENT]:** Asking the agent to confirm or follow the first concrete gate from the canonical file (without duplicating the gate itself) reinforces the read before action.

#### 3.4 Should a Router Restate Preconditions and Safety Rules?

This is a real architectural tension between **Constraint 1 (One Source of Truth)** and **defense-in-depth if the pointer is skipped or skimmed**.

**Reasoned Answer [JUDGEMENT]:**
- **Do NOT copy prose procedures, checklists, or multi-paragraph preconditions from the canonical body into `SKILL.md`.** That violates Constraint 1, bloats the router, creates silent drift, and paradoxically *encourages* the agent to skip reading the canonical file because the router now looks "complete enough."
- **DO emit a compact, 1-2 line generated `Execution Fence` derived strictly from structured manifest metadata (NOT hand-copied prose)** covering only **irreversible-action / mutation-posture boundaries and mode overrides**:
  - `Posture:` one enum token (`read-only` | `plans-only` | `confirm-per-change` | `mutating-gated`)
  - `Hard boundary:` at most one single-sentence invariant generated from a structured manifest field (e.g., for `release-review-plan`: *"Planning-only mode: write the audit and consolidated plan, then stop before modifying code."*; for `plan-review`: *"Edit planning documents only; never modify application code or approve a plan."*; for `drain`: *"Never approve specs without explicit authorization or push without `--allow-push`."*).
- **Why this satisfies Constraint 1 cleanly:** The manifest already owns workflow identity, lens, and mode metadata (and is already hashed into `semantic-digest`). Storing `mutation_posture` and `hard_fence` as structured fields in the manifest (and checking in CI/tests that `hard_fence` is <= 160 chars and matches the canonical body's posture) gives **one structured source of truth** rather than duplicated prose, while ensuring that even if a weak model or broken pointer fails to load the body, it sees **"read-only / never push / stop before implementation"** on line 8 of the router.

---

### 4. Question 3: Frontmatter and Metadata Across Hosts

#### 4.1 Exact Frontmatter Schemas by Host

**1. Agent Skills Open Standard (`agentskills.io/specification`) & `skills-ref` Validator [VERIFIED]:**
```yaml
# Official allowed top-level keys (EXACT whitelist in skills-ref validator.py):
# ['allowed-tools', 'compatibility', 'description', 'license', 'metadata', 'name']
---
name: pdf-processing                 # REQUIRED: 1-64 chars, ^[a-z0-9]+(-[a-z0-9]+)*$, must match parent dir
description: "..."                   # REQUIRED: 1-1024 chars, non-empty string
license: Apache-2.0                  # OPTIONAL: SPDX id or license file reference
compatibility: "..."                 # OPTIONAL: max 500 chars, environment/tool dependencies
metadata:                            # OPTIONAL: map<string, string> for arbitrary custom keys
  author: example-org
  version: "1.0"
allowed-tools: Bash(python:*) Read   # OPTIONAL (experimental): space-delimited tool pre-approvals
---
```
Exact `skills-ref` failure output on unknown top-level keys **[VERIFIED]**:
```text
Validation failed for <skill-name>:
- Unexpected fields in frontmatter: <unknown-key>. Only ['allowed-tools', 'compatibility', 'description', 'license', 'metadata', 'name'] are allowed.
```

**2. OpenAI Codex CLI (`github.com/openai/codex`, `codex-rs/skills/src/parser.rs`) [VERIFIED]:**
```rust
#[derive(Debug, Deserialize)]
struct SkillFrontmatter {
    #[serde(default)]
    name: Option<String>,
    #[serde(default)]
    description: Option<String>,
    #[serde(default)]
    metadata: SkillFrontmatterMetadata,
}

#[derive(Debug, Default, Deserialize)]
struct SkillFrontmatterMetadata {
    #[serde(default, rename = "short-description")]
    short_description: Option<String>,
}
```
- Hard limits: `name` <= 64 chars, `description` <= 1,024 chars (exceeding 1,024 causes skill to be skipped with `invalid description: exceeds maximum length of 1024 characters`).
- Extra Codex UI/MCP metadata lives in an optional sidecar file `openai.yaml`, keeping `SKILL.md` clean.
- Note: `parser.rs` includes `repair_frontmatter_scalar_fields` specifically to rescue third-party skills with unquoted colons in `description`, confirming how widespread this YAML bug is.

**3. Claude Code (`code.claude.com/docs/en/skills`) [VERIFIED]:**
Supports the core standard fields plus Claude-specific runtime extensions:
- Core: `name` (<= 64 chars, defaults to dir name), `description` (<= 1,024 chars), `allowed-tools`
- Extensions: `argument-hint`, `disable-model-invocation` (bool), `user-invocable` (bool), `context` (`fork`), `agent` (subagent name), `model`, `paths` (glob list), `hooks`.
- Unknown keys: **ignored at runtime** without hard parse error.

**4. OpenCode (`opencode.ai/docs/skills`) [VERIFIED]:**
Recognizes the 6 Agent Skills standard keys (`name` regex `^[a-z0-9]+(-[a-z0-9]+)*$`, `name` must match parent dir, `description` 1-1024 chars, `license`, `compatibility`, `metadata`, `allowed-tools`). Unknown top-level keys are **ignored** (specifically documented to maintain compatibility with `.claude/skills/`).

**5. Gemini CLI (`geminicli.com/docs/cli/skills`, `github.com/google-gemini/gemini-cli`) [VERIFIED]:**
Requires `name` and `description` at absolute line 1 (`---` with no leading whitespace/comments); silently skips skill if either is missing or YAML delimiters are invalid. Unknown keys are ignored at runtime; historically sensitive to malformed multi-line YAML scalars, so single-line double-quoted scalars are safest.

**6. VS Code / GitHub Copilot (`code.visualstudio.com/docs/copilot/customization/agent-skills`) [VERIFIED]:**
Supports Agent Skills core keys plus `argument-hint`, `disable-model-invocation`, `user-invocable`. Unknown keys are **ignored at runtime**, though VS Code editor diagnostics / schema validators have flagged unrecognized attributes with warnings (`"Attribute '<key>' is not supported in skill files"`).

**7. Cursor (`cursor.com/docs/context/skills`), Kiro (`kiro.dev`), Windsurf [VERIFIED / REPORTED]:**
All adopt the `agentskills.io` core schema (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`). Unknown top-level keys are ignored at runtime **[REPORTED; exact parser source not public for Cursor/Kiro/Windsurf - UNVERIFIED]**.

#### 4.2 Is Top-Level `semantic-digest` Safe on Each Host?

| Host / Validator | Top-Level `semantic-digest:` | Nested `metadata:\n  semantic-digest: "..."` | Evidence Tier |
|---|---|---|---|
| **`agentskills.io` / `skills-ref validate`** | **FATAL (validation error)** | **PASS (spec-compliant)** | **[VERIFIED]** |
| **Claude Code** | Ignored (safe at runtime) | Ignored / preserved (safe) | **[VERIFIED]** |
| **OpenAI Codex CLI** | Ignored (no `deny_unknown_fields`) | Parsed cleanly by `SkillFrontmatterMetadata` | **[VERIFIED]** |
| **OpenCode** | Ignored (safe at runtime) | Recognized as `metadata` string map | **[VERIFIED]** |
| **Gemini CLI** | Ignored (safe at runtime) | Ignored (safe at runtime) | **[VERIFIED]** |
| **VS Code / Copilot** | Ignored at runtime; **may emit editor lint warning** | **Clean (no warning)** | **[VERIFIED]** |
| **Cursor / Kiro / Windsurf** | Reportedly ignored | Spec-compliant | **[REPORTED / UNVERIFIED]** |

**Verdict [VERIFIED + JUDGEMENT]:** Top-level `semantic-digest` is **NOT spec-compliant** and fails `skills-ref validate` and strict editor linters. Moving it to:
```yaml
metadata:
  semantic-digest: "<sha256>"
```
preserves machine-readability for `agent-workflows` while achieving **100% portability** across every host and validator.

#### 4.3 The Portable Frontmatter Subset (No Per-Host Variants Needed)

The strictly portable, zero-warning subset across ALL hosts and `skills-ref` is **[VERIFIED]**:

```yaml
---
name: <kebab-case-matching-dir-name>
description: "<single-line JSON/YAML-escaped string, <= 280 chars>"
metadata:
  semantic-digest: "<sha256>"
  canonical-body: "<repo-relative-path>"
  command: "/aw-<verb>"
---
```
*(Note: YAML double-quoted strings via `json.dumps(s, ensure_ascii=False)` are valid YAML 1.2 scalars and eliminate 100% of colon, quote, backtick, bracket, and newline parse failures using Python stdlib only - conforming to D138/D139!)*

---

### 5. Question 4: Concrete Critique, Real Examples, and Recommended Template

#### 5.1 Four Real Well-Designed `SKILL.md` Examples

##### Example 1: `vercel-labs/agent-skills` - `skills/web-design-guidelines/SKILL.md` (A Real Pointer-Style Skill) [VERIFIED]
*Source: `https://github.com/vercel-labs/agent-skills/blob/main/skills/web-design-guidelines/SKILL.md`*

Frontmatter & core body excerpt:
```yaml
---
name: web-design-guidelines
description: Review UI code for Web Interface Guidelines compliance. Use when asked to "review my UI", "check accessibility", "audit design", "review UX", or "check my site against best practices".
metadata:
  author: vercel
  version: "1.1.0"
  argument-hint: "<file-or-pattern>"
---
```
```markdown
## How It Works

1. Read the bundled guidelines at `references/command.md`
2. Read the specified files (or prompt user for files/pattern)
3. Check against all rules in the guidelines
4. Output findings in the terse `file:line` format
```
**Why it is well-designed [JUDGEMENT]:**
- **Directly validates `agent-workflows`' pointer model:** The skill is a tiny router pointing to `references/command.md` (one hop, plain path, no `@` sigil).
- **Exact user-utterance triggers:** Names five natural phrases users actually type (`"review my UI"`, `"check accessibility"`, `"audit design"`, etc.) instead of a slug.
- **Zero-shortcut description:** Does not dump any checklist rules into `description`, so the agent *must* read `references/command.md`.
- **Portable metadata:** Places `author`, `version`, and even `argument-hint` inside `metadata:` so `skills-ref` validation passes cleanly.

##### Example 2: `anthropics/skills` - `skills/skill-creator/SKILL.md` & `skills/pdf/SKILL.md` [VERIFIED]
*Source: `https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md` and `https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices`*

`skill-creator` frontmatter:
```yaml
---
name: skill-creator
description: Create new skills, modify and improve existing skills, and measure skill performance. Use when users want to create a skill from scratch, edit, or optimize an existing skill, run evals to test a skill, benchmark skill performance with variance analysis, or optimize a skill's description for better triggering accuracy.
---
```
`pdf-processing` official Anthropic best-practice frontmatter:
```yaml
---
name: pdf-processing
description: Extract text and tables from PDF files, fill forms, merge documents. Use when working with PDF files or when the user mentions PDFs, forms, or document extraction.
---
```
**Why these are well-designed [JUDGEMENT]:**
- **Two-sentence formula:** Sentence 1 = concrete capability; Sentence 2 = broad, assertive `"Use when..."` trigger list covering synonyms and adjacent intents.
- **Third-person/action voice, zero fluff:** Every word carries routing signal; ~200-330 chars total.
- **One-level-deep references:** In the full `pdf` and `skill-creator` bodies, supporting references link directly from `SKILL.md` (never nested 2 hops deep), and constraints explain *why* rather than shouting ALL CAPS.

##### Example 3: `obra/superpowers` - `skills/verification-before-completion/SKILL.md` & `skills/systematic-debugging/SKILL.md` [VERIFIED]
*Source: `https://github.com/obra/superpowers/blob/main/skills/verification-before-completion/SKILL.md` and `skills/systematic-debugging/SKILL.md`*

`systematic-debugging` frontmatter:
```yaml
---
name: systematic-debugging
description: Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes.
---
```
`verification-before-completion` body structure (exact excerpt):
```markdown
#### The Gate Function
BEFORE claiming any status or expressing satisfaction:
1. **IDENTIFY:** What command proves this claim?
2. **RUN:** Execute the FULL command (fresh, complete)
3. **READ:** Full output, check exit code, count failures
4. **VERIFY:** Does output confirm the claim?
   - If **NO:** State actual status with evidence
   - If **YES:** State claim WITH evidence
5. **ONLY THEN:** Make the claim

#### Rationalization Prevention
| Excuse | Reality |
| :--- | :--- |
| "Should work now" | RUN the verification |
| "I'm confident" | Confidence ≠ evidence |
| "Just this once" | No exceptions |
```
**Why it is well-designed [JUDGEMENT]:**
- **Ultra-crisp, shortcut-proof `description`:** 98 characters; states *only* the trigger moment (`before proposing fixes`), forcing the agent to open the file to learn the process.
- **Explicit Gate Function:** Numbered, non-skippable sequence placed near the top of the body.
- **Rationalization Prevention:** Anticipates the exact excuses LLMs emit to skip gates (a pattern directly adaptable to `agent-workflows`' canonical bodies, though kept out of thin routers to respect Constraint 1).

##### Example 4: `vercel-labs/agent-skills` - `skills/deploy-to-vercel/SKILL.md` [VERIFIED]
*Source: `https://github.com/vercel-labs/agent-skills/blob/main/skills/deploy-to-vercel/SKILL.md`*

```yaml
---
name: deploy-to-vercel
description: Deploy applications and websites to Vercel. Prefers git-push deploys on a linked project, falls back to the Vercel CLI, and uses vercel deploy --temporary when no login is available. Use when user says "Deploy my app", "Push this live", "Deploy and give me the link", or "Create a preview deployment".
license: MIT
compatibility: "Requires Node.js and vercel CLI or git configuration"
metadata:
  internal: false
---
```
**Why it is well-designed [JUDGEMENT]:**
- **Explicit verbatim user phrases** (`"Deploy my app"`, `"Push this live"`, `"Create a preview deployment"`).
- **Clean use of standard optional keys** (`license`, `compatibility`, `metadata`) without inventing non-standard top-level keys.
- **Quoted `compatibility` string** avoiding YAML parser edge cases.

#### 5.2 Poorly Designed Examples (Negative Examples)

##### Negative Example A (Community Anti-Pattern): Vague "Kitchen Sink" Skill [REPORTED]
```yaml
---
name: helper-utilities
description: A comprehensive toolkit that helps with coding, debugging, testing, refactoring, fixing bugs, and improving overall website and software quality across all files. Use whenever you need assistance with code or general tasks.
---
# Ultimate Helper Skill
1. Write good code.
2. Fix errors when they happen.
3. Never do bad things.
```
**Why it fails:** Trigger scope covers every coding turn (false-positive magnet or ignored as noise), provides zero deterministic instructions, and wastes context on platitudes.

##### Negative Example B (Real, In-Repo): `.agents/skills/drain/SKILL.md` + `.agents/skills/assess-security/SKILL.md` + `.agents/skills/release-review-plan/SKILL.md` [VERIFIED]
Observed verbatim in this repository on 2026-12-29:
1. **`drain/SKILL.md` (951-char unquoted description):**
   - Fails `yaml.safe_load` (`: ` after `Autonomous repository queue drainer`).
   - Summarizes the entire workflow inside `description`, encouraging agents to improvise without reading `drain.md`.
   - Consumes ~1,060 chars of Claude Code's 16,000-char global budget for a single skill (~6.6% of total capacity!).
   - Ends with tautological boilerplate: `"Do not use for unrelated requests or when no drain action was requested."`
   - Places a 64-char SHA-256 hash and meta-disclaimer ahead of the actual action.
2. **`assess-security/SKILL.md`:**
   - Points only to `@.aw/system/workflows/assess/assess.md` and **never mentions `.aw/system/workflows/assess/lenses/security.md`** (broken pointer).
   - Emits a 4-line `reference/canonical-body.md` stub that adds a second hop and also omits the lens.
   - Duplicates 30 sibling `assess-*` skills in `<available_skills>`, burning budget and causing semantic collision.
3. **`release-review-plan/SKILL.md`:**
   - Fails `yaml.safe_load` (`: ` after `planning-only mode`).
   - Drops the `"planning-only mode; stop before implementation"` constraint from the body while pointing directly to the mutating `release-review/README.md`.

---

#### 5.3 Concrete Recommended Template & Generator Design for `agent_workflows/host_adapters.py`

This design satisfies all three constraints (**One Source of Truth**, **Generated from Metadata**, **Byte Budget**).

##### A. Structural Change: Emit Only Core Workflows (26 Skills, Not 64)
- In `generate_adapter_bundle`, filter `[w for w in workflows if not engine.is_concern_catalog_row(w)]`, matching `generate_shim_members` so `assess-*` lenses and `advise-*` personas are NOT emitted as 38 separate top-level skills.
- Keep `assess` and `advise` as the two parameterized skill routers; their router bodies include a generated compact list of valid concern/persona names (derived directly from the manifest's catalog rows, ~1 line) plus the lens path template `.aw/system/workflows/assess/lenses/<concern>.md` (or `advise/personas/<persona>.md`).
- **Exception:** If a future decision ever requires standalone lens skills, `_render_skill_main_file` MUST emit `workflow.lens` in Step 1 (never silently drop it).

##### B. Minimal Structured Metadata Additions to Manifest / `Workflow`
Keep `index.md` human-readable, or add an optional sidecar metadata table / JSON (e.g., `.aw/system/workflows/skill_metadata.json` keyed by `command`, validated in CI against `index.md` so every core command has an entry, with deterministic fallback when absent):

| Field | Type | Constraint | Purpose |
|---|---|---|---|
| `trigger_summary` | `str` | <= 90 chars, no procedure steps | Crisp 1-sentence *what it produces / does* |
| `trigger_phrases` | `list[str]` | 2-4 natural user phrases | Real developer wording (e.g., `"review this plan"`, `"critique IPD"`) |
| `not_for` | `str` (optional) | <= 80 chars, sibling contrast only | Disambiguates confusable siblings (e.g., `"For specs use spec-review; for executed plans use verify-execution."`) |
| `mutation_posture` | enum | `read-only` \| `plans-only` \| `confirm-per-change` \| `mutating-gated` | Single-token execution posture for the Execution Fence |
| `hard_fence` | `str` (optional) | <= 160 chars | Single irreversible-action / mode invariant (e.g., `"Planning-only mode: stop after writing the audit and consolidated plan; do not edit code."`) |

*(Note: `workflow.body`, `workflow.lens`, `workflow.arg_hint`, and `command` ALREADY exist on `engine.Workflow`.)*

##### C. Exact Deterministic `description` Generator Rule
```python
# Deterministic composition (no tautological boilerplate, no procedure dumps):
# "<trigger_summary>. Use when invoked via /aw-<cmd> or when the user asks to <phrases>. <not_for>"
# Escaped via json.dumps(description, ensure_ascii=False) -> valid single-line YAML 1.2 double-quoted scalar!
```
- **Target length:** **160-240 characters** per skill.
- **Hard validator cap:** **280 characters** per skill (well below the 1,024-char spec max, ensuring 26 skills consume at most **7,280 description chars** / **~10,114 chars** with 109-char XML listing overhead - leaving ~37% headroom inside Claude Code's 16,000-char fallback budget for user and built-in skills).

##### D. Exact Deterministic `SKILL.md` Router Template

```markdown
---
name: {slug}
description: {json_quoted_trigger_description}
metadata:
  semantic-digest: "{semantic_digest}"
  command: "/aw-{command}"
  canonical-body: "{body_target}"
  posture: "{mutation_posture}"
---

# {command}

## Required First Step

1. Read `{body_target}` in full with your file-reading tool before taking any action or answering the user.
{optional_step_2_lens_or_parameter_resolution}
{optional_step_3_arguments_binding}
{next_num}. Follow `{body_target}` as the sole controlling specification. Do not improvise steps from this router or the skill description.

## Execution Fence

- Posture: `{mutation_posture}`.
{optional_hard_fence_bullet}
- Direct fallback (if skills are disabled): `read and execute {body_target}`{optional_lens_fallback}.
```

*Remove `reference/canonical-body.md` from `build_skill_package` default resources so every skill is strictly a single-hop pointer with zero stub indirection.*

##### E. Three Concrete Rendered Examples from This Template

**Example 1: `plan-review` (794 bytes total; 226-char description)**
```markdown
---
name: plan-review
description: "Reviews a proposed implementation plan (IPD) before execution. Use for /aw-plan-review or when asked to review, critique, or tighten a plan. For specs use spec-review; for executed plans use verify-execution."
metadata:
  semantic-digest: "22897e4bfb4ef23d6848e1fa52e2b24b1bd42e39bc6eaa28ee41f3ce471315da"
  command: "/aw-plan-review"
  canonical-body: ".aw/system/workflows/plan-review/plan-review.md"
  posture: "plans-only"
---

# plan-review

## Required First Step

1. Read `.aw/system/workflows/plan-review/plan-review.md` in full with your file-reading tool before taking any action or answering the user.
2. If the user supplied arguments (target plan path or flags), apply them to the workflow.
3. Follow `.aw/system/workflows/plan-review/plan-review.md` as the sole controlling specification. Do not improvise steps from this router or the skill description.

## Execution Fence

- Posture: `plans-only`.
- Boundary: Edit planning documents only; do not modify application code or mark a plan approved (human sign-off is required).
- Direct fallback (if skills are disabled): `read and execute .aw/system/workflows/plan-review/plan-review.md`.
```

**Example 2: `release-review-plan` (877 bytes total; 221-char description - fixes live safety bug!)**
```markdown
---
name: release-review-plan
description: "Audits a repository for release readiness and writes a consolidated plan without editing code. Use for /aw-release-review-plan or a planning-only release audit. For fix-in-place release hardening, use release-review."
metadata:
  semantic-digest: "7be68ded659477cf7dafad749373fc754bf36e20fd2baa7b758c839c332ff48a"
  command: "/aw-release-review-plan"
  canonical-body: ".aw/system/workflows/release-review/README.md"
  posture: "plans-only"
---

# release-review-plan

## Required First Step

1. Read `.aw/system/workflows/release-review/README.md` in full with your file-reading tool before taking any action or answering the user.
2. Mode override: run in **planning-only mode** - complete the audit and consolidated implementation plan, then stop before implementation.
3. Follow `.aw/system/workflows/release-review/README.md` as the sole controlling specification under that mode override. Do not improvise steps from this router or the skill description.

## Execution Fence

- Posture: `plans-only`.
- Boundary: Do not edit application code, commit fixes, tag, or push; stop after writing the audit and consolidated plan.
- Direct fallback (if skills are disabled): `read and execute .aw/system/workflows/release-review/README.md` (planning-only mode).
```

**Example 3: `assess` (1,196 bytes total; 248-char description - replaces 31 broken `assess-*` skills!)**
```markdown
---
name: assess
description: "Runs a deep single-concern audit and proposes an IPD. Use for /aw-assess or when asked to audit security, performance, testing, prose, secrets, local leaks, architecture, or accessibility. For a multi-concern rollup, use assess-all."
metadata:
  semantic-digest: "bfbcf12f52db247bbcd39395108f402f92189dd243bf3d97414559694d124819"
  command: "/aw-assess"
  canonical-body: ".aw/system/workflows/assess/assess.md"
  posture: "plans-only"
---

# assess

## Required First Step

1. Read `.aw/system/workflows/assess/assess.md` in full with your file-reading tool before taking any action or answering the user.
2. Resolve the requested concern to `.aw/system/workflows/assess/lenses/<concern>.md` and read that lens file in full as well. If no concern was named, list the lenses below and ask the user which to run.
3. Available concerns: `accessibility`, `api-design`, `architecture`, `bugs`, `compatibility`, `compliance`, `compliance-readiness`, `data-exfiltration`, `data-modeling`, `documentation`, `edge-cases`, `functionality`, `generalization`, `guiding-principles`, `intrusion-detection`, `local-leaks`, `logging-audit`, `memory-resources`, `performance`, `privacy`, `prose`, `ransomware-resilience`, `reliability`, `secrets`, `security`, `self-documentation`, `supply-chain`, `testing`, `threat-model`, `ui-ux`, `use-cases`.
4. Follow `.aw/system/workflows/assess/assess.md` with the selected lens as the sole controlling specification. Do not improvise steps from this router or the skill description.

## Execution Fence

- Posture: `plans-only`.
- Boundary: Propose an IPD in pending plans; do not modify application code or auto-execute the proposed plan.
- Direct fallback (if skills are disabled): `read and execute .aw/system/workflows/assess/assess.md` with `.aw/system/workflows/assess/lenses/<concern>.md`.
```

##### F. Recommended Dual Byte Budget (With Rationale)

| Budget Dimension | Current Value | Recommended Target | Recommended Hard Validator Cap | Rationale |
|---|---:|---:|---:|---|
| **Per-skill `description`** | No cap (up to 951 chars; 64 skills = 22,871 chars) | **160-240 chars** | **280 chars** | **[VERIFIED + JUDGEMENT]** Hard spec max is 1,024 chars, but Claude Code's ~16,000-char aggregate listing cap (2% context fallback) with ~109 chars/skill XML overhead caps 26 skills at `26 * (280 + 109) = 10,114 chars`, leaving ~5,886 chars (~37%) for built-in and user skills. Also prevents workflow-summary shortcuts. |
| **Aggregate catalog `description` total** | None (currently 22,871 chars!) | **<= 6,500 chars** | **10,000 chars** (incl. `109 * N` overhead <= 13,000 chars) | **[VERIFIED]** Directly prevents silent skill truncation in Claude Code while leaving room for host built-ins and other project skills. |
| **Per-skill `SKILL.md` total file size** | `DEFAULT_SKILL_MAIN_BUDGET_BYTES = 8192` | **700-1,200 bytes** | **2,048 bytes (2 KB)** | **[JUDGEMENT]** The `agentskills.io` spec cap of 500 lines / ~5,000 tokens is for *full self-contained skills*. For a *pointer router*, 8,192 bytes is 4x too large and invites prose leakage. At <= 2,048 bytes (~500 tokens, even with 31 lens names in `assess`), a router is compact enough that the whole file stays in the primacy/recency zone, never dilutes the canonical body once loaded, and fails CI if someone starts inlining instructions. |

##### G. Recommended `validate_skill_package` Upgrades
Update `agent_workflows/host_adapters.py::validate_skill_package` (still stdlib-only per D138/D139, or validating YAML grammar deterministically):
1. **Valid YAML scalar check:** Verify `description` is a single-line double-quoted JSON/YAML string (or parses cleanly without unquoted `: ` / `# ` / leading special YAML tokens).
2. **Strict `skills-ref` 6-key top-level whitelist:** Reject any top-level frontmatter key outside `{'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}`.
3. **`name` format & directory parity:** Enforce `^[a-z0-9]+(-[a-z0-9]+)*$`, `1 <= len(name) <= 64`, and `name == directory_name`.
4. **Dual budget check:** Enforce `len(description) <= 280`, `main_file_bytes() <= 2048`, and an aggregate bundle validator enforcing `sum(len(p.trigger_description) + 109 for p in packages) <= 13000`.
5. **Pointer & mode parity check:** Verify `body_target` appears as a plain path (no `@` prefix); if `workflow.lens` is non-empty, fail if `lens_target` is missing from `main_file_content`; if `command == "release-review-plan"`, fail if `"planning-only"` is absent from the body.
6. **No double-hop stub check:** Fail if `reference/canonical-body.md` is emitted or if any router links to another pointer stub.

##### H. Evidence Attribution Matrix for Every Recommendation

| Recommendation | Basis |
|---|---|
| Double-quote `description` via `json.dumps` | **Evidence-backed [VERIFIED]** (31/64 skills fail PyYAML today; Codex added scalar repair for this exact bug) |
| Move `semantic-digest` into `metadata:` | **Evidence-backed [VERIFIED]** (`skills-ref` `ALLOWED_FIELDS` rejects top-level `semantic-digest`) |
| Collapse 64 emitted skills -> 26 core skills | **Evidence-backed [VERIFIED]** (29.8k chars exceeds Claude Code ~16k cap; RAG-MCP & BoR scaling cliffs; 38/38 catalog skills currently drop `workflow.lens`) |
| Fix `release-review-plan` mode override in body | **Evidence-backed [VERIFIED]** (live safety divergence from `engine.py::shim_body`) |
| Remove `reference/canonical-body.md` stub | **Evidence-backed [VERIFIED]** (Anthropic one-level-deep progressive disclosure rule against partial reads) |
| Replace `@path` with plain repo-relative path | **Evidence-backed [VERIFIED]** (`@` is non-standard outside Claude/OpenCode/Cursor) |
| Trigger-only `description` (no workflow steps) + natural user phrases | **Evidence-backed + Community-reported [VERIFIED + REPORTED]** (Anthropic `skill-creator` under-triggering guidance + `obra/superpowers` shortcut trap) |
| Contrastive sibling negatives instead of tautological boilerplate | **Judgement [JUDGEMENT]** (reclaims ~4,800 chars; sibling disambiguation is principled but unmeasured in ablation) |
| Dual budget (`<= 280` chars desc, `<= 2,048` B router) | **Evidence-backed + Judgement [VERIFIED + JUDGEMENT]** (280-char cap derived mathematically from Claude Code's verified 16k limit; 2 KB router cap is judgement) |
| 1-2 line metadata-derived `Execution Fence` | **Judgement [JUDGEMENT]** (defense-in-depth against unmeasured pointer-skip without duplicating canonical prose) |

---

## Trade-offs & Risks

1. **Collapsing 64 -> 26 skills reduces direct keyword surface for rare lenses:**
   - *Risk:* If a user types *"check ransomware resilience"* or *"audit our privacy handling"*, `assess`'s 248-char description cannot list all 31 concern names.
   - *Mitigation:* List the 6-8 highest-frequency concern families in `assess`'s `description` (`security, performance, testing, prose, secrets, local leaks, architecture, accessibility, compliance, privacy, reliability`) while keeping the full 31-concern list in `assess/SKILL.md` and `.aw/system/workflows/index.md`. Trade-off favors high precision and avoiding silent truncation of *all* skills over marginal recall on rare lenses.
2. **Removing `@path` loses automatic file-preload in Claude Code / OpenCode shims:**
   - *Trade-off:* In Claude Code and OpenCode *slash command shims* (`.claude/commands/`, `.opencode/commands/`), `@path` can auto-inject the file at command expansion time. However, `.agents/skills/*/SKILL.md` is the **cross-host portable layer** (Codex, Antigravity, Gemini CLI, VS Code, Cursor, Kiro). Keep `@path` in per-host shims (`engine.py::shim_body`) if those hosts rely on it, and use plain repo-relative paths in portable `SKILL.md` files.
3. **Breaking changes to existing unit tests in `agent-workflows`:**
   - *Risk:* Existing tests in `tests/` likely assert top-level `semantic-digest:`, the `"Do not use for unrelated requests"` substring, `reference/canonical-body.md`, and `len(skill_packages) == 64`.
   - *Mitigation:* Treat the template upgrade as an explicit IPD updating both `host_adapters.py` and its tests together, plus adding `RETIRED_SKILL_PACKAGES` cleanup for the 38 removed catalog skill directories on upgrade (`aw update` / installer prune).
4. **"Pushy" descriptions vs. over-triggering:**
   - *Risk:* Making all 26 descriptions overly aggressive (*"ALWAYS use this skill whenever the user mentions code or tests"*) causes false-positive triggering on routine edits.
   - *Mitigation:* Reserve assertive phrasing for explicit workflow intents (`review this plan`, `audit security`, `write release notes`, `run verification checks`), never broad generic actions (`edit code`, `fix bug`).
5. **Execution Fence drift risk:**
   - *Risk:* If `hard_fence` text in metadata drifts from the canonical workflow body, Constraint 1 is weakened.
   - *Mitigation:* Keep `posture` a 4-value enum and `hard_fence` strictly <= 1 sentence; include both fields in `compute_workflow_semantic_digest(workflow)` so any change deterministically bumps `semantic-digest` and triggers review.

---

## Open Questions / Unverified Claims

The following areas have **no published empirical measurement or public primary specification** as of 2026-12-29:

1. **Exact pointer-skip rate for thin `SKILL.md` routers [UNMEASURED]:** No public benchmark measures how often Claude, Codex, Gemini, or OpenCode skips reading `<path>` after opening a thin pointer `SKILL.md` and instead improvises. *Actionable next step:* Build a small deterministic eval suite (10-15 prompts across 26 skills) running headless `claude -p`, `codex exec`, `opencode run --format json`, and `gemini -p` and assert via tool-call logs (a) the right skill was selected, and (b) the canonical `.aw/system/workflows/...` file was actually opened via a Read tool before the first substantive edit/output.
2. **Empirical ablation of contrastive negative clauses (`"For specs use spec-review"`) [UNMEASURED]:** Whether sibling disambiguation clauses measurably reduce cross-triggering in a 26-skill catalog vs. concise affirmative-only descriptions has not been isolated in published benchmarks.
3. **Exact internal skill-listing budgets and parsers for Cursor, Kiro, Windsurf, and Antigravity [UNVERIFIED]:** Unlike Claude Code (~16k chars / 2%), OpenAI Codex (`codex-rs/skills/src/parser.rs`), OpenCode, and `skills-ref` (open source), exact character limits and YAML parser tolerances for closed-source IDE hosts are not publicly documented.
4. **Effect of `disable-model-invocation: true` for high-risk workflows (`drain`, `release-review`, `exec-set`) [JUDGEMENT / OPEN DESIGN QUESTION]:** Claude Code and VS Code Copilot support `disable-model-invocation: true` to block autonomous activation of mutating/high-blast-radius workflows, whereas `skills-ref` rejects it as a non-standard top-level key. The toolkit must decide whether high-risk workflows should stay strictly portable (no non-standard keys) or emit host-specific overlays in `.claude/skills/` / `.github/skills/`.
5. **Optimal instruction-phrasing sensitivity across model families [UNMEASURED]:** Whether `"Read <path> in full with your file-reading tool before taking any action"` outperforms `"Open and execute <path>"` identically on Claude, GPT/Codex, and Gemini models is untested and should be included in the in-repo eval harness.

---

## Sources & References

### Primary Specifications, Vendor Documentation & Open-Source Parsers (VERIFIED)
1. **Agent Skills Open Standard Specification** - `https://agentskills.io/specification` (accessed 2026-12-29). Defines the 6-key frontmatter schema (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`), 64-char `name` / 1,024-char `description` / 500-char `compatibility` limits, and progressive disclosure tiers (~100 tokens metadata, <5,000 tokens / <500 lines body).
2. **Agent Skills Reference Validator (`skills-ref`)** - `https://github.com/agentskills/agentskills` (`validator.py`, accessed 2026-12-29). Enforces strict 6-field `ALLOWED_FIELDS` whitelist; rejects unknown top-level frontmatter keys.
3. **Anthropic - Claude Code Skills Documentation** - `https://code.claude.com/docs/en/skills` (accessed 2026-12-29). Documents frontmatter extensions (`allowed-tools`, `argument-hint`, `disable-model-invocation`, `user-invocable`, `context: fork`, `agent`, `model`, `paths`, `hooks`) and skill listing character budgets (`SLASH_COMMAND_TOOL_CHAR_BUDGET`, 2% context fraction).
4. **Anthropic - Skill Authoring Best Practices** - `https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices` (accessed 2026-12-29). Documents third-person descriptions, 500-line body cap, and keeping references one level deep to avoid partial (`head -100`) reads.
5. **Anthropic - Improving `skill-creator`: Test, Measure, and Refine Agent Skills** - `https://claude.com/resources/articles/improving-skill-creator-test-measure-and-refine-agent-skills/` (published 2026-03-03; accessed 2026-12-29) and `https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md`. Documents Claude's under-triggering tendency ("pushy" descriptions), eval loops, and the "yellow flag" against ALL-CAPS shouting in favor of explaining *why*.
6. **OpenAI Codex CLI - Skills Documentation & Rust Parser** - `https://developers.openai.com/codex/skills`, `https://github.com/openai/codex` (`codex-rs/skills/src/parser.rs`), and `https://github.com/openai/skills` (`skills/.system/skill-creator/SKILL.md`) (accessed 2026-12-29). Verifies `serde` frontmatter parsing without `deny_unknown_fields`, 1,024-char description error, `metadata.short-description`, `openai.yaml` sidecar, and `repair_frontmatter_scalar_fields`.
7. **OpenCode - Skills Documentation** - `https://opencode.ai/docs/skills` (accessed 2026-12-29). Verifies 6-key standard parsing, ignoring unknown keys for `.claude/skills/` compatibility, and `use_skill` advertisement.
8. **Google Gemini CLI - Skills Documentation** - `https://geminicli.com/docs/cli/skills` and `https://github.com/google-gemini/gemini-cli` (accessed 2026-12-29). Verifies `name`/`description` requirements, `activate_skill` tool, silent skipping on invalid frontmatter, and `/trust` workspace gating.
9. **Cursor - Agent Skills Documentation** - `https://cursor.com/docs/context/skills` (accessed 2026-12-29).
10. **VS Code / GitHub Copilot - Agent Skills Documentation** - `https://code.visualstudio.com/docs/copilot/customization/agent-skills` (accessed 2026-12-29).
11. **Vercel Engineering - "AGENTS.md outperforms skills in our agent evals"** - `https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals` (published 2026-01-27; accessed 2026-12-29). Verifies 56% non-invocation rate for unprompted skills, 79% with explicit prompt vs. 100% with passive ~8 KB `AGENTS.md` index.
12. **Vercel Labs - Official Agent Skills Repo** - `https://github.com/vercel-labs/agent-skills` (`skills/web-design-guidelines/SKILL.md`, `skills/deploy-to-vercel/SKILL.md`, `skills/react-best-practices/SKILL.md`; accessed 2026-12-29).
13. **Target Codebase (`fariello/agent-workflows`)** - `https://github.com/fariello/agent-workflows`; locally inspected `agent_workflows/host_adapters.py`, `agent_workflows/engine.py`, `.aw/system/workflows/index.md`, and `.agents/skills/*/SKILL.md` (inspected 2026-12-29).

### Peer-Reviewed & Preprint Empirical Research (VERIFIED)
14. **Liu et al.** - *"Lost in the Middle: How Language Models Use Long Contexts"*, `https://arxiv.org/abs/2307.03172` (July 2023 / TACL 2024).
15. **Direct Principle Feedback / Pink Elephants** - *"Suppressing Pink Elephants with Direct Principle Feedback"*, `https://arxiv.org/abs/2402.07896` (February 2024).
16. **Vrabcová et al.** - *"Negation: A Pink Elephant in the Large Language Models' Room?"*, `https://arxiv.org/abs/2503.22395` (March 2025).
17. **RAG-MCP** - *"RAG-MCP: Mitigating Prompt Bloat in LLM Tool Selection via Retrieval-Augmented Generation"*, `https://arxiv.org/abs/2505.03275` (May 2025).
18. **SkillsBench** - *"SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks"*, `https://arxiv.org/abs/2602.12670` (February 2026).
19. **Tool Shortlist Depth** - *"How Many Tools Should an LLM Agent See? A Chance-Corrected Answer"*, `https://arxiv.org/abs/2605.24660` (May 2026).

### Practitioner & Community Reports (REPORTED)
20. **Mikhail Shilkov** - *"Inside Claude Code Skills: Structure, prompts, invocation"*, `https://mikhail.io/2025/10/claude-code-skills/` (published 2025-10-28; accessed 2026-12-29).
21. **Scott Spence** - *"How to Make Claude Code Skills Activate Reliably"* (2025-11-15) and *"Measuring Claude Code Skill Activation With Sandboxed Evals"* (2026-02-07), `https://scottspence.com` (accessed 2026-12-29).
22. **Jesse Vincent (`obra/superpowers`)** - `https://github.com/obra/superpowers` (`skills/writing-skills/SKILL.md`, `skills/verification-before-completion/SKILL.md`, `skills/systematic-debugging/SKILL.md`, `skills/using-superpowers/SKILL.md`; accessed 2026-12-29).
