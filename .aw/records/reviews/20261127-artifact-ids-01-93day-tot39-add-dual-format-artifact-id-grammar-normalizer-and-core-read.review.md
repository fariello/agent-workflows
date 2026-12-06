---
subject: 93day-tot39
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/93day-tot39.jsonl; use `aw show 93day-tot39`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 93day-tot39

## Subject-Path

.aw/records/plans/pending/20261127-artifact-ids-01-93day-tot39-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md

## Round 1

### Proofreading

#### Changes
- Replaced two em dashes (`U+2014`) in the validation-state boilerplate rule with plain punctuation (cleared both `IPD-C802` advisories).
- Defined `MNCuVCu-CuVCuMN` components (`M` in `1-9`, `N` in `0-9`, `Cu` lowercase ASCII consonant excluding `l`, `V` lowercase ASCII vowel `aeiou`) on first use in `## Concern`.
- Replaced legacy `Scope-Paths` phrasing in the execution contract with post-cutover `scope_paths` (recorded in `.aw/records/meta/93day-tot39.jsonl`).
- Synced the `## Proposed changes` Mermaid flowchart labels with the exported pattern constants, all five `artifact_naming` regexes, and dual-path selector resolution.

#### Issues
None remaining after revisions.

### Step T

- Tier classification: `93day-tot39` changes the foundational artifact ID grammar across six core modules (`artifact_core.py`, `artifact_naming.py`, `artifact_adopt.py`, `artifact_meta.py`, `artifact_refs.py`, `selectors.py`), touches metadata store path/lock validation (`meta/<id>.jsonl`), review subject parsing, and both selector resolution engines (`resolve` and `_resolve_token_sqlite`), and serves as Order 01 of Set `artifact-ids` on which downstream plans `25gob-ceh80`, `57wuc-fon53`, and `62tim-vaj20` depend. Full checks R1 through R7 apply.
- AW-TIER: complex

### Step R1

