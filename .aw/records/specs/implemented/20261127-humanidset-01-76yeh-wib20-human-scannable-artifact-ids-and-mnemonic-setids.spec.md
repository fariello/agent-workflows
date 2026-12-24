---
id: 76yeh-wib20
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/76yeh-wib20.jsonl; use `aw show 76yeh-wib20`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Human-scannable artifact identifiers and mnemonic set IDs

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Purpose

Agent Workflows uses stable artifact identifiers across filenames, metadata logs, citations, dependencies, reviews, and command-line interface (CLI) selectors. Current six-character base36 identifiers (`id6`, using ASCII digits `0-9` and lowercase letters `a-z`, `[0-9a-z]{6}`) are hard to scan and hold in short-term memory. In addition, several artifact creators currently copy an artifact's own `id6` (or a source backlog item's `id6`) into the filename `<setid>` slot instead of a readable topic label: at review HEAD `dba9f05aa`, 922 of 5,186 clustered records in `.aw/records/` carry `set == id6` (833 of 1,383 backlog items via `agent_workflows/backlog.py::run_new`, 43 of 51 specs via `agent_workflows/specs.py::run_new`, 16 of 24 prompts via `agent_workflows/prompts.py::_resolve_set_id`, 1 of 1 release via `agent_workflows/releases.py::_create_release_preview`, plus 14 reviews, 13 walkthroughs, 1 roadmap, and 1 plan), and 240 additional plans and reviews carry a digit-leading six-character ID copied from another artifact into `<setid>`.

This specification defines two reinforcing contracts for newly authored artifacts while preserving every previously issued artifact identifier, legacy filename, and append-only metadata log:

1. A human-scannable artifact identifier format (`id10`, shape `MNCuVCu-CuVCuMN`, where `M` is `1-9`, `N` is `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`) that frames two pronounceable letter triplets between two-digit numbers and separates them with a literal ASCII hyphen.
2. A mnemonic `<setid>` contract that requires newly created sets and newly created standalone artifacts (specs, backlog items, prompts, releases, plans, research reports, walkthroughs, roadmaps, and `--to-id6` renames) to use a short, letter-first human-readable topic slug (for example `metastore`, `artifact-ids`, or `installmore`) and never an artifact identifier or random token.

## Scope

This specification governs stable artifact identifiers (`id10` and legacy `id6`) and `<setid>` values across all tracked `.aw/records/` trees (plans, specifications, backlog items, research reports, prompts, reviews, releases, walkthroughs, and roadmaps), CLI lookup and creation commands, filename parsing, metadata storage and validation, hooks, runner selectors, and opt-in repository rollout.

## Non-goals

- Changing non-artifact identifier classes: run IDs, attempt IDs, session IDs, Git commit hashes, and artifact-local checklist or question IDs (`E-01`, `V-01`, `OQ-01`) retain their own contracts.
- Bulk rekeying of existing artifacts or rewriting historical filenames, typed citations, or prior append-only bytes in `.aw/records/meta/<id>.jsonl`.
- Renaming persisted, wire, JSON, environment, or regex compatibility keys (such as `id6`, `target_id6`, `AW_ITEM_ID6`, or `parse_clustered` group `id6`).
- Changing the cross-type shared-topic semantics of `<setid>` or type-scoped resolution defined by spec `53kus-woy60` (`N1`).
- Enabling `id10` issuance automatically during bare `aw migrate` or tying `id10` enablement to a `CURRENT_METADATA_SCHEMA` bump; existing repositories adopt `id10` only by explicit opt-in.
- Providing distributed lock coordination across independent Git clones of a repository.

## Dependencies and related specifications

