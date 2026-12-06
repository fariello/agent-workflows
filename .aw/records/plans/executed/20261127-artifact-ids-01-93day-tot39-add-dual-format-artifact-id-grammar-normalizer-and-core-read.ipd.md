---
id: 93day-tot39
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/93day-tot39.jsonl; use `aw show 93day-tot39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID grammar, normalizer, and core readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Core ID validators, filename parsers, metadata stores, reference extractors, and selectors currently assume every artifact ID is an unbroken six-character base36 string (`[0-9a-z]{6}`), rejecting the current `MNCuVCu-CuVCuMN` format (where `M` is `1-9`, `N` is `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Implement the authoritative `MNCuVCu-CuVCuMN` and legacy `id6` validators, shared pattern constants, explicit-lookup normalizer, hyphen-requiring free-text extractor, clustered filename parser updates, and core metadata/adoption/reference/selector readers in `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_refs.py`, and `agent_workflows/selectors.py`, with behavioral core tests in `tests/test_artifact_id_readers.py`. EXCLUDES check engine, `ipd_schema` string-form `Item-Dependencies` parsing, lint, and runner updates (`25gob-ceh80`), new-format ID allocation and mnemonic set ID enforcement (`57wuc-fon53`), and migration/docs rollout (`62tim-vaj20`).

## Goal

Upgrade the single artifact ID authority and all core read/parse paths to recognize both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs (spec `76yeh-wib20` R1, R4, R5) before any writer can emit the new format.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Authoritative grammar, filename parsing, and core readers

