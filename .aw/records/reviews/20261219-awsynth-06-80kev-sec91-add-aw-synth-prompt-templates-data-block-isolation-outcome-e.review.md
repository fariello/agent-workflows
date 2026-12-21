---
subject: 80kev-sec91
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80kev-sec91.jsonl; use `aw show 80kev-sec91`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 80kev-sec91

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` items 1-4, `F-03`, `Mermaid`, `E-04`, `V-02` | Left template override allowlist/containment, CSPRNG delimiter generation, single-pass placeholder substitution, `agy` 96 KiB UTF-8 byte + no-absolute-path checks, and `synth_freeze` `prompt_renderer` seam implicit | Restricted templates to the closed 8-template allowlist with `template_dir`/`repo_root` containment, required `secrets.token_hex(8)` delimiters scanning opening/closing/bare tokens, specified single-pass template substitution (never re-scanning `SYNTH-DATA` payloads for `{{...}}`), added `make_prompt_renderer` for `38cay-zon70`, and enforced 96 KiB UTF-8 byte and no-absolute-path checks on `agy` prompts | Prevents override path/symlink traversal, prevents untrusted `{{...}}` brief text from causing false `template-unfilled` errors or double substitution, and enforces `R-23`, `R-82`, and `R-83` (`PR-001`) |
| `E-01` item 4, `E-03` items 1-6, `E-04`, `V-03` | Omitted outbox path-traversal confinement on `documents[].path`, omitted `citation_verdicts` on `verify`, left pre-strip vs post-strip `bytes`/`sha256` order and empty-after-strip check unstated, omitted `unit-index.json` companion schema, omitted explicit `SEVERITIES` pre-validation before `is_gating`, and omitted `validate_companion_files` from `V-03` | Required strict outbox relative-path/non-symlink confinement before reading declared documents, added `citation_verdicts` to `verify` envelope, verified raw `bytes`/`sha256` before stripping `<!-- synth:end -->` and rejected empty stripped bodies as `truncated`, shipped `unit-index.json` (9 schemas total), validated `severity` against `review_findings.SEVERITIES` before `is_gating`, pinned `revise` disposition validation, and added `validate_companion_files` to `V-03` | Closes outbox path-traversal risk, prevents `citation_verdicts` false `ignored-field` in `46cap-zar80`, prevents `is_gating` fail-open on typos, and aligns `V-03` with `E-03` item 6 (`PR-002`) |
| `E-01` items 2-3, `Step 0`, `## Deferred`, `V-01`, `V-02`, `V-03`, `## Approval and execution gate` | Omitted Section 7.3/7.4/`R-110` template content rules and zero-dash check, left `AC-45`/`AC-93` Order-06 boundaries unstated, left `JSON`/`URI`/`SHA-256`/`KiB` unexpanded, used informal symbol references, and omitted `--scope-reason`/`--scope-ack` | Specified Section 7.3/7.4/`R-110` template rules and zero em/en dashes, clarified Order-06 vs downstream `99bog-fut54`/`18piz-mus56`/`43fuv-pec81` boundaries for `AC-45` and `AC-93`, expanded abbreviations on first use, normalized Section 11.1 `path::Symbol` anchors, and updated Scope-fence wording for `aw ipd finalize` | Satisfies `37jip-mej96` Sections 7.1-7.5, Technical Writing Requirements 1, 4, 6, 12(d)-(e), `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Establishes the eight v1 prompt templates, the `outcome.json` envelope (`synth_outcome: 1`), the nine companion JSON schemas (`synth_schema: 1`), finding ID allocation (`<doc-id6>.F<nn>`), and materiality contracts consumed by `38cay-zon70`, `99bog-fut54`, `32fir-xak20`, `46cap-zar80`, `18piz-mus56`, and `95wan-xax29`.
2. Yes. Enforces `SYNTH-DATA` prompt-injection isolation (`R-82`), template-override containment and safety checks (`R-23`), outbox document path confinement (`R-28a`), and the `agy` 96 KiB UTF-8 `-p` ceiling (`R-83`).
3. Standard. Four execution items across four task groups creating packaged templates/schemas, two modules (`agent_workflows/synth_templates.py`, `agent_workflows/synth_outcome.py`), and one test module.
4. Yes. All four work `scope_paths` are declared in `.aw/records/meta/80kev-sec91.jsonl` and unchanged in Round 1.
5. Yes. Defects in delimiter isolation, single-pass placeholder substitution, outbox path confinement, or severity/materiality checks could enable path traversal, break valid briefs containing `{{...}}`, or silently accept truncated/malformed outputs.
- Selected tier: `complex` (foundational prompt-isolation, outcome-validation, and companion-schema contracts for Set `awsynth`; full `R1` through `R7` applied).

AW-TIER: complex

### Step R1