- **Extends `39zak-xis24` (`uniform-artifact-naming-grammar.spec.md`, `implemented`)**: extends the `<id>` filename slot in `YYYYMMDD-<setid>-NN-<id>-<slug>.<type>.md` (and research's `.<model>.<kind>.md` core) to accept both `id10` and `id6`, and replaces its standalone-singleton `setid == id6` default for post-cutover artifacts while preserving closed facets and 2-or-3-digit `NN`.
- **Extends `53kus-woy60` (`setid-shared-topic-label-and-type-scoped-resolution.spec.md`, `implemented`)**: preserves cross-type topic sharing (`N1`), type-scoped resolution, and configurable `<setid>` length policy (`N8`, `.aw/config/project.json` `setids` and `cutovers.setid_length`) while adding letter-first mnemonic syntax and no-artifact-ID rules for new `<setid>` values.
- **Depends on `45xew-rij49` (`artifact-metadata-store.spec.md`, `implemented`)**: builds on the metadata-v2 store (`.aw/records/meta/<id>.jsonl`, two-key YAML front-matter mirror `id`/`status`, review YAML mirror `subject`/`subject_type`, and SQLite index cache) without bumping `CURRENT_METADATA_SCHEMA`.
- **Preserves `24koj-nax18` (`prompt-purity-lint.spec.md`, `implemented`)**: prompt artifacts continue to store their canonical ID inside the leading `<!-- aw-prompt: ... -->` metadata comment rather than visible Markdown bullets.
- **Conforms to `72wad-nit19` (`spec-requirement-id-convention-and-trace-contract.spec.md`, `implemented`)**: declares traceable requirement IDs (`R1`-`R6`) and acceptance criteria (`AC-1`-`AC-8`) in separate namespaces.
- **Release gate**: none (`blocks_release` is unset on `76yeh-wib20`).

## Entity model

```mermaid
erDiagram
    REPOSITORY ||--o{ ARTIFACT : owns
    REPOSITORY ||--o{ SET : organizes
    SET ||--o{ ARTIFACT : groups
    ARTIFACT ||--|| METADATA_LOG : appends
    ARTIFACT ||--o{ REFERENCE : cites
```

## Requirements

### R1. Canonical artifact identifier forms

Agent Workflows must recognize two canonical artifact identifier forms:

| Form | Use | Pattern |
| --- | --- | --- |
| Current (`id10`) | Newly issued artifact identifiers on fresh `aw install` repositories and on existing repositories that opt in | `MNCuVCu-CuVCuMN` |
| Legacy (`id6`) | Existing and imported six-character artifact identifiers, and fallback issuance when `artifact_ids.issuance_mode` is absent, malformed, or paused | `[0-9a-z]{6}` |

In the current (`id10`) format:

- `M` must be an ASCII digit in `1-9` (preventing leading zeros `00` through `09`).
- `N` must be an ASCII digit in `0-9`.
- `Cu` must be a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`, 20 characters).
- `V` must be a lowercase ASCII vowel (`aeiou`, 5 characters).
- The separator must be one ASCII hyphen-minus (`-`, U+002D) between the two five-character halves.
- The resulting identifier has 10 alphanumeric characters, 11 display characters, and 32,400,000,000 possible values (`90 * 2000 * 2000 * 90`, about 14.88 times the base36 six-character keyspace of `36^6 = 2,176,782,336`).

Canonical validators must enforce exact ASCII, case-sensitive whole-string matching (`re.ASCII` with `\A...\Z`, never `$` which matches a trailing newline) against these pattern bodies:

```regex
\A[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]\Z
\A[0-9a-z]{6}\Z
```

Agent Workflows must maintain one authoritative format definition (compiled validators and unanchored pattern constants for composition) in `agent_workflows/artifact_core.py` and import it everywhere instead of duplicating regex literals. Existing persisted, wire, JSON, regex-group, and environment compatibility keys (such as `id6`, `target_id6`, `AW_ITEM_ID6`, and `parse_clustered` group `id6`) must remain readable under their existing names and must accept either canonical form once dual-format readers are in place.

### R2. Mnemonic set identifier contract

Mnemonic `<setid>` enforcement is governed by a per-repository `mnemonic_setid` cutover independently of `id10` opt-in issuance, so mnemonic set IDs apply to newly created artifacts even while a repository issues `id6` identifiers or pauses `id10` issuance. Every newly created `<setid>` across all tracked artifact creators (`aw specs new`, `aw backlog new`, `aw ipd scaffold`, `aw prompts new`, `aw releases new`, `aw research new`/`new-comparison`, `aw walkthrough new`, `aw group`, and `aw rename --to-id6` or `--set`) must satisfy all of the following rules:

1. **Letter-first mnemonic syntax (MUST)**: a new `<setid>` must start with a lowercase ASCII letter and contain only lowercase ASCII letters, ASCII digits, and single internal hyphens (`\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z` with `re.ASCII`). Single-character letter-first set IDs (length 1) remain syntactically valid for compatibility with existing tests and short labels.
2. **Length limits (SHOULD / MUST)**: new `<setid>` values should be 2 to 14 characters long (and auto-derived mnemonics must target 2 to 14 characters so callers who omit `--set` do not receive spurious length warnings). Lengths above the configured warning threshold (default 14, up to the maximum default 24) must warn (`check.setid-length-warn`), and lengths above the configured maximum (default 24) must be refused (`check.setid-length-error`), honoring the repository's existing `setids` policy in `.aw/config/project.json`.
3. **No artifact ID in `<setid>` (MUST)**: authoring commands and post-cutover validators must refuse any new `<setid>` that equals the artifact's own identifier, matches the current `id10` format, or matches any issued artifact identifier in the repository inventory.
4. **Automatic mnemonic derivation for standalone creators (MUST)**:
   - `aw specs new` must accept an explicit `--set <mnemonic>` or, when omitted, derive a deterministic letter-first mnemonic from `--slug` or `--title` rather than writing the spec's own artifact ID into `<setid>`.
   - `aw backlog new`, `aw prompts new`, `aw releases new`, and `aw rename --to-id6` (when `--set` is omitted) must likewise derive a deterministic letter-first mnemonic from their slug, title, summary, or version rather than copying or falling back to an artifact ID.
   - `aw ipd scaffold` (including `--from-backlog`) must reject an explicit `--set` that violates rules 1 through 3 and must never copy a backlog item's artifact ID into `<setid>`.
   - Deterministic derivation must lowercase and kebab-normalize the input, drop or prefix non-letter leading characters so the result starts with `[a-z]`, clamp cleanly to at most 14 characters without a trailing hyphen, fall back to a deterministic letter-first token when no letters remain, and disambiguate deterministically if the candidate collides with an issued repository artifact ID.
5. **Syntactic disjointness (invariant)**: because every `id10` begins with two digits (`10`-`99`) and every new `<setid>` begins with a lowercase ASCII letter (`a`-`z`), newly minted `id10` values and newly created mnemonic `<setid>` values can never collide syntactically.
6. **Legacy grandfathering and inherited join keys (MUST)**:
   - Grandfathering is per artifact against `cutovers.mnemonic_setid` in `.aw/config/project.json` (registered in `config.KNOWN_FEATURE_CUTOVERS` via the single existing cutover resolver and stamper, failing open when unstamped to match `cutovers.setid_length`).
   - Pre-cutover artifacts whose `<setid>` is a legacy six-character ID or starts with a digit must remain valid on read, check, index rebuild, status transitions, and non-`--set` renames (for example `--slug` or `--order` renames); supplying a new explicit `--set` on rename or regroup must satisfy rules 1 through 3.
   - Derived companion records whose filename intentionally copies a subject artifact's `<setid>` as a join key (specifically `.review.md` records and walkthroughs targeting a grandfathered pre-cutover artifact) must remain valid when inheriting that subject's grandfathered `<setid>`.
   - Cross-type sharing of a valid mnemonic `<setid>` (for example a spec, backlog item, plan set, review, and walkthrough sharing `artifact-ids`) must remain valid per spec `53kus-woy60` (`N1`).

### R3. Allocation, uniqueness, and concurrency

1. **Uniform CSPRNG generation (MUST)**: new `id10` values must be drawn uniformly from the full `MNCuVCu-CuVCuMN` alphabet using `secrets.choice` (cryptographically secure pseudorandom number generator, CSPRNG), with an injectable random-number generator (RNG) parameter for deterministic unit testing.
2. **Repository-wide occupancy check (MUST)**: allocation must check each candidate against the repository-wide occupied ID inventory, including live, terminal (`executed`, `done`, `implemented`, `shipped`), superseded, parked, and archived artifacts, metadata logs under `.aw/records/meta/`, and uncommitted on-disk artifacts across sibling linked Git worktrees of the same repository checkout.
3. **Cross-worktree allocation locking (MUST)**: allocation and record creation (`artifact_meta.create`) must execute together inside one repository-scoped allocation lock located under the shared checkout control root (visible to all linked worktrees of the same repository), acquired with bounded non-blocking polling via `platform_lock.acquire` (never an unbounded `blocking=True` wait and never coupled to the full-suite `main`-publish integration lock). Holding the lock across both occupancy scanning and atomic record creation prevents time-of-check to time-of-use (TOCTOU) duplicate-ID races across concurrent worktree writers.
4. **Bounded retry and explicit exhaustion failure (MUST)**: on candidate collision, the allocator must retry with a fresh candidate up to a finite, bounded retry budget; if the budget is exhausted (or the allocation lock wait expires), it must fail explicitly with a structured error without creating or modifying any record or metadata log.
5. **Interruption and dry-run safety (MUST)**: an interrupted creation or retry must leave at most one created artifact record (and its companion metadata log) on disk, must not leave partial files, and must not rely on a persisted reservation file that can orphan a claimed ID on crash. Dry-run and preview invocations (without `--apply`) must write no files and claim no ID.

### R4. Lookup, normalization, and free-text extraction

1. **Explicit ID lookup (MUST)**: CLI selectors, ID-specific flags, and direct lookup APIs must accept both canonical forms (`id10` and `id6`), trim surrounding ASCII horizontal whitespace (spaces and tabs only, never newlines or control characters), fold ASCII uppercase to lowercase, and accept the compact 10-character spelling of `id10` (`43bimtox82` -> `43bim-tox82`) by inserting a literal hyphen after character 5 and validating against the `id10` pattern. Misplaced hyphens, extra hyphens, non-ASCII characters (including Unicode dashes or non-ASCII digits), internal whitespace, newlines, control characters, and trailing punctuation must be rejected as IDs. When a selector token fails ID normalization in a multi-kind selector lookup (`selectors.resolve`), the original unmutated token must pass through unchanged to `setid`, `status`, `stem`, and `substring` resolution.
2. **Canonical serialization (MUST)**: all written records, filenames, typed references (such as `item_dependencies`, `from_spec`, `from_backlog`, `from_plan`, `supersedes`, `blocks_release`, `target_id`, `reviews_spec`, `carrier`, and review `subject`), metadata logs, JSON outputs, and emitted IDs must use lowercase canonical form with the literal hyphen preserved for `id10`.
3. **Free-text extraction (MUST)**: free-text reference extractors must require the literal hyphen for `id10` so unbroken 10-character hexadecimal strings (such as `43badcab82` or short Git hashes) never false-match. Boundary detection must use non-consuming ASCII token boundaries (`(?<!\w)` and `(?!\w)` with `re.ASCII`) so shared delimiters (such as commas in `43bim-tox82, 10pev-diw99`) and hyphen-delimited contexts (such as filenames and `PLAN-43bim-tox82`) match cleanly while adjacent alphanumeric characters (such as `x43bim-tox82` or `43bim-tox820`) do not. Matching `id10` before `id6` prevents partial matches, and every extracted shape match must still be resolved against the repository inventory before acting on it.
4. **Filename parsing (MUST)**: `agent_workflows/artifact_naming.py` (`parse_clustered`, `_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, `_IDENTITY_NO_SLUG_RE`, `identity_parts`, and `parse_attributed`) must capture the full `MNCuVCu-CuVCuMN` token (including its internal hyphen) as the single identity field alongside hyphenated `<setid>` values and 2-or-3-digit `NN` order numbers, while preserving existing compatibility `re.Match` group names (`date`, `set`, `nn`, `id6`, `slug`, `type`). For example, `parse_clustered("20261127-artifact-ids-01-43bim-tox82-sample-slug.ipd.md")` must yield `date="20261127"`, `set="artifact-ids"`, `nn="01"`, `id6="43bim-tox82"`, `slug="sample-slug"`, and `type="ipd"`.