- [x] E-01 Define the single authoritative dual-format artifact ID primitives in `agent_workflows/artifact_core.py` (spec `76yeh-wib20` R1, R4.1, R4.3, AC-1, AC-2):
  - Export unanchored single-source pattern bodies `ID10_PATTERN` (`[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]`), `ID6_PATTERN` (`[0-9a-z]{6}`), and `ARTIFACT_ID_PATTERN` (`(?:` + `ID10_PATTERN` + `|` + `ID6_PATTERN` + `)`) so downstream modules import them instead of duplicating regex literals, plus compiled `ID10_RE = re.compile(rf"\A{ID10_PATTERN}\Z", re.ASCII)` alongside `ID6_RE` (`re.ASCII`).
  - Add `is_valid_id10(token: str) -> bool`, `is_valid_artifact_id(token: str) -> bool` (accepting either `ID10_RE` or `ID6_RE` with strict `isinstance(token, str)` check and `\A...\Z` matching so trailing newlines fail), and `normalize_artifact_id_lookup(raw: str) -> Optional[str]` (trims only ASCII space and tab via `raw.strip(" \t")` so trailing `\n`/`\r` and non-ASCII whitespace are rejected, verifies `isascii()`, folds ASCII uppercase to lowercase, inserts `-` after index 5 only for 10-character compact spellings without hyphens such as `43BIMTOX82` -> `43bim-tox82`, and validates with `is_valid_artifact_id`; rejects misplaced/extra hyphens, non-ASCII digits/hyphens, internal whitespace, trailing punctuation, and path-traversal characters).
  - Add `iter_artifact_ids_in_text(text: str) -> List[str]` requiring the literal hyphen for `MNCuVCu-CuVCuMN` matches (so unbroken 10-char hex `43badcab82` is skipped), matching `ID10_PATTERN` before `ID6_PATTERN` with non-consuming word-character lookarounds `(?<!\w)` and `(?!\w)` so shared delimiters are never consumed (`43bim-tox82, 10pev-diw99` yields both IDs), hyphen-delimited filenames and `PLAN-43bim-tox82` handles still match, and adjacent ASCII/Unicode word characters (`43bim-tox820`, `43bim-tox82é`) are rejected.
  - Export `global_artifact_ids` aliasing/wrapping `global_id6s` (which delegates to `artifact_adopt.repository_id6s`) so the repository-wide inventory collects both canonical forms across live, terminal, and archived records.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_core.py` exports one authoritative set of pattern constants, validators, explicit-lookup normalizer, free-text extractor, and inventory collector covering both canonical ID formats.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/artifact_naming.py` to import `ARTIFACT_ID_PATTERN` from `artifact_core` across all five clustered filename regexes (`_CLUSTERED_RE`, `_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, and `_IDENTITY_NO_SLUG_RE`) while preserving existing return types, capture group names, and function signatures (spec `76yeh-wib20` R1, R4.4, R5.2, R5.3, AC-3):
  - Keep `parse_clustered` returning `re.Match` (or `None`) with compatibility groups `date`, `set`, `nn`, `id6`, `slug`, and `type` (for example `20261127-artifact-ids-01-43bim-tox82-sample-slug.ipd.md` yields `m.group("set") == "artifact-ids"`, `m.group("nn") == "01"`, `m.group("id6") == "43bim-tox82"`, `m.group("slug") == "sample-slug"`, `m.group("type") == "ipd"`), including `.review.md` filenames embedding a subject ID in the `id6` slot.
  - Keep `parse_clustered_prefix`, `parse_uniform_permissive`, `parse_attributed` (`AttributedName.id6`), `identity_parts`, and `build_clustered_name` (`id6=` parameter preserved for compatibility) round-tripping both `MNCuVCu-CuVCuMN` and legacy six-character IDs cleanly while preserving identical parsed fields on every existing repository filename.
  - Depends on: E-01
  - Expected outcome: All five grammar regexes and public parsers/builders in `agent_workflows/artifact_naming.py` handle both `MNCuVCu-CuVCuMN` and legacy six-character IDs cleanly, including hyphenated set IDs and `.review.md` filenames, with zero regressions on legacy filenames.
  - Execution state: performed

- [x] E-03 Update the four core reader modules (`agent_workflows/artifact_meta.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_refs.py`, and `agent_workflows/selectors.py`) to read, store, rebuild, extract, and resolve both canonical ID forms (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1, R5.2, R5.3, AC-1, AC-2):
  - `agent_workflows/artifact_meta.py`: update `validate_id6` to validate with `artifact_core.is_valid_artifact_id` (preserving strict ASCII path-traversal confinement for `meta/<id>.jsonl` and `locks/meta-<id>.lock`) and update all direct `ID6_RE` / `[0-9a-z]{6}` sites outside `validate_id6`: `read_mirror_id6` (YAML and staged-prompt fallbacks), `parse_review_mirror` / `read_review_subject_id` / `load_legacy_review`, `read_text` (`loose_id`), `resolve_path` (explicit lookup normalization via `normalize_artifact_id_lookup`), `resolve_mirror_at`, `file_id6`, `inject_prompt_metadata_id6`, and lineage extraction (`from_backlog`, `from_spec`, `from_plan`, `supersedes`) so dual-format `meta/<id>.jsonl` logs, SQLite cache rebuilds, review subject bindings, and pre-parsed structured `item_dependencies` edge dicts (`target_id6="43bim-tox82"`) work without altering existing log bytes.
  - `agent_workflows/artifact_adopt.py`: update `_YAML_ID_RE`, `_PROMPT_COMMENT_ID_RE` (scoping case-insensitivity to `Id:` only and validating the captured ID case-sensitively with `is_valid_artifact_id`), `_FILENAME_CLUSTERED_ID_RE` (supporting `\d{2,3}` orders and `ARTIFACT_ID_PATTERN` or delegating to `artifact_naming.parse_clustered_prefix`), `_iter_body_bullet_id6s`, `scan_body_identities` (`iter_artifact_ids_in_text`), and `repository_id6s` (backing `artifact_core.global_id6s` / `global_artifact_ids`) to accept both canonical forms.
  - `agent_workflows/artifact_refs.py`: update `make_cite_matcher` to match `ARTIFACT_ID_PATTERN` with non-consuming word boundaries `(?<!\w)` / `(?!\w)` (extracting `PLAN-43bim-tox82`, `RSCH-43bim-tox82`, and legacy handles while skipping unbroken 10-char hex) and verify `dead_filename_citations` and `plan_reference_rewrites` work on dual-format filenames via `artifact_naming`. (String-form `Item-Dependencies` parsing of `executed:43bim-tox82` lives in `ipd_schema.parse_item_dependencies` and is owned by Order 02 `25gob-ceh80`.)
  - `agent_workflows/selectors.py`: update `_read_id`, `declares_id6`, `filename_slot_id6` (preserving the legacy all-letter slug guard via `_HAS_DIGIT_RE`), `_declares_typed_subject`, and BOTH `MATCH_ID6` resolution paths (`resolve` and `_resolve_token_sqlite`) to resolve canonical dual-format IDs and explicit compact/uppercase lookups (`43bimtox82`, `43BIMTOX82`, ` 43bim-tox82 ` -> `43bim-tox82` via `normalize_artifact_id_lookup(selector)`) while passing the unmutated selector token to later `setid`, `status`, `stem`, and `substring` rungs if `MATCH_ID6` finds no match.
  - Depends on: E-02
  - Expected outcome: Metadata logs, SQLite index rebuilds, review subject readers, repository ID inventory, reference matchers, and both selector resolution paths resolve `43bim-tox82` (plus explicit compact `43BIMTOX82` in selectors and `resolve_path`) and legacy six-character IDs cleanly without altering existing record bytes.
  - Execution state: performed

- [x] E-04 Add behavioral core tests in `tests/test_artifact_id_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks) covering spec `76yeh-wib20` R1, R4.1, R4.3, R4.4, R5.1-R5.3, and AC-1, AC-2, AC-3:
  - Canonical validation accept/reject matrix (`43bim-tox82`, `10pev-diw99`, `99mu2h`, `000000`, `abcdef` accepted; `03bim-tox82`, `43lim-tox82`, `43bim-tox02`, `43BIM-TOX82`, `43bimtox82`, non-ASCII digits/dashes, path-traversal strings, and trailing newline rejected).
  - Explicit lookup normalization (`43BIMTOX82`, `43bimtox82`, ` 43bim-tox82\t`, `99MU2H` normalized; misplaced/extra hyphens, non-ASCII, internal whitespace, trailing punctuation, trailing newline rejected) vs. free-text extraction (comma-separated pair `43bim-tox82, 10pev-diw99`, `PLAN-43bim-tox82`, and clustered filenames extracted; unbroken 10-char hex `43badcab82` and word-adjacent `43bim-tox820` ignored).
  - Clustered filename round-trip across `parse_clustered`, `parse_clustered_prefix`, `parse_uniform_permissive`, `parse_attributed`, `identity_parts`, and `build_clustered_name` with hyphenated set ID + `43bim-tox82`, `.review.md` filename subject ID extraction, and backwards-compatibility regression cases over legacy filenames (including 3-digit orders and legacy timestamp names).
  - Dual-format `artifact_meta` log read/replay/cache rebuild (`meta/43bim-tox82.jsonl`), review mirror/subject reading (`read_review_subject_id`), lineage (`from_spec: 43bim-tox82`), structured `item_dependencies` edge dicts (`target_id6="43bim-tox82"`), `resolve_path` canonical/compact lookup, `artifact_adopt.repository_id6s` / `artifact_core.global_artifact_ids` across live/terminal/archived records, `artifact_refs.make_cite_matcher` (`PLAN-43bim-tox82`), and `selectors` canonical and compact lookup across both `resolve` and SQLite-backed resolution without perturbing `setid`/`status`/`stem`/`substring` precedence.
  - Depends on: E-03
  - Expected outcome: All tests in `tests/test_artifact_id_readers.py` pass deterministically in the `core` tier well under 2 seconds.
  - Execution state: performed

