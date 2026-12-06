---
id: 39zak-xis24
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/39zak-xis24.jsonl; use `aw show 39zak-xis24`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: uniform artifact-naming grammar with a `.type.md` suffix across `.aw/records/`

- **RELEASE BLOCKER (maintainer-confirmed 2026-08-17):** this MUST be addressed before the first `.aw/`-layout release. It is a naming-CONTRACT change; doing it pre-release avoids a future rename migration (same logic as spec 20260817-35goj-giy58-01 Section 0). The release-review Go/No-Go (run 20260817-153418) is NO-GO until this spec is implemented (or explicitly waived). Separable from the directory-taxonomy blocker (spec 20260817-35goj-giy58-01) - both block.

## Motivation

Today the record types name their files inconsistently: plans/specs/research use an id6-bearing clustered name, but prompts/backlog/comms/walkthroughs/roadmaps do not all share one grammar, and only specs carry a type suffix (`.spec.md`). The DIRECTORY carries the type, so two dirs named `prompts` (staging vs library) are indistinguishable at a glance - actively hostile to a reader who pattern-matches on the word (the maintainer flagged this as a recurring, dyslexia-aggravating confusion). Moving the TYPE signal into the filename (`.prompt.md`, `.ipd.md`, ...) makes every artifact self-identifying regardless of its directory, greppable/sortable by type, and robust to being moved to the wrong place.

## Relation to prior work

BUILDS ON the Set-clustering filename grammar (`YYYYMMDD-<set-id>-NN-<id6>-<slug>.md`) already used by plans/specs/research and documented in AGENTS.md; EXTENDS it to all durable record types and adds a `.type.md` suffix. Companion to spec 20260817-35goj-giy58-01 (the DIRECTORY taxonomy cleanup): that spec fixes WHERE artifacts live, this spec fixes HOW they are NAMED. Absorbs the tooling gaps captured in backlog 93naq-mos43.

## 0. PRE-RELEASE FRAMING

Like spec 20260817-35goj-giy58-01: the `.aw/` layout has NOT shipped. If this lands pre-release, it is a
one-time rename of dev-repo files + a change to how PRODUCERS name new files + a legacy `.agents/` ->
final NAME mapping in the migration - NOT a released-name -> new-name migration hop. Treat any existing
non-conforming names as dev-only and fix by a one-time `aw plans mv`-style rename.

## 1. One-line summary

Adopt ONE artifact-naming grammar for every durable `.aw/records/` type -
`YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md` - where `<type>` is a per-type token
(`ipd`/`prompt`/`spec`/`walkthrough`/`roadmap`/`backlog`/`comms`), research keeps its richer
`.<model>.<kind>.md` convention as the one principled exception, and run-artifacts keep their
`<RUN_ID>/` timestamp-dir convention (out of scope).

## 2. The grammar

```
YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md
```

- `YYYYMMDD` - creation date (local).
- `<setid>` - the Set id for Set members; for a STANDALONE (non-Set) artifact, the item's own `<id6>`
  is the setid (a singleton set), so a lone item reads `YYYYMMDD-<id6>-NN-<id6>-<slug>.<type>.md` with
  `NN=01` (mirrors how `aw backlog` already derives "a singleton from the item id"). (OQ-resolved.)
  LENGTH IS BOUNDED BY POLICY, NOT BY THIS GRAMMAR (added 2026-09-23, plan `90noc-joc23`; catalog invariant
  I-17, spec `53kus-woy60` N8 normative). A setid of 14 characters or fewer is strongly PREFERRED, over 14
  WARNS, and over 24 is REFUSED. The regex group for this segment is deliberately left UNBOUNDED
  (`artifact_naming.parse_clustered`, `_UNIFORM_RE`), because a grammar match is binary and cannot
  express two tiers or the per-repository cutover that grandfathers existing long setids per ARTIFACT.
  So an over-length setid is a POLICY finding (`check.setid-length-warn` / `check.setid-length-error`,
  `IPD-M109` on a plan) and is NOT a `check.name-nonconformant` violation; do not "tighten" the regex to
  enforce it, which would refuse the 36 grandfathered setids the cutover exists to protect.
  AMENDED 2026-12-05 (IPD `79soz-mad25`, spec `76yeh-wib20` R2): for artifacts created at or after the repository's
  `cutovers.mnemonic_setid` boundary, standalone creators (`aw specs new`, `aw backlog new`,
  `aw prompts new`, `aw releases new`, and `aw rename --to-id6`) derive or accept a letter-first mnemonic
  `<setid>` (`\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z`, targeting 2 to 14 characters) rather than copying
  the artifact's own ID into `<setid>`, and authoring commands refuse any new `<setid>` matching `id10`,
  the artifact's own ID, or an issued repository artifact ID. Pre-cutover artifacts whose `<setid>` equals
  an `id6` or starts with a digit remain grandfathered per artifact, along with derived reviews and
  walkthroughs that inherit a grandfathered subject's `<setid>`.