- Checked: specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, Sections 4.3-4.6, 4.10, 6.6, 6.7.4-6.7.5, 7.1-7.6, and 9 `AC-18`, `AC-21`, `AC-25`, `AC-45`, `AC-61`, `AC-62`, `AC-93`), `pyproject.toml` (`[tool.hatch.build.targets.wheel]` lines 168-179, `[tool.hatch.build.targets.sdist]` lines 181-192), `agent_workflows/model_vocab.py` (`_PACKAGE_DATA_FILE` line 25), `agent_workflows/review_findings.py` (`SEVERITIES`, `is_gating` lines 945-959), and `agent_workflows/config.py` (`findings_gate_threshold` lines 1853-1868).
- Found three actionable defects (`PR-001` through `PR-003`); all fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (4 work paths in `.aw/records/meta/80kev-sec91.jsonl`, unchanged), `item_dependencies: executed:28quq-num96, executed:38cay-zon70`, post-cutover qualified spec citations (`37jip-mej96 R-*` and `AC-*`), absence of hardcoded mutable corpus or test counts, runtime-demonstration reachability of all `V-*` items (clarified Order-06 boundaries for `AC-45` and `AC-93` and added `validate_companion_files` to `V-03`), `## Deferred / out of scope` carrier subfields (`18piz-mus56`, `32fir-xak20`), `## Approval and execution gate` execution contract (prerequisites, conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`, `--scope-reason`/`--scope-ack`, `aw commit 80kev-sec91`, never-push), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Prompt-injection isolation (`R-82`): CSPRNG `secrets.token_hex(8)` per-run delimiters; collision scanning on opening, closing, and bare delimiter tokens; single-pass substitution preventing double expansion of untrusted brief text (`PR-001`).
  - Path confinement (`R-23`, `R-28a`): allowlisted 8-template names with `template_dir`/`repo_root` containment against symlink or `..` traversal; strict relative-path non-symlink outbox confinement on `documents[].path` before reading files; no absolute paths in `agy` rendered prompts (`PR-001`, `PR-002`).
  - Gate integrity (`R-39`, `R-33`): self-scores and undefined outcome keys emit `ignored-field` and never influence gating; severities validated strictly against `review_findings.SEVERITIES` before `review_findings.is_gating` so typos never fail open (`PR-002`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: single-pass substitution prevents false `template-unfilled` on briefs containing `{{...}}`; pre-strip raw `bytes`/`sha256` verification precedes `<!-- synth:end -->` stripping and non-empty body check; `citation_verdicts` admitted on `verify` outcomes; `unit-index.json` added to shipped companion schemas (`PR-001`, `PR-002`).
  - Architecture and operability: Hatchling `packages = ["agent_workflows"]` and sdist `include = ["/agent_workflows", ...]` verified in `pyproject.toml`; pure stdlib schema validation (`D138`/`D139`); `make_prompt_renderer` connects cleanly to `38cay-zon70`'s `prompt_renderer` seam.
  - Anti-regression and domain invariants: reuses `review_findings.SEVERITIES`, `review_findings.is_gating`, and `config.findings_gate_threshold`; preserves zero em/en dashes across all eight templates.
  - Testing and verification: aligned `E-04` and `V-01`..`V-04` with every added guardrail and negative case.
  - KISS and right-sizing: 4 E-items across 4 work `scope_paths`.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught multi-pass substitution hazard on briefs containing `{{...}}`, pre-strip vs post-strip `sha256` ordering on `<!-- synth:end -->`, marker-only empty files, missing `citation_verdicts` key on `verify`, and missing `unit-index.json` companion schema.
  2. Testing and regression: Made `V-02 (b)` (`AC-45`) and `V-03 (b)` (`AC-93`) boundaries explicit for Order 06, added `validate_companion_files` to `V-03`, and added negative tests for outbox traversal, symlink escape, unknown severities, and incomplete `revise` dispositions.
  3. UI / UX: Ensured `companion-invalid` diagnostics report companion-relative paths and offending fields for `status --verbose` and `finalize`.
  4. Architect: Connected `synth_templates.make_prompt_renderer` directly to `38cay-zon70`'s injectable `prompt_renderer` seam and verified Hatchling wheel/sdist packaging in `pyproject.toml`.
  5. Software engineer: Specified `secrets.token_hex(8)` delimiters, `ceil(len(utf8_bytes) / 4)` prompt budgeting, `96 * 1024` UTF-8 byte ceiling for `agy`, and explicit `SEVERITIES` pre-validation before `is_gating`.
  6. Power user: Allowed policy `template_dir` overrides safely within `repo_root` while blocking overrides that remove required safety rules or outbox contracts.
  7. Novice: Expanded `JSON`, `URI`, `SHA-256`, and `KiB` on first use and updated the Mermaid flowchart to show delimiter collision checks before single-pass substitution.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96 R-22`, `R-23`, `R-28`, `R-28a`, `R-32`, `R-33`, `R-39`, and `R-82`.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 4 work `scope_paths` (`agent_workflows/data/synth/**`, `synth_templates.py`, `synth_outcome.py`, and one test file). Well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `28quq-num96` (Order 04), `38cay-zon70` (Order 05), `99bog-fut54` (Order 07), `32fir-xak20` (Order 08), `46cap-zar80` (Order 09), and `18piz-mus56` (Order 10).
- Interface and file-partition alignment:
  - `item_dependencies: executed:28quq-num96, executed:38cay-zon70` matches `46mam-kog69` row 06.
  - Zero file overlap with every other child in Set `awsynth`.
  - Supplies `make_prompt_renderer` for `38cay-zon70` / `18piz-mus56`, `agy` 96 KiB / relative-path rendering for `99bog-fut54`, `unit-index.json` schema for `32fir-xak20`, `citation_verdicts` verify outcome key and `claims.json` schema for `46cap-zar80`, and envelope validation for `18piz-mus56` (`import --returns`).

### Step S5

- Checked: `## Open questions` (`None`), all three findings raised in Round 1 (`PR-001`..`PR-003`), and whether any decision requires human input.
- All three findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository code. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Template override containment, CSPRNG delimiter security, single-pass placeholder substitution, `agy` 96 KiB UTF-8 / no-absolute-path checks, and `38cay-zon70` `prompt_renderer` seam (R1/R3/R4) | `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:524-534`, `683-684`; `.aw/records/plans/pending/20261219-awsynth-05-38cay-zon70-add-aw-synth-state-store-event-log-freeze-obligations-packet.ipd.md:51` | `E-02` omitted allowlisted override containment inside `template_dir`/`repo_root`, CSPRNG delimiter generation (`secrets.token_hex(8)`) scanning opening/closing/bare tokens, single-pass template substitution (needed so brief text containing `{{...}}` neither expands nor triggers false `template-unfilled`), `agy` 96 KiB UTF-8 byte and no-absolute-path checks, and the `make_prompt_renderer` adapter for `38cay-zon70`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` items 1-4, `F-03`, Mermaid flowchart, `E-04`, and `V-02` to enforce allowlisted override containment, CSPRNG delimiters, single-pass substitution, `agy` 96 KiB UTF-8 and no-absolute-path checks, and `make_prompt_renderer`. |
| PR-002 | BLOCKER | IN-SCOPE | Outbox `documents[].path` traversal confinement, `verify` `citation_verdicts` key, pre-strip `bytes`/`sha256` verification, `unit-index.json` schema, explicit `SEVERITIES` check before `is_gating`, and `V-03` companion validation coverage (R1/R3/R4) | `agent_workflows/review_findings.py:945-959`; `agent_workflows/config.py:1853-1868`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:550-563`, `1121-1172`, `1285-1328` | `E-03` did not confine `documents[].path` strictly inside `outbox` (allowing `../` or symlink escapes), omitted `citation_verdicts` from `verify` outcomes (causing false `ignored-field` in `46cap-zar80`), left raw pre-strip `bytes`/`sha256` order and empty-after-strip rejection unstated, omitted `unit-index.json` from companion schemas, relied on `is_gating` (which fails open on unknown severities), and omitted `validate_companion_files` from `V-03`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 4, `E-03` items 1-6, `F-01`, `E-04`, and `V-03` to enforce outbox path confinement, allow `citation_verdicts` on `verify`, verify raw `bytes`/`sha256` pre-strip and reject empty stripped bodies as `truncated`, ship `unit-index.json`, validate `severity` against `SEVERITIES` before `is_gating`, and cover `validate_companion_files` in `V-03`. |
| PR-003 | MEDIUM | IN-SCOPE | Section 7.3/7.4/`R-110` template rules, zero-dash check, Order-06 `AC-45`/`AC-93` reachability boundaries, Section 11.1 citations, abbreviation expansions, and Scope-fence polish (P/R1/R2) | `pyproject.toml:168-192`; `agent_workflows/model_vocab.py:25`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:1341-1367`, `1601`, `1650` | `E-01` omitted Section 7.3/7.4/`R-110` template content rules and zero em/en dashes; `V-02 (b)` (`AC-45`) and `V-03 (b)` (`AC-93`) did not delineate Order-06 vs downstream `99bog-fut54`/`18piz-mus56`/`43fuv-pec81` boundaries; `Step 0` and `## Findings` used informal references; `JSON`/`URI`/`SHA-256`/`KiB` were unexpanded; and Scope fence omitted `--scope-reason`/`--scope-ack`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `E-01` items 2-3, updated `Step 0`, `F-02`, `## Deferred`, `V-01`..`V-03`, and `## Approval and execution gate` with exact template rules, Order-06 boundaries, Section 11.1 anchors, expanded abbreviations, and `--scope-reason`/`--scope-ack` wording. |