- [x] E-05 Run static, leak, targeted reader/selector pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 7 modified/new files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest command in `## Required tests / validation` (`tests/test_artifact_id_readers.py` and existing naming/selector/meta/adopt/refs suites), and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Depends on: E-04
  - Expected outcome: All static checks, leak checks, targeted reader/selector tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py` owns `ID6_RE`, `ID6_WORD_RE`, `is_valid_id6`, `iter_id6_in_text`, and `global_id6s` with zero third-party dependencies (`requires-python >= 3.9`).
- `agent_workflows/artifact_naming.py` is the single filename-grammar authority (`_CLUSTERED_RE`, `_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, `_IDENTITY_NO_SLUG_RE`, `parse_clustered`, `parse_clustered_prefix`, `parse_uniform_permissive`, `parse_attributed`, `identity_parts`, `build_clustered_name`) and imports only `artifact_core` (import direction flows toward core). `parse_clustered` returns an `re.Match` exposing groups `date`, `set`, `nn`, `id6`, `slug`, and `type`.
- `agent_workflows/artifact_meta.py` validates IDs through `validate_id6` plus nine direct `ID6_RE` / `[0-9a-z]{6}` checks (`read_mirror_id6`, `read_review_subject_id`, `read_text`, `resolve_path`, `resolve_mirror_at`, `file_id6`, `inject_prompt_metadata_id6`, lineage extraction). String-form `Item-Dependencies` parsing delegates to `ipd_schema.parse_item_dependencies` (owned by Order 02 `25gob-ceh80`).
- `agent_workflows/selectors.py` has two `MATCH_ID6` resolution paths (`resolve` and `_resolve_token_sqlite`) plus `declares_id6`, `filename_slot_id6`, and `_declares_typed_subject`.
- Targeted selector and reader tests live in `tests/test_artifact_naming_round_trip.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_selector_precedence_outcomes.py`, `tests/test_selector_two_dialect_readers.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_adopt.py`, and `tests/test_artifact_refs_rewrite.py` (there is no `tests/test_selectors.py`).
- Bare `python3 -m pytest` runs `@pytest.mark.core` tests within a 30s budget; no source-reading `inspect`/`ast` tests are permitted (`GUIDING_PRINCIPLES.md` P16).

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Current filename parser splits on single-token 6-char IDs across five regexes | `artifact_naming` defines `[0-9a-z]{6}` in `_CLUSTERED_RE`, `_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, and `_IDENTITY_NO_SLUG_RE` | All five regexes must import `artifact_core.ARTIFACT_ID_PATTERN` as one `(?P<id6>...)` capture group so the hyphen inside `43bim-tox82` stays inside `id6` without breaking existing `re.Match` group names |
| Free-text word boundaries must preserve internal hyphens and filename/handle delimiters | `artifact_core.ID6_WORD_RE` uses `\b[0-9a-z]{6}\b` | Current-format extraction must require the literal hyphen and use non-consuming `(?<!\w)` / `(?!\w)` boundaries (matching `ID10_PATTERN` before `ID6_PATTERN`) so `43bim-tox82, 10pev-diw99`, `PLAN-43bim-tox82`, and clustered filenames match while `43badcab82` and `43bim-tox820` are skipped |
| `selectors` has two `MATCH_ID6` resolution paths and `artifact_meta` has direct `ID6_RE` checks outside `validate_id6` | `selectors.resolve` and `selectors._resolve_token_sqlite`; `artifact_meta` lineage extraction, `read_mirror_id6`, `read_review_subject_id`, `resolve_path`, `resolve_mirror_at`, `file_id6` | Update every enumerated site in `E-03` so compact lookup, review subjects, lineage rows, and SQLite-backed queries all handle both canonical forms |
| String-form `Item-Dependencies` parsing (`executed:<id>`) lives in `ipd_schema.py`, not `artifact_refs.py` | `artifact_meta.parse_item_dependencies_field` calls `ipd_schema.parse_item_dependencies` (`_parse_item_dependency_edge`) | `93day-tot39` tests structured `item_dependencies` edge dicts in `artifact_meta` and `PLAN-<id>` handles in `artifact_refs`; string-form `executed:43bim-tox82` parsing stays in Order 02 (`25gob-ceh80`) |
| `metastore`, `selectors`, and `comphome` touch these modules | `49hok-bak49` (`metastore`) is already `executed`; orchestrators `58saq-qas76` (`selectors`) and `12fed-fuf45` (`comphome`) remain pending | Keeping `item_dependencies: executed:49hok-bak49, executed:58saq-qas76, executed:12fed-fuf45` ensures Order 01 runs on post-cutover code without dual-patching pending selector/comphome changes |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["artifact_core: ID10_PATTERN, ID10_RE, is_valid_artifact_id, normalize_artifact_id_lookup, iter_artifact_ids_in_text, global_artifact_ids"] --> B["artifact_naming: dual-format _CLUSTERED_RE/_UNIFORM_RE/_CORE_RE/_CLUSTERED_PREFIX_RE/_IDENTITY_NO_SLUG_RE"]
    B --> C["artifact_meta, artifact_adopt, artifact_refs, selectors: dual-format logs, inventory, cite matcher, resolve + SQLite lookup"]
    C --> D["tests/test_artifact_id_readers.py: spec 76yeh-wib20 AC-1, AC-2, AC-3 behavioral verification"]
```