### R5. Storage, history, and backwards compatibility

1. **Metadata-v2 storage and path confinement (MUST)**: every artifact must carry its single canonical ID (`id10` or `id6`) in its metadata log path under the repository metadata store (`.aw/records/meta/<id>.jsonl`), its in-file front-matter mirror (two-key YAML `id:`/`status:` mirror on log-backed records, leading `<!-- aw-prompt: ... -->` comment on prompts, or legacy `- Id:` bullet on pre-cutover records), and its filename identity slot. Metadata-log and per-record lock path builders (`artifact_meta.validate_id6`) must enforce exact canonical ASCII validation so no path separator, traversal sequence, control character, or trailing newline can reach the filesystem.
2. **Legacy preservation (MUST)**: existing six-character IDs, artifact basenames (absent an explicit rename), typed references, and prior append-only bytes in `.aw/records/meta/<id6>.jsonl` must remain unchanged across rollout, status-directory transitions, and index rebuilds.
3. **Review records and mirrors (MUST)**: review filenames (`YYYYMMDD-<setid>-NN-<subject-id>-<slug>.review.md`) and review front-matter mirrors (YAML `subject:` / `subject_type:` and legacy `- Subject-Id:`) must accept and resolve both legacy `id6` and current `id10` subject identifiers.

### R6. Phased opt-in rollout and pause safety