- Verified all cited modules, symbols, test files, governing spec `76yeh-wib20`, and prerequisite plans directly in the worktree.
- Found and fixed `F-01`: `tests/test_selectors.py` does not exist on disk (cited in `E-05`, `## Required tests / validation`, and `V-03`); replaced with real selector and reader test modules (`tests/test_selector_resolver_matrix.py`, `tests/test_selector_precedence_outcomes.py`, `tests/test_selector_two_dialect_readers.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_adopt.py`, `tests/test_artifact_refs_rewrite.py`).
- Found and fixed `F-02`: `artifact_naming.parse_clustered` returns an `re.Match` with groups `date`, `set`, `nn`, `id6`, `slug`, `type` (not `set_id`, `order`, `id`, `facet`); `artifact_naming.py` also has four more hardcoded `[0-9a-z]{6}` regexes (`_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, `_IDENTITY_NO_SLUG_RE`) and no standalone review front-matter parser (which lives in `artifact_meta.py`).
- Found and fixed `F-03`: string-form `Item-Dependencies` parsing (`executed:43bim-tox82`) lives in `ipd_schema.parse_item_dependencies` (owned by Order 02 `25gob-ceh80`), not `artifact_refs.py` (which owns `make_cite_matcher` for `PLAN-<id>`/`RSCH-<id>` handles and filename citation helpers).
- Found and fixed `F-04`: `49hok-bak49` (`metastore`) is already in `.aw/records/plans/executed/` (not pending), and governing spec `76yeh-wib20` is currently `status: to-review` (noted as an approval/execution gate condition).

### Step R2

- Found and fixed `F-05`: the execution contract unconditionally commanded `aw ipd finalize 93day-tot39 --apply` (conflicting with runner ownership under `aw oc run`/`aw agy run`) and omitted human approval, governing spec `76yeh-wib20` approval, prerequisite status, isolated worktree rules, and never-push/no-`git add -A` hygiene.
- Found and fixed `F-06`: added qualified `76yeh-wib20` requirement/AC citations (`76yeh-wib20 R1`, `R4.1`, `R4.3`, `R4.4`, `R5.1-R5.3`, `AC-1..AC-3`) across `E-01..E-05` and `V-01..V-05`, scoped `ruff` commands to the 7 work files, and named concrete units in `V-05` (clearing `IPD-Z603`).

### Step R3

- Found and fixed `F-07` across five concrete security/boundary risks:
  1. Trailing-newline and non-ASCII whitespace bypass in `normalize_artifact_id_lookup` (`raw.strip(" \t")` instead of `raw.strip()`, plus `isascii()` and `re.ASCII` `\A...\Z`).
  2. Free-text boundary trap in `iter_artifact_ids_in_text` (non-consuming `(?<!\w)` / `(?!\w)` with `ID10_PATTERN` before `ID6_PATTERN` and literal hyphen requirement so filenames, `PLAN-43bim-tox82`, and comma-separated pairs match while `43badcab82` and `43bim-tox820` are skipped).
  3. Dual selector engines (`resolve` and `_resolve_token_sqlite`) plus unmutated fallback token preservation so explicit compact lookups (`43BIMTOX82`) do not perturb `setid`/`status`/`stem`/`substring` precedence.
  4. Case-insensitive leak risk in `artifact_adopt._PROMPT_COMMENT_ID_RE` (scope `(?i)` to `Id:` only and validate captured ID case-sensitively) and `\d{2,3}` order width in `_FILENAME_CLUSTERED_ID_RE`.
  5. Strict ASCII path-traversal containment via `artifact_meta.validate_id6` for `meta/<id>.jsonl` and `locks/meta-<id>.lock`, plus updating all nine direct `ID6_RE` / `[0-9a-z]{6}` sites outside `validate_id6` (including lineage extraction `from_spec`/`from_backlog`/`from_plan`/`supersedes`, `read_mirror_id6`, `read_review_subject_id`, `read_text`, `resolve_path`, `resolve_mirror_at`, `file_id6`, and `inject_prompt_metadata_id6`).

### Step R4

- Found and fixed `F-08`: added exported single-source unanchored pattern constants (`ID10_PATTERN`, `ID6_PATTERN`, `ARTIFACT_ID_PATTERN`) in `artifact_core.py` per spec `76yeh-wib20` R1 so downstream regexes import them without duplicating regex literals, and aligned `V-01`/`V-03` evidence to cover `is_valid_id10`, `ID10_PATTERN`, and `global_artifact_ids`.

### Step R5

- Audited through executor, security/red-team, maintainer/spec-author, and skeptic personas. Confirmed `43badcab82` is a valid compact `MNCuVCuCuVCuMN` spelling (`43bad-cab82`) properly rejected by free-text `iter_artifact_ids_in_text` due to missing literal hyphen, and confirmed `selectors.filename_slot_id6`'s `_HAS_DIGIT_RE` guard against all-letter legacy slug words (`assess`) continues working cleanly because every `id10` starts with `[1-9][0-9]`.

### Step R6

- Plan stays at 5 E-items (`E-01..E-05`, matching `highest_e_allocated: "05"`) and 7 work `scope_paths` (within the 8-path followability threshold). `- Size assessment: standard` is accurate; explicit per-module sub-bullets in `E-03` and per-unit evidence in `V-03`/`V-05` make every step followable by a modest executor without needing a Set split.

### Step R7

- Cross-checked Set `artifact-ids` (`12cub-gaj65`, `93day-tot39`, `25gob-ceh80`, `57wuc-fon53`, `62tim-vaj20`) and prerequisites (`49hok-bak49` executed, `58saq-qas76` reviewed, `12fed-fuf45` reviewed).
- Removing the misattributed `executed:43bim-tox82` string-parsing claim from `93day-tot39` (`F-03`) resolves the only overlap with `25gob-ceh80` (`ipd_schema.py` `E-02`). `57wuc-fon53` cleanly consumes `is_valid_id10` and `global_artifact_ids` defined in `93day-tot39` `E-01`; `62tim-vaj20` cleanly runs `tests/test_artifact_id_readers.py`.
- Out-of-scope note for sibling reviews (not edited here): `12cub-gaj65`, `25gob-ceh80`, `57wuc-fon53`, and `62tim-vaj20` share the template em-dash, `V-05` `IPD-Z603`, and unconditional finalize-line issues for their own `/plan-review` turns.

### Step S5

- All eight findings (`F-01` through `F-08`) were resolved deterministically from verified code and spec `76yeh-wib20` with reversible planning edits. No blocking human design question remains. Governing spec `76yeh-wib20` is still `to-review` and is recorded as a prerequisite in `## Approval and execution gate` before human approval and execution.

### Pass 2

- Re-read revised `93day-tot39` end to end and ran `aw ipd lint --phase author`: exit 0, `conforming`, 0 errors, 0 warnings, 0 advisories (fixed an intermediate `IPD-Z603` unit-count advisory on `E-05` by referencing `## Required tests / validation` in `E-05` while preserving the explicit unit list in `V-05`).
- Confirmed exact `E-01..E-05` / `V-01..V-05` bijection, zero em/en dashes, zero line-number anchors, valid synced Mermaid diagram, and complete execution contract. No new issues introduced.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | high | in-scope | references | `ls tests/*selector*` confirmed `tests/test_selectors.py` is absent | Cited non-existent `tests/test_selectors.py` in `E-05`, `## Required tests / validation`, and `V-03`, which fails pytest collection on execution | low | fixed | Replaced with existing selector and reader test modules (`test_selector_resolver_matrix.py`, `test_selector_precedence_outcomes.py`, `test_selector_two_dialect_readers.py`, `test_artifact_meta_read.py`, `test_artifact_adopt.py`, `test_artifact_refs_rewrite.py`) |
| F-02 | high | in-scope | contracts | Verified `agent_workflows/artifact_naming.py` and `agent_workflows/artifact_meta.py` | Asserted wrong `parse_clustered` return fields (`set_id`, `order`, `id`, `facet`), omitted four `[0-9a-z]{6}` regexes in `artifact_naming.py`, and misattributed review front-matter parsing to `artifact_naming.py` | low | fixed | Specified actual `re.Match` groups (`set`, `nn`, `id6`, `slug`, `type`), enumerated all five regexes (`_CLUSTERED_RE`, `_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, `_IDENTITY_NO_SLUG_RE`), and placed review front-matter parsing in `artifact_meta.py` |
| F-03 | high | in-scope | scope | Verified `artifact_meta.parse_item_dependencies_field` calls `ipd_schema.parse_item_dependencies` and `25gob-ceh80` `E-02` owns `ipd_schema.py` | Demanded `executed:43bim-tox82` string dependency parsing inside `artifact_refs.py`, making `E-04`/`V-03` unreachable within `93day-tot39`'s `scope_paths` | low | fixed | Scoped `93day-tot39` to `artifact_refs.make_cite_matcher` (`PLAN-43bim-tox82`) and `artifact_meta` structured `item_dependencies` edge dicts + lineage, deferring string-form `executed:43bim-tox82` parsing to Order 02 (`25gob-ceh80`) |
| F-04 | medium | in-scope | references | Verified `.aw/records/plans/executed/...49hok-bak49...` and `.aw/records/specs/to-review/...76yeh-wib20...` | Described `49hok-bak49` (`metastore`) as pending though it is already `executed`, and omitted noting that governing spec `76yeh-wib20` is currently `to-review` | low | fixed | Updated `## Findings` to reflect `49hok-bak49` executed (`58saq-qas76`, `12fed-fuf45` pending) and added spec `76yeh-wib20` approval gate to `Execution contract` |
| F-05 | high | in-scope | executability | Verified `steps/r2-executability.md` and `steps/s7-finalize.md` execution-contract rules | Unconditionally instructed `aw ipd finalize 93day-tot39 --apply`, used legacy `Scope-Paths`, and omitted approval, prerequisite, worktree isolation, and never-push clauses | low | fixed | Replaced with complete five-clause execution contract with conditional runner vs. standalone finalize ownership and post-cutover `scope_paths` |
| F-06 | medium | in-scope | traceability | `aw ipd lint --phase author` exited 0 (`conforming`, 0 errors, 0 warnings, 0 advisories) | Missing qualified `76yeh-wib20` R/AC citations across checklist items, `IPD-Z603` suite-only advisory on `V-05`, and two `IPD-C802` em-dash advisories on the validation boilerplate | low | fixed | Added qualified `76yeh-wib20` citations to every `E-*`/`V-*`, named concrete units in `V-05`, scoped `ruff` to the 7 work files, and removed em dashes |
| F-07 | high | in-scope | security | Verified every ID site in `artifact_core.py`, `artifact_meta.py`, `artifact_adopt.py`, `artifact_refs.py`, and `selectors.py` | Omitted newline/ASCII whitespace safety in `normalize_artifact_id_lookup`, free-text hyphen/delimiter boundary details in `iter_artifact_ids_in_text`, `selectors._resolve_token_sqlite` dual path and fallback safety, `artifact_adopt._PROMPT_COMMENT_ID_RE` case-sensitivity and `\d{2,3}` width, and nine direct `ID6_RE` sites outside `artifact_meta.validate_id6` | low | fixed | Added explicit boundary, security, path-traversal, and per-site requirements across `E-01`, `E-03`, `E-04`, `V-01`, and `V-03` |
| F-08 | medium | in-scope | engineering | Verified `76yeh-wib20` R1 single-source definition requirement | Did not export unanchored pattern constants (`ID10_PATTERN`, `ID6_PATTERN`, `ARTIFACT_ID_PATTERN`) for zero-duplication reuse per `76yeh-wib20` R1, and omitted `is_valid_id10` and `global_artifact_ids` from `V-01`/`V-03` | low | fixed | Added exported pattern constants to `E-01`, wired `E-02`/`E-03` to import them, and expanded `V-01`/`V-03` evidence checks |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-01 | Should `artifact_naming.parse_clustered` keep returning `re.Match` with compatibility groups `set`/`nn`/`id6`/`slug`/`type` (F-02)? | Preserve `re.Match` and existing group names (`set`, `nn`, `id6`, `slug`, `type`) | Change `parse_clustered` to return a dict/NamedTuple with `set_id`/`order`/`id`/`facet` (breaks existing callers repo-wide) | spec `76yeh-wib20` R1 compatibility-key preservation + codebase verification | yes |
| D-02 | Where does string-form `Item-Dependencies` (`executed:43bim-tox82`) parsing belong (F-03)? | Keep string-form parsing in Order 02 (`25gob-ceh80` `ipd_schema.py`) and test structured edge dicts + `artifact_refs.make_cite_matcher` in `93day-tot39` | Widen `93day-tot39` `scope_paths` into `ipd_schema.py` (creates overlap with `25gob-ceh80`) | codebase verification + Set `artifact-ids` file partitioning | yes |
| D-03 | Which boundary and whitespace rules should `iter_artifact_ids_in_text` and `normalize_artifact_id_lookup` enforce (F-07)? | Use non-consuming `(?<!\w)` / `(?!\w)` with `ID10_PATTERN` before `ID6_PATTERN` in `iter_artifact_ids_in_text` and `raw.strip(" \t")` + `isascii()` in `normalize_artifact_id_lookup` | Use `(?<![0-9A-Za-z-])` (breaks filenames and `PLAN-43bim-tox82`) or bare `raw.strip()` (silently accepts trailing `\n`) | spec `76yeh-wib20` R4.1, R4.3, AC-1, AC-2 | yes |
| D-04 | Should `artifact_core.py` export unanchored pattern constants alongside `ID10_RE` (F-08)? | Export `ID10_PATTERN`, `ID6_PATTERN`, and `ARTIFACT_ID_PATTERN` from `artifact_core.py` | Duplicate regex bodies inside `artifact_naming`, `artifact_adopt`, `artifact_meta`, and `artifact_refs` | spec `76yeh-wib20` R1 single authoritative definition | yes |