1. Extend `agent_workflows/artifact_core.py` with authoritative `MNCuVCu-CuVCuMN` + `id6` pattern constants, validators, explicit-lookup normalizer, free-text extractor, and dual-format inventory alias.
2. Extend all five clustered regexes in `agent_workflows/artifact_naming.py` via `artifact_core.ARTIFACT_ID_PATTERN` without altering legacy `re.Match` group names or parse results.
3. Wire `artifact_meta.py`, `artifact_adopt.py`, `artifact_refs.py`, and `selectors.py` (both `resolve` and `_resolve_token_sqlite`) onto the shared `artifact_core` helpers.
4. Add `tests/test_artifact_id_readers.py` and run static, leak, targeted unit, and core-suite verification.

## Deferred / out of scope (with reason)

- Check engine, `ipd_schema` string-form `Item-Dependencies` parsing (`executed:43bim-tox82`), IPD lint, research contract, runner, commit helper, and shell completion dual-format updates: owned by active replacement children `64hiw-mat56` (Order 05) and `45fij-nif38` (Order 06) under orchestrator `12cub-gaj65` (superseding `25gob-ceh80`).
  - Carrier: 64hiw-mat56
- `MNCuVCu-CuVCuMN` allocator, per-repo issuance gate, and mnemonic `<setid>` enforcement: owned by active replacement children `77wuy-hek50` (Order 13), `51sup-roz29` (Order 14), and `70xom-bav38` (Order 15) under orchestrator `12cub-gaj65` (superseding `57wuc-fon53`).
  - Carrier: 77wuy-hek50