```mermaid
flowchart TD
    A["Install dual-format readers"] --> B{"Fresh aw install without existing project.json or legacy records?"}
    B -->|Yes| C["Stamp artifact_ids.issuance_mode = id10"]
    B -->|No (existing repo)| D["Keep id6 fallback or existing setting; run enablement preflight to opt in"]
    D --> E{"Preflight prerequisites ready?"}
    E -->|No| F["Refuse enablement; keep id6 issuance mode"]
    E -->|Yes| G["Explicitly enable id10 issuance mode"]
    C --> H["Mint MNCuVCu-CuVCuMN (id10) artifact IDs"]
    G --> H
    H --> I{"Pause id10 issuance?"}
    I -->|Yes| J["Revert issuance mode to id6; keep dual-format reads and mnemonic set IDs"]
    I -->|No| H
```

1. **Readers before writers (MUST)**: dual-format readers across all tracked record trees, checks, linters, hooks, selectors, and runners must ship before `id10` issuance can be enabled.
2. **Fresh-install default, existing-repository opt-in, and safe fallback (MUST)**: a fresh `aw install` into a repository without an existing `.aw/config/project.json` and without legacy records must stamp `artifact_ids.issuance_mode = "id10"` in committed repository policy. Existing repositories remain opt-in via committed repository policy in `.aw/config/project.json` or an explicit `aw migrate artifact-ids --apply --preview-token <token>` step, and must never be flipped silently by reinstalling, by bare `aw migrate`, or by a `CURRENT_METADATA_SCHEMA` bump. When `artifact_ids.issuance_mode` is absent in `.aw/config/project.json`, issuance must fall back to `id6`; a malformed `artifact_ids` section or issuance-mode value must warn and fall back safely to `id6` rather than enabling `id10`.
3. **Fail-closed preflight and stale-preview refusal (MUST)**: enablement preflight must run preview-only by default, verify concrete readiness conditions (metadata store at current schema, dual-format reader support active, writable repository config, clean lock acquisition, and repository layout/worktree checks), report planned config changes with a state-bound preview token, and refuse apply without mutating `.aw/config/project.json` if prerequisites fail or the repository state changed after preview.
4. **Pause safety (MUST)**: pausing or disabling `id10` issuance after one or more `id10` artifacts exist must revert *future* mints to `id6` while keeping all already-issued `id10` artifacts readable, checkable, lintable, and resolvable, and keeping R2 mnemonic `<setid>` enforcement active.