- `NN` - order within the Set, two digits (`00` reserved for an orchestrator, `01+` otherwise), or three digits for Order 100 to 999 (amended 2026-11-09 by maintainer ruling: a Set split by step complexity can exceed 99 plans; every two-digit name is unchanged and parses identically);
- `<set-id>` and `<slug>` are strict kebab-case: lowercase letters and digits in runs joined by single hyphens, never starting or ending with a hyphen (amended 2026-11-09, maintainer ruling; this was always the rule the plan-name tool enforced, and the library now enforces the same one).
- ONE PARSER (amended 2026-11-09, maintainer ruling): `agent_workflows/artifact_naming.py` is the only code that defines this grammar. Every reader (the linter's filename check, `aw check`, the attention board, the run viewer, the runners, prompts and reference rewriting, and the shipped `normalize_plan_names.py`, which therefore requires the toolkit package) calls it. `tests/test_one_filename_parser.py` checks that each consumer gives the library's answer on every tracked record name.
  `01` for a standalone singleton.
- `<id6>` - the stable 6-char base36 id (the artifact's `- Id:`), in the filename.
  AMENDED 2026-12-05 (IPD `79soz-mad25`, spec `76yeh-wib20` R1, R4.4): the filename identity slot (retained under
  the compatibility group name `id6` in `artifact_naming.parse_clustered`) accepts both legacy
  six-character base36 IDs (`[0-9a-z]{6}`) and the opt-in current `id10` format `MNCuVCu-CuVCuMN`
  (`[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]`,
  for example `43bim-tox82`). Legacy six-character IDs remain permanent and valid without rekeying.
- `<slug>` - lowercase kebab-case.
- `.<type>.md` - the type suffix (below).

### 2.1 Type tokens

| Type | Suffix | Note |
|---|---|---|
| Plan / IPD | `.ipd.md` | (was bare `.md`) |
| Prompt | `.prompt.md` | staging AND library items are `.prompt.md`. AMENDED 2026-09-23 (IPD `76pux-ber13`): a STAGED prompt now also carries the id6-clustered grammar GOING FORWARD, `aw prompts new` emitting `YYYYMMDD-<setid>-NN-<id6>-<slug>.prompt.md`, with `aw check prompts` enforcing it for a prompt dated at/after the repository's `cutovers.prompt_id6` boundary and GRANDFATHERING pre-cutover legacy `YYYYMMDD-HHMM-NN-<slug>.prompt.md` names (converted on demand with `aw rename prompts <legacy> --to-id6`). A prompt's id6 is declared inside its single `<!-- aw-prompt: ... -->` comment rather than as a `- Id:` bullet, because approved spec `20260808-24koj-nax18-01-24koj-nax18-prompt-purity-lint` R1/P4 forbids visible non-prompt content above the body. This reverses IPD `99xuj-yas97` OQ-02 on the maintainer's instruction of 2026-09-20. |
| Spec | `.spec.md` | The `.spec.md` suffix was always the convention; the id6-in-filename requirement is now ALSO applied to specs GOING FORWARD (IPD 88div-fin86): `aw specs new` produces `YYYYMMDD-<id6>-NN-<id6>-<slug>.spec.md`, and `aw check specs` enforces the id6-clustered grammar for a spec dated at/after the repository's dynamic install cutover date (resolved dynamically via `config.resolve_cutover_date` / `check_engine.SPEC_ID6_CUTOVER_DATE`) while GRANDFATHERING pre-cutover legacy `YYYYMMDD-HHMM-NN-<slug>.spec.md` names. A legacy spec is converted on demand with `aw rename specs <legacy> --to-id6` (mints the id6, injects `- Id:`, rewrites references). |
| Walkthrough | `.walkthrough.md` | AMENDED 2026-09-27 (IPD `68bub-ret15`): walkthroughs adopt the id6-clustered grammar GOING FORWARD, `set_records.write_walkthrough` emitting `YYYYMMDD-<setid>-NN-<id6>-<slug>.walkthrough.md` with the walkthrough's OWN minted id6 in the slot and the plan linked via `Target-Id:` (DECISIONS.md D140), with `aw check walkthroughs` enforcing it for a walkthrough dated at/after the repository's `cutovers.walkthrough_id6` boundary and GRANDFATHERING pre-cutover legacy `YYYYMMDD-HHMM-NN-<slug>-walkthrough.md` names (converted on demand with `aw rename walkthroughs <legacy> --to-id6`). |
| Roadmap | `.roadmap.md` | |
| Backlog item | `.backlog.md` | |
| Comms message | `.comms.md` | (if comms files adopt the grammar; see OQ) |
| Research | `.<model>.<kind>.md` | **EXCEPTION**: keep the existing richer convention (encodes model+kind, more than a type token; forcing `.research.md` would lose information). (OQ-resolved.) |

## 3. Scope

- IN: durable `.aw/records/` types (plans, prompts [staging + library], specs, walkthroughs, roadmaps,
  backlog, comms), the producers that create them (`aw ipd scaffold`, prompt creation, `aw backlog new`,
  `aw research new` [research keeps its convention], spec authoring), the parsers/resolvers/indexers
  that read them, `aw plan-names` (validate the grammar), the legacy `.agents/` -> final NAME mapping
  in `layout_migration.py`, and the shipped docs/AGENTS.md that describe names.
- OUT (OQ-resolved): run-artifacts under `.aw/workflow-artifacts/<workflow>/<RUN_ID>/` keep their
  timestamp-dir convention (ephemeral, grouped by run, not individually id6-addressable). Research's
  internal suffix. The four physical roots. Directory taxonomy (spec 20260817-35goj-giy58-01).

## 4. Goals

- G1 `[Must]` One documented grammar `YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md` for all in-scope types,
  with the standalone-singleton rule and the research exception explicit.
- G2 `[Must]` Every PRODUCER emits the conforming name by default (`aw ipd scaffold` -> `.ipd.md`,
  prompt creation -> `.prompt.md`, `aw backlog new` -> `.backlog.md`, etc.). This subsumes the 93naq-mos43
  finding that `aw ipd scaffold` did not derive the canonical name.
- G3 `[Must]` Every PARSER/resolver/indexer reads the new names (and, pre-release, the dev-repo files are
  renamed once so nothing is orphaned). Plans/specs/research indexers keep working.
- G4 `[Must]` `aw plan-names` (and equivalent for other types) VALIDATES the grammar incl. the
  `.type.md` suffix and flags divergence (subsumes the 93naq-mos43 "plan-names does not flag divergence").
- G5 `[Must]` `aw plans mv`/`aw research mv` rename to the grammar AND preserve `- Order:` (fixes the
  93naq-mos43 "mv clobbers Order to 0" bug); scaffold+mv agree on the canonical name.
- G6 `[Must]` The legacy `.agents/` -> final migration maps to the final NAMES (no released-name
  migration hop; Section 0).
- G7 `[Must]` AGENTS.md + shipped docs reconcile the two conflicting documented grammars (AGENTS.md
  line 26 Set-clustering vs line 51 lifecycle `YYYYMMDD-HHMM-NN-<slug>`) to this ONE grammar
  (subsumes the 93naq-mos43 AGENTS.md-grammar finding).
- G8 `[Must]` Stdlib only; Python 3.9; ships in the package.

## 5. Non-goals

- NOT changing directory locations (spec 20260817-35goj-giy58-01).
- NOT renaming run-artifacts.
- NOT changing research's internal `.<model>.<kind>.md` convention.
- NOT building a released-name -> new-name migration (pre-release, Section 0).

## 6. Open questions

### OQ-1: do comms messages adopt the grammar, or keep their envelope naming?
- Blocking: no. Comms messages have an envelope/ack convention (comms.py) that may already name files
  differently (inbox routing). Decide whether `.comms.md` + the grammar fits or comms is a second
  documented exception like research.

### OQ-2: is this a release blocker? [RESOLVED]
- Blocking: no (resolved). Maintainer confirmed 2026-08-17: YES, pre-release release blocker (avoid a
  later name migration). Tracked via blocked backlog + the release-review Go/No-Go.

### OQ-3: `.gitkeep`/`README.md`/`INDEX.*`/`STATUS.md` are NOT artifacts.
- Blocking: no. Confirm the grammar applies only to artifact files, not to the structural
  `README.md`/`.gitkeep`/generated `INDEX.json`/`INDEX.md`/`STATUS.md` (they keep their fixed names).

## 7. Acceptance criteria

- Every in-scope durable artifact filename matches `YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md` (research
  excepted); `aw plan-names` (+ peers) validate it and flag divergence.
- Producers emit conforming names by default; `aw plans mv` preserves `- Order:`.
- Indexers/resolvers read the new names; full serial suite green.
- Legacy `.agents/` fixtures migrate to the final names directly.
- AGENTS.md documents exactly ONE grammar; the 93naq-mos43 tooling gaps are closed.

## 8. Sequencing

Runs AFTER (or coordinated with) the directory-taxonomy spec 20260817-35goj-giy58-01 / Order 07, since both
touch the migration mapping, resolvers, and shipped docs. Recommend: land Order 07 (dirs) first, then
this naming grammar, so files are renamed once into their final directories. This spec supersedes the
lightweight backlog 93naq-mos43 (fold its four tooling gaps into G2/G4/G5/G7); 93naq-mos43 can be closed as
"promoted to this spec" once this is approved.