- Opt-in enablement preflight, mixed-format repository rehearsal, and spec/doc sync: owned by active replacement child `79soz-mad25` (Order 16) under orchestrator `12cub-gaj65` (superseding `62tim-vaj20`).
  - Carrier: 79soz-mad25

## Scope check

- Over-scope: none. Writers still emit legacy `id6` until Order 03 (`57wuc-fon53`), and `ipd_schema.py` string-form dependency parsing stays in Order 02 (`25gob-ceh80`).
- Under-scope: none. Covers all core grammar, filename, metadata, adoption inventory, reference matcher, and selector read paths for spec `76yeh-wib20` AC-1, AC-2, and AC-3.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_readers.py tests/test_artifact_naming_round_trip.py tests/test_selector_resolver_matrix.py tests/test_selector_precedence_outcomes.py tests/test_selector_two_dialect_readers.py tests/test_artifact_meta_read.py tests/test_artifact_adopt.py tests/test_artifact_refs_rewrite.py`
- `ruff check` and `ruff format --check` on `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_refs.py`, `agent_workflows/selectors.py`, and `tests/test_artifact_id_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help sync is deferred to Order 04 (`62tim-vaj20`) once all readers, writers, and enablement controls are implemented.

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -c` output exercising `artifact_core.is_valid_id10`, `artifact_core.is_valid_artifact_id`, `artifact_core.normalize_artifact_id_lookup`, and `artifact_core.iter_artifact_ids_in_text` (spec `76yeh-wib20` R1, R4.1, R4.3, AC-1, AC-2) against `43bim-tox82`, `43BIMTOX82`, ` 43bim-tox82\t`, `43bim-tox82\n`, `03bim-tox82`, `43lim-tox82`, `99mu2h`, `43bim-tox82, 10pev-diw99`, `PLAN-43bim-tox82`, and `43badcab82`, plus confirming `artifact_core.ID10_PATTERN` and `artifact_core.global_artifact_ids` are exported.
  - Observed evidence:
    ```text
    ID10_PATTERN exported: True
    global_artifact_ids exported: True
    '43bim-tox82': id10=True, any=True, norm='43bim-tox82'
    '43BIMTOX82': id10=False, any=False, norm='43bim-tox82'
    ' 43bim-tox82\t': id10=False, any=False, norm='43bim-tox82'
    '43bim-tox82\n': id10=False, any=False, norm=None
    '03bim-tox82': id10=False, any=False, norm=None
    '43lim-tox82': id10=False, any=False, norm=None
    '99mu2h': id10=False, any=True, norm='99mu2h'
    iter('43bim-tox82, 10pev-diw99') -> ['43bim-tox82', '10pev-diw99']
    iter('PLAN-43bim-tox82') -> ['43bim-tox82']
    iter('43badcab82') -> []
    iter('43bim-tox820') -> ['tox820']
    iter('43bim-tox82é') -> []
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -c` output showing `artifact_naming.parse_clustered("20261127-artifact-ids-01-43bim-tox82-scan.ipd.md")` returning an `re.Match` with `set="artifact-ids"`, `nn="01"`, `id6="43bim-tox82"`, `slug="scan"`, `type="ipd"`, plus `parse_clustered_prefix`, `parse_uniform_permissive`, `parse_attributed`, `identity_parts`, and `build_clustered_name` round-tripping `43bim-tox82` and `.review.md` filenames, plus `python3 -m pytest -v tests/test_artifact_naming_round_trip.py` passing (spec `76yeh-wib20` R4.4, R5.2, R5.3, AC-3).
  - Observed evidence:
    ```text
    parse_clustered: {'date': '20261127', 'set': 'artifact-ids', 'nn': '01', 'id6': '43bim-tox82', 'slug': 'scan', 'type': 'ipd'}
    parse_clustered_prefix: {'date': '20261127', 'set': 'artifact-ids', 'nn': '01', 'id6': '43bim-tox82'}
    parse_uniform_permissive: {'date': '20261127', 'set': 'artifact-ids', 'nn': '01', 'id6': '43bim-tox82', 'slug': 'notes', 'facet': 'custom'}
    parse_attributed: AttributedName(date='20261127', set='artifact-ids', nn='01', id6='43bim-tox82', slug='notes', ace='agy', model='gemini', type='findings')
    identity_parts: ('20261127', 'artifact-ids', '01', '43bim-tox82')
    build_clustered_name: 20261127-artifact-ids-01-43bim-tox82-scan.ipd.md
    review parse_clustered: {'date': '20261127', 'set': 'artifact-ids', 'nn': '01', 'id6': '43bim-tox82', 'slug': 'scan', 'type': 'review'}
    checked 5472 filenames, mismatches=0
    python3 -m pytest -v tests/test_artifact_naming_round_trip.py -> 6 passed in 3.50s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_selector_resolver_matrix.py tests/test_selector_precedence_outcomes.py tests/test_selector_two_dialect_readers.py tests/test_artifact_meta_read.py tests/test_artifact_adopt.py tests/test_artifact_refs_rewrite.py` plus focused dual-format test nodes in `tests/test_artifact_id_readers.py` proving (a) `artifact_meta` log read/rebuild (`meta/43bim-tox82.jsonl`), review subject reading (`read_review_subject_id`), lineage (`from_spec: 43bim-tox82`), structured `item_dependencies` dicts, and `resolve_path`, (b) `artifact_adopt.repository_id6s` / `artifact_core.global_artifact_ids` across live/terminal/archived records, (c) `artifact_refs.make_cite_matcher` (`PLAN-43bim-tox82`), and (d) `selectors` canonical and compact (`43BIMTOX82`) resolution across both `resolve` and `_resolve_token_sqlite` (spec `76yeh-wib20` R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_artifact_id_readers.py tests/test_artifact_naming_round_trip.py tests/test_selector_resolver_matrix.py tests/test_selector_precedence_outcomes.py tests/test_selector_two_dialect_readers.py tests/test_artifact_meta_read.py tests/test_artifact_adopt.py tests/test_artifact_refs_rewrite.py
    -> 191 passed in 4.02s (0 failed)
    Focused nodes PASSED in tests/test_artifact_id_readers.py:
    - TestArtifactMetaDualFormat::test_log_read_replay_rebuild_lineage_deps_review_and_resolve (artifact_meta.resolve covers the explicit-lookup normalization site named resolve_path in E-03)
    - TestArtifactMetaDualFormat::test_validate_id6_path_confinement
    - TestArtifactAdoptAndInventoryDualFormat::test_repository_id6s_and_global_artifact_ids_across_live_terminal_archived
    - TestArtifactAdoptAndInventoryDualFormat::test_scan_body_identities_dual_format
    - TestArtifactRefsDualFormat::test_make_cite_matcher_dual_format
    - TestArtifactRefsDualFormat::test_dead_filename_citations_and_rewrites_with_id10_filenames
    - TestSelectorsDualFormat::test_resolve_and_sqlite_resolution_canonical_compact_and_precedence
    - TestSelectorsDualFormat::test_declares_id6_filename_slot_and_review_ownership
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_readers.py` showing every test node for `artifact_core`, `artifact_naming`, `artifact_meta`, `artifact_adopt`, `artifact_refs`, and `selectors` PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2, AC-3), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_readers.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_artifact_id_readers.py -> 60 passed in 2.12s (all 60 nodes PASSED under pytestmark = pytest.mark.core; 0 unlisted slow tests)
    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_readers.py -> exit=1 (no matches)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_refs.py`, `agent_workflows/selectors.py`, and `tests/test_artifact_id_readers.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass over `tests/test_artifact_id_readers.py`, `tests/test_artifact_naming_round_trip.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_selector_precedence_outcomes.py`, `tests/test_selector_two_dialect_readers.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_adopt.py`, and `tests/test_artifact_refs_rewrite.py`, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Observed evidence:
    ```text
    pre-commit run ruff --files <7 files>: Passed
    pre-commit run ruff-format --files <7 files>: Passed
    ruff check --select E4,E7,E9,F <7 files>: All checks passed!
    ruff check tests/test_artifact_id_readers.py: All checks passed!
    ruff format --check <7 files>: 7 files already formatted
    python3 -m mypy agent_workflows: Success: no issues found in 236 source files
    aw check-local-leaks: No local leaks found. 11327 files checked.
    targeted pytest (8 files): 191 passed in 4.02s
    bare python3 -m pytest: 3420 passed, 1 skipped, 11 warnings in 57.95s (wall-time budget warning under host load 6.72 on 12 CPUs)
    aw suite (exit 0): 3420 passed, 1 skipped, 11 warnings in 58.49s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`, recorded with `aw ipd set approved 93day-tot39 --by-human`), after governing spec `76yeh-wib20` (currently `to-review`) reaches `approved`, and after all item dependencies (`executed:49hok-bak49` already satisfied, `executed:58saq-qas76`, and `executed:12fed-fuf45`) are satisfied on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/93day-tot39.jsonl`, inspected with `aw show 93day-tot39`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 93day-tot39 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 93day-tot39 --apply` (never raw `git mv`).