## Security and failure modes

- **Path traversal and injection**: because canonical IDs appear directly in `.aw/records/meta/<id>.jsonl`, `.aw/state/locks/meta-<id>.lock`, artifact filenames, and worktree lane names (`aw/lane/<id>`), every validator and path builder must reject `/`, `\`, `..`, NUL, control characters, trailing newlines, and non-ASCII lookalikes via exact `\A...\Z` ASCII matching.
- **Newline injection in lookup**: explicit ID lookup trims only ASCII spaces and tabs (`" \t"`), never `\n` or `\r`, preventing multi-line values from passing validation.
- **Lock contention and deadlock avoidance**: cross-worktree allocation uses bounded non-blocking polling on a dedicated checkout-control-root lock rather than `blocking=True` or the long-running `main`-publish integration lock, so a stuck process produces a bounded refusal instead of hanging a runner lane.
- **Safe failure on malformed config or exhausted retries**: malformed `.aw/config/project.json` issuance settings warn and fall back to `id6`; exhausted retry budgets and failed preflight checks exit nonzero without modifying `.aw/config/project.json`, records, or metadata logs.

## Decisions

| ID | Decision | Alternatives rejected | Rationale | Irreversible? |
| --- | --- | --- | --- | --- |
| D-1 | Use `MNCuVCu-CuVCuMN` (`43bim-tox82`, `id10`) with `M` in `1-9`, `N` in `0-9`, `Cu` excluding `l`, `V` in `aeiou`, and a literal hyphen | Base36 `id8`/`id10`, ULID/UUID prefixes, Crockford base32, dictionary word pairs | Two pronounceable CVC syllables improve human scanning and short-term recall; excluding `l` avoids `1`/`l` confusion; leading `10`-`99` guarantees syntactic disjointness from letter-first `<setid>`; 5+5 hyphenated shape is prefix-disjoint from 6-character `id6` in filenames and avoids 10-character hex collisions in free text; 32.4B keyspace is ~14.88x base36 `id6`. | **Yes** (once any repository enables and mints an `id10`, the format is permanent for readers) |
| D-2 | Permanent dual-format coexistence (`id10` + `id6`) with no bulk rekeying | Rekeying existing `id6` records to `id10` | Preserves immutable cross-file citations, Git history, and append-only `meta/<id6>.jsonl` bytes without a high-risk corpus rewrite. | No (a separate opt-in rekey tool could be built later, though not planned) |
| D-3 | Keep existing wire, schema, JSON, env, and regex-group compatibility names (`id6`, `target_id6`, `AW_ITEM_ID6`, `parse_clustered` group `id6`) | Renaming all persisted/API keys to `artifact_id` | Avoids breaking every internal caller, hook, test, and external consumer in one flag day while allowing values to carry either canonical form. | No |
| D-4 | Accept compact 10-character spelling (`43bimtox82`) only in explicit ID lookup and require the literal hyphen in free-text extraction and serialization | Accepting hyphenless `id10` in free text, or rejecting compact spelling everywhere | Gives humans low-friction CLI typing while guaranteeing unbroken 10-character hex strings (like `43badcab82`) never false-match in prose or logs. | No |
| D-5 | Decouple mnemonic `<setid>` enforcement (`cutovers.mnemonic_setid`) from opt-in `id10` issuance (`artifact_ids.issuance_mode`) | Gating mnemonic `<setid>` behind `id10` enablement | Mnemonic set IDs fix an active readability defect (922 `set == id6` records at HEAD `dba9f05aa`) immediately even under `id6`, and must remain active if `id10` issuance is paused. | No |
| D-6 | Default fresh `aw install` repositories (without existing `project.json` or legacy records) to `id10`, keep existing repositories opt-in outside bare `aw migrate` and `CURRENT_METADATA_SCHEMA`, and retain `id6` as the absent/malformed fallback | Bumping `CURRENT_METADATA_SCHEMA` to 3, auto-enabling in bare `aw migrate`, or flipping absent config default from `id6` to `id10` | New repositories get human-scannable `id10` identifiers immediately across all install presets, while existing repositories staying on `id6` remain valid and unaffected without forced adoption (amended per backlog item `81cav-zok56`). | **Yes, per `id10`-enabled repo** (pausing reverts future mints to `id6` only; already-minted `id10` records remain permanent) |

## Honest limits

- **No coordination across independent clones**: the checkout-control-root allocation lock coordinates writers across linked Git worktrees of the *same* local checkout only. Independent clones on separate machines or CI runners cannot share a local lock and rely on the 32.4-billion uniform keyspace (~180,000 artifacts before a 50% birthday collision probability; ~0.0015% at 1,000 artifacts).
- **No semantic check of mnemonic quality**: syntax and no-artifact-ID checks stop random IDs from entering `<setid>`, but tooling cannot judge whether a chosen letter-first string (such as `misc` or `temp`) is genuinely descriptive to a human.
- **Pause is not rollback**: pausing `id10` issuance stops future `id10` mints, but any `id10` artifacts already created stay permanent; dual-format readers remain required for that repository indefinitely.
- **Preflight checks only the local environment**: enablement preflight verifies the local repository and installed `agent_workflows` version, not whether every collaborator or external CI job has upgraded to a dual-format build before `id10` artifacts are pushed.
- **Conservative-superset collision pool**: repository-wide ID scanning for minting intentionally over-collects quoted IDs from document bodies (matching `artifact_core.global_id6s`); this is safe for minting (costing at most one extra draw) and must never be used as proof of a live duplicate-ID defect.
- **External scripts are out of reach**: third-party hooks, dashboards, or user scripts outside `agent_workflows` that hardcode `[0-9a-z]{6}` will not recognize `id10` until their owners update them.

## Open questions

None open. All design decisions required to plan and implement this specification are recorded in `## Decisions`. The post-soak decision on fresh `aw install` defaulting was resolved by backlog item `81cav-zok56`: fresh `aw install` repositories without existing `project.json` or legacy records default to `artifact_ids.issuance_mode = "id10"`, while existing repositories remain opt-in and absent or malformed configuration falls back to `"id6"`.

## Acceptance criteria

| Criterion | Covers | Verifiable evidence |
| --- | --- | --- |
| AC-1. Canonical validation and compatibility keys | R1 | Validators accept `43bim-tox82`, `10pev-diw99`, `99mu2h`, `000000`, and `abcdef`, and reject `03bim-tox82`, `43lim-tox82`, `43bim-tox02`, `43BIM-TOX82`, `43bimtox82`, non-ASCII digits/hyphens, control characters, and trailing newlines (`"43bim-tox82\n"`). Compatibility keys (`id6`, `target_id6`, `AW_ITEM_ID6`) accept both canonical forms without schema rename. |
| AC-2. Lookup normalization vs. free-text extraction | R4.1, R4.3 | Explicit lookup trims ASCII spaces/tabs and normalizes ` 43BIMTOX82\t` and `43bim-tox82` to the same artifact, rejects misplaced/extra hyphens (`43bi-mtox82`, `43bim--tox82`), internal whitespace, newlines, non-ASCII characters, and trailing punctuation, and passes non-ID tokens unchanged through `selectors.resolve` to `setid`/`status`/`stem`/`substring`. Free-text extraction finds both IDs in `43bim-tox82, 10pev-diw99` and `PLAN-43bim-tox82`, ignores unbroken 10-character hex `43badcab82` and adjacent alphanumerics (`x43bim-tox82`, `43bim-tox820`), and ignores shape matches absent from the repository inventory. |
| AC-3. Filename parsing | R4.4 | `artifact_naming.parse_clustered` parses `20261127-artifact-ids-01-43bim-tox82-sample-slug.ipd.md` into `date="20261127"`, `set="artifact-ids"`, `nn="01"`, `id6="43bim-tox82"`, `slug="sample-slug"`, and `type="ipd"`, handles 3-digit `nn` (`100`) and sibling helpers (`_UNIFORM_RE`, `_CORE_RE`, `_CLUSTERED_PREFIX_RE`, `_IDENTITY_NO_SLUG_RE`, `identity_parts`, `parse_attributed`), and parses 100% of existing repository filenames identically to baseline. |
| AC-4. Mnemonic set IDs and grandfathering | R2.1-R2.6 | `aw specs new`, `aw backlog new`, `aw prompts new`, `aw releases new`, `aw ipd scaffold`, and `aw rename --to-id6` produce letter-first mnemonic `<setid>` values (2 to 14 characters when derived, including digit-leading or non-letter titles), accept single-character explicit `--set s`, warn on 15 to 24 characters (`check.setid-length-warn`), refuse over 24 (`check.setid-length-error`), and refuse any new `<setid>` matching `id10`, the artifact's own ID, or any issued repository artifact ID. Pre-cutover legacy ID-shaped and digit-leading `<setid>` records (and new reviews/walkthroughs inheriting a grandfathered subject's `<setid>`) still pass `aw check`, while post-cutover violations fail `aw check`. |
| AC-5. Allocation, locking, and failure safety | R3.1-R3.5 | Forced collision against live, terminal, and archived IDs retries cleanly via injectable RNG; two concurrent linked-worktree writers seeded with the same initial candidate cannot both create that ID; retry-budget exhaustion and lock-wait expiry fail explicitly without modifying records or logs; interrupted creation leaves at most one artifact and zero orphaned reservation files; dry-run/preview writes nothing and claims no ID. |
| AC-6. Fresh-install default, opt-in enablement, existing-repo preservation, stale-preview refusal, and pause | R6.1-R6.4 | Fresh `aw install` without existing `project.json` or legacy records stamps `artifact_ids.issuance_mode = "id10"` across all install presets and immediately mints `id10` records, while reinstalling over an existing repository (absent `artifact_ids`, explicit `"id6"`, or legacy records) preserves its issuance mode. Mixed-format repository rehearsal demonstrates: bare `aw migrate` never flips issuance mode; malformed `.aw/config/project.json` issuance mode warns and falls back to `id6`; preflight refuses when prerequisites fail and refuses `--apply` on a stale preview token without mutating config; explicit enablement mints `id10` records readable across `aw find`, `aw check`, `aw attention`, `aw show`, and index rebuild; pausing reverts future mints to `id6` while keeping issued `id10` records readable and R2 mnemonic `<setid>` rules active. |
| AC-7. Storage, path confinement, legacy preservation, and reviews | R5.1-R5.3 | Created `id10` artifacts write canonical `.aw/records/meta/<id10>.jsonl`, two-key YAML mirrors (or prompt comments), and clustered filenames; path-traversal and newline inputs (`../43bim-tox82`, `43bim-tox82\n`) are refused before filesystem access; SHA-256 hashes of existing legacy `id6` filenames and prior `.aw/records/meta/<id6>.jsonl` lines remain byte-identical across enablement, transitions, and index rebuilds; review filenames and YAML `subject:` mirrors resolve both `id6` and `id10` subjects. |
| AC-8. Canonical serialization | R4.2 | Written records, filenames, typed references (`item_dependencies`, `from_spec`, `from_backlog`, `from_plan`, `supersedes`, `blocks_release`, `target_id`, `reviews_spec`, `carrier`, review `subject`), metadata logs, and JSON CLI outputs serialize `id10` strictly in lowercase hyphenated canonical form even when supplied in compact or uppercase form on the command line. |
