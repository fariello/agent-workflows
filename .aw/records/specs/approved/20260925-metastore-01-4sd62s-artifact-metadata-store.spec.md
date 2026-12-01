# Spec: Artifact metadata store: id+status front matter, per-artifact event logs, SQLite cache

- Date: 2026-09-25
- Status: approved
- From-Backlog: ms06pi
- Blocks-Release: next
- Id: 4sd62s
- Author: aw specs new
- Scope: Move all aw artifact metadata and history into tracked per-artifact JSONL event logs at .aw/records/meta/<id6>.jsonl; compact front matter (id, status); a gitignored SQLite cache built only from the logs is the sole read path and replaces INDEX.* and STATUS.md; facade-first build, then a hard cutover via aw migrate metadata
- Work-Kind: feature
- Relation to prior work: SUPERSEDES approved spec `2vev8j` (artifact metadata storage), maintainer ruling 2026-10-24 (spec-review round 2, SR-102). Its surviving rules are FOLDED IN here: seq ordering (4.3 -> this spec 4.2), the UTC and reader-clock rule (4.4 as amended 2026-10-13 -> this spec 4.2b), the cache rule (4.6 -> 4.5), and legacy import (4.7 -> 4.2a). Its backward-edge ruling (4.8) already lives in the IPD spec and `ipd_lifecycle._LEGAL_BACKWARD_EDGES`. Its C4, 4.5, C8 and AC-11 are REPLACED, and its OQ-2/OQ-3 are resolved. Section 9 lists the specs this one must stay compatible with.

- Set: metastore
## 0. Terms used in this spec

This section is informative. It defines each term once, and the rest of the spec uses the same term
for the same concept.

| Term | Meaning |
|---|---|
| record | Any tracked Markdown (`.md`) file under `.aw/records/`, except README files. |
| artifact | A record that has a lifecycle status and an `id6` (plans, specs, backlog items, research, releases, prompts). Review records are records but not artifacts (4.1a). Walkthroughs are records with an `id6` and an event log but no status, so they are not artifacts either (4.1). Some artifacts do not have an `id6` yet; the migration gives them one (5.2 step 3). |
| corpus | All tracked records in this repository. |
| terminal directory | A lifecycle directory for a final status: `executed/`, `done/`, `superseded/`, `implemented/` or `not-executed/`. |
| Set | A named group of related records, which can span record types. In a plan Set, the orchestrator has order `00`, and child plans have order `01` and higher. A Set id is a grouping key, not an artifact id6. |
| subject | The artifact that a review record reviews. |
| aw-owned field | A metadata field that `aw` commands write and read, as opposed to body prose. |
| `id6` | The stable six-character identifier of an artifact (lowercase letters and digits). |
| plan, IPD | An Implementation Plan Document. The filename type facet is `ipd`. |
| field | One named metadata value of an artifact, for example `status` or `blocks_release`. |
| bullet block | The legacy metadata format: `- Field: value` lines at the top of a record. |
| front matter | The block between two `---` lines at the start of a record. (Some legacy function names, such as `_front_matter_bullets`, use the name for the bullet block.) Staged prompts have none; they carry the staged-prompt comment instead (4.1, OQ-25). |
| staged-prompt comment, in-file mirror | The single leading `<!-- aw-managed-prompt: ... -->` comment that holds `id` and `status` on a staged prompt (4.1, OQ-25). "In-file mirror" means front matter or this comment. |
| records root | The resolved directory that holds the records and their `meta/` logs; outside the repository for the `companion` and `home` backends (4.5). |
| begin receipt | The gitignored record that `aw ipd begin` writes; its base commit starts the finalize diff (spec `37am1y`). |
| description journal, migration journal, operation journal | The gitignored recovery files of 4.2 SHORT DESCRIPTION, 5.2 and 4.3: generated descriptions, migration progress and rename maps, and pending writes. |
| rollup retirement | `ipd_lifecycle.retire_orchestrator`: the runner moves an orchestrator to `executed` without finalize once every child is terminal (spec `77tr3o`). |
| D177 facets | The optional `[.<ace>][.<model>]` filename segments of `DECISIONS.md` D177, which name the agent environment and model that wrote a record (OQ-32). |
| event | One immutable entry that records one change to, or one fact about, an artifact. Its `op` value states the type (4.2). |
| append | One write by one tool: the events it adds together. Every event carries `append`, the `seq` of the first event of its write, so the loader can check rules that require events in the same append (4.2, OQ-24). |
| path-bearing event | An event that sets where the artifact's file lives: `create`, `checkpoint`, `rename`, or a `transition` that moves the file to another disposition directory. It carries the NEW `path` only (4.2, OQ-17). |
| short description | The one-line `short_description` field (at most 300 characters) that `aw attention --details` and `aw find` show (4.2, OQ-19, OQ-22). |
| finalize event, turn event | Tracked event types whose payloads are specified in spec `37am1y` (execution record); this spec reserves their op names (4.2). |
| event log, log | The tracked file `.aw/records/meta/<id6>.jsonl`, which holds every event of one artifact or walkthrough, one JSON object per line (JSON Lines, JSONL). |
| `seq` | The sequence number of an event in its log. A migrated log starts with checkpoint 0. A newly created log starts with create 1. Later numbers are consecutive (4.2). |
| replay | Calculate the current state of an artifact: start with no values, apply each event in `seq` order, and let each event overwrite the values that it changes. The values that remain after the last event are the current state. Example: events `create status=draft`, `transition draft->to-review`, `set blocks_release=next` replay to `status=to-review, blocks_release=next`. |
| current state | The result of a replay. |
| cache | The gitignored SQLite database `.aw/state/index.db`. It holds a copy of the replayed state and the projections of `review` and `coverage` events (4.5a). Specs `37am1y` and `bfuzs6` add their own tables to it (execution record; run index). The toolkit can delete and rebuild it at any time. In this spec, "cache" always means this database, never the operating-system file cache. |
| SQL | Structured Query Language, the query language of SQLite. |
| loader | The one component inside `artifact_meta` that fills the cache. After the cutover, it reads the log files and the review files (specs `37am1y` and `bfuzs6` add the plan bodies and the runs tree). Before the cutover, the legacy loader has this role and reads the bullet blocks and history sections of the `.md` files (4.3). |
| mirror | A copy of a logged value outside the log, kept for people or for the filename grammar, for example the front-matter `status` line (or, on a staged prompt, the `id` and `status` in its leading HTML comment, 4.1, OQ-25). |
| drift | A difference between a mirror and the current state. |
| disposition | The lifecycle directory that holds an artifact, for example `pending/` or `executed/`. |
| registry | The table in `artifact_meta` that lists every allowed field for each record type that has a log (artifacts and walkthroughs), with its value type. |
| gate | A check that refuses an action, for example a pre-commit hook or an `aw check` rule. Two other terms use the same word: a "gate review" is a review event with `review_kind: gate` (4.1a), and a "blocked-by gate" is the `Gate-Kind`/`Gate-Ref` fields of a blocked item. |
| blob sha | The hash that git uses to identify the content of one file version. |
| setter | An `aw` command that changes metadata, for example `aw specs set`. |
| attestation | A field that records that a step happened, for example `readiness` or `coverage`. |
| worktree, lane | A git worktree is an extra checkout of the same repository. The runner gives each plan it executes its own worktree, which it calls a lane. |
| sidecar | The gitignored file `.aw/records/history.jsonl`, which holds history and rename records on the maintainer's machine only. Some of them exist nowhere else (section 1). |
| cutover | The one-time migration run (`aw migrate metadata`, 5.2) that converts the repository from the bullet-block format to the log format. The cutover commit is the one commit that this run makes. |
| facade-first | The build order in section 7: first build the `artifact_meta` interface over the old format, then move every caller onto it, and only then change the storage format. |
| phase A, B, C | The three build phases of section 7. Phase B moves every consumer onto `artifact_meta` while the legacy format is still on disk. |
| interface | The functions that `artifact_meta` provides (4.3). |
| maintainer | The human who owns this repository and makes the decisions recorded here. |
| round, finding (`SR-nnn`) | A spec review round, and a numbered issue that a round found. The review record is `.aw/records/reviews/20260925-4sd62s-01-4sd62s-artifact-metadata-store.review.md`. |
| UTC, RFC 3339 | Coordinated Universal Time, and the standard timestamp text format (`2026-10-25T09:30:00Z`). |
| H1 | A first-level Markdown heading (`# Title`). |

## 1. Problem statement

Today, each Markdown artifact stores its metadata as a hand-editable bullet block. It also has a
`## Workflow history` section, which only grows.

The table below shows measured values. The values were measured at these points:

| Label | Point of measurement | HEAD commit |
|---|---|---|
| (authoring) | Authoring, 2026-09-25 | `83b14a5f` |
| [round 1] | Review round 1, 2026-09-25 | `44df26b3` |
| round 2 | Review round 2, 2026-10-24, about 7,950 commits after the earlier measurements (the original text does not name the reference commit) | `46ab9fdbf` |
| (no label) | Review round 5, 2026-10-24 (full re-measurement) | `e12f81ac1` |
| r6 | Review round 6 (spot check) | `61fce3bfd` |
| r7 | Review round 7 (spot check) | `2edf1f3ac` |
| r9 | Review rounds 9 and 10 (spot checks of the sidecar, id-less, walkthrough, `Kind` and coverage counts) | `34f785e4d` |
| r11 | Review round 11 (spot checks of records, reviews, sidecar, and specs compatibility) | `b5697af54` |
| r17 | Review round 17 (spot checks of legacy timestamp filenames, id-less records, staged prompts, and D177 filenames) | `ea6b18773` |

Values without a label are round-5 values. Values in square brackets are round-1 values, shown only
where they differ from round 5. The values
change daily, so the implementing plan must measure them again. The corpus more than doubled between
round 1 and round 5. This growth is the strongest reason to do this work before release 2.0.0.

| Fact | Value |
|---|---|
| Package modules that read or write bullet metadata | 49 of 208 [37 of 174], found with a broad `rg` search for the bullet patterns |
| Independent general-purpose key/value metadata parsers | 11 or more [about 9]: `ipd_schema.parse_metadata_block`, `runner_shared._front_matter_bullets`, the `status_set` `finditer` loop, `plan_readiness._OQ_FIELD_RE`, `backlog.parse_item`, the `specs._read_*` line readers, `research_contract.parse_frontmatter` (YAML), `comms.parse_envelope_header`, `prompts.read_metadata_id6` and `read_metadata_status`, `prompts_index._parse_metadata_comment` (new since round 1), `review_findings._META_RE`, the shared history-block reader in `attention_contract` (backlog `kgv213`), and the per-field public readers `selectors.read_front_matter_id`, `_status` and `_blocks_release`, which 9 modules use. Smaller helpers: `check_engine._metadata_status`, `releases._in_metadata_region`, `attention._frontmatter_block` |
| Copies of the `Id`, `Status` and `Set` regular expressions | 95 regular-expression literals [more than 50]. 86 of them are anchored on `^-`, in 30 files. They use different whitespace patterns (`^- ` 71 times, `^-\s*` 18 times, `^-[ \t]*` 9 times) and different capture rules. One real result, fixed on 2026-09-25 in commit `44df26b3`: `attention._plans_id` showed plan `je74a0` as `je7` on the board |
| Modules that refer to `## Workflow history` | 27 [23]. They use four incompatible orderings (see `2vev8j` section 1) |
| Readers that give different results for the same records | `selectors` and `plans_index` disagree on 24 plans (see the PARITY CONSTRAINT note in `selectors.py`, which is still present) |
| Different field names used before the first `##` heading | 68 [57]. New since round 1: `Coverage`, `Coverage-Fingerprint`, `Coverage-Checked`, `Scope-Exceeded`, `Close-Evidence`, `Attended`, `Findings` (reviews), and, from specs, `Review-Depth` and `Pipeline` (see 4.2c) |
| Tracked `.md` records under `.aw/records/` | 4,382 (r6: 4,383; r7: 4,391; r11: 4,416; r17: 4,435) [1,969]: plans 1,696 (r11: 1,705), reviews 1,275 (r11: 1,287), backlog 1,113 (r11: 1,128), research 171, specs 45 (r11: 46), prompts 36 (r11: 34), walkthroughs 27 (r11: 26), other 19. 2,922 [1,411] have a `## Workflow history` section (r11: 2,952). 1,535 [549] have no `- Id:` bullet (r11: 1,524), and 1,275 (r11: 1,287) of these are reviews. 39 non-review records have no `id6` in any form. This count excludes 24 READMEs, 4 prompt-library templates and 2 research templates (r9: 39 INCLUDING those 6 templates, so 33 without them; r17 corrected count excluding 26 READMEs: 45 INCLUDING those 6 templates, or 39 without them — 17 legacy specs, 11 walkthroughs, 7 comms, 3 `.data/` companion files, and `plans/STATUS.md` — because 6 legacy `YYYYMMDD-HHMM-NN` filenames start their slug with a 6-letter English word that `parse_clustered` misread as `id6`; 6 additional terminal `YYYYMMDD-HHMM-NN` records already carry `- Id:` in-file; see 5.2 step 3 and OQ-26) |
| Review records | 1,275 `.review.md` files (r6: 1,276; r7: 1,278; r11: 1,287) [338]. In 1,257 files, the `id6` in the filename is the same as the `Subject-Id`, by design. In 18 files (r6: 19; r7: 21; r11: 24), it is not. All of these are `specflow` refinement records for spec `18hh1u`, and each refinement iteration adds one. 5 subjects have more than one review file: `18hh1u` has 18 (r6: 19; r7: 21; r11: 24), and `rtvdak`, `e25iy9`, `l4vw9o` and `urv602` have 2 each. Rounds per file: 1,151 files have one round, 109 have two, 12 have three, 2 have four, and 1 has six. 29 files (r6: 30; r7: 32; r11: 35) have a verdict that is not in `plan_readiness.VERDICTS`: 14 (r6: 15; r7: 17; r11: 20) `REVIEWED - MATERIAL CHANGES APPLIED`, 11 `REVIEWED`, 3 `REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION`, and 1 `REVIEWED - CONVERGED WITH REVISIONS` (see 4.1a) |
| Records in terminal directories | 2,828 (r11: 2,829) [1,055]: `executed/` 1,650, `done/` 1,086 (r11: 1,089), `superseded/` 59 (r11: 56), `implemented/` 17 (r11: 22), `not-executed/` 16 (r11: 12) |
| Generated index files | 6 gitignored `INDEX.{json,md}` files [4], for plans, research and prompts (`prompts_index.py` is new since round 1). Also the committed file `plans/STATUS.md`, which has not been updated since 2026-08-17 |
| History sidecar `.aw/records/history.jsonl` (gitignored) | 413 (r7: 414; r9: 462 for 319 `id6` values; r11: 466 for 320 `id6` values) records for 296 `id6` values [306 records]: backlog 309, specs 82, research 11, plans 8, walkthroughs 2, roadmaps 1 (r9: backlog 331, specs 109; r11: backlog 331, specs 113, others unchanged). r9 detail: 425 are status/history records and 37 are rename or regroup records (r11: 427 status/history and 39 rename/regroup records: 20 rename, 19 group) written by `aw rename` and `aw group`. 8 records (7 `id6` values) belong to no tracked record, for example backlog `3srje9`, which commit `ed82ce52f` purged on purpose. About 367 records repeat a line that is also in the record's own `## Workflow history` section, because the spec and backlog setters write both (a text-prefix match, not exact); about 87 exist only in the sidecar |
| Commits that only repaired index files, before the index files became gitignored | 14 of 328 commits in 14 days (backlog `ila6vl`) |

Problems that result:

- P1 Duplication. Each consumer reads metadata with its own regular expression. So behavior differs
  between consumers, and a fix in one reader does not reach the others.
- P2 Forgeable attestations. `Readiness`, `Approval` and `Status` are text that any editor can
  write. AGENTS.md has a full section that forbids this. Lint rule `IPD-M107` and the hook
  `status_untooled_gate` can only find such an edit after it is made.
- P3 History is not ordered and is partly lost (`2vev8j`, evidence E1 to E4). Some writers add lines
  at the top, some at the bottom, and some replace lines. The only full history for backlog items and
  specs is the gitignored sidecar.
- P4 Context cost. Each time an agent reads an artifact, it also reads about 16 metadata bullets and
  the full history. The task almost never needs the history.
- P5 Query cost. `aw find`, `aw attention` and `aw ipd board` read all records on each call. The
  worst duplicate reads were removed after round 1 (backlog `59t9x5`, Set `findonce`; backlog `8cpbia`,
  plan `jpn6hy`; both closed, the backlog items as `done` and the plan as `executed`). So P5 now comes from the full read itself, and that cost grows with the
  corpus. AC-13 measures this cost. This spec does not state a value for it.

## 2. Evidence and options considered

The maintainer asked for the best solution for cost, maintainability and user experience. The
maintainer also noted that almost no one else uses the toolkit yet, and that no release was made
after 1.2.0. So a change that breaks compatibility costs other users almost nothing.
`CHANGELOG.md` already has an entry `2.0.0 (pending)`.

The number of commits in `v1.3.0-rc.1..HEAD`, as recorded at each point in section 1: 4,050 at
authoring, 4,125 at round 1, 12,133 at round 3, 12,135 at round 4, 12,137 at round 5, 12,139 at
round 6, and 12,144 at round 7. A later recount with `git rev-list --count` can give a slightly
different value for the same commit (for example 4,120 for the authoring commit).

The storage options below were compared against how this repository executes plans: each executed
plan gets its own isolated git worktree, and `runner_shared.integrate_lane_branch` merges the result back.

| Option | Decision | Reason |
|---|---|---|
| O1 SQLite as the tracked authority | Rejected | The file is binary, so each parallel lane that finalizes causes a merge conflict. A diff or review cannot show the changes. It breaks the code that compares HEAD with staged content (see the 4.4 list). A SQLite merge driver works only on the local machine, and `git clone` does not copy it. |
| O2 A gitignored SQLite file as the only store, including history | Rejected | A fresh clone, CI (continuous integration), a second machine or a collaborator gets no metadata. `2vev8j` evidence E4 measured this loss: at that time, 176 of 177 sidecar records existed on only one machine, and at round 2 the sidecar held 408 records that exist nowhere else. Gate `IPD-S405` and the finalize evidence gates would fail on any checkout that has no database. O5 also uses SQLite as the only read path, but O5 never uses it as the store. That is the difference between O5 and O2. |
| O3 History from `git log` and commit trailers, indexed by SQLite | Rejected | Squash merges and rebases remove intermediate transitions. Shallow clones, source distributions and tarballs lose history. A hand edit followed by a raw commit skips an event without any warning. Every writer would have to follow a commit-trailer convention. |
| O4 One state file `<id6>.json` per artifact, with a history array | Rejected | The file stores state and history side by side, so they can disagree. This needs a drift check inside each file, in addition to the front-matter drift check. Each change produces a diff of several lines. |
| O5 One append-only event log `<id6>.jsonl` per artifact as the tracked durable record, and SQLite as the only read path, built only from the logs (4.5) | Chosen | The logs are tracked, so they survive a clone, a squash merge and a tarball. The path depends only on the `id6`, which never changes, so renames and moves never change it. Different artifacts never write the same file (C3). Each change appends lines and never rewrites earlier ones. The `seq` number sets the order. State cannot contradict history, because the toolkit calculates state from history. Every reader queries SQLite (maintainer decision 2026-10-24, finding SR-101), so no consumer parses a log, and queries use indexes. |

Front-matter options:

| Option | Decision | Reason |
|---|---|---|
| F1 `id` only | Rejected | People could no longer see the status on GitHub, in raw file views or in `.md` diffs. |
| F2 `id` and `status` | Chosen (maintainer, 2026-09-25; staged prompts use a single leading HTML comment instead of visible `---` front matter, OQ-25) | Status is the one field that people look for. The cost is one mirrored field, which a drift check keeps correct. |
| F3 All current fields, as YAML | Rejected | It is not compact, and it brings back P1 and P2. |

## 3. Criteria

Each criterion has a label:
- `[Must]`: a mandatory requirement.
- `[Constraint]`: a mandatory limit on the solution that the maintainer set.
- `[Want]`: a desired result that is not mandatory.

- C1 `[Must]` The per-artifact event log is the only authority for every aw-owned metadata field and
  for all history. No other surface (front matter, filename, SQLite, directory) is an authority.
  Section 4.6 names the surfaces that are deliberate mirrors of the log, and `aw check meta` checks
  each mirror against the log.
- C2 `[Must]` A fresh clone, including a clone made with `--depth 1`, contains all current metadata
  and the full history.
- C3 `[Must]` Two lanes that change DIFFERENT artifacts never write the same tracked file.
- C4 `[Must]` The order of events comes only from `seq`. Line position, dates and commits never set
  the order (from `2vev8j` C1).
- C5 `[Must]` Exactly one read/write interface, `artifact_meta`, handles metadata. No module outside
  it parses front matter or event logs.
- C5a `[Must]` The SQLite cache answers every metadata read, through `artifact_meta`. This applies to
  every command, gate, hook, runner and workflow helper. The loader inside `artifact_meta` is the only
  code that parses a `meta/*.jsonl` log. No other code opens a log, not even to read it (maintainer
  decision 2026-10-24, finding SR-101). The log stays the durable, tracked record, and the log is
  correct when the log and the cache disagree (4.5).
- C6 `[Must]` A refused change or a `--dry-run` change writes no event. If the event write fails, the
  change fails (from `2vev8j` C5).
- C7 `[Must]` A review diff shows each status change: the front-matter `status` line and the
  appended events of that change, which contain exactly one `transition` event (an append can also
  hold, for example, an `unset` of `approval` and the finalize scope fields).
- C8 `[Constraint]` The change adds no runtime dependency. `sqlite3` and `json` are in the Python
  standard library, and `filelock` is already a dependency. The only model or network use that the
  change adds is the migration's short-description generation (OQ-22). It invokes a model through
  the toolkit's existing host launchers (the host command-line tools that the runners use) in a mode
  that grants no tool, file-system or network permission beyond the model request (OQ-31), adds no
  Python package, and runs only in `aw migrate metadata`. No read path, setter or other command
  calls a model or the network.
- C9 `[Constraint]` Hard cutover: after the migration, the toolkit reads only ONE format. There are
  no readers for two formats (maintainer, 2026-09-25).
- C10 `[Constraint]` The metadata in filenames (date, Set id, `NN` order, `id6`, slug, type facet)
  does not change (maintainer, 2026-09-25). The filename stays a checked mirror of `set` and `order`.
  ONE EXCEPTION (maintainer decision 2026-10-31, OQ-26): the one-time cutover renames the 34 legacy
  `YYYYMMDD-HHMM-NN-<slug>` artifacts and walkthroughs to the clustered form (5.2 step 3). After the
  cutover, filename metadata changes only through `aw rename`, `aw group` and `aw archive`.
- C10a `[Must]` During implementation, every commit on `main` reads and writes exactly ONE on-disk
  metadata format. The test suite passes at every such commit:
  - The core tier (bare `python3 -m pytest`, which is the runner's merge gate) passes at every merge.
  - The thorough tier (`make test-all`) passes at the end of each phase of section 7 and at the
    cutover commit.

  Before the cutover commit, that one format is the bullet-block format, and code reaches it only
  through `artifact_meta`. From the cutover commit, it is the log format. This is how the toolkit
  satisfies C9 when the runner merges each plan to `main` as soon as the plan is done (section 7;
  maintainer decision 2026-10-24, finding SR-103).
- C11 `[Want]` An agent reads fewer bytes for each artifact, and `aw find`, `aw attention` and the
  board run faster. AC-13 measures both.
- C12 `[Must]` THE MIGRATION MIGRATES ANY REPOSITORY, FROM ANY PRIOR FORMAT THIS TOOLKIT HAS
  WRITTEN, AND THE IMPLEMENTING SET BUILDS THE TOOL THAT DOES IT (maintainer decision 2026-11-07).
  This repository is ONE input, not the definition of the input. Section 5.3 makes every command
  refuse an unmigrated repository, so every repository that uses this toolkit is forced through
  `aw migrate metadata`, and the toolkit must therefore ship a migration proven on the shapes those
  repositories actually have. Measured on the maintainer's machine on 2026-11-07: 28 other
  repositories use the toolkit, most still on the legacy `.agents/` layout, and the phase-A cache
  built by Orders 02 to 06 returned 0 records for one of them (`.agents/` layout, 201 records seen by
  `status_set`). The shapes the migration MUST handle, each with a fixture in AC-42:
  - (a) the legacy `.agents/` layout (records under `.agents/plans/...`, `.agents/docs/...`), with or
    without `- Id:` and `- Status:` bullets;
  - (b) a mixed repository holding both `.agents/` and `.aw/` trees;
  - (c) id-less records with no bullet block at all, for example a prose plan whose first line is
    `# Implementation Plan Document (IPD) - <title>` and which carries no metadata bullet;
  - (d) a repository with NO history sidecar (every repository except the maintainer's main
    checkout of this one);
  - (e) a `companion` or `home` records backend (records under the per-project directory that
    `project_context` resolves, not under the repository).
  NOTHING IN THE MIGRATION MAY BE KEYED TO THIS REPOSITORY'S CONTENT. Every count, filename, id6 and
  Set named in 5.2 is a MEASUREMENT of this repository used as evidence, never a constant the code
  reads. The migration DISCOVERS its inputs, reports them in the dry-run census, and applies the
  same rules to every repository: legacy-timestamp renames, id minting for id-less records, the
  Set and order rule, the citation rewrite and the sidecar import are each a generic rule of which
  this repository's 34 renames and 466 sidecar records are one instance.

## 3a. Non-goals

- N1 This spec does NOT change the artifact naming grammar or the lifecycle directories (`pending/`,
  `executed/` and so on). Directories still show the disposition.
- N2 This spec does NOT change the status vocabularies or the lifecycle transition tables. (The
  backward-edge decision of `2vev8j` 4.8 is already in the IPD spec and in
  `ipd_lifecycle._LEGAL_BACKWARD_EDGES`.) This spec adds no status vocabulary. It adds the
  refinement review verdicts (4.1a) and the payload enumerations of the new event types (4.2, for
  example `review_kind` and `scope_result`; spec `37am1y` adds `turn_role` and `decision`); none of them changes a status.
- N3 This spec does NOT move prose. Body sections (execution and validation checklists, open
  questions, execution and validation (E/V) items) stay in Markdown. Only aw-owned metadata fields and history move.
- N4 This spec does NOT change comms envelopes. It does NOT change how the toolkit stores or writes
  run records (`.aw/records/runs/`) and run analytics. A read-only index of run records is specified
  in spec `bfuzs6` (maintainer decision 2026-10-25, finding SR-701). The cache never writes to them, and they stay
  gitignored and local to one machine. Spec `bfuzs6` may replace `run_analytics_cache` with a view
  over the cache. Spec `37am1y` amends this non-goal for its tracked `turn` and `finalize` totals.
- N5 This spec does NOT include a period in which both formats are in use (C9).

## 3b. Acceptance criteria

In this table, "pasted" means that the implementer pastes the actual command output or test output
into the plan's validation evidence.

| ID | Covers | Criterion | Evidence that satisfies it |
|---|---|---|---|
| AC-1 | C1, C5 | No module outside `artifact_meta` reads or writes front matter, the staged-prompt comment, bullet metadata, `## Workflow history` or `meta/*.jsonl`. | (1) A pasted `rg` search of `agent_workflows/` for the legacy bullet and heading patterns, the `aw-prompt` and `aw-managed-prompt` comment patterns, and `records/meta`. It finds matches ONLY in `artifact_meta.py` and `migrations/m0001_metadata_v2.py`. Body-prose bullets that N3 keeps in Markdown (for example the `Carrier`, `Carrier-Evidence` and `Carrier-Declined` bullets in plan open-question rows) are not counted: the `rg` command excludes them with an explicit pattern that the evidence lists, never silently. (2) A behavioral test that creates a test repository and shows that the result of a metadata command changes only through `artifact_meta`. The test must not read source code (the repository's no-code-pinning rule). |
| AC-1a | C5a | The cache serves every metadata read, and only the loader opens a log. | Pasted behavioral tests compare `aw find`, `aw attention --format json`, `aw show <id6> --history`, a setter, `aw check meta` and a pre-commit gate with cold, warm, deleted and corrupt caches. Each gives the same result for the same valid sources. An external log edit appears on the next read; an invalid replacement is reported rather than returning stale state. The AC-1 manual audit checks ownership of reads; automated tests do not assert caller identities or call counts. In phase B, run the same cases against the legacy loader and `.md` sources (3c). |
| AC-1b | C10a | `main` uses one format and passes its tests at every commit of the Set. | For each merge of a child plan, the pasted core-tier summary line. For the end of each phase and for the cutover commit, the pasted thorough-tier summary line. For the cutover commit, a pasted check that no migrated record still has a bullet block, and that no `meta/` directory existed before that commit. |
| AC-2 | C2 | A `git clone --depth 1` contains the full state and history. | Clone into a temporary directory. Run `aw show <id6> --history` on a migrated plan that has several events. Paste the output. |
| AC-3 | C3 | Two branches that change the status of different artifacts merge without conflict. | A pasted two-branch merge test. |
| AC-4 | C4 | The order of a replay does not depend on the order of lines in the file. | A test that shuffles the lines of a log and asserts that the `seq`-ordered replay gives the same result. A test that refuses a log with a gap in `seq` or a duplicate `seq`. |
| AC-5 | C6, 4.3 | Refused and dry-run writes change no authoritative file. Failure before the log commit leaves every authoritative file unchanged. Failure after it reports the committed change and required repair. Repair restores mirrors and moves without a second event. | Pasted failure-injection tests at each write step for a transition, creation and rename. The creation test recovers the exact body, or refuses if recovery data is absent. A repair replay is idempotent; a second mutation refuses while repair is pending. |
| AC-6 | C7 | The diff of a status transition shows the front-matter `status` line and the appended events, with exactly one `transition`. | A pasted `git diff` of a real transition, and of a finalize transition with its `unset` and scope fields. |
| AC-7 | C10, 4.6, 4.1a, 4.2 | `aw check meta` checks every row of the 4.6 table (in-file `status` and `id` mirrors, filename Set, `NN`, `id6` and date, research filename facets, disposition directory, logged path, orphans, review rounds) against the log. The finalized E/V items check is specified in spec `37am1y`. | Pasted `aw check meta` output that detects each type of drift in a test repository. Pasted output that shows zero findings on the migrated corpus. |
| AC-8 | 4.5 | The cache is disposable: deleting it changes no command output. | Run `aw find` and `aw attention --format json` with and without `.aw/state/index.db`. Paste the diff, which must be empty. |
| AC-9 | 4.5, C11 | The `INDEX.*` files and `STATUS.md` are deleted, and nothing creates them again. | Pasted `git ls-files` output and file-system check. An `rg` search for `INDEX.json` and `STATUS.md` in `agent_workflows/` finds only the migration's cleanup code. |
| AC-10 | 5, 4.2 | A second run of the migration changes nothing. The migration keeps a journal, is a dry run by default, and loses no information. | On a copy of this repository: the dry-run report; an apply; a second apply that changes nothing; and an automated round-trip check that finds every legacy field value and every raw legacy history line in the logs. The round-trip test corpus includes a history line longer than `MAX_PROSE_DESCRIPTIVE_LEN` and one with a control character, and both are recovered byte-for-byte; a post-cutover setter given the same long value is refused (SR-903). All pasted. |
| AC-11 | C9, 5.3 | Every metadata-reading command refuses an unmigrated repository with a message that names `aw migrate metadata`. A new repository with no legacy records is stamped at install and is never refused. | Pasted tests: (1) a test repository with legacy records and no stamp is refused with that message; (2) `aw install` in an empty repository writes `metadata_schema: 2`, and a following `aw backlog new --apply` plus `aw find` succeed without `aw migrate metadata`; (3) `aw install` in a repository with legacy records does not write the stamp. |
| AC-12 | C8 | The `dependencies` list in `pyproject.toml` does not change, and no command other than `aw migrate metadata` calls a model or the network. | Pasted: the unchanged `dependencies` list; and a test that a setter, `aw find` and `aw attention` succeed with the model launcher and the network unavailable. |
| AC-13 | C11 | Before and after values are measured for: the bytes that an agent reads for one plan, and the end-to-end time of `aw find` and `aw attention`, with a warm and with a cold operating-system file cache, as the AGENTS.md end-to-end rule defines them. Also measured: the size of a typical executed plan's log after the cutover, the time of one append to such a log, and the cost of the short-description generation (OQ-22). | The pasted values, measured by the end-to-end rule in AGENTS.md. This spec sets no target value. |
| AC-14 | 4.1a | Review records have no own log. Each round matches exactly one subject-log review event by stable file reference and round number. | Pasted tests: recording a round adds one subject event and no review log; equal counts with different round numbers fail; duplicate bindings and missing files fail; adding or renaming a second review file leaves the first file's events correctly attributed. |
| AC-14a | 4.1a | Review kinds are typed. A `gate` event accepts only `plan_readiness.VERDICTS`. A `refinement` event accepts only the refinement vocabulary and never has `readiness`. The migration keeps each legacy verdict unchanged. | Pasted tests: (1) a `gate` event with a refinement verdict is refused; (2) a `refinement` event that has `readiness` is refused; (3) any number of `refinement` rounds are added in `seq` order; (4) both setter spellings refuse `->reviewed` for a spec whose log has only `refinement` review events, and `check.spec-review-unattested` reports it, while one `gate` event (migrated or new) satisfies the rule (4.4, finding SR-601); (5) after the migration of a test corpus that contains each DIFFERENT off-vocabulary verdict string found in the corpus at implementation time, every original verdict string can be recovered byte for byte. (At round 5 there were 4 different strings in 29 records; 30 records at round 6, 32 at round 7, and 35 at round 11.) |
| AC-15 | 4.4 | For a plan, `readiness` is written only by the payload of a gate `review` event; a `set readiness` is refused. The coverage fields have the parallel rule: only an `op: coverage` event writes them (4.4). The `approval` field is owned by the `approved` transition, and leaving `approved` or moving backward clears the owned attestations (4.4, SR-901). | Pasted tests: (1) a `set readiness=go` event is refused, alone or together with a review event; (2) a gate `review` event whose payload carries `readiness: go` sets `readiness` on replay; (3) a `set coverage=...` is refused, and an `op: coverage` event that carries the value succeeds; (4) a generic `set approval=...` is refused, a `transition` to `approved` writes `approval` in the same append, and a `transition` away from `approved` unsets it in the same append; (5) a backward `transition` of a plan to `draft` or `to-review` unsets `readiness` in the same append, and replay refuses a hand-written log in which `approval` or `readiness` survives such a transition. |
| AC-16 | 5.2, OQ-26, OQ-30 | Only the migration may rewrite artifacts in terminal directories in bulk. The migration makes exactly one commit, and that commit passes every installed gate. | Pasted output that shows: (1) the migration commit, including the renamed terminal files, passes `executed_transition_gate`, `backlog_blocking_close_gate` and the pre-push gate `aw attention --check --agent`, without `--no-verify`, and `aw sanitize --agent` reports zero `fail` diagnostics on it; (2) after the cutover, `executed_transition_gate` refuses a raw transition into `executed` that is neither a finalize append nor an orchestrator rollup-retirement append (including replacing an executed file's `id`) and accepts both of those; the 4.8 `meta/*.jsonl` hook refuses any non-append or rule-violating change to an executed plan's log, refuses a `set` of `readiness`, `approval`, `blocks_release` or `scope_result` there, and accepts the appends that OQ-30 allows (`turn` once spec `37am1y` is implemented, `rename` with verb `archive`, `rename` or `group`, `set` of `short_description`, `note`, `review`). The `evidence-changed-after-finalize` check is tested by spec `37am1y`. |
| AC-17 | C3, 4.7 | Incompatible changes to the same artifact are reported, even when git merges without a text conflict. A duplicate `seq` never passes `aw check meta`. | Pasted two-branch tests cover different events at the same sequence and identical appends. Invalid replay refuses; identical valid appends need no repair. A confirmed divergent-tail repair leaves the winning committed prefix unchanged and validates every resulting field and transition. |
| AC-18 | 4.5 | With a `companion` or `home` records backend, the logs are next to the records that they describe, and the cache still works. | A pasted test with a companion backend that shows `meta/<id6>.jsonl` under the resolved records root, and a working `aw find`. |
| AC-19 | 4.2b | Filename dates and creation values retain their distinct meanings and clocks. | Pasted tests migrate research with a Set filename date different from its creation day and retain both without drift. A record with no known creation day stays unknown. Age and grandfathering results match before and after migration. A new record created at 23:30 local time behind UTC has a full UTC creation timestamp, no day-only creation field, and no false filename drift. `tests/test_date_reader_clock_parity.py` or its behavioral replacement passes. |
| AC-20 | 4.2c | The registry contains every field that the corpus or an approved spec uses, and the migration drops no field unless the census records the drop as deliberate. | The migration dry-run's field census for this repository, pasted. It lists every different field name used before the first `##` heading, with its destination (log field, body section, or a recorded deliberate drop), and it shows zero `unknown-field` refusals. |
| AC-21 | 4.4a | This spec meets the obligations that executed plans gave to it. | For each row of 4.4a, the pasted evidence that the row names. |
| AC-22 | 5.2 | The cutover refuses to run when the history sidecar is not present. When it runs correctly, it does not lose the sidecar records. | (1) A test that runs the migration preflight with `--force-worktree` in a lane-style worktree that has no sidecar, and asserts a refusal that names the sidecar. (The same run without `--force-worktree` refuses earlier, on the worktree condition; AC-27 tests that.) (2) The real cutover's preflight line that reports the sidecar record count. Both pasted. |
| AC-23 | 4.5, 4.5a | The cache schema is the schema in 4.5a, and the toolkit generates it from the registry. | Pasted: (1) a test that compares the table set and the columns of each table with 4.5a; (2) a test that adds a field to the registry, with no other change, and shows that the next read rebuilds the cache and has the new column; (3) `EXPLAIN QUERY PLAN` output that shows an index is used for: `aw find` by status and Set, "which artifacts depend on X", "the latest gate review of X", and "where did this file live" (`artifact_paths(path)`). |
| AC-24 | 4.2, 4.5a | Dependencies, lineage and actors keep their structure through a migration and a replay. | Pasted: (1) a migration test with each form of `Item-Dependencies` (`executed:`, `exists:`, `state:`, `none`, `unresolved`, and no field). It asserts the parsed conditions and the `dependency_declaration`, and that `none` and "no field" stay different. (2) A test in which the writer refuses an event whose `actor` or `message` contains a session id, an absolute path or a user name, and the leak sanitizer reports it; a relative `path` payload is accepted. (3) a migration retains declared plan Sets, individual origin links and unresolved declarations separately. A declared Set with no individual origin link remains visible, and reverse links with no declaration remain visible. `aw graduation` combines both sources without inventing child links; malformed, duplicate and dangling declarations remain diagnosable. |
| AC-26 | 4.3 | The next read shows a new, deleted or moved record, with no `aw index rebuild`. | Pasted tests that add a log and an artifact, delete one, and `git mv` one into another disposition directory without `artifact_meta` (as a pull or checkout does). Also replace bytes while preserving size and mtime, add a previously dangling target, and change only the target of a `next` reference. After each change, the next query shows current content and resolution. Include a new nested directory and a directory membership change with restored mtime. |
| AC-27 | 5.2 | Each preflight refusal in 5.2 step 1 refuses without `--force`, `--force` overrides each one, and the migration reports every override. `--force` never overrides the worktree refusal; `--force-worktree` overrides only that refusal. | Pasted tests, each in a test repository and each with no files written on a refusal: (1) for each of the three step-1 conditions (an uncommitted change under `.aw/records/` not named in `--include-paths`, integration lock held by another process, a lane worktree with an unmerged plan change), the dry run refuses and names the condition, and the same run with `--force` continues and its output names the overridden condition; (2) in a linked worktree, the run refuses with `--force` and names `--force-worktree`; (3) in a linked worktree with `--force-worktree` and no sidecar, the run still refuses on the sidecar condition (step 2); (4) `--force-worktree` in the main checkout with an uncommitted record change still refuses on that condition; (5) a dirty `.aw/records/` file named in `--include-paths` passes the step-1 preflight without `--force`, while a second, unlisted dirty `.aw/records/` file in the same run still refuses without `--force` (and with `--force`, the override names only the unlisted file). |
| AC-28 | 5.1 | `aw install` starts a pending migration only after a yes answer at a terminal, or with `--migrate`. `-y`/`--yes` never starts one. | Pasted tests on a test repository with a pending migration: (1) at a terminal, answering no leaves every record byte-identical and prints the command that runs the migration; answering yes runs it; (2) with no terminal and no `--migrate`, the install only reports, and every record is byte-identical; (3) `aw install --yes` and `aw install all --yes` leave every record byte-identical and report the pending migration; (4) `aw install --migrate` runs it, and when a step-1 condition is true it still refuses, because `--migrate` adds neither `--force` nor `--force-worktree`. |
| AC-29 | 4.1, 4.6 | Only the record types that 4.1 names get an event log. Comms messages and research companion data files keep no `id6`, front matter or log, and `aw check meta` does not report them. | Pasted: (1) after a migration of a test corpus with one walkthrough without an id, one comms message and one `<doc-stem>.data/` file, the walkthrough has an `id6`, the one-key front matter (`id` only, no `status`) and a log with no `transition` event, and the comms message and the data file are byte-identical; a walkthrough setter call that requests a status is refused; (2) `aw check meta` on that corpus reports no orphan for the comms message or the data file, and does report an orphan for a walkthrough whose log was deleted. |
| AC-30 | 5.2 | Every sidecar record is kept: in the log of its record, or, for an `id6` with no tracked record, in the gitignored export. Nothing purged is committed, and the sidecar cannot be committed by accident after the cutover. | Pasted: (1) a migration test on a test corpus whose sidecar has a status record, a record that repeats an inline history line, a rename record and a record for an `id6` with no tracked record. It asserts one `legacy` event with `source: sidecar` and the JSON object unchanged for each of the first three (the repeated line also stays as its `source: history` event), no log for the fourth, and the fourth in the export; (2) after the apply, `git status --porcelain --ignored` shows no `records/history.jsonl` in the working tree, and an `rg` search finds no `history.jsonl` ignore line in `.aw/.gitignore`, the `engine.py` template or `placement_switch.py`; (3) the real cutover's census lines for the `id6` values with no tracked record. |
| AC-31 | 4.2 | After the cutover, `aw rename` and `aw group` record each rename as one `rename` event, and nothing writes the sidecar. | Pasted: (1) a test that renames an artifact and regroups another, and asserts one `rename` event each, with `verb` and `path` (the new records-root-relative path; no old path), and a `set` event with the same `append` when `set` or `order` changed; (2) a test that runs a spec setter, a backlog setter, a rename and a group, and asserts that no `history.jsonl` file is created. |
| AC-32 | 4.2, 4.2a, 4.4 | A migrated log has the 4.2a layout, every event time is the time it was written, and migration does not change how old an artifact looks. | Pasted: (1) a migration test on an artifact with two inline history lines, one sidecar record and a review file with two rounds: the log is `seq` 0 checkpoint, two `source: history` legacy events, one `source: sidecar` legacy event, two `review` events, in that order, and the replayed state equals the checkpoint state plus the review values; (2) every migrated event has `at` with a time of day equal to the migration time; each legacy event, and the last-round review event of each review file, carries the original day in `observed_day` (earlier rounds carry none, K5a); (3) `aw attention --format json` gives the same `last_history_at` for that artifact before and after the migration; (4) after one post-cutover setter call, `last_history_at` is that event's `at`; (5) after the cutover, an `rg` over the new logs written by a test run finds no day-only value outside `filename_date`, imported `created_day`, `observed_day` and checkpoint `last_history_day`; new `create` events omit `created_day`. |
| AC-33 | 4.2, 4.3 | Replay rejects invalid initial events, changed identity, unsupported versions and transitions whose `from` is not the prior status. Revision reads use that revision's paths and both source blobs. | Pasted tests refuse each invalid log, preserve every source byte, and never return its old cached state as valid. A historical read after a rename returns the old revision's metadata; an absent record and an invalid revision give distinct results; a companion-backend fixture reads blobs from the records repository, and an unversioned placement (`home`, `repository-untracked`) returns the distinct unversioned result. |
| AC-34 | 4.2, 4.5a (OQ-17) | Every path change is recorded once, with who did it, and path history can be queried. | Pasted tests: (1) `create`, `aw rename`, `aw group` and a transition that moves the file to another disposition directory each append an event with `path` relative to the records root and no `from_path`; (2) `artifact_paths` lists every path in `seq` order and its previous path is the prior row; (3) each row resolves the actor: `by_human` for a human, otherwise `tool`, `model` and `run_id`; (4) an absolute path, a `..` path and a path outside the records root are refused and the sanitizer reports a planted absolute path; (5) a migrated artifact's first row comes from its checkpoint; for a record that the cutover renamed (OQ-28), the first row is the OLD path and the second is the `rename` event's new path (`actor.tool: aw migrate metadata`), and an old filename resolves to the record. |
| AC-36 | 4.2, 4.5a (OQ-19, OQ-22) | Every migrated record has a validated short description unless the census lists its absence, and a new record has one when a creating command or setter supplies it; `aw attention --details` reads it, and the migration writes it with a model through a reusable description journal. | Pasted tests: (1) the creating commands of each type (4.2 SHORT DESCRIPTION) write `short_description`; a value over `MAX_DESCRIPTIVE_LEN`, with a newline or a control character is refused; (2) `aw attention --details` and `aw find` show it after deleting the cache; (3) with a fake model, a migration dry run fills the description journal, a second dry run and `--apply` make no new model call for unchanged records, a changed source triggers exactly one new call, and an interrupted run resumes without repeating finished calls; (4) a generated value over the limit is regenerated once and otherwise left absent and listed in the census, never truncated; (5) the generated text for a fixture plan does not say that it is a plan; (6) the census of this repository shows the count of records with and without a description. (7) with a fake model, a fixture record whose body contains an injected instruction and a home-directory path produces no tool call, and a generated value that contains the path is refused by the leak sanitizer and counted as a failed generation. (8) a fixture record with a valid inline short description keeps that value verbatim and causes no model call, and a dry run with `--describe-limit 0` reuses matching journal entries with no model call. |
| AC-39 | 4.2, 4.3 (OQ-24) | The `append` key makes every same-append rule checkable. | Pasted tests: (1) every multi-event write gives its events consecutive `seq`, the same `append`, `at` and `actor`; (2) the loader refuses a hand-edited log in which a `set approval`, an `unset approval`, an `unset readiness`, or a `set` of `scope_result`, `out_of_scope_paths` or `widened_paths` appears outside the append of its owning transition; (3) a migrated log's checkpoint and imported events share `append` 0. (4) finalizing a test plan writes `scope_result`, `out_of_scope_paths` and `widened_paths` (each path with its reason) in the same append as its `transition` to `executed`; they appear in `scope_exceptions` with `exception_kind` `out-of-scope` or `widened` and `source` `finalize`; a migrated `Scope-Exceeded` bullet appears with `exception_kind` `out-of-scope` and `source` `checkpoint`; rollup retirement writes none of the three. |
| AC-40 | 4.1, 4.6, 5.2 (OQ-25) | A migrated staged prompt is upload-ready and its in-file mirror is checked. | Pasted: (1) after migrating a fixture with an `aw-prompt` prompt and a prompt with no comment, line 1 of each is the single `aw-managed-prompt` comment, no `---` line exists, the old comment is gone, and `prompt_kind`, `set` and `order` are in the log; (2) the comment contains no instruction addressed to an agent; (3) a setter transition rewrites only the comment's `status`; (4) `aw check meta` reports drift on a hand-edited comment `status` or `id`. |
| AC-41 | C10, 4.6, 5.2 step 3 (OQ-26, OQ-27, OQ-28) | The cutover leaves no legacy-timestamp artifact or walkthrough filename, keeps every Set and order consistent, and keeps imported history exact. | Pasted: (1) the dry-run rename map for all 34 records, with minted `id6` values for 28 and the preserved `Id`, `Set` and logged `Order` for 6 (`wvlk84` becomes `awphysical-17`); (2) in a fixture, a legacy name whose slug starts with a 6-letter word is classified as legacy; (3) after apply, no tracked artifact or walkthrough matches `_LEGACY_TIMESTAMP_RE` and no two plans share a Set and order; (4) every raw history line that cited an old name is recovered byte for byte (AC-10), and `aw show --history` displays it with the current name; (5) the citation-rewrite report per location, with 0 ambiguity warnings and the list of deliberately unchanged citations. |
| AC-42 | C12, 5.1, 5.2, 5.2a, 5.3 | `aw migrate metadata` migrates a repository of each prior shape, end to end, with the same code and no repository-specific constant. | On a test corpus with one ANONYMIZED fixture repository per C12 shape (a) to (e), each built with real `git init` from the structure of a real repository that uses the toolkit (no record text copied verbatim), and on a COPY of this repository, pasted for EACH: (1) the dry-run census, which lists every record found, every id it will mint, and every record it cannot classify; (2) `--apply`, then a second `--apply` that changes nothing (AC-10 per repository); (3) the round-trip check that every legacy field value and history line is in the logs; (4) `aw find`, `aw attention --format json` and `aw show <id6> --history` on a migrated record; (5) that `aw find` before the migration (legacy readers) and after it (logs) list the same records with the same status; (6) for shape (d), that the migration runs with no sidecar and states that in the census instead of refusing; (7) for shape (a) and (b), that the layout migration (5.2a) ran first in the same transaction. Plus a pasted search proving no migration module names a repository-specific id6, filename or count. |

## 3c. Honest limits

- The size counts in sections 1 and 6 come from one inventory pass. The implementing plan must measure
  them again.
- C12's "any prior format" means every format THIS TOOLKIT HAS WRITTEN, as found in the AC-42 corpus.
  It cannot cover a format nobody has shown the toolkit: a repository hand-edited into a shape no
  release wrote may still produce census entries the migration lists but cannot convert. The rule for
  those (5.2a item 4) is to report and leave them, never to guess. AC-42's corpus is drawn from the
  maintainer's own repositories, so a shape only a different user has is covered only once someone
  adds a fixture for it.
- Two lanes can append incompatible events for the same artifact. This is expected to
  be rare, because each lane owns different plans. The toolkit reports conflicting histories and does not
  resolve them automatically (4.7). Git may merge identical changes without a textual conflict.
- Tool-written events reduce accidental attestation edits. Anyone with write access can still add
  a schema-valid event by hand. Hooks and `aw check` detect invalid event shapes and violations of
  write rules. They cannot determine who actually wrote a valid event. Neither is an authentication
  boundary; this follows guiding principle P15.
- The front-matter `status` line is a mirror that can drift after a hand edit. The toolkit detects the
  drift. It does not prevent it.
- The token savings (C11) are an expectation until AC-13 measures them.
- C2 applies to the RECORDS. It does not apply to data that exists only on one machine. `aw attention`
  also shows stranded lanes and run state, which are in the gitignored `.aw/records/runs/` directory and
  in worktrees. A fresh clone has none of this data, before and after this spec, EXCEPT the finalize scope fields (4.2c). Spec `37am1y` adds tracked per-turn and per-item totals. C2 does not mean that a clone shows everything that one machine shows.
- The review verdict becomes tool-written (4.1a), but the findings and decisions TABLES stay as text
  in the review file. A person can still change a severity or a decision by hand. The existing
  `review_findings` rules reject malformed tables and evaluate their current content. They cannot
  distinguish a valid manual edit from a tool-written edit. The log does not authenticate that text.
- The migration rewrites every terminal artifact one time (5.2 step 4a). This one commit is a
  deliberate exception to the rule that no commit changes an executed plan. After it, `git blame` on
  those files shows the migration commit. The logs keep the history. Line-level blame of the old
  bullet blocks is lost.
- "SQLite is the only read path" (C5a) applies to the code of THIS toolkit, and a behavioral test
  checks it. A person or another tool can still read a log with `cat`, and git reads logs during a
  merge. Neither is a metadata read in the sense of C5a. The SQLite file is never the durable record:
  deleting it loses nothing (AC-8), and the tracked log is correct when the two disagree.
- In phase B of the facade-first order (section 7), `artifact_meta` reads the LEGACY format. Until
  the cutover commit, the cache gets its data from bullet blocks, not from logs. So the C5a rule "only
  the loader parses a log" can be tested only from the cutover commit. Before that commit, the
  testable rule is the same rule applied to the artifact `.md` files: only the legacy loader parses
  metadata from them (AC-1, and the phase-B form of AC-1a).
- The cutover depends on data that exists only on one machine. The gitignored history sidecar holds
  the only copy of some of its 462 records (r9: 462; r11: 466; about 87, see section 1), and it exists only in the maintainer's main checkout. So the cutover
  must run there. It must not run in a runner lane worktree, which has no sidecar (AC-22). For this
  reason, a person must attend the cutover, and the runner cannot do it unattended. A person who
  passes `--force-worktree` and `--force` together can still run it in a lane; the migration then
  loses the sidecar records, and it reports both overrides.
- `--force` can override every preflight refusal in 5.2 step 1 (maintainer decision 2026-10-25,
  OQ-12). With `--force`, the migration can therefore run while a live run holds the integration
  lock. It then commits without the lock and can race a driver that publishes to `main`, which is
  the failure the integration lock exists to prevent (measured 2026-09-22). `--force` can also mix
  uncommitted record edits into the migration commit or lose them. The migration reports each
  override, but nothing prevents these results once a person passes `--force`.
- A tooled write is NOT atomic across files (4.3, finding SR-705). The log write is atomic. The
  front-matter update and the directory move come after it. A crash between these steps leaves drift
  that the toolkit can detect and repair deterministically. The committed log retains the metadata change. Recovery of a new record also requires the
  staged body described in 4.3; a log cannot reconstruct prose that was never stored. Until repair,
  a reader can see a `status:` line or a directory that is behind the log.
- The writing tool supplies the `actor` object, and nothing verifies it (comms senders have the same
  limit). It records who CLAIMED to act. It does not authenticate the agent or the model.
- GENERATED SHORT DESCRIPTIONS ARE MODEL OUTPUT (OQ-22, OQ-31). They can be inaccurate. A record
  body can contain prompt-injected or leaked content (some records hold adopted outside-LLM output).
  The tool-less invocation, the quoted-data prompt and the leak-sanitizer check reduce this risk;
  they do not prove the text is benign. The FULL text of every record (about 3,100) is sent to the
  configured model provider. The plan names the host and model, and the maintainer reviews the
  dry-run text before `--apply`. A model outage blocks `--apply` until the description journal is
  complete or the census records the absence.
- C10a depends on the test suite finding each regression. In phase B, a behavior that no test
  exercises can change without anyone noticing. For this reason, each phase-B plan must name the
  behavior that its moved consumers had and the test that checks it (section 7).

## 4. Design

### 4.1 Artifact file shape

```
---
id: abc123
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/<id>.jsonl; use `aw show <id>`; agents read .aw/AGENT_QUICKSTART.md -->
# <Title>
...body...
```

- The front matter uses YAML delimiters (`---`), except on staged prompts (`.aw/records/prompts/`, OQ-25). An artifact other than a staged prompt, a walkthrough, a roadmap, or a status-less research record has exactly two keys, `id` and
  `status`, in that order. A review record has `subject`, `subject_type` and an optional `ref` (4.1a).
  A walkthrough or roadmap has exactly one key, `id` (see the walkthrough bullet below).
  A status-less `research` record (`research-prompt` records and status-less legacy research notes) omits `status` from its event-log checkpoint and carries a one-key `id`-only front-matter mirror, matching walkthroughs and roadmaps; status-bearing `research` records and all other non-walkthrough, non-roadmap artifact types keep the strict two-key `id` and `status` mirror (maintainer decision 2026-11-21, Option A).
  A staged prompt under `.aw/records/prompts/` stays upload-ready with zero visible non-prompt lines (`AGENTS.md`, "Writing prompts for another AI"): it has NO `---` front matter, and instead carries its `id` and `status` mirror plus pointer notice in a single leading HTML comment on line 1 (`<!-- aw-managed-prompt: id: <id> | status: <status> . Pipeline metadata only; not part of the prompt. Metadata: .aw/records/meta/<id>.jsonl -->`). Unlike the artifact banner, this comment contains NO instruction addressed to an agent, because an uploaded prompt shows the raw comment to an outside model, which could follow it (today's `prompts._METADATA_TRAILER` uses the same "pipeline metadata only" wording), while `prompt_kind`, `set`, `order` and history live in `meta/<id>.jsonl` (maintainer decision 2026-10-31, OQ-25).
  `artifact_meta` parses both the `---` front matter and the staged-prompt HTML-comment mirror with a strict line grammar, not with a YAML library. This
  avoids a new dependency (C8) and removes ambiguity.
- The banner is ONE HTML comment. The proposed `# START README FIRST` H1 block was rejected for three
  reasons:
  - GitHub shows an H1 as a large heading.
  - It conflicts with the "first H1 is the title" rule in the `ipd_schema` section-order checks.
  - About 80 tokens in each of about 2,000 files is a real cost that repeats on every read.

  GitHub does not show the comment, and agents still read it. `artifact_meta` owns the exact text as
  a template, and a check confirms that the comment is present. For artifacts with `---` front matter, the comment
  points to `meta/<id>.jsonl` and `aw show <id>`. For staged prompts, the single leading `aw-managed-prompt` HTML comment combines the `id`/`status` mirror and that pointer so only one comment precedes the prompt body (OQ-25). For review records (4.1a), the text is:
  `<!-- aw-managed: review metadata lives in .aw/records/meta/<subject>.jsonl; use aw show <subject>; agents read .aw/AGENT_QUICKSTART.md -->`.
- The installer creates `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md`. These files do not exist
  today.
- Records have no `## Workflow history` section. `aw show <id6> --history` shows the history.
- Records that are not artifacts (maintainer decision 2026-10-25, OQ-2):
  - Walkthroughs get an `id6`, a ONE-key front matter (`id` only) and an event log. A walkthrough
    with no `id6` in any form gets one at migration (5.2 step 3). Walkthroughs have NO status
    (maintainer decision 2026-10-25, round 9, finding SR-801): their log has `create`, `set`,
    `unset`, `note`, `rename`, `checkpoint` and `legacy` events, and never a `transition` event. So
    this spec adds no status vocabulary for them (N2), and `attention_contract.TREE_POLICY` keeps
    walkthroughs untracked. Measured at r9: 24 of 27 tracked walkthroughs have no `- Status:` line,
    and the other 3 hold free prose (for example `IN PROGRESS - Stage 1 ...`). The migration moves
    such a prose line into the body unchanged; it does not map it to a status.
  - Comms messages do NOT change: no `id6`, no front matter and no event log (N4). `aw check meta`
    does not report them as orphans.
  - Research companion data files (the files in a `<doc-stem>.data/` directory) do NOT change, and
    `aw check meta` does not report them as orphans.
  - For research reference packages, the plan decides.

  The plan must also decide, by name, how to handle:
  - `roadmaps/` (1 record, metadata in bold prose, excluded from attention by decision `uxb0tz`);
  - `prompt-library/` (4 files, no id);
  - research companion directories `<doc-stem>.data/` (backlog `mtdxiu`);
  - READMEs, which are not records and are excluded.

### 4.1a Review records are events in their SUBJECT's log

MAINTAINER DECISION, 2026-09-25, made during spec review (finding SR-001).

THE PROBLEM: the `id6` in a review record's filename is the `id6` of the REVIEWED artifact. This is
a deliberate design, so that the link survives renames (`.aw/records/reviews/README.md`, section
"Naming": "`<id6>` is the REVIEWED ARTIFACT's id6, not a fresh identifier"). At round 1, all 338 review
records used the `id6` of their subject, and none had an id of its own. With the path rule in 4.2, a
review and its subject would therefore use the SAME file `meta/<id6>.jsonl`. The second writer would
damage or refuse the first writer's history. The first version of this spec did not address this, and
its field list in 4.2 named `subject-id/type (reviews)`, which implied that reviews get a log.

THE DECISION: a review has NO log and NO id of its own. Each review ROUND is ONE event in the
SUBJECT's log. A review is metadata about its subject. Also, 4.4 lets only a review event set
`readiness`, so the review must be an event in the subject's log.

RESULTS (points R1 to R4):

R1. A new event type `op: review` (added to the `op` list in 4.2). It has `round` (an integer that
   matches the file's `## Round <n>` heading), `verdict` (typed by `review_kind`, as amended in K1 to K5),
   `reviewer`, and, for a gate review of a plan, `readiness`. A tool writes the verdict. Today the verdict is a
   hand-editable `- Verdict:` line.
R2. The review FILE keeps its `## Round <n>`, `### Findings` and `### Decisions` TABLES as readable text (N3). Their shape does
   not change, and `review_findings` still parses those body sections, while reading the file's front matter (`subject`, `subject_type` and optional `ref`) and the subject's replayed review verdicts through `artifact_meta` (deleting `review_findings._META_RE`, AC-1). The file's front matter is `subject: <id6>`
   and `subject_type: <ipd|spec>` (plus optional `ref`), NOT `id:`. So no tool can mistake the file for an artifact with
   its own log.
R3. `aw check meta` (4.6) treats a review file as a dependent of its subject. It checks a
   one-to-one match between the file's round numbers and its subject-log review events (K4).
   Equal counts alone are insufficient: rounds 1 and 3 do not match events for rounds 1 and 2.
R4. `review_findings.subject_gating_blocks` still reads the findings of the current round from the
   FILE (identifying the subject via `artifact_meta`), while the verdict and `readiness` come from the subject's log.

REJECTED ALTERNATIVES:
- (a) Reviews get no log, and their fields stay in the file. Rejected because the verdict stays
  forgeable, which is P2, the problem that this spec exists to fix.
- (b) Give each review its own `id6` and link it with a separate field. Rejected because it renames
  all 338 records and reverses the deliberate link-by-subject design, with no benefit that the
  subject's log does not already give.

THIS DECISION CANNOT BE EASILY REVERSED. It sets the review record's front-matter shape and a new
event type in a tracked format that every later review writes. To reverse it later, every review
event must be rewritten.

ROUND-2 AMENDMENT: TYPED REVIEW KINDS (maintainer decision 2026-10-24, finding SR-104). After round
1, the spec-refinement pipeline (spec `18hh1u`, Set `specflow`) started to write review records that
break two assumptions above:
- 18 of these records (at round 3) have their OWN `id6`. Example:
  `20261024-specflow-04-vprs7o-spec-refinement.agy.gemini38flashhigh.review.md`, subject `18hh1u`.
- Their verdicts report whether the refinement CONVERGED (`18hh1u` section 6.3:
  `REVIEWED - MATERIAL CHANGES APPLIED | NO MATERIAL IMPROVEMENTS FOUND`). They do not report approval.

The maintainer requires that this type of multi-round iteration continue to work. Therefore (points
K1 to K6):

K1. Every `op: review` event has `review_kind`, which is `gate` or `refinement`. (The name follows the
   naming rule in 4.5c.)
K2. `/plan-review`, `/spec-review` and `aw ipd recheck-readiness` write `gate` events. The `verdict`
   of a `gate` event is one of `plan_readiness.VERDICTS`. Only a `gate` event can have `readiness`
   (4.4).
K3. An iterative refinement pipeline writes `refinement` events. The `verdict` of a `refinement`
   event comes from a separate closed vocabulary that the registry owns. That vocabulary contains at
   least the two `18hh1u` values. A `refinement` event NEVER has `readiness`. A `refinement` event
   alone never satisfies the transition authority for `->reviewed` (4.4). A subject can have any
   number of refinement rounds. The round number orders rounds within one review file, and `seq` orders all events for the subject.
K4. How each event is matched to its review file (`review_ref`):
   - A review record whose filename `id6` differs from its subject keeps its own `id6` as a reference.
     The writer records the reference as `review_ref` in the subject's events and as `ref: <own-id6>` in its
     front matter. (There are 18 such records at round 5, 19 at round 6 and 21 at round 7. All are
     `specflow` refinement records for `18hh1u`.)
   - When several review files use the subject's `id6`, each file uses its date prefix or its
     clustered filename stem (for example `20260930-reqids-02` and `20261007-reqids-02`) as
     `review_ref`, in its front matter (`ref: <stem>`) and in its events. This case applies to the 4
     historical pairs of gate re-reviews for `rtvdak`, `e25iy9`, `l4vw9o` and `urv602`, from
     2026-09-30 and 2026-10-07.
   - A sole review file that uses the subject's `id6` has no `review_ref` when migrated, or when
     first created after cutover. This absence becomes the permanent default reference for that file. Adding another review file does not change existing events or that default binding.
     Every additional file gets a nonempty reference unique within its subject. References remain
     stable on file renames; a date or stem is an initial reference value, not a value recomputed
     from the current filename.
   - No record is renamed.

   A subject can have SEVERAL review files (5 subjects have more than one at round 5, and `18hh1u`
   has 18). So the round-identity rule in 4.6 compares events for each pair of subject and review file. It
   compares each file's rounds with the subject's `review` events that have that file's `review_ref`.
   For the permanently designated default file, it uses events with no `review_ref`, even after
   another file is added. It never compares one file with all of the subject's events. The loader
   rejects duplicate bindings and duplicate round numbers within a file binding. Missing files or
   unresolved bindings remain visible as defects; the loader never assigns them to another file.
K5. The migration keeps every legacy verdict string UNCHANGED in the event field `legacy_verdict`. The
   vocabulary checks apply only to events written after the cutover. So the migration keeps the 29
   off-vocabulary verdicts measured at round 5, and it does not map them to new values (the
   legacy-import rule, 4.2a). These were 14 `REVIEWED - MATERIAL CHANGES APPLIED`, 11 `REVIEWED`, 3
   `REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION`, and 1
   `REVIEWED - CONVERGED WITH REVISIONS`. The migration sets `review_kind` from the writer, where the record shows the writer: the `specflow`
   refinement files are `refinement`, and all other files are `gate`. No readiness check and no
   approval check uses an event that has `legacy_verdict`.

   K5a. A file's `- Verdict:` line is ONE verdict for the whole file, but a file can have several rounds
   (124 files had two or more rounds at round 3). So the migration puts the file's verdict, and the
   file's one `Reviewer` value and one `Reviewed-At` value (as `observed_day`, 4.2a), on the event of the LAST round only. The
   events of earlier rounds have `legacy_verdict: null` and the observed round number. A verdict for
   each round would be invented data (4.2a).
K6. The other bullet-block fields of a review record become fields OF THE REVIEW EVENT: `Reviewer`
   becomes `reviewer`, `Reviewed-At` becomes `observed_day` (it is a day, not a time; 4.2a), and the `Findings` summary bullet becomes
   `findings_summary`. (`/plan-review` started to write the `Findings` bullet on 2026-10-12. 431
   records have it.) `Findings` is a summary of the file's findings table, so a check compares the
   event value with the table and does not trust it.

Coordination: spec `18hh1u` is at `draft`. Whichever of the two specs is implemented second must
agree with this section. The registry owns the refinement verdict vocabulary. The text of neither
spec owns it.

### 4.2 Event log: `.aw/records/meta/<id6>.jsonl`

- The log files are tracked. They are in one flat directory. (This resolves `2vev8j` OQ-3. About
  3,100 logs at round 2 is not a problem for git or for file systems. Splitting the directory later is
  a change that can be reversed.)
- Every interface call and every path calculation validates `<id6>` with a FULL match against
  `artifact_core.ID6_RE` (`\A[0-9a-z]{6}\Z`). This prevents directory traversal. A `^...$` pattern
  with `re.match` is NOT sufficient, because `$` also matches before a final newline.
- Each line is one JSON object, in UTF-8, with sorted keys, no trailing whitespace, and a line feed
  (LF) at the end.
- Event schema, version 1:
  - `v`: the schema version (integer).
  - `seq`: the sequence number (integer), with no gaps, for each artifact. `0` is the migration
    checkpoint of a migrated artifact, and the migration's `legacy` and `review` events follow it as
    `1`, `2`, and so on (4.2a). `1` is the creation event of an artifact created after the
    cutover (from `2vev8j` 4.3).
  - `append` (integer, round 16, maintainer decision OQ-24): the `seq` of the first event of the
    write that added this event. A single-event write has `append` equal to its own `seq`. Events
    of one write have consecutive `seq` values and the same `append`, `at` and `actor`. The loader
    checks every "same append" rule in this spec against this key (LOADER VALIDATION, 4.3). The
    migration writes the checkpoint and its imported events as one append with `append` 0.
  - `at`: an RFC 3339 timestamp in UTC, with a time of day, always. It is used for display, and for age and staleness comparisons on the UTC
    clock (4.2b). It never sets the order (from
    `2vev8j` 4.4). It is the time the event was WRITTEN, so every event that the migration writes has the
    migration's time. A day-only value is never an event time (maintainer decision 2026-10-25, round 9,
    finding SR-808): after the cutover, no writer stores a day without a time in a log, except fields that mirror a filename or preserve an imported day-only value:
    `filename_date` (4.2b), `created_day` (known legacy creation day, 4.2b) and `observed_day`
    (an imported legacy history day, 4.2a), plus checkpoint `last_history_day` (4.4).
    New creations use a full timestamp, not `created_day`.
  - `actor`: an OBJECT, not a string (round 8, finding SR-702). Keys:
    - `tool`: the `aw` command or workflow that wrote the event, for example `aw specs set` or
      `/spec-review`. Always present.
    - `ace`: the agent environment, for example `opencode` or `antigravity`.
    - `host`: the runner host id, for example `oc` or `agy`.
    - `model`: the model that ACTUALLY ran (the resolved model id).
    - `variant`: the effort level or variant.
    - `run_id` and `attempt` (integer): the run and the attempt that wrote the event.

    Every key except `tool` is written only when the writer knows its value. A key with no value is
    left out; it is never written as `null`. The writer must refuse these values in the `actor`
    object and in `message`: session ids (the leak sanitizer's `session-id` rule, the `ses_`
    pattern in `leak_sanitizer.py`), command lines, absolute or home-directory file-system paths,
    user names and host names. These values stay in the gitignored run records. Relative paths in
    the payload keys and field values `path`, `from_path`, `out_of_scope_paths` and
    `widened_paths` (spec `37am1y` adds `changed_paths`) are allowed: `path` is
    records-root-relative and checked by the path rules (PATH HISTORY below), while
    `out_of_scope_paths` and `widened_paths` (along with `from_path` and spec `37am1y`'s
    `changed_paths`) are repository-relative (relative, no `..`, not absolute,
    leak-sanitizer-scanned, and resolving inside the repository root). The
    REQUESTED model is not part of the actor; spec `37am1y`'s `turn` event carries it as the payload key
    `requested_model`. The actor of a `turn` event is specified in spec `37am1y`.
    The actor is an object now because the log is tracked, and its schema cannot be reversed after
    the corpus is migrated. The cache, in contrast, can be rebuilt at any time. So a query must be
    able to answer "which model changed what in which run" without parsing free text (P1).
  - `op`: the event type. One of `create`, `set`, `unset`, `transition`, `note`, `checkpoint`,
    `legacy`, `review` (4.1a), `coverage` (4.4), `rename`, `finalize` and `turn` (reserved; payloads in spec `37am1y`).
  - `fields`: for `create`, `set` and `checkpoint`, an object that maps each field to its new value.
    For `unset`, a list of field names.
  - `from` and `to`: for `transition` (a status change). The writer validates them against the
    lifecycle table of the artifact's TYPE. Not every type has a table. At round 2:
    - specs use `attention_contract.SPEC_TRANSITIONS`;
    - backlog items use `attention_contract.BACKLOG_TRANSITIONS` (added after round 1, backlog `cc2m29`);
    - plans use the `ipd_lifecycle` ranks and `ipd_lifecycle._LEGAL_BACKWARD_EDGES`;
    - research, prompts and releases have no table, and only the target VALUE is validated.

    A type with no table validates only the value, as today. This spec does not add tables (N2). The
    implementation uses the tables that exist at implementation time, not this list.
  - `by_human`: a boolean. It is present only on events that a setter records with `--by-human`.
  - `overrides`: a list of the override flags the setter was given (`allow-open-questions`,
    `allow-terminal-reopen`, `allow-unresolvable-release-sentinel`), present only when at least one
    was used, so every overridden transition can be found by query. `aw specs set --date` is refused
    once `metadata_schema` is 2, because an event's `at` is always its write time; the original day
    may still go in `message` (maintainer decision 2026-11-02, plan `cxxmyv` OQ-01).
  - `message`: optional free text.
  - `legacy`: for `op: legacy`, the original line unchanged, `observed_day` (the day the line states, as written, with no clock conversion), the original position
    in the file, `ordering_confidence` (`known`, `inferred-from-git` or `unknown`), per 4.2a, and
    `source`: `history` for a line from the record's `## Workflow history` section, or `sidecar` for
    a record from the history sidecar. For `source: sidecar`, the original line is the sidecar's JSON
    object unchanged, including the rename keys (5.2 step 2).
  - For `op: rename` (round 9, finding SR-802): `verb` (`rename`, `group` or `archive`; see PATH
    HISTORY) and `path`. `aw rename` and `aw group` append it, in the same append as the `set` of any changed `set` or `order` field. It
    replaces the rename ledger that `record_history.append_rename` writes into the sidecar today.
    Maintainer decision 2026-10-25. This op name cannot be reversed after the cutover, like every
    other part of the log format.
  - PATH HISTORY (round 15, maintainer decision OQ-17). Every event that changes where the
    artifact's file lives carries `path`: the NEW path, relative to the resolved records root (for
    example `plans/executed/20261024-revsteps-01-3bwrfx-....ipd.md`). This applies to `create`, the
    migration `checkpoint`, `rename`, and every `transition` that moves the file to a different
    disposition directory. `rename` has three verbs: `rename` and `group` (`aw rename`, `aw group`)
    and `archive`, which records a move into an archive shard with no status change
    (`aw archive plans`, `plans_archive.apply_shard_moves`). `aw research mv` writes verb `rename`
    and `aw research set-assign` writes verb `group`. A research shelf move (`research_archive`,
    `aw research promote`) changes status, so it is a `transition` that carries `path`. An event never carries the old path: the previous path is the
    `path` of the previous path-bearing event in `seq` order, and the `create` or `checkpoint` event
    always carries the first one (for a record that the cutover renamed, the checkpoint carries the
    OLD path and a `rename` event in the same append carries the new one, OQ-28). The writer refuses an absolute path, a path containing `..`, and a
    path outside the records root; the leak sanitizer scans the value like every other log string.
    WHO MOVED IT is the event's `actor` object and `by_human` flag: `by_human` true for a human,
    otherwise `actor.tool` (for example `oc_runipd`), `actor.model` (for example
    `gpt-6-astra-medium`), `actor.host`, and `actor.run_id` with `actor.attempt` when a runner did
    it. The event `at` is the time. The legacy `from_name`/`to_name` sidecar keys survive unchanged
    inside imported `legacy` events (5.2 step 2). A move made WITHOUT a tool (a hand `git mv`, or a
    pull that brings a move) has no event: the cache shows the discovered path (AC-26), and
    `aw check meta` reports the difference from the newest logged `path` as `path-drift` (4.6).
    If the operation journal holds a pending move for that artifact (4.3), `aw meta repair`
    completes the move from the log and appends no event. Otherwise (a move made without a tool),
    it appends, after a person confirms it, a `rename` event with verb `rename`,
    `actor.tool: aw meta repair` and no `by_human` key.
  - For a new `op: review` (4.1a): `round` (positive integer), `verdict` (string),
    `review_kind` (`gate` or `refinement`), `reviewer` (string), and optional `review_ref`,
    `findings_summary`, `review_depth` and `readiness` (gate reviews of plans only). Migrated review
    events instead carry `legacy_verdict` (and, on the last round only, `observed_day`), which is the original string on the last round or JSON
    null on earlier rounds (K5a). They omit `verdict` and omit unknown reviewer values rather than
    inventing them. A new writer cannot use this migration exception.
  - For `op: coverage` (4.4): `coverage` and `coverage_fingerprint` (strings). The event's `at` and
    `actor` record when and by whom the coverage was checked. `coverage_checked` (string) is kept only
    on migrated values, because today it is a day plus a model name (`2026-10-06 by <model>`, 39
    plans at r9).
  - `op: finalize` and `op: turn`, per-item attribution (`AW-ITEM`) and money amounts are
    specified in spec `37am1y` (execution record, split from this spec 2026-11-01). This spec
    reserves the two op names in the op list and the registry; their payload schemas, writers and
    cache tables are owned there. Until `37am1y` is implemented, finalize writes the plan's
    `scope_result`, `out_of_scope_paths` and `widened_paths` (each path with its reason, 25kzda
    5.5a) as a `set` in the append that contains the `transition` to `executed` (4.2c, 4.4).
    Rollup retirement writes none of them.
- IRREVERSIBLE AFTER THE CUTOVER. These become part of the tracked format that every later writer
  and reader depends on, so changing them later means rewriting every log: the event envelope
  (`v`, `seq`, `append`, `at`, `actor`); every op name and op payload schema (including `finalize`,
  `turn`, `review`, `coverage` and `rename`); the records-root-relative `path` rule; the field names
  (including `short_description`, `plan_role`, `research_kind`, `prompt_kind`, `ace` and `model`);
  the in-file mirror formats (4.1, OQ-25); and the filenames produced by the OQ-26 renames.
- FIELD NAMES in the log are lowercase snake_case and follow the naming rule in 4.5c. The migration
  renames the legacy field `Kind` (the plan role: `child`, `orchestrator` and so on) to `plan_role`
  (maintainer decision 2026-10-25, finding SR-703). It also renames the research YAML key `kind`
  (161 records at r9, for example `research-report` and `findings`) to `research_kind`, and the
  prompt `Kind` in the `aw-prompt` comment (24 staged prompts at r18, for example `run-once`) to `prompt_kind`
  (maintainer decision 2026-10-25, round 9, finding SR-809). This rename cannot be reversed, because every
  migrated log and every later writer uses the new name. The other legacy names map one to one: for
  example `Work-Kind` becomes `work_kind`, `Gate-Kind` becomes `gate_kind`, and `Blocks-Release`
  becomes `blocks_release`. The same Set updates the `aw` options and the documents that name `Kind`
  (5.4).
- The log stores `item_dependencies` PARSED, not as the raw bullet text:
  - `dependency_declaration` is `listed`, `none` or `unresolved`. If the field is not present, the
    artifact declared nothing.
  - An ordered list of conditions. Each condition is
    `{condition, target_type, required_status, target_id6, raw}`, and `condition` is `executed`,
    `exists` or `state`.

  The three forms in use today make a closed grammar. Measured at round 8: `executed:<id6>` 464
  times, `exists:<type>:<id6>` 5 times, and `state:<type>:<status>:<id6>` 5 times. `none` is a
  POSITIVE statement, and `ipd_dependency_statement_gate` treats it differently from a missing
  field. So the store must always keep `none` and "no field" separate.
- Every `create` or initial `checkpoint` declares the record's `id` and `type`. They must agree
  with the log filename and the record owner. Later events cannot change either value. A new log
  starts with exactly one `create` at seq 1; a migrated log starts with exactly one `checkpoint` at
  seq 0. No other initial shape or later create/checkpoint is valid. Event version 1 is explicit;
  unsupported versions refuse without altering the source.
- Replay validates each operation against its prior state. A transition's `from` must equal that
  state, as well as form a legal edge to `to`. Generic `set`/`unset` cannot write status or
  identity. A `set` or `unset` of an EVENT-OWNED field is valid ONLY inside the append that
  contains its owning event, and is refused everywhere else. The owners are: `readiness` and
  `review_depth`: set ONLY by replaying the payload of a gate `review` event (a `set` of either is
  always refused); `readiness` is cleared by an `unset` in the append of a backward `transition`
  to `draft` or `to-review`. `coverage` and `coverage_fingerprint`: an `op: coverage` event (4.4).
  `approval`: a `set` in the append that contains the `transition` to `approved`, and an `unset` in
  the append that contains a `transition` away from `approved` (4.4). `scope_result`, `out_of_scope_paths` and `widened_paths`: a `set` by finalize in the append
  that contains a plan's `transition` to `executed`. `path`: path-bearing events. "Same append" is checked with the `append` key. An approved transition cannot be
  manufactured by a legal-looking edge with the wrong starting status. A `note` event changes no field. Op payload keys (for example `review_kind`, `coverage_fingerprint`) are validated by a per-op schema in the registry,
  separate from the field list. The loader and writer enforce the same rules; migration-only
  checkpoint and legacy exceptions remain explicit.
- The current state is the replay of the events in `seq` order (section 0). The log holds EVERY
  aw-owned field (4.2c). Review records have no log (4.1a). The registry in `artifact_meta` lists the
  exact fields for each type, and the writer and the loader refuse unknown fields.
- SHORT DESCRIPTION (round 15, maintainer decisions OQ-19 and OQ-22). Every artifact and
  walkthrough may carry a logged field `short_description`: one line of at most
  `attention_contract.MAX_DESCRIPTIVE_LEN` (300) characters, refused by
  `attention_contract.refuse_unsafe_descriptive` with the 300-character bound. The cache copies it
  into `artifacts.short_description`, and `aw attention --details` and `aw find` read that column
  instead of parsing body prose.
  - WHO WRITES IT. The creating command of each type: `aw backlog new --summary`, `aw specs new
    --summary`, `aw releases new --summary`, `aw research new --summary`, `aw adopt --summary`,
    and a new `--summary` option on `aw ipd scaffold` and `aw prompts new`; and a setter for any type
    (the plan names it). Walkthroughs have no creating command today; the plan names the tooled
    command that creates a walkthrough and its log (for example `aw walkthrough new`), because after
    the cutover a walkthrough written by hand has no log and `aw check meta` reports it as an orphan
    (4.6). Today `aw specs new --summary` accepts up to `MAX_PROSE_DESCRIPTIVE_LEN` (4,300)
    characters; under this spec the logged field takes at most 300, and longer `--summary` text
    for a spec is written to the body as its summary section and no `short_description` is
    written; the record shows its title until a setter writes one. The field is optional at creation; a record without it shows its title.
  - HOW THE MIGRATION FILLS IT (OQ-22). A record whose legacy mirror already carries a tool-written
    short description (the bullet `Short-Description`, the staged-prompt comment key
    `Short-Description`, or the research YAML key `short-description`, all written by the
    pre-cutover creating commands and setters) keeps that value verbatim as its
    `short_description`, without `description_source`, `description_model` or
    `description_prompt_version`, and is not sent to the model. Reason: AC-10 requires that no
    legacy field value is lost, and the OQ-22 measurement below (sources `Scope`, `Summary`, title,
    `Concern`) predates the inline field. An inline value that fails the short-description
    validation (`m0001_describe.validate`: empty, over 300 characters, newline or control
    character, leak-sanitizer finding, or absolute path) refuses the run and names the record and
    the reason; the migration never truncates, replaces or drops it. For every other record, a cheap
    model writes `short_description` from the record's full text, using a tracked prompt file that
    requires clear, concise, accurate text in the style of ASD-STE100 (without its controlled
    vocabulary), saying what the record does, addresses or defines, with no superfluous information;
    it never restates the record type (a plan's description does not say it is a plan). Measured
    2026-10-26: today's `attention._extract_detail` source is `Scope` for 1,726 records, `Summary`
    for 1,305, the title for 76 and `Concern` for 1; 7 have none; 1,402 sources exceed 300
    characters.
  - DESCRIPTION JOURNAL. The migration keeps a gitignored description journal next to its
    migration journal, one entry per record, keyed by its `id6` or, for a record that step 3 gives
    a new `id6`, by its current records-root-relative path (step 3 records each minted `id6` in the
    migration journal, so every dry run and the apply mint the same value). Each entry holds the text, the model, the prompt version and a
    SHA-256 digest of the record's source text. Every run, including a dry run, reuses each entry
    whose source digest still matches, and calls the model only for records with no entry or a
    changed source, saving each result as soon as it arrives, so an interrupted run resumes without
    calling the model again for finished records. The dry run therefore shows the real text, and
    `--apply` makes no new call for unchanged records. Passing `--describe-limit 0` reuses every
    journal entry whose digests match and makes no model call and no policy probe; records with no
    matching entry stay listed as lacking a description, so `--apply` still refuses until the
    journal is complete or the census records the absence. `--no-describe` keeps its existing
    meaning (skips both journal reuse and model calls).
  - SAFEGUARDS (maintainer decision OQ-31). Record text is untrusted DATA, never instructions. The
    generation call grants no tool, file-system or network permission beyond the model request (a
    tool-less host mode, or a scratch working directory with no write access); the Antigravity
    launcher's default `--dangerously-skip-permissions` posture is not used. The prompt presents the
    record text as quoted data. Each result must pass `refuse_unsafe_descriptive` (300-character
    bound) AND the leak sanitizer (`aw sanitize` rules) before it is journaled. A value that fails
    either check is regenerated once and otherwise left absent and listed in the census, never
    truncated. The checkpoint records `description_source: generated` with the model and prompt
    version. If the model cannot be reached, the dry run reports which records still lack a
    description and `--apply` refuses until the journal is complete (or the census records a
    deliberate absence).
  - The longer prose of `Summary`, `Scope` and `Concern` still moves to the body unchanged.
- Prose fields (`Summary`, `Scope`, `Concern`, `Motivation`, `Relation to prior work`) move into BODY
  sections during the migration. They do not go into the log (N3). `title` stays the H1 heading. Today,
  every write path refuses unsafe descriptive values in these fields (specs and releases `uz05bl`,
  research `deftzy`, backlog Summary `dtg7dz`, research checker `xnogdl`). These refusals MUST stay.
  They move with the field to the body-section writer. They also apply to every string value that
  `artifact_meta` writes into a log or into the in-file mirror (front matter or staged-prompt HTML comment, 4.1), with ONE exception (round 14,
  finding SR-903): the migration's imported values (`legacy.line`, the unchanged sidecar JSON
  object, and `legacy_verdict`) are stored byte-for-byte without the length or control-character
  refusal, because 4.2a and AC-10 require that no legacy text is changed or lost. Measured at r14:
  34 of 82,506 inline history lines fail `attention_contract.is_safe_prose_descriptive` (33 exceed
  `MAX_PROSE_DESCRIPTIVE_LEN` of 4,300 characters, the longest is 5,736; 1 contains a control
  character). JSON encoding escapes any control character, so the one-line JSONL rule (4.2) still
  holds. Every writer other than the migration keeps the refusal, and display paths (`aw show
  --history`) render imported text through the existing output-safety rules rather than raw.

### 4.2a Legacy import without invented precision (taken from `2vev8j` 4.7)

The migration keeps each legacy history line unchanged, as a `legacy` event. The event has
`observed_day`, the line's original position in the file, and an `ordering_confidence` value (`known`,
`inferred-from-git` or `unknown`). The validated chain of events starts at the `seq` 0 checkpoint,
which accepts the migrated state as correct.

LAYOUT OF A MIGRATED LOG (maintainer decision 2026-10-25, round 9, finding SR-807): `seq` 0 is the
checkpoint. The `legacy` events follow it, first the inline history lines in their original file
order, then the sidecar records in sidecar file order, then the `review` events of the record's
review files (4.1a). All of these events form ONE append with `append` 0 (4.2). The checkpoint also carries the record's `path`, `short_description` and, for a plan with a `Scope-Exceeded` bullet, `scope_result` (5.2 step 4). No `finalize` or `turn` event is written for earlier work. The first event written after the cutover takes the next `seq`. The `seq` of a
`legacy` event is IMPORT order, not time order; `ordering_confidence` states how much that order
means. A `legacy` event and a `note` event change NO field during replay, so the state after the
legacy events is the checkpoint state. A migrated `review` event changes no status either; it sets
only the review values of 4.5a. The loader does NOT validate transitions across the legacy events,
because they carry no transition. Some legacy history went back and forth across several
days, and no reader can order it. With this rule, that history no longer causes false failures, and
the migration does not invent an order. The same rule applies to every other legacy value that has no
exact match in the new vocabulary, for example the off-vocabulary review verdicts in 4.1a. Keep the
value unchanged, mark it as legacy, and do not map it.

### 4.2b One clock for each stored value (taken from `2vev8j` 4.4, as amended 2026-10-13)

- Every writer records the event `at` in UTC. Local time is used only for display. Use the shared UTC
  helper in `artifact_core` (Set `5ivkdh`). Do not write a new helper.
- A READER MUST USE THE CLOCK THAT WROTE THE STORED VALUE. Code that compares a stored date with
  "today" (for age, staleness, retention or cleanup) calculates "today" on the SAME clock that wrote
  the value:
  - A UTC value (the event `at`) is compared with "today" in UTC.
  - A LOCAL value (the filename date prefix, and the workflow-artifacts `RUN_ID`, which
    `DECISIONS.md` D55 defines as local) is compared with "today" in local time.

  Readers do NOT use UTC by default. Reason, from a measurement: plan `840y6i` finding F-01 found ten
  artifacts whose staleness result changed with the reader's time zone.
- FILENAME DATE AND CREATION ARE DISTINCT (maintainer decision 2026-10-26, OQ-16).
  `filename_date` is the LOCAL-clock day represented by the filename prefix. It can be a group's
  date: research filenames use the Set date, while their `created` field records the individual
  report's creation day. For example, research `cxe3dw` has filename date 2026-09-03 and creation
  day 2026-09-23. Neither value is drift. The migration must preserve both facts.
- Initial `create` and `checkpoint` events carry `filename_date`. A migrated checkpoint also
  carries `created_day` when legacy creation information exists, preserving the day on its
  original LOCAL clock. If that information is absent, the value remains unknown. Migration
  never substitutes the filename date or its own execution time for an unknown creation value.
  The cache's `created_at` is NULL for migrated records, since a day alone supplies no time of day.
  New records instead use their `create.at` UTC timestamp as `created_at`; they do not write a
  day-only `created_day`. No conversion invents midnight for a legacy day.
- The filename drift check compares the filename prefix with `filename_date`, never with
  `created_day` or `created_at`. Existing filenames (except the OQ-26 cutover rename) and grouping rules do not change. Commands
  that calculate age from legacy creation metadata continue using that preserved day and its
  LOCAL clock. For new creations they use the full timestamp and UTC. Filename-based rules
  continue using the filename day. The registry census records each legacy date field's meaning
  and destination so readers cannot silently swap one date concept for the other.
- Date consumers include `plans_archive._age_days`, `research_archive._age_days`, the dependency
  and carrier grandfathering rules in `check_engine` (`_DATE_LINE_RE`), the citation plan-date
  rule in `ipd_lint`, `plans_refs`, `artifact_rename`, and `config.applies_to_artifact_date`.
  Preserve each consumer's existing source-date meaning and reader clock for migrated records.
  Every per-repository cutover in `.aw/config/project.json` continues to exempt the same existing
  artifacts; migrating or regrouping a record does not make it newly created.
- `tests/test_date_reader_clock_parity.py` (or the test that replaces it) checks this rule (AC-19).

### 4.2c Field registry obligations (round 2, finding SR-106)

For each field that the corpus uses, the registry (OQ-1) must contain the field or record a
deliberate disposition for it. The dispositions are: log field, body section, review-event field, or
a drop with a reason. The migration's field census checks this (AC-20).

The first version of this spec listed these fields: type, set, order, kind, priority, work-kind,
blocks-release, readiness, approval, from-backlog, from-spec, graduated-to, item-dependencies,
gate-kind, gate-ref, gate-summary and version. Round 2 found these additional fields, which the
registry must also include:

| Field | Used by | Source | Required disposition |
|---|---|---|---|
| `coverage`, `coverage-fingerprint`, `coverage-checked` | orchestrator plans (34; r9: 39) | spec `25kzda` 2.5e, `coverage_record.py` | Attestation. Only an `op: coverage` event writes these fields (4.4). `coverage-checked` is kept for migrated values only (4.2). |
| `review-depth` | plans | approved spec `k3yx72` (its section 12 maps itself onto this spec) | A field that the gate `review` event sets, per `k3yx72` section 12. |
| `pipeline` (`standard` or `quick`) | plans | approved spec `4iyd78` | A field with a closed set of values. The writer refuses any other value. |
| `scope-exceeded` | plans (41 at r16) | finalize, `ipd_lifecycle._format_scope_exceeded_value` | The bullet is a list of `path (reason)` entries and exists only when finalize accepted out-of-scope paths. Migration: a plan WITH the bullet gets checkpoint `scope_result: exceeded` and `out_of_scope_paths` parsed to `{path, reason}`, and the raw bullet text is kept for the AC-10 round trip; a plan WITHOUT it gets no `scope_result` (unknown, never `within`), because most executed plans predate the scope gate and accepted widenings were never recorded. After the cutover only finalize writes `scope_result`, in the append that contains the `transition` to `executed` (4.2); spec `37am1y` later moves it into its `finalize` event. |
| `short_description` (new) | all artifacts and walkthroughs | creating commands, a setter, the migration | Tool-written logged field, at most `MAX_DESCRIPTIVE_LEN` (4.2 SHORT DESCRIPTION, OQ-19, OQ-22). The migration checkpoint also carries the migration-only fields `description_source` (`generated`), `description_model` and `description_prompt_version`. |
| `scope_result`, `out_of_scope_paths`, `widened_paths` (new) | plans | finalize | Event-owned fields written by finalize in the append that contains the `transition` to `executed`; a `set` outside that append is refused. A migrated checkpoint carries `scope_result: exceeded`, `out_of_scope_paths` and the raw bullet text `scope_exceeded_raw`, projected into `scope_exceptions` (4.5a). Spec `37am1y` later moves these into its `finalize` event. |
| `summary`, `scope`, `concern`, `question`, `title` (as the details source) | all types | `attention._extract_detail` | Input to the model that writes `short_description` at migration (4.2, OQ-22); the prose itself moves to the body. |
| `attended` | plans (2) | runner | Field. |
| `close-evidence` | backlog (55) | backlog setter | A field that the `done` transition writes. |
| `release-exempt-kind`, `release-exempt-ref` | backlog | `backlog/README.md` (`ghna7l`) | Fields. |
| `scope-paths`, `item-dependencies`, `from-plan`, `supersedes`, `canonical`, `target-id` | several types | existing | Fields. |
| `reviewer`, `reviewed-at`, `findings`, `verdict` | review records | `review_findings.render_review`, `/plan-review` | Review-event fields (4.1a point K6). `reviewed-at` becomes `observed_day`. |
| `kind` (research YAML), `Kind` (prompt `aw-prompt` comment) | research (161), staged prompts (24 of 30 at r18) | `research_contract`, `prompts` | Renamed to `research_kind` and `prompt_kind` (4.2, 4.5c). |
| other keys of the prompt `aw-prompt` comment: `Created` 24, `Author` 16, `Targets` 14, `Concerns` 12, `Set` 8, `Results-go-to` 5, `Results` 4, `Grounding` 2, `Goal` 2, `Reviews-spec`, `Basis`, `Relation` 1 each (r18) | staged prompts | `prompts`, `prompts_index` | Log fields or recorded drops, never body text, because a staged prompt has no visible non-prompt line (OQ-25). 3 research-prompt records also embed a non-leading `aw-prompt` comment below their YAML front matter; the plan decides whether it is metadata (log or drop) or body prose. |
| `ace`, `model` (D177 filename facets) | reviews, staged prompts, specs, research (32 files at r17) | `DECISIONS.md` D177 | Registry fields for every type that can carry them, migrated from the filename, checked as filename mirrors (4.6, OQ-32). Research's existing `model` YAML key maps to the same `model` field. |
| `plan_role` legacy values | plans | `Kind` | Values other than `child` and `orchestrator` (2 at r18: `different-approach`, `tool-defect`) and an absent `Kind` (102 plans) are kept as migrated values under 4.2a; the census lists them; an absent role uses the orchestrator rule of `ipd_lifecycle.retire_orchestrator` (no `plan_role` and `order` 0; spec `77tr3o`). |

Specs that are still at `draft` add more fields. Spec `18hh1u` adds `Prior-Id`, `Slot`, `ACE`,
`Requested-Model`, `Resolved-Model`, `Variant`, `Iteration`, `Contributors`, `Matrix-Ref` and
`Supersedes`. Spec `yfz5u9` adds research YAML keys. This spec does NOT add these fields to the
registry now. Whichever spec is implemented second must agree with the other (section 9).

### 4.3 The single interface: `agent_workflows/artifact_meta.py`

- Functions: `read(id6) -> State`, `history(id6) -> list[Event]`, `query(...)` (for queries across
  all records, used by find, attention and the board), `append(id6, events, *, expect_seq)`,
  `create(...)`, `resolve(path|id6)`, `read_at(id6, rev)` for a staged or committed revision
  (4.4), `read_text(text, *, record_type=None) -> State`, and
  `check_staged_log_append(id6) -> list[str]` (refusal reasons for a staged `meta/<id6>.jsonl`
  change, reading HEAD and staged blobs through `read_at`'s blob path and the loader, 4.8).
  `read_text` runs the same loader as `read_at`, caches nothing, and exists for in-memory text in
  phase B.
- THE CACHE ANSWERS EVERY READ (C5a). Before each public read function answers, it brings the cache
  up to date for the data that it will return. Then it answers with a SQL query. Neither of the two
  checks below is sufficient alone, so the function does both (round 8, finding SR-704):
  1. MEMBERSHIP. For each directory in scope (`meta/`, and every record-type and disposition
     directory), compare the directory's `mtime_ns` with its row in the `directories` table (4.5a).
     If it changed, list the directory again. A directory timestamp alone is only a hint: if
     membership can change without a distinguishable timestamp, verify its entry names again.
     A `stat` of known files cannot find a new file. Recursively discover new subdirectories and
     remove vanished members from the cached inventory.
  2. CONTENT. For each known file, compare `(size, mtime_ns)` with its row in the `files` table.
     A matching size and timestamp is not proof that the bytes are unchanged. If no trusted
     change notification proves identity, the loader compares a digest of the CURRENT working
     bytes, including unstaged bytes. A HEAD or index blob sha cannot substitute for this digest.
     The implementation may use an optimization only with evidence that it detects same-size,
     same-timestamp replacements. AC-13 measures the cost.
     This finds an edit inside a file, which does not change the directory's mtime.

  Changes to target records also invalidate resolved reference values, even if the source log
  did not change. This includes a formerly missing id6, a renamed Set, and `Blocks-Release: next`
  resolving to a different release. Resolve these values against the refreshed target inventory
  before answering; preserve raw declarations unchanged.

  The function gives each changed or new file to the LOADER. The loader is the ONLY code that opens
  and parses a `meta/*.jsonl` log. It validates the log, replays it, and writes the rows. The loader
  can be several functions, but they make one internal component of `artifact_meta`, with one entry
  point. No other code, inside or outside `artifact_meta`, opens a log. The `aw meta repair` command
  and the migration also READ through the loader. They WRITE through the same atomic write path as
  `append`.
- COST OF THE FRESHNESS CHECK. For a query across all records in this repository, the starting
  point is one `stat` call for each file in scope (about 7,500 logs and artifacts) and one for each
  directory. A cheaper method is acceptable ONLY if it can never return a row that is older than its
  file:
  - Directory mtimes alone do NOT meet this condition, because an edit inside a file does not change
    the directory's mtime. The toolkit uses directory mtimes only to find new, deleted and moved files.
    It never uses them in place of the per-file check.
  - `HEAD` plus the index mtime does NOT meet this condition, because it does not detect unstaged
    edits.

  AC-13 measures the end-to-end cost of the method that the plan builds. This spec does not state
  that the cost is acceptable.
- WRITES. Every write (`append`, `create`, `aw meta repair` and the migration) takes a lock on the
  artifact (`platform_lock`, the repository's single wrapper for
  `filelock`) and checks `expect_seq` against the log's current `seq` (optimistic concurrency). Then,
  while it holds the lock, it does these steps IN THIS ORDER. (Round 8, finding SR-705. This replaces
  an earlier statement that the log and the mirror "change together or not at all". The toolkit
  cannot replace three separate files in one atomic step.)
  1. LOG. Write the whole log to a temporary file, call `fsync`, and replace the log in one atomic
     step (logs are small). This step is the COMMIT POINT. If it fails, nothing changed, and the write
     fails (C6). The implementation must distinguish failure before replacement from failure
     after the commit point; a later durability or mirror error must not be reported as no change.
  2. IN-FILE MIRROR. Materialize the required in-file mirror (front matter, or the staged-prompt
     comment, 4.1) with the same atomic-replace method. Walkthroughs have only `id`; they never
     acquire a status line.
  3. DISPOSITION. If the new status belongs in a different lifecycle directory, move the artifact
     file.
  4. CACHE. Update the rows. If this fails, the write still succeeds, and the next read loads the log
     again.

  Before step 1 for `create`, retain the new record's body and intended contained destination in
  a durable, gitignored local operation journal. For rename/group, retain the source and destination
  mapping, including companion paths, before committing the log. The journal is recovery data, not metadata authority. A
  successful repair consumes the journal only after verifying every required file. If its body
  payload is absent, refuse with the missing recovery source; never invent an empty body.
  Subsequent metadata appends refuse pending mirror/move recovery rather than overwriting its
  evidence. `aw meta repair` that only restores mirrors adds no duplicate metadata event and
  leaves the authoritative log byte-identical. Apply `expect_seq` to the current authoritative
  state under the lock; repairs cannot repeat a transition merely to retry its file move.

  After step 1 succeeds, the change has happened, because the log is the authority. If a crash or a failure stops steps 2 or 3,
  the required files may be missing or behind the log. `aw check meta` detects this drift (4.6).
  `aw meta repair` restores mirrors from the log and any pending creation or move from the
  retained recovery data with no human decision. The setter reports this partial result as a failure that names the repair
  command. It never reports it as a success.
- THE LOG IS CORRECT WHEN THE LOG AND THE CACHE DISAGREE. A gitignored cache cannot be the durable
  record (option O2). Git delivers changes from a pull, a merge, a checkout or another worktree as
  edits to logs. So the freshness check, not a fallback that reads the log outside the cache, is
  what makes C5a safe.
- LOADER VALIDATION. The loader refuses a log that has one of these problems:
  - malformed JSON;
  - a gap in `seq`, or a duplicate `seq`;
  - an unknown `op`, an unknown field, or an op payload that fails its per-op schema;
  - an id or type that differs from the artifact's;
  - a status transition that is not in the lifecycle table, or whose `from` is not the prior status;
  - an `append` value that is not the `seq` of the first event of a contiguous run with the same
    `append`, `at` and `actor`, or a "same append" rule (4.2 replay paragraph) that the `append`
    values do not satisfy;
  - a `set` of `scope_result`, `out_of_scope_paths` or `widened_paths` outside the append that contains a plan's `transition` to
    `executed`; the rules for the `finalize` and `turn` event types are in spec `37am1y`;
  - a reserved op (`finalize`, `turn`) whose payload schema no implemented spec has registered;
  - a `path` value that is absolute, contains `..` or lies outside the records root, or a
    path-bearing op without `path`;

  The loader removes any previously valid state projection before recording a refusal. A read
  of that artifact fails and names the problem. A cross-artifact query reports invalid or missing
  records and an incomplete result; it cannot silently omit them and return a clean empty result.
  The in-memory fallback uses the same SQLite schema and validation rules, not a separate Python
  interpretation of the data. It does not turn unreadable sources into valid state.
- BEFORE THE CUTOVER (section 7, phase B), a legacy loader serves the same interface. It parses
  today's bullet block and history section into the same rows. So every caller already reads from the
  cache through `artifact_meta` before the format changes. At the cutover commit, that loader moves,
  without further change, into `migrations/m0001_metadata_v2.py` (5.2).
- Delete every parser listed in section 1 (11 or more, plus the smaller helpers) and the 95
  regular-expression literals, and change their callers to use `artifact_meta`. With one reader, the
  disagreement between `selectors` and `plans_index` on 24 records cannot occur. The plan must record
  which behavior each consumer of the two disagreeing readers loses.

### 4.4 Consumers that change behavior (not only a port)

- `attention._extract_detail` is replaced by `artifacts.short_description`, so the details text
  changes to the generated value (4.2 SHORT DESCRIPTION).
- Finalize writes `scope_result`, `out_of_scope_paths` and `widened_paths` as a `set` in the append
  that contains the `transition` to `executed`, instead of the
  `Scope-Exceeded` bullet (`ipd_lifecycle._format_scope_exceeded_value`, 4.2); spec `37am1y` later
  moves them into its `finalize` event.
- Gate `IPD-S405`, and every gate that reads history, calls `artifact_meta.history`. None reads
  Markdown.
- `attention_contract.last_history_at` becomes the `at` of the newest event written after the
  cutover. If the artifact has none, it is the checkpoint field `last_history_day`, which the
  migration computes with today's `attention_contract.newest_history_record` rule. Without this rule,
  every migrated artifact would look touched on the cutover day, because every migrated event has the
  migration's `at` (4.2; finding SR-808). The published `last_history_at` key of
  `aw attention --format json` keeps its name; its value is a UTC RFC 3339 time when it comes from an
  event and a day (`YYYY-MM-DD`) when it comes from `last_history_day`, and the output states which
  (for example a `last_history_precision` key with `time` or `day`). (At round 2: `newest_history_record` already fixed the
  file-order defect that `2vev8j` evidence E3 described. So this is a port, not a bug fix.)
- READS OF A STAGED OR COMMITTED REVISION ALSO USE THE CACHE (C5a). A gate that compares a staged or
  committed revision calls `artifact_meta.read_at(id6, rev)`. The function:
  1. runs git against the repository that owns the resolved `records_root` (`companion` records live in their own git repository, not the product repository; unversioned `home` and `repository-untracked` placements have no git history for records and return a distinct unversioned result), and finds the git blob sha of `meta/<id6>.jsonl` and of the artifact `.md` file at that revision
     (`git ls-files -s` for the index, `git rev-parse <rev>:<path>` for a commit). Resolve the
     record's path within THAT index or commit, not from its current working-tree location.
     An absent record and an invalid revision have distinct results; neither uses working-tree
     metadata as a fallback;
  2. looks up each blob sha in the cache tables that use blob shas as keys (4.5a: `rev_log_states` and
     `rev_mirrors`);
  3. for a blob sha that is not in the cache, reads the content with `git cat-file` and gives it to the
     SAME loader; if either blob fails loader or mirror validation, `read_at` fails closed with the validation error and caches no valid row in `rev_log_states` or `rev_mirrors` (AC-33).

  Gates never parse git content themselves. The returned `State` contains the replayed log state and
  the mirrored `status` from the `.md` file at that revision (`---` front matter, or the leading `aw-managed-prompt` HTML comment on a staged prompt, 4.1, OQ-25). Gate rules change as follows:
  - "The status changed with no matching history line" becomes "the mirrored `status` differs
    from the replayed state" (drift), or "the staged log violates the allowed event-append rules" (untooled). A valid event
    does not prove which tool or person wrote it (3c).
  - "An executed transition" becomes "the staged status is terminal and the HEAD status is not".
- LIST OF CODE THAT READS HEAD, STAGED OR BRANCH CONTENT. This list was measured again at round 2
  (finding SR-107). It is a MINIMUM. The implementing plan must search again for `git show`,
  `--cached`, `cat-file`, `ls-files -s` and `<ref>:<path>`, and record what happens to each consumer.
  - **Readers of git content that must change to use `read_at`:**
    - `check_engine._status_meta` and `_blob_text`, and their callers `check_status_untooled`,
      `check_status_untooled_range`, `check_staged_illegal_backlog_transition`,
      `_lane_carrier_is_executed`, `_staged_backlog_done_items` and `check_release_gate_consistency`.
    - `agent_workflows/hooks/executed_transition_gate.py`.
    - `agent_workflows/hooks/ipd_dependency_statement_gate.py`.
    - `agent_workflows/hooks/status_untooled_gate.py`, which calls `check_engine`.
    - `agent_workflows/hooks/backlog_blocking_close_gate.py` (missing from the round-1 list).
    - `status_set._prepare_status_change`, which reads the HEAD status.
    - `plan_readiness.review_staleness_index`, which reads plan content at review commits.
    - In `runner_shared`: `backlog_item_paths_for_commit`, `check_review_lane_artifacts`,
      `read_merge_stage`, `classify_conflict_set_for_rederivation` and `integrate_lane_branch`.
    - `ipd_lifecycle._release_own_plan_edit_before_landing`.
  - **Not metadata readers:**
    - `leak_sanitizer.scan_working_tree_counted` reads tracked files to find leaks. This is not a
      metadata read. It must scan `meta/*.jsonl` as ordinary text, because each log contains an
      `actor` object and is a new place where leaks can occur.
    - `artifact_audit.FinalizeEvidenceIndex` reads commit SUBJECT lines, not file content. So it is
      NOT a content reader. The round-1 list included it in error.
    - Code that reads only lists of paths (`work_cmd`, `cli`, `git_commit_helper`, `commit_lock`,
      `clean_delta`) does not change.

  The hooks are in `agent_workflows/hooks/`, not in a top-level `hooks/` directory as round 1 stated.
- `runner_shared._body_change_is_history_insert_only`, and similar finalize scope logic, treat
  `meta/<id6>.jsonl` of the plan that is being finalized as a path that the plan owns.
- `IPD-M107` (an unattested Readiness) is replaced by this rule: `readiness` is written only by a
  gate `review` event (`review_kind: gate`) of the same subject that carries it in its payload
  (4.1a, 4.2). A `set readiness` event is refused (AC-15).
  - `IPD-M113` (Readiness REQUIRED at `reviewed` and `approved`, plan `fhinri`) and the auto-approve
    refusal of a missing readiness (plan `l56tyz`) change to read the replayed state. Their meaning
    does not change.
  - `plan-review` and `spec-review` are agent workflows, not `aw` commands. Their instructions change
    from "write `- Readiness:` into the plan" (`plan-review.md`, "Write the structured `Readiness`
    field") to "run a tooled command that records the review and appends the event". The implementing
    plan names that command.
  - `aw ipd recheck-readiness` (`readiness_recheck.py`, which today replaces the field with a
    regular expression) also appends a gate `review` event. It no longer edits a field.
- THE PLAN `approval` FIELD IS A TRANSITION-OWNED ATTESTATION (round 14, finding SR-901). Today the
  status setter writes `- Approval: <day>, <attestation>: <message>` when a plan enters `approved`,
  removes it when a plan leaves `approved`, and removes `- Readiness:` when a plan moves backward to
  `draft` or `to-review` (`status_set.py`, the `rec.record_type == "plans"` branches that match
  `^- Approval:` and `^- Readiness:`). P2 names `Approval` as a forgeable attestation, so it must
  not become a generic field. Under this spec:
  - Only the append that contains the `transition` to `approved` may set `approval`. Its value
    keeps today's two attestation forms (human, with `by_human: true` on the transition, or
    "recorded via aw ipd set"). A generic `set` of `approval` is refused by the writer and by replay.
  - The append that contains a `transition` away from `approved` also contains an `unset` of
    `approval`. The append that contains a backward `transition` to `draft` or `to-review` also
    contains an `unset` of `readiness`. Replay refuses a log in which these fields survive such a
    transition.
  - This is a port of the current behavior into the event model. It adds no new rule.
- THE `->reviewed` ATTESTATION FOR SPECS USES THE LOG AND BECOMES STRICTER (round 7, finding SR-601).
  Today, ONE predicate, `review_findings.review_attestation_missing`, enforces
  `attention_contract.TRANSITION_AUTHORITY["->reviewed"]` (`review_record: True`). Both spec setters
  (`specs._review_attestation_refusal` and the positional path in `status_set`) and
  `check_engine.check_spec_review_attestation` (`check.spec-review-unattested`) call it.
  - Today it accepts ANY record that names the subject, declares `Subject-Type: spec`, and parses. It
    does not read the verdict. So each of the 24 `specflow` refinement records for `18hh1u` (r18) would
    satisfy it today.
  - Under this spec, it stays one function, and all three callers still use it. It passes only when
    the subject's replayed state has at least one `review` event with `review_kind: gate`, and the review file
    of that event parses. It refuses a subject that has only `refinement` events.
  - Migrated gate events count, whatever their `legacy_verdict` (4.1a point K5 sets `review_kind` during the
    migration). So the cutover does not invalidate a spec that is already at `reviewed`. The check
    still applies only to specs whose current status is `reviewed`, as today.
  - This consumer implements 4.1a point K3. It is a deliberate behavior change, and the plan that
    changes the predicate must state this.
- THE COVERAGE RECORD IS ALSO AN ATTESTATION (round 2, finding SR-106). Spec `25kzda` 2.5e (added
  2026-10-06) records the orchestrator coverage verdict as the bullets `- Coverage:`,
  `- Coverage-Fingerprint:` and `- Coverage-Checked:`, a required history line (`IPD-M112`), and a
  `## Coverage findings` body section. `coverage_record.py` writes all of them. Under this spec:
  - Only an `op: coverage` event writes the coverage fields.
  - The `IPD-M112` rule "attested in workflow history" becomes "the last event that wrote these fields
    is a `coverage` event".
  - The `## Coverage findings` section stays as body text (N3).
  - The record stays outside `frozen_region_digest`, as `25kzda` requires.
- The 4.6 orphan rule ("an artifact with no log is an error") replaces backlog `v5m5y8` (refuse a
  backlog item whose history block is empty). The new rule is stricter.
- The code that walks `.aw/records/` (`selectors`, `artifact_refs`, `check_engine`, `ipd_lint`,
  `specs`, `releases`, `artifact_core.iter_scan_files`) excludes `records/meta/` through ONE shared
  exclusion list. At round 2, `artifact_core` has no such list. The nearest one is
  `layout.TRAVERSAL_EXCLUSIONS`, which only `selectors` uses. `_SKIP_NAMES` is defined three times, in
  `check_engine`, `selectors` and `artifact_refs`. The plan chooses where the list lives and deletes
  the copies. (`attention_contract`, which the round-1 list included, walks no directories.)

### 4.4a Obligations from executed plans (round 2, finding SR-108)

The executed plans in this table did not carry these items, because this spec owns them. Those
plans gave this reason: "A spec is not an accepted carrier type". So this table is the only record
of these obligations, and AC-21 checks it.

| From plan | Obligation of this spec | Evidence required |
|---|---|---|
| `me227c` (researchsel) | Research readers use `artifact_meta`. | Covered by AC-1. |
| `wja06w` (faov03) | After the `aw find` rewrite, `tests/test_find_filters.py` still passes. | A pasted run of that test module. |
| `zyj8io` (selquiet) | An `aw find` selector that matches nothing still exits with code 2. | The pasted exit code. |
| `pw2ln3` (gradtravers) | `graduated-to`, `from-backlog` and `from-spec` come from one store. `aw graduation` preserves explicit Set declarations and reverse origin links as distinct facts. | A test with declarations alone, origin links alone, and both; queries preserve each source of the relationship. |
| `fhinri` (rdyreq) | `IPD-M107` is replaced by the event rule (4.4). | Covered by AC-15. |
| `l56tyz` (rdyclosed) | Auto-approve still refuses a missing readiness. | A pasted test. |
| `63zo2f` (setdisp) | Its row `Carrier: 4sd62s` is closed when the setters change to use `artifact_meta` (4.8). | A reference to the closing evidence. |
| backlog `6tjye0` (done; closed because this spec makes it unnecessary) | Every artifact that has no `id6` gets one (5.2 step 3). | Covered by the census in AC-20. |

### 4.5 SQLite cache: `.aw/state/index.db`

- The cache file is gitignored (by the existing `/state/` rule in `.aw/.gitignore`). It uses the
  standard-library `sqlite3` module in WAL (write-ahead logging) mode.
- The toolkit finds the cache location through the project-context resolver
  (`project_context.resolve_project_context`, as `runner_shared.state_root` finds run state). It does
  NOT assume `<repo>/.aw/`. A repository whose `records_backend` is `companion` or `home` keeps its
  records, and so its `meta/*.jsonl` logs, OUTSIDE the repository. The logs are always under the
  RESOLVED records root, next to the records that they describe (AC-18).
- WHERE THE CACHE IS FOR EACH WORKTREE (measured at round 6, finding SR-501). For the `repository`
  backend, `resolve_project_context` called inside a runner lane worktree returns that worktree's OWN
  `.aw/state`. So each lane has its own `index.db`, which starts empty. Lanes do NOT share a cache.
  This spec does NOT move the `repository`-backend cache to `--git-common-dir` to share it. The first
  build in each lane is a real cost. AC-13 measures it, and this spec does not assume that it is
  small.
- ONE CACHE FOR EACH RESOLVED RECORDS ROOT, AND NO WORKTREE COLUMN (round 8, finding SR-706. This
  replaces the worktree key added in round 5.) One cache file describes exactly one records root:
  - For the `repository` backend, that root is inside each worktree. So each worktree already has its
    own cache file, and a worktree column would have the same value in every row.
  - For `companion` and `home`, every worktree of the repository uses the SAME records files. So rows
    for each worktree would be identical copies of the same data.

  In both cases, the key is `id6` alone. The `meta` table records the resolved records root. If the
  recorded root differs from the root that the toolkit resolves now, the toolkit deletes and rebuilds
  the cache. This gives the protection that the worktree key was meant to give. Pruning by worktree
  (round 5) is deleted. Lane teardown deletes a per-worktree cache together with its worktree.
- ROLE. The cache is the ONLY READ PATH for metadata (C5a). It is never the durable record. Only the
  `artifact_meta` loader fills it (4.3). Every SQL query in `artifact_meta` MUST use parameter
  bindings (`?`) for values. Values must never be interpolated into SQL. Generated table and column identifiers come
  only from validated registry entries and fixed internal vocabulary, with SQLite identifier
  quoting. SQL value placeholders cannot stand for table or column names. User-provided filter
  names must resolve through that registry before a statement is built.
- Tables: see 4.5a. Updates are incremental (4.3). The loader verifies directory membership and current working bytes as required by 4.3.
  Size and timestamp checks are hints, not a freshness guarantee. It replays only changed content,
  but may read unchanged bytes to prove their identity. The cache removes repeated parsing and
  replay; it does not promise to eliminate every file read.
  When a file is removed or moved (for example by a lifecycle transition), the toolkit deletes or
  updates its rows. The `rev_*` tables use git blob shas as keys. A blob sha always identifies the
  same content, so these rows never become out of date and need no freshness check.
- THE SCHEMA VERSION IS A HASH OF THE REGISTRY (round 8, finding SR-707). The toolkit GENERATES the
  per-type tables from the field registry (4.2c, OQ-1). So `meta.schema_hash` is a hash of the
  registry and the cache layout version. Any registry change (a field is added, renamed, or gets a new
  type) causes a rebuild on the next read. No person has to remember to change a version number.
- FAILURES. If the cache cannot be opened or is damaged, the toolkit deletes and rebuilds it. A
  missing or damaged cache alone must not make a command fail (AC-8). If the persistent
  cache cannot be rebuilt, the loader uses an in-memory SQLite database. A source error, exhausted memory,
  or inability to build either database still fails with its real cause; it is not a cache hit. SQLite's own locking (in WAL
  mode) and a busy timeout make concurrent processes wait for each other (for example parallel lanes,
  or a hook that runs during a command). If the cache stays busy after the timeout, the command builds
  the data in memory and answers. A source-validation failure still fails; cache contention alone does not.
- Similar code in this repository: `run_analytics_cache.py` is already a disposable, rebuildable cache
  of the runs tree that uses fingerprints (the model for 4.5b). `run_ledger_store.py` is an
  append-only JSONL store that uses `platform_lock`.
- The cache REPLACES:
  - `plans/INDEX.{json,md}`, `research/INDEX.{json,md}` and `prompts/INDEX.{json,md}` (the last added
    after round 1, `prompts_index.py`);
  - `plans/STATUS.md`;
  - `artifact_audit._INDEX_CACHE`;
  - the full reads of all records in `aw find`, `aw attention` and `aw ipd board`.

  `aw index <type>` becomes `aw index rebuild`. `aw index plans`, `aw index research` and
  `aw index prompts` stay as aliases of `aw index rebuild`, for backward compatibility, and print an
  information message. The `--check` drift checks for INDEX files are deleted, together with
  `check.stale-index-*`, which `plans_index`, `research_index` and `prompts_index` report today. The
  INDEX ignore lines that are written directly in `placement_switch.py` are also deleted.
- The `aw find` rewrite must keep these behaviors (from executed plans, 4.4a):
  `tests/test_find_filters.py` passes, and a selector that matches nothing still exits with code 2.

### 4.5a Cache schema (round 8, findings SR-706 to SR-709; design pass directed by the maintainer, 2026-10-25)

DESIGN RULES. Each rule decides a case that the first version of this spec left open.

1. ONE TYPED COLUMN FOR EACH FIELD. NO TABLE OF NAME/VALUE ROWS. The usual reasons for a general
   name/value table (an "entity-attribute-value" design) do not apply here. The registry is closed (4.2: unknown fields are refused). The
   cache is disposable, so a schema change costs one rebuild and no source-data migration. A generic name/value
   table needs extra joins to combine fields and separate machinery to preserve their types.
   Typed columns directly support the filters and indexes required here. So each field is a typed column in the table of its
   artifact type. A field that can hold several values gets its own CHILD TABLE. It is never stored
   as one string with separators.
2. EACH RELATIONSHIP TABLE HAS A NAME THAT STATES ITS MEANING. Relationships with different meanings
   are in different tables (`dependencies`, `lineage`, `graduation_targets`, `release_gates`, `gates`). There is no general
   `links` table.
3. EACH REFERENCE STORES ITS RAW TEXT AND ITS RESOLVED TARGET. A reference is a pair of columns:
   `<x>_raw` (the text as written) and `<x>_id6` (the `id6` that the text resolves to, or NULL if it
   resolves to nothing). Reference columns have NO foreign-key constraints. A reference that resolves
   to nothing is a FINDING for `aw check` (`check.from-backlog-dangling` and the similar rules become
   queries). It is not a reason for the cache to refuse rows.
4. HISTORY IS EVENTS. CURRENT STATE COMES FROM THE EVENTS. The `events` table is the cached log.
   Every other artifact table holds the replayed state of `events`, stored as rows so that queries
   are fast. Status changes are `events` rows with `op = 'transition'`. Field changes are
   `field_changes` rows with the old value and the new value. Op payloads (`review`, `coverage`, and
   the event types of spec `37am1y`) are projected into their own tables and produce no
   `field_changes` rows, except for the event-owned fields they set (4.2 replay paragraph).
   `artifacts.title` (the H1) comes from the BODY, not from events.
5. TIMESTAMPS FOLLOW 4.2b. Columns whose names end in `_at` hold UTC RFC 3339 text. `filename_date` holds the LOCAL-clock filename day (`YYYY-MM-DD`).
   `created_day` holds a known legacy creation day, or NULL. Other columns ending in `_day` hold
   imported day-only values (`observed_day`, `last_history_day`). No column holds two of these kinds.

TABLES. "PK" means primary key. The columns shown are the minimum. Each per-type table also has one
column for each registry field of that type, generated from the registry.

| Table | Columns | Purpose |
|---|---|---|
| `meta` | `key` PK, `value` | Holds `schema_hash`, `records_root`, `built_at`, `tool_version`, `runs_root` and `run_reader_version` (the last two reserved for spec `bfuzs6`, 4.5b). A mismatch in `schema_hash` or `records_root` causes a full rebuild. A mismatch in `runs_root` or `run_reader_version` discards and rebuilds only the run tables (4.5b). |
| `directories` | `path` PK, `mtime_ns` | Caches a directory timestamp hint; membership is verified under 4.3 check 1. |
| `files` | `path` PK, `file_role` (`log`, `artifact`, `walkthrough` or `review`; run files are tracked by spec `bfuzs6`), `id6`, `size`, `mtime_ns`, `content_digest`, `loaded_at`, `load_error` | Shows whether a file changed (4.3 check 2). For a log that failed validation, `load_error` holds the reason. |
| `artifacts` | `id6` PK, `type`, `path`, `disposition`, `status`, `title`, `short_description`, `set_id`, `order_nn`, `filename_date`, `created_day`, `created_at`, `updated_at`, `last_history_day`, `last_seq`, `valid`, `defect` | One row for each artifact, and one for each walkthrough (with `status` NULL, 4.1), with the columns that all types share and that most queries filter on. `updated_at` is the `at` of the newest post-cutover event, or NULL if there is none; `last_history_day` is the checkpoint value. `attention_contract.last_history_at` (4.4) reads `updated_at`, else `last_history_day`. Rule 5 holds: no column holds both a time and a day. `created_at` is the `at` of the `create` event, or NULL for a migrated artifact. A row with `valid = 0` is never returned as state, and `defect` states why. |
| `ipd`, `spec`, `backlog`, `research`, `release`, `prompt`, and so on | `id6` PK and FK (foreign key) to `artifacts`, and the registry fields of that type. Examples: `ipd` has `plan_role`, `work_kind`, `priority`, `readiness`, `approval`, `coverage`, `coverage_fingerprint`, `coverage_checked`, `review_depth`, `pipeline`, `scope_result` (replayed from finalize's executed append, otherwise the migration checkpoint; NULL means unknown; it replaces the legacy `scope-exceeded` bullet), `attended` and `dependency_declaration`. `backlog` has `priority`, `work_kind`, `close_evidence`, `release_exempt_kind` and `release_exempt_ref`. | The current state that is specific to one type. Each table name is the logical record type (4.5c). |
| `scope_paths` | (`id6`, `ordinal`) PK, `path` | The values of the multi-value field `scope-paths`: what a plan DECLARES it will change. |
| `artifact_paths` | (`id6`, `seq`) PK, `path`, `at`, `actor_id`, `by_human`, `op`, `verb` | Every path an artifact has had, one row per path-bearing event (4.2 PATH HISTORY; OQ-17). `op` is the event `op` (`create`, `checkpoint`, `rename`, `transition`); `verb` is `rename`, `group` or `archive` for a `rename` event and NULL otherwise. `path` is relative to the records root. The previous path is the row with the next-lower `seq`. Answers "where did this file live on date X" and resolves old links. |
| (execution record) | see spec `37am1y` | The tables `changed_paths`, `plan_items`, `turns` and `turn_items` are specified in spec `37am1y`. |
| `scope_exceptions` | (`id6`, `ordinal`) PK, `path`, `reason`, `exception_kind`, `source` | `exception_kind` is `out-of-scope` or `widened`; `source` is `checkpoint` or `finalize`. The parsed legacy `Scope-Exceeded` entries of a migrated checkpoint (`exception_kind` `out-of-scope`), and the `out_of_scope_paths` and `widened_paths` that finalize writes after the cutover (4.2c). `ordinal` numbers all rows of the plan from 1, out-of-scope entries first and then widened, so it is unique across both kinds. |
| `dependencies` | (`dependent_id6`, `ordinal`) PK, `condition` (`executed`, `exists` or `state`), `target_type`, `required_status`, `target_raw`, `target_id6` | The parsed `Item-Dependencies` (4.2). An index on `target_id6` answers "which artifacts wait for X" with one lookup. |
| `lineage` | (`child_id6`, `relation`, `parent_raw`) PK, `parent_id6` | `relation` is `from_backlog`, `from_spec`, `from_plan` or `supersedes`. These are individual artifact-origin links. Explicit `graduated-to` Set declarations remain separate in `graduation_targets`; reversing lineage does not replace them (OQ-15). |
| `graduation_targets` | (`source_id6`, `ordinal`) PK, `target_raw`, `target_set_id` | Each explicitly declared `Graduated-To` plan Set. The source log preserves the declaration as a multi-value field. `target_raw` retains the declaration; `target_set_id` is its resolved Set id, or NULL if no plan Set resolves. This is a group reference, not an artifact id6 and not an artifact foreign key. Preserve declaration order and duplicates so existing checks can diagnose them. |
| `release_gates` | (`id6`, `release_raw`) PK, `release_id6` | `Blocks-Release`. `release_raw` keeps `next` as written. `release_id6` holds the current resolution after target refresh, even when the source log is unchanged (4.3). |
| `gates` | `id6` PK, `gate_kind`, `gate_ref`, `gate_summary` | The typed blocked-by gate of a blocked item. `gate_ref` can name an issue, a date or an external item, so the toolkit never resolves it as an `id6`. |
| `actors` | `actor_id` PK (a hash of the actor object in canonical JSON), `tool`, `ace`, `host`, `model`, `variant`, `run_id`, `attempt` | Who did the action (4.2). The same actor gets the same key after every rebuild. |
| `events` | (`id6`, `seq`) PK, `append`, `op`, `at`, `actor_id` FK, `by_human`, `from_status`, `to_status`, `path`, `message`, `raw` | The cached log, one row for each line. `raw` holds the JSON line unchanged, so the cache loses nothing from the log. The status history is the rows with `op = 'transition'`. |
| `field_changes` | (`id6`, `seq`, `field`) PK, `old_value`, `new_value`, `unset` | The change history of each field, which the loader writes during the replay. For example: who changed `blocks_release`, from which value, and when. Values are JSON text, so one table holds every field type. |
| `review_files` | `path` PK, `subject_id6`, `review_ref`, `round_count`, `parse_ok` | One row for each review record file, for the round-identity rule in 4.6. |
| `reviews` | (`subject_id6`, `seq`) PK, `review_ref`, `round`, `review_kind` (`gate` or `refinement`), `verdict`, `legacy_verdict`, `observed_day`, `readiness`, `review_depth`, `findings_summary`, `reviewer` | The `op = 'review'` events, with one typed column for each value (4.1a). "The latest gate review of X" is one indexed query. The findings themselves stay as text in the review file (N3). |
| `rev_log_states` | `log_blob_sha` PK, `id6`, `status`, `last_seq`, `state_json` | The replayed state of a log AT ONE REVISION, for `read_at` (4.4). |
| `rev_mirrors` | `md_blob_sha` PK, `id6`, `status` | The mirrored `id` and `status` in the `.md` file AT ONE REVISION (`---` front matter, or the leading HTML comment on a staged prompt, 4.1, OQ-25). `read_at` joins this table with `rev_log_states`. One hash cannot be the key for both, because the state at a revision depends on two files. |

Minimum indexes: `artifacts(status)`, `artifacts(type, status)`, `artifacts(set_id, order_nn)`,
`dependencies(target_id6)`, `lineage(parent_id6)`, `graduation_targets(target_set_id)`,
`release_gates(release_id6)`,
`events(id6, op)`, `reviews(subject_id6, review_kind, seq)`, `artifact_paths(path)`,
and the indexes that specs `37am1y` and `bfuzs6` define for their tables.

Graduation navigation combines declared Set targets with reverse origin links. It keeps the
source of each relationship visible, as `check_engine.graduation_cluster` does today. A declared
Set can resolve through any plan in that Set, including terminal plans; it does not assert that
every member independently names the same source. Queries must not manufacture those links.
Existing malformed, duplicate and dangling declaration checks remain. Refresh Set resolution and
membership when targets change, even when the source log does not. This preserves both recorded
handoff intent and individual provenance (maintainer decision 2026-10-26, OQ-15).

Rejected alternatives:
- a general `fields(id6, name, value)` table (rule 1);
- one `links` table (rule 2);
- foreign-key constraints on references (rule 3);
- caching the review findings (they stay as text that `review_findings` parses (N3), and reading them
  again is fast);
- a `worktree` column (finding SR-706).

### 4.5b Run records (moved)

The read-only index of the local runs tree (`.aw/records/runs/`) is specified in spec `bfuzs6`
(run index, split from this spec 2026-11-01). This spec only reserves the cache keys `runs_root`
and `run_reader_version` in the `meta` table and requires that a change in either rebuilds only
the run tables. Non-goal N4 still holds: this spec does not change how run records are stored.

### 4.5c Naming rule: `type`, `kind`, `role`, `status`, `disposition`, `op`

Today the corpus uses these words for different things. Measured: `Kind` is the plan role on 1,596
plans (r9: 1,603), research `kind` is the report type, prompt `Kind` is the prompt's use, `Work-Kind` is the nature of the work, `Gate-Kind` is what blocks an item, and
`Subject-Type: ipd|spec` is the class of artifact. From the cutover, logs, cache columns, interface
fields and JSON output use this rule:

| Word | Meaning | Can it change? | Examples |
|---|---|---|---|
| `type` | The CLASS of a record. It decides which schema and which table apply. Each record has exactly one logical type. Most types use the same filename facet; research uses `research` as its logical type and its `research_kind` as its filename facet, for example `findings`. | Never | `ipd`, `spec`, `backlog`, `review` |
| `<thing>_kind` | A variant WITHIN a type that changes behavior. The name always states what it classifies. A column or field named only `kind` is not permitted, because one record can have several kinds. | Rarely | `work_kind`, `review_kind`, `gate_kind`, `release_exempt_kind`, `research_kind`, `prompt_kind`, `item_kind` |
| `<thing>_role` | The position or function of a record, file or session in a structure of related things. | Rarely | `plan_role` (`child`, `orchestrator`), `file_role`, `turn_role`, `outcome_role` |
| `status` | The position in the lifecycle. Only a `transition` event changes it. | Yes | `approved`, `executed` |
| `disposition` | The lifecycle DIRECTORY for a status (N1). | When the status changes | `pending`, `executed` |
| `op` | What an event did. Events never change. | No | `set`, `transition`, `review` |
| `relation`, `condition` | The meaning of one row in a relationship table. | No | `from_spec`, `executed` |

Exceptions: names that are a published contract of another part of the toolkit keep their current
form. That exception is the filename grammar (C10, including attributed `[.<ace>][.<model>].<type>.md` facets per `DECISIONS.md` D177). Review files move their `Subject-Id` and `Subject-Type` bullets to `subject` and `subject_type` in `---` front matter parsed by `artifact_meta`, while keeping their Markdown `## Round <n>`, `### Findings` and `### Decisions` tables unchanged (4.1a R2, N3).

### 4.6 Mirrors and drift (`aw check meta`)

The log is the authority. The values below are deliberate mirrors. `aw check meta` checks each one,
and `aw meta repair --apply` can repair each one.

| Mirror | Why it exists | Drift rule |
|---|---|---|
| In-file `status` mirror | People can see the status (F2, 4.1, OQ-25). | Front-matter `status` (or the staged-prompt HTML-comment `status`) must equal the replayed status. A walkthrough or roadmap has no `status` line and no status, so this rule does not apply to it (4.1). A status-less `research` record (`research-prompt` or status-less legacy research note) has replayed status `None` and must carry a one-key `id`-only mirror with no `status` line; a status-bearing `research` record must carry the two-key `id` and `status` mirror matching its replayed status, and drift in either direction fails `aw check meta` (maintainer decision 2026-11-21, Option A). |
| In-file `id` mirror | Connects the file to its log (4.1, OQ-25). | Front-matter `id` (or the staged-prompt HTML-comment `id`) must equal the filename `id6` and the log's identity. |
| Filename Set id, `NN`, `id6` and date | C10, D177, OQ-26 | Must equal the replayed `set`, `order` and `id`, parsed from the canonical clustered `YYYYMMDD-<set>-<NN>-<id6>-<slug>` prefix ahead of any optional D177 `[.<ace>][.<model>]` attribution facets; the D177 `ace` and `model` facets must equal the logged `ace` and `model` fields (OQ-32). `artifact_naming` owns this parse; today `parse_clustered` returns no match for a D177 filename, so it gains facet parsing (section 6). The migration's legacy loader tests `\A\d{8}-\d{4}-\d{2}-` first so a 6-letter slug word on a legacy timestamp filename is never misread as `id6`. Because 5.2 step 3 renames all 34 legacy `YYYYMMDD-HHMM-NN-<slug>` artifacts and walkthroughs at cutover, no legacy-timestamp artifact or walkthrough filename remains and no pre-cutover `check.identity-absent-from-name` grandfathering exception survives (OQ-26); comms messages and any template the plan leaves unrenamed are outside this check. The filename day must equal `filename_date`, never `created_day` or the UTC `at` (4.2b). |
| Research filename facets (order, model, kind) | C10 | Must equal the replayed `order`, `model` and `research_kind`. This replaces today's mirror checks in the research index (`okw4ke`, and the rename-time rewrite `ax8eg1`). |
| Disposition directory | N1 | Must agree with the replayed status, by the rules of the artifact's type. |
| Logged path | 4.2 PATH HISTORY (OQ-17) | The `path` of the newest path-bearing event must equal the discovered location. A difference is `path-drift`. `aw meta repair` completes a journaled pending move (4.3) with no event, or else appends a confirmed `rename` event (4.2). |
| Orphans | (none stated) | A log with no record, or an artifact or walkthrough with no log, is an error. A review file is a DEPENDENT of its subject, never an orphan (4.1a). Comms messages and research companion data files are not checked (4.1, OQ-2). The migration creates no log for a sidecar `id6` that has no tracked record (5.2 step 2), so the rule never fires on the migrated corpus for that reason. |
| Review rounds | 4.1a | Every `## Round <n>` has exactly one matching `review` event for the stable file binding, and every such event has a matching round. Missing, duplicate or different round numbers fail even when the counts match (4.1a K4). |
| Short description | 4.2 (OQ-19) | Not a mirror: the body prose may differ. No drift rule. |

### 4.7 Concurrency and merges

- Different artifacts: their metadata logs differ, so metadata appends do not conflict (C3).
  This does not promise that edits to shared prose or configuration cannot conflict.
- The same artifact on two branches: both branches add events after the same `seq`. Different appended events may cause a
  conflict at the end of the log (AC-17). Status changes may also conflict in the mirror. Notes and
  other metadata changes need not change the status line; identical changes may merge cleanly.
  The post-merge validator still checks event sequence and replay, whether or not git conflicted.
  - Do NOT use `merge=union` to resolve it, because it would create duplicate `seq` values without
    any warning.
  - The runner's existing conflict handling keeps the lane.
  - `aw meta repair <id6>` can renumber the events of the losing branch so that they come after the
    events of the winning branch. It validates the result against the transition table again, and a person
    must confirm it. The winning branch's committed prefix stays byte-identical. Only the
    divergent, not-yet-integrated tail is resequenced. The repair preview shows every resulting
    field change, not only status transitions. If the branches cannot be reconciled without
    changing that prefix, repair refuses and preserves both histories. This explicit repair is
    distinct from the deterministic mirror repair in 4.3.

### 4.8 Tooled writes only

- Every metadata change goes through one of these: `aw set`, `aw specs set`, `aw backlog set`,
  `aw prompts new`, `aw prompts set`, the walkthrough-creating command (4.2 SHORT DESCRIPTION),
  `aw ipd ...`, `aw group`, `aw rename`, `aw archive plans` (`rename` events with verb
  `archive`, 4.2), the research shelf moves (`transition` events that carry `path`), finalize (including its scope fields; spec `37am1y` adds its `finalize` event, OQ-29), orchestrator rollup retirement (`transition` to `executed` with `path`, spec `77tr3o`), the
  coverage recorder, the short-description setter, and the writers that spec `37am1y` adds (runner
  drivers and its crash importer). These already
  exist, and they change to use `artifact_meta`. After round 1, approved spec `wy9aru` made `status_set`
  the single setter engine. So this change happens once, inside that engine. The cutover retires the
  `history.jsonl` sidecar writer, which `wy9aru` 4.3 keeps for backlog items and specs, and the
  rename ledger that `aw rename` and `aw group` write into it; a `rename` event replaces that ledger
  (4.2, 5.2 step 2).
  This agrees with `wy9aru` 3a, which leaves storage to this spec.
- ADD `--history` and `--format json` to the existing `aw show` command. (Today, `aw show <action_ref>`
  prints the full content of a record and has no `--history` option.) Add `aw meta repair` and
  `aw check meta`. Do not create a second `show` command.
- The toolkit extends the optional hooks. A hook refuses a staged change to `meta/*.jsonl` unless the
  change only adds valid events at the end of the log.

### 4.9 Diagrams (informative)

These diagrams show 4.1a, 4.2, 4.3, 4.4, 4.5, 4.5a, 4.7, 5.1, 5.2 and section 7. They are INFORMATIVE.
The text sections are the requirements. If a diagram and its section disagree, the section is correct
and the diagram has the defect. The diagrams add no requirement.

#### 4.9.1 SQLite cache entities (`.aw/state/index.db`, 4.5a)

The toolkit calculates every row from other files, so deleting the cache file loses nothing (AC-8).
The tracked logs under `meta/` are the durable record of artifact metadata. The runs tree is the
durable record of runs. These diagrams are informative: 4.5a is the requirement, and a
note here never adds a rule.

How to read these diagrams:
- Each box is a table (an entity). The box title gives the table name and what ONE ROW holds. Each
  line in a box is a column (an attribute): its data type, its name, and a note. The note states
  what the value means, where it comes from (which event, file or rule fills it), its allowed values
  or format, when it is NULL, and which section defines it.
- `PK` marks part of the primary key. `FK` marks a column that refers to a row of another table.
- A line between two boxes shows a relationship. The symbols at each end show how many rows can be
  on that side: `||` exactly one; `o|` zero or one; `|{` one or more; `o{` zero or more. The left
  end shows the same symbols mirrored (`|o` is zero or one).
- Reference columns (`*_id6`, `*_set_id`, `release_id6`) have NO foreign-key constraint (4.5a rule
  3). A relationship line shows what a reference RESOLVES to. A reference that resolves to nothing
  is an `aw check` finding, not a load error.
- Times: a column ending in `_at` is UTC RFC 3339 text with a time of day. `filename_date` and
  `created_day` are day-only values on the LOCAL clock that wrote them; other `_day` columns are
  imported day-only values (4.2b, 4.5a rule 5).
- The `IPD` box is an example of a per-type table. The `spec`, `backlog`, `research`, `release`,
  `prompt` and `walkthrough` tables have the same shape, with the columns that the registry
  generates for that type.

Diagram 1. Artifact state and history:

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS: one row per artifact or walkthrough, holding the current state that every type shares. Rebuilt by replaying the tracked log."] {
        text id6 PK "Stable 6-character id. Full match of artifact_core.ID6_RE. Equals the log filename meta/id6.jsonl, the front-matter id and the filename id6. Never changes."
        text type "Logical record type from the create or checkpoint event: ipd, spec, backlog, research, release, prompt or walkthrough. Never changes. Selects the per-type table (4.5c)."
        text path "Current DISCOVERED file path relative to the records root. Normally equals the newest artifact_paths row; a move made without a tool makes them differ, which aw check meta reports as path-drift (4.6). In phase B only, a file outside the records root is stored as @repo/<repository-relative path>."
        int id_derived "Phase B only: 1 when the legacy loader derived the id6 from the path because the file declares none (6oi2nu D-3). Always 0 after the cutover."
        text disposition "Lifecycle directory that holds the file now, for example pending, executed, done. A mirror checked against status by aw check meta (4.6)."
        text status "Current lifecycle status: the to value of the newest transition event, else the checkpoint or create value. NULL for walkthroughs, which have no status."
        text title "Text of the first H1 heading of the body. Body prose, not a logged field. Used for display only."
        text short_description "One line, at most 300 characters (MAX_DESCRIPTIVE_LEN). Logged field written only by tools (--summary on the creating command, or a setter). Read by aw attention --details and aw find. The migration writes it with a cheap model through the description journal (OQ-19, OQ-22). NULL when absent."
        text set_id "Set id (a grouping key, not an id6). From the logged set field. A checked mirror of the filename Set segment (C10)."
        int order_nn "Two-digit order in the Set from the logged order field: 0 for an orchestrator, 1 or higher for a child. A checked mirror of the filename NN segment."
        text filename_date "LOCAL-clock day YYYY-MM-DD that the filename prefix states. Can be a Set date rather than the creation day (research). Compared only with the filename (4.2b, OQ-16)."
        text created_day "Known legacy creation day YYYY-MM-DD on its original LOCAL clock, from the migration checkpoint. NULL when unknown and for every record created after the cutover."
        text created_at "UTC time of the create event. NULL for a migrated record, because a legacy day has no time of day and none is invented."
        text updated_at "UTC at of the newest event written after the cutover. NULL if there is none yet; then last_history_day applies (4.4)."
        text last_history_day "Day of the newest legacy history record, computed by the migration with attention_contract.newest_history_record. Used for age only until a post-cutover event exists."
        int last_seq "Highest seq in the log. Writers pass it as expect_seq for optimistic concurrency (4.3)."
        int valid "1 when the log passed every loader check. 0 when it failed; a row with 0 is never returned as state."
        text defect "Why valid is 0, naming the failed check, for example seq-gap or illegal-transition. NULL when valid."
    }
    IPD["IPD: per-type current state, one row per plan. Every per-type table has this shape; its columns come from the field registry."] {
        text id6 PK, FK "The plan's id6. One-to-one with ARTIFACTS."
        text plan_role "Position in a Set: child or orchestrator. Renamed from the legacy Kind field (4.2, OQ-11)."
        text work_kind "Nature of the work: bug, feature, chore, security or followup. A bug must carry a release gate while live."
        text priority "high, medium or low, from the logged priority field."
        text readiness "go, go-pending-approval or no-go. Set only by replaying a gate review event's payload; a generic set is always refused (4.2, AC-15). Unset by a backward move to draft or to-review."
        text approval "Approval attestation text. Written only by the transition to approved and unset when the plan leaves approved (4.4, SR-901)."
        text coverage "Orchestrator coverage verdict. Written only by an op coverage event (4.4)."
        text coverage_fingerprint "Digest of the text the coverage answer depends on, so a changed passage triggers a new check (25kzda 2.5e)."
        text coverage_checked "Legacy day plus model text, kept only for migrated values. NULL for new coverage events."
        text review_depth "simple, standard, complex or orchestrator. Set by replaying a gate review event that carries it; a generic set is refused (4.2, k3yx72 section 12)."
        text pipeline "standard or quick (4iyd78). Any other value is refused."
        text attended "Whether a person must attend execution, for example required."
        text dependency_declaration "listed, none or unresolved. NULL means the field was absent, which is different from none (4.2)."
        text scope_result "within, widened or exceeded. Written by finalize, otherwise the migration checkpoint (exceeded when a Scope-Exceeded bullet existed). NULL means unknown."
    }
    EVENTS["EVENTS: the cached event log. One row per line of meta/id6.jsonl, in seq order."] {
        text id6 PK, FK "The artifact whose log holds this line."
        int seq PK "Sequence number. Contiguous with no gaps. 0 is a migration checkpoint, 1 is the create of a new record. Sets the order; at never does (C4)."
        int append "seq of the first event of the write that added this event. Events of one write share it, so the loader can check same-append rules (OQ-24)."
        text op "Event type: create, set, unset, transition, note, checkpoint, legacy, review, coverage, rename, finalize or turn (4.2)."
        text at "UTC time the event was WRITTEN. For migrated events, the migration time; the original day is in observed_day inside raw."
        text actor_id FK "Who wrote the event: key of the ACTORS row."
        int by_human "1 only when a setter recorded --by-human, attesting that a human made or approved the change. NULL otherwise."
        text from_status "Status before a transition. Must equal the replayed status at that point. NULL for other ops."
        text to_status "Status after a transition, validated against the type's lifecycle table where one exists. NULL for other ops."
        text path "New records-root-relative path for create, checkpoint, rename and moving transitions. NULL otherwise (OQ-17)."
        text message "Optional free text from --message. Refused if unsafe (4.2)."
        text raw "The JSON line exactly as stored, so the cache loses nothing from the log."
    }
    FIELD_CHANGES["FIELD_CHANGES: one row per field that one event changed, with the value before and after. Written by the loader during replay."] {
        text id6 PK, FK "The artifact."
        int seq PK, FK "The event that made the change."
        text field PK "Registry field name, snake_case, for example blocks_release."
        text old_value "JSON text of the value before the event. NULL if the field was not set."
        text new_value "JSON text of the value after the event. NULL when unset."
        int unset "1 when the event removed the field, 0 when it set a value."
    }
    ARTIFACT_PATHS["ARTIFACT_PATHS: every path an artifact has had, one row per path-bearing event (OQ-17)."] {
        text id6 PK, FK "The artifact."
        int seq PK, FK "The event that set this path. The previous path is the row with the next-lower seq."
        text path "Path relative to the records root. Never absolute, never contains .., never outside the root."
        text at "UTC time of the move."
        text actor_id FK "Who moved it: tool, model, host and run in ACTORS."
        int by_human "1 when a human made the move with --by-human."
        text op "The op that set the path: create, checkpoint, rename or transition."
        text verb "For a rename event: rename, group or archive. NULL otherwise."
    }
    ACTORS["ACTORS: one row per distinct actor object. The same object always gets the same key."] {
        text actor_id PK "SHA-256 of the actor object in canonical JSON."
        text tool "The aw command, module or workflow that wrote the event, for example aw specs set, oc_runipd, agy_runipd, aw meta repair or /spec-review. Always present."
        text ace "Agent environment, for example opencode or antigravity. NULL when unknown."
        text host "Runner host id: oc or agy. NULL outside a runner."
        text model "Model that actually ran and wrote the event, for example gpt-6-astra-medium. NULL when no model wrote it (spec 37am1y defines turn events)."
        text variant "Effort level or variant of that model. NULL when none."
        text run_id "Run that wrote the event. Joins to the run tables of spec bfuzs6 when the run records exist on this machine."
        int attempt "Queue-item attempt number within that run."
    }
    ARTIFACTS ||--o| IPD : "type-specific state"
    ARTIFACTS ||--o{ EVENTS : "state is replayed from"
    EVENTS ||--o{ FIELD_CHANGES : "changed"
    ARTIFACTS ||--|{ ARTIFACT_PATHS : "has lived at"
    EVENTS ||--o| ARTIFACT_PATHS : "set path"
    ACTORS ||--o{ EVENTS : "wrote"
    ACTORS ||--o{ ARTIFACT_PATHS : "moved"
```

Diagram 2. Relationships between artifacts. Each table has a name that states the meaning of its rows (4.5a rule 2):

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS: one row per artifact, see diagram 1."] {
        text id6 PK "Stable artifact id."
    }
    DEPENDENCIES["DEPENDENCIES: one row per condition an artifact waits on, parsed from Item-Dependencies (4.2)."] {
        text dependent_id6 PK, FK "The artifact that waits."
        int ordinal PK "Position of the condition in the declaration, from 1."
        text condition "executed (target must be executed), exists (target must exist) or state (target must have required_status)."
        text target_type "Record type of the target: ipd, spec, backlog and so on."
        text required_status "Status the target must have. Only for condition state; NULL otherwise."
        text target_raw "The condition exactly as written, for diagnostics."
        text target_id6 "id6 the condition resolves to now. NULL when it resolves to nothing: a dangling dependency finding."
    }
    LINEAGE["LINEAGE: one row per individual origin link of an artifact."] {
        text child_id6 PK, FK "The artifact that names its origin."
        text relation PK "from_backlog, from_spec, from_plan or supersedes."
        text parent_raw PK "The reference exactly as written."
        text parent_id6 "id6 the reference resolves to. NULL when dangling."
    }
    GRADUATION_TARGETS["GRADUATION_TARGETS: one row per plan Set that a backlog item or spec explicitly declares it graduated into (OQ-15)."] {
        text source_id6 PK, FK "The backlog item or spec that declares Graduated-To."
        int ordinal PK "Position in the declaration. Order and duplicates are kept so checks can report them."
        text target_raw "The declared Set exactly as written."
        text target_set_id "Resolved Set id: a grouping key, not an artifact id6. NULL when no plan Set matches."
    }
    RELEASE_GATES["RELEASE_GATES: one row per release an artifact must be done before."] {
        text id6 PK, FK "The gating artifact."
        text release_raw PK "As written: a release id6 or next."
        text release_id6 "Release the value resolves to now. next resolves to the single planned release and is refreshed when releases change, even if this log did not."
    }
    GATES["GATES: the typed blocked-by gate of a blocked item. At most one per artifact."] {
        text id6 PK, FK "The blocked artifact."
        text gate_kind "What it waits on: artifact, decision, todo, issue, date or external."
        text gate_ref "Reference for that kind. Never resolved as an id6, because it can name an issue, a date or an outside item."
        text gate_summary "Optional human context for the gate."
    }
    SCOPE_PATHS["SCOPE_PATHS: one row per path a plan DECLARES it will change (Scope-Paths)."] {
        text id6 PK, FK "The plan."
        int ordinal PK "Position in the declaration, from 1."
        text path "Repository-relative path or glob as declared."
    }
    SCOPE_EXCEPTIONS["SCOPE_EXCEPTIONS: one row per out-of-scope or widened path of a plan: from a migrated Scope-Exceeded bullet, or written by finalize after the cutover (4.2c)."] {
        text id6 PK, FK "The plan."
        int ordinal PK "Numbers all rows of the plan from 1, out-of-scope entries first, then widened, so it is unique across both kinds."
        text path "Repository-relative path."
        text reason "Recorded reason for accepting it (25kzda 5.5a)."
        text exception_kind "out-of-scope or widened."
        text source "checkpoint (migrated bullet) or finalize."
    }
    ARTIFACTS ||--o{ DEPENDENCIES : "waits on"
    ARTIFACTS |o--o{ DEPENDENCIES : "is the target of"
    ARTIFACTS ||--o{ LINEAGE : "came from"
    ARTIFACTS |o--o{ LINEAGE : "is the parent of"
    ARTIFACTS ||--o{ GRADUATION_TARGETS : "declares output Sets"
    ARTIFACTS ||--o{ RELEASE_GATES : "must ship before"
    ARTIFACTS ||--o| GATES : "is blocked by"
    ARTIFACTS ||--o{ SCOPE_PATHS : "declares it will change"
    ARTIFACTS ||--o{ SCOPE_EXCEPTIONS : "accepted out of scope"
```

Diagram 3 (execution record: `PLAN_ITEMS`, `TURNS`, `TURN_ITEMS`) is in spec `37am1y`.

Diagram 4. Reviews (the run tables are in spec `bfuzs6`):

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS: one row per artifact, see diagram 1."] {
        text id6 PK "Stable artifact id."
    }
    REVIEW_FILES["REVIEW_FILES: one row per review record file under records/reviews."] {
        text path PK "File path relative to the records root."
        text subject_id6 "The reviewed artifact, from the front matter subject key. A reference with no foreign-key constraint, so a missing subject stays diagnosable."
        text review_ref "Stable file reference unique within the subject. NULL is the permanent default binding of a sole file (4.1a K4)."
        int round_count "Number of Round n headings. Used by the round-identity check, never as proof alone."
        int parse_ok "1 when review_findings parses the file cleanly. A parse failure blocks the subject's approval."
    }
    REVIEWS["REVIEWS: one row per review event in a subject's log."] {
        text subject_id6 PK, FK "The reviewed artifact."
        int seq PK "The review event."
        text review_ref "Which review file this round belongs to. NULL means the default file."
        int round "Round number. Must match a Round n heading of that file."
        text review_kind "gate (can set readiness and satisfy reviewed) or refinement (never does)."
        text verdict "For new events: one of plan_readiness.VERDICTS for gate, the refinement vocabulary for refinement."
        text legacy_verdict "Migrated events only: the original string unchanged, or NULL on earlier rounds. Never an approval signal."
        text observed_day "Migrated last-round events only: the file's Reviewed-At day, as written (K5a). NULL otherwise."
        text readiness "Gate reviews of plans only."
        text review_depth "simple, standard, complex or orchestrator."
        text reviewer "Agent and model that reviewed. Omitted for migrated rounds where it is unknown."
        text findings_summary "Summary bullet. Checked against the findings table, never trusted."
    }
    ARTIFACTS |o--o{ REVIEW_FILES : "is reviewed in"
    ARTIFACTS ||--o{ REVIEWS : "has review rounds"
    REVIEW_FILES |o--o{ REVIEWS : "holds rounds"
```

Diagram 5. Cache bookkeeping. These tables hold no metadata of their own. They record how up to date the cache is, and what a file contained at a git revision:

```mermaid
erDiagram
    META["META: cache settings that decide when the cache or its run tables are rebuilt."] {
        text key PK "One of schema_hash, records_root, runs_root, run_reader_version, built_at, tool_version. schema_hash or records_root forces a full rebuild; runs_root or run_reader_version rebuilds only the run tables."
        text value "schema_hash: hash of the registry plus layout version. records_root and runs_root: resolved roots. built_at: UTC time of the last full build."
    }
    DIRECTORIES["DIRECTORIES: one row per directory in scope, as a hint for finding new or removed files."] {
        text path PK "Directory path relative to the records root."
        int mtime_ns "Last seen modification time. A hint only: membership is verified by listing (4.3 check 1)."
    }
    FILES["FILES: one row per known source file, proving whether its bytes changed."] {
        text path PK "File path relative to the records root."
        text file_role "log, artifact, walkthrough or review."
        text id6 "Artifact the file belongs to."
        int size "Last seen size in bytes. A hint."
        int mtime_ns "Last seen modification time. A hint."
        text content_digest "Digest of the current working bytes, including unstaged edits. The proof of identity (4.3 check 2)."
        text loaded_at "UTC time the loader last read the file."
        text load_error "Why the last load failed. NULL when it succeeded."
    }
    REV_LOG_STATES["REV_LOG_STATES: replayed log state of one log blob at a git revision, for read_at (4.4)."] {
        text log_blob_sha PK "git blob sha of meta/id6.jsonl at that revision. Content-addressed, so the row never goes stale."
        text id6 "The artifact."
        text status "Replayed status at that revision."
        int last_seq "Highest seq at that revision."
        text state_json "Full replayed state at that revision."
    }
    REV_MIRRORS["REV_MIRRORS: in-file id and status mirror of one artifact blob at a git revision (front matter, or staged-prompt HTML comment, OQ-25)."] {
        text md_blob_sha PK "git blob sha of the artifact .md file at that revision."
        text id6 "The artifact."
        text status "Mirrored status in the .md file at that revision. read_at joins it with REV_LOG_STATES."
    }
    DIRECTORIES ||--o{ FILES : "lists"
```

#### 4.9.2 A metadata read (4.3, 4.5; C5a)

```mermaid
flowchart TD
    A["Any metadata read: aw find, attention, board, a gate, a hook, a runner"] --> B["artifact_meta read / history / query"]
    B --> C{"index.db opens, and meta.schema_hash and meta.records_root match?"}
    C -- "no, or corrupt" --> D["rebuild persistent cache, or use in-memory SQLite"]
    D --> E
    C -- yes --> E["MEMBERSHIP: verify directory entries; timestamps are hints"]
    E --> E2{"membership changed?"}
    E2 -- yes --> E3["re-list it: find new, deleted and moved files"]
    E2 -- no --> E4
    E3 --> E4["CONTENT: verify current working bytes; matching size and mtime alone are insufficient"]
    E4 --> F{"per file: changed, new, removed, or unchanged?"}
    F -- removed --> G["delete its rows, or re-point them if the file moved"]
    F -- "changed or new" --> H["LOADER, the only code that opens a meta log: parse, validate, replay"]
    H --> I{"log valid? JSON, contiguous seq, known op and field, id matches, legal transition"}
    I -- no --> J["FILES.load_error and ARTIFACTS.valid = 0; reads of that artifact fail closed naming the defect"]
    I -- yes --> K["one transaction: replace that artifact's rows in every table"]
    F -- unchanged --> L
    G --> L
    J --> J2["report invalid records; affected reads fail and aggregate results are incomplete"]
    K --> L["refresh resolved references; answer with a value-bound SQL query"]
    C -. "busy past the timeout" .-> M["build in-memory SQLite with identical validation; source errors still fail"]
    M --> E
```

Before the cutover (phase B), the LOADER box is the legacy loader. It reads the bullet blocks and
the `## Workflow history` sections of the artifact `.md` files. Nothing else in the diagram changes
(4.3, 3c).

#### 4.9.3 A tooled metadata write (4.3, 4.8; C6, C7)

```mermaid
sequenceDiagram
    autonumber
    participant S as Setter or command (status_set engine, aw ipd, finalize, coverage recorder)
    participant M as artifact_meta.append
    participant L as Per-artifact lock (platform_lock)
    participant G as Tracked files
    participant C as index.db
    S->>M: append(id6, events, expect_seq)
    alt dry-run, or the setter refused earlier
        M-->>S: no event written, every file byte-identical (AC-5)
    else
        M->>L: acquire
        M->>C: read current state (refreshed as in 4.9.2)
        alt seq is not expect_seq, transition or field invalid, path absolute or outside the root, or actor carries a forbidden value
            M-->>S: refuse, nothing written
        else
            M->>M: retain local recovery data for create, rename or group
            Note over M: a move adds path to its event. Finalize appends the transition, any unset and the set of scope_result, out_of_scope_paths and widened_paths as one append (spec 37am1y later adds its finalize and turn events)
            M->>G: 1 LOG: temp file, fsync, atomic replace (the COMMIT POINT)
            alt failure before log replacement
                M-->>S: fail, authoritative files unchanged
            else
                M->>G: 2 MIRROR: materialize the in-file mirror (front matter or staged-prompt comment)
                M->>G: 3 DISPOSITION: move the file if its directory changes
                M->>C: 4 CACHE: update rows (best effort)
                alt step 2 or 3 failed
                    M-->>S: fail, change IS recorded, run aw meta repair (drift is detected by aw check meta)
                else
                    M-->>S: ok, a status transition shows the status mirror and event (AC-6)
                end
            end
        end
        M->>L: release
    end
```

#### 4.9.4 A gate reading a staged or committed revision (4.4 `read_at`)

```mermaid
flowchart LR
    A["hook or check_engine gate"] --> B["artifact_meta.read_at id6, rev"]
    B --> C["in the git repo owning records_root: blob shas of the meta log and the md file at rev (unversioned placement returns unversioned)"]
    C --> D1{"log sha in REV_LOG_STATES?"}
    C --> D2{"md sha in REV_MIRRORS?"}
    D1 -- no --> E1{"git cat-file bytes pass loader validation?"}
    D2 -- no --> E2{"git cat-file bytes pass type-specific mirror parse?"}
    E1 -- yes --> S1["store REV_LOG_STATES row"]
    E2 -- yes --> S2["store REV_MIRRORS row"]
    E1 -- no --> X["fail closed with validation error; store no valid row"]
    E2 -- no --> X
    D1 -- yes --> F
    S1 --> F
    D2 -- yes --> F
    S2 --> F["after BOTH inputs resolve: State at rev from log state and type-specific mirror"]
    F --> G["gate compares HEAD and staged State, e.g. terminal now and not before"]
```

#### 4.9.5 Same artifact changed on two branches (4.7)

```mermaid
flowchart TD
    A["lanes 1 and 2 both append after seq N to the same log"] --> B["merge"]
    B --> V{"merged log has unique seq and valid replay?"}
    V -- yes --> OK["valid merged log; identical appends need no repair"]
    V -- no --> C["report textual conflict or invalid merged history"]
    C --> D["runner's existing conflict path preserves the lane"]
    D --> E["preview repair of divergent tail; keep winning committed prefix unchanged"]
    E --> F{"re-validated against the transition table, and a human confirms?"}
    F -- yes --> G["one valid contiguous log"]
    F -- no --> H["left conflicted; aw check meta fails; never a silent duplicate seq"]
```

#### 4.9.6 Cutover migration `m0001` (5.1, 5.2)

```mermaid
flowchart TD
    I["aw install: yes at the prompt, or --migrate (never -y alone, 5.1)"] --> Z
    Z["aw migrate metadata"] --> Z1{"journal shows an interrupted apply?"}
    Z1 -- yes --> Z2["resume or roll back from the MigrationManager journal; never restart half-applied"]
    Z1 -- no --> PW{"1: running in a linked git worktree, such as a runner lane?"}
    PW -- "yes, without --force-worktree (--force does not override this)" --> R["refuse, name the condition, write nothing"]
    PW -- "no, or --force-worktree given and reported" --> P{"1: preflight conditions: uncommitted change under .aw/records not named in --include-paths, a live run holds the integration lock, a lane has unmerged plan changes"}
    P -- "one or more true, without --force" --> R
    P -- "none true, or --force given and each override reported" --> PL["acquire and hold the integration lock if no live run holds it; with --force past a held lock, run without it"]
    PL --> PS{"2: history sidecar present? report its record count"}
    PS -- "absent, without --force" --> R
    PS -- "present, or --force given and reported" --> W["run steps 2 to 6 in a SCRATCH COPY"]
    W --> S2["2: read the sidecar; id6 with no record goes to the gitignored export, no log; the others become legacy events in step 4"]
    S2 --> S3["3: rename all 34 legacy YYYYMMDD-HHMM-NN records to clustered form and rewrite citations: mint id6 for 28 id-less specs/walkthroughs, preserve existing Id/Set/NN on 6 already-id'd terminal records; comms and .data excluded"]
    S3 --> S3d["generate missing or stale short descriptions with the model into the gitignored description journal, also in a dry run"]
    S3d --> S4["4: per artifact: checkpoint seq 0, append 0, with path, filename_date and known created_day, last_history_day, short_description from the inline value when present or otherwise from the journal, scope_result for Scope-Exceeded, mapped field names, parsed dependencies; then legacy events seq 1..n in the same append: inline lines, then sidecar records; no finalize or turn events; prose fields to body, front matter and banner"]
    S4 --> S4r["4, review files: one review event per round into the SUBJECT's log, review_kind, legacy verdict verbatim, review_ref"]
    S4r --> S4a["4a: terminal directories migrated too, under a journaled marker the executed-plan hook accepts"]
    S4a --> S5["5: delete STATUS.md and INDEX files and their ignore lines"]
    S5 --> S6{"6: census has no unknown or unparseable field, description journal complete or absence recorded, round trip recovers every legacy value and line, aw check meta clean?"}
    S6 -- no --> X["report; refuse --apply; nothing written to tracked files"]
    S6 -- yes --> Y{"--apply given?"}
    Y -- "no (the default)" --> Y1["print census and round-trip result; stop"]
    Y -- yes --> Y2["apply to the repository under the journal, re-verify, stamp metadata_schema: 2"]
    Y2 --> S7["7: one commit via aw commit --no-plan, passing every installed gate with no --no-verify"]
```

#### 4.9.7 Facade-first build order (section 7; C10a)

```mermaid
flowchart LR
    subgraph A["Phase A, additive, legacy format on disk"]
        A1["1: artifact_meta, registry, cache, legacy loader; supersede 2vev8j"] --> A2["2: aw show --history, aw index rebuild"] --> A3["3: migration framework and m0001, run on a COPY only"]
    end
    subgraph B["Phase B, one green merge per plan, legacy format on disk"]
        B4["4: writers via artifact_meta"] --> B5["5: readers via artifact_meta and read_at"] --> B6["6: fixtures on one shared builder"] --> B7["7: delete INDEX, STATUS and legacy parsers; AC-1 test"]
    end
    subgraph C["Phase C, ONE attended commit in the sidecar-holding checkout"]
        C8["8: docs, managed block, templates"] --> C9["9: loader and writer switch to logs, legacy loader into m0001, migrate, stamp; measure AC-13"]
    end
    A3 --> B4
    B7 --> C8
```

## 5. Installer and migration

### 5.1 Numbered migration chain (new)

- Today the toolkit has no numbered migration chain. (Commit `19313eed` deleted the migration test
  suites, and they were added again on 2026-10-16 and 2026-10-17. The four `migration_*` and
  `compat_migration` modules migrate workflow bodies and command shims, not records, and they are not
  a chain.)
- The project configuration file `project.json` (at the `project_context`-resolved `config_project` path: `.aw/config/project.json` in a standard checkout, or the external project config under `clean-delta` / `companion` placement) already has `schema_version: 2` for its CONFIGURATION schema. So the new
  stamp must use a different key.
- Add `agent_workflows/migrations/`, with ordered, numbered migrations, and a `metadata_schema` stamp
  in that resolved `project.json`.
- After `aw install` installs the bundle, it lists the pending migrations and asks, for each one,
  whether to run it now (maintainer decision 2026-10-25, OQ-3). It runs a migration only when the
  person answers yes. With no terminal, it only reports the pending migrations and the command that
  runs each one. `-y`/`--yes` (today: "skip preflight confirmations") does NOT answer yes to this
  question, so a script that passes `-y`, including `aw install all --yes`, never starts a
  migration. The new option `--migrate` answers yes without a terminal: `aw install --migrate` runs
  every pending migration after the bundle install (maintainer decision 2026-10-25). `--migrate`
  does not add `--force` or `--force-worktree`, so the migration's own preflight refusals (5.2 step
  1) still stop it. `aw migrate metadata` runs this migration directly.
- `aw migrate` does NOT exist today. The existing `aw migrate-layout` is a separate top-level command,
  with the actions `inventory`, `plan`, `apply`, `status`, `resume`, `rollback`, `cleanup` and
  `wizard`. Plan step 3 decides whether `migrate-layout` becomes `aw migrate layout`, next to
  `aw migrate metadata`, so that the command-line interface does not have two spellings for
  migrations. (See the command-line inventory, research `ffi66q`, status `todo`, which is an input to
  the naming review.)
- Use the `layout_migration.MigrationManager` components (transaction journal, writer lock, rollback).
  Do not write new ones.

### 5.2 Migration 0001 `metadata-v2` (hard cutover, one commit)

0. DRY RUN IS THE DEFAULT. Without `--apply`, the migration runs the step-1 preflight on the
   checkout, then steps 2 to 6 in a scratch copy. It prints the field census (AC-20) and the
   round-trip result. It writes nothing to tracked files; its only writes are gitignored (the
   migration journal and the description journal, 4.2 SHORT DESCRIPTION), and its only network use
   is the model call for each record whose description journal entry is missing or stale (OQ-22).
   Description generation runs after step 3 and before step 4. The migration refuses `--apply` if
   the census finds an `unknown-field` or a value that it cannot parse, or if the description
   journal lacks an entry for a record that the census does not list as a deliberate absence. If an `--apply` is interrupted, the migration continues it or rolls it back from
   the `MigrationManager` journal (5.1). It never starts again from a partly applied state.
1. PREFLIGHT. The migration refuses to continue if one of these conditions is true. It reports the
   condition that failed.
   - The `.aw/records/` tree has uncommitted changes that are not exempted by `--include-paths`. A dirty `.aw/records/` entry is exempt only when every path of that entry (both the new path and the old path for a rename or copy) is named in `--include-paths`. Any dirty entry under `.aw/records/` that is not named still refuses without `--force`.
   - A live run holds the integration lock.
   - A lane worktree has plan changes that are not merged. The migration lists each such worktree.

   `--force` overrides each of these three conditions (maintainer decision 2026-10-25, OQ-12). The
   migration still reports every condition that `--force` overrode (for unlisted uncommitted entries
   under `.aw/records/`, naming only the unlisted entries). The consequences of each
   override:
   - Uncommitted changes in `.aw/records/`: the migration rewrites those files, so the uncommitted
     edits are mixed into the migration commit or lost.
   - A live run holds the integration lock: the migration cannot acquire the lock, so it runs and
     commits without holding it, and it can race a driver that publishes to `main`.
   - A lane has unmerged plan changes: when that lane merges later, git reports a conflict on each
     file that the migration also rewrote, and a person must resolve it.

   The migration runs in the checkout that holds the history sidecar. When no live run holds the
   integration lock, the migration acquires it and holds it while it runs.

   WORKTREE REFUSAL. The migration also refuses to run in a linked git worktree, that is, any
   checkout whose git directory differs from the repository's common git directory. Every runner
   lane is such a worktree (3c, AC-22). `--force` does NOT override this refusal. Only the separate
   option `--force-worktree` overrides it (maintainer decision 2026-10-25), and the migration
   reports that it was overridden. A runner lane has no history sidecar, so a run in a lane also
   meets the step 2 sidecar refusal, which `--force-worktree` does not override.

   For these reasons, a person must attend the migration. The runner cannot run it unattended.
2. SIDECAR FIRST. Read the gitignored `.aw/records/history.jsonl` sidecar before any other step,
   so that no later step can lose it. Its records are WRITTEN into the logs in step 4, after each
   checkpoint (4.2a). At r9, it held 462 records for 319 `id6` values (r11: 466 for 320 `id6` values), about 87 of which exist
   nowhere else (section 1). It exists only on
   the machine that runs the migration. A migration on a machine WITHOUT that sidecar loses those
   records. So the preflight must report whether the sidecar exists and how many records it holds.
   It must refuse, unless `--force` is given, when a sidecar is expected but not present. A sidecar
   is EXPECTED when the records tree has at least one spec or backlog item with an `id6`, because
   every setter of those two types appends to it (`specs._sidecar_append`, `backlog.run_new`, and
   `status_set.apply_status_change`).
   (This is the only refusal outside step 1 that `--force` overrides.)

   HOW EACH SIDECAR RECORD IS IMPORTED (maintainer decisions 2026-10-25, round 9, findings SR-802
   to SR-804):
   - Every record whose `id6` has a tracked record becomes one `legacy` event with
     `source: sidecar` in that record's log (in step 4), with the JSON object unchanged, and with
     `observed_day` taken from its `date` key. The migration does NOT
     remove a sidecar record that repeats an inline history line. Both are kept, each with its
     `source`, because a text match cannot prove that two lines record the same event. A display,
     for example `aw show --history`, may hide exact duplicates. The log keeps both.
   - A record whose `id6` has NO tracked record (8 records for 7 `id6` values at r9, including
     purged items) gets NO log. The census lists each such `id6` and its record count, and the
     records are written to a gitignored export next to the migration journal. So nothing is lost,
     and history that the maintainer purged from git is not committed again.
   - Rename and regroup records are imported as `legacy` events like all others. They are not
     converted to `rename` events, because their order relative to the inline history is not known
     (4.2a).

   After this step, the migration retires the sidecar writer (4.8; `record_history.append`,
   `append_advisory` and `append_rename`), moves the sidecar file into the same gitignored export,
   and deletes every place that ignores or re-adds the sidecar: the `.aw/.gitignore` line, the
   `engine.py` `.aw/.gitignore` template, the `engine.py` code that adds a missing
   `records/history.jsonl` line on install, and the `placement_switch.py` list. The sidecar file
   must not remain in the working tree once its ignore line is gone, because a later broad
   `git add` would then commit it, including the purged records.
3. NEW IDS AND LEGACY-TIMESTAMP FILENAMES (maintainer decisions 2026-10-31, OQ-26, OQ-27, OQ-28).
   The migration's legacy loader tests `_LEGACY_TIMESTAMP_RE` (`\A\d{8}-\d{4}-\d{2}-`) BEFORE
   `artifact_naming.parse_clustered`: 7 legacy `YYYYMMDD-HHMM-NN-<slug>` filenames start their slug
   with a 6-letter English word (`agents` twice, `assess` twice, `honest`, `prompt`, `mirror`) that
   `parse_clustered` otherwise misreads as `set=HHMM` and `id6=<word>` (which caused the r9 count of
   22 id-less specs and walkthroughs instead of 28). This ordering rule applies to the migration only;
   after the cutover no artifact has a legacy name, and a clustered name whose Set id is 4 digits must
   not be misread as legacy (`artifact_rename.py` notes this ambiguity).
   - Re-measured at r17 (`ea6b18773`), excluding 26 READMEs and 1,287 review records (4.1a): 45
     tracked non-review records have no `id6` in any form, or 39 excluding the 4 `prompt-library/`
     templates and 2 `research/` templates: 17 legacy specs in `implemented/` and `superseded/`, 11
     walkthroughs, 7 comms messages, 3 `.data/` companion files (`s1..s3.md`), and `plans/STATUS.md`
     (deleted in step 5). Comms messages and `.data/` companion files remain EXCLUDED and keep no
     `id6` (4.1, OQ-2); the 6 templates follow the plan's template decision (4.1). Step 3 therefore
     mints a fresh repository-unique `id6` for 28 id-less records (the 17 legacy specs and 11
     walkthroughs), recording each minted value in the migration journal so that every dry run and
     the apply use the same one.
   - Step 3 renames all 34 legacy-timestamp artifacts and walkthroughs to the clustered form
     `YYYYMMDD-<set>-<NN>-<id6>-<slug>.<type>.md`: the 28 id-less records above, and 6 terminal
     records that already carry a valid `- Id:` (5 executed plans: `lus9ou`, `7qx7ys` and `8q6yr9` in
     `Set: plans-adopter` with `Order` 0, 6 and 7; `4o5lt9` with no `Set`; `wvlk84` in
     `Set: awphysical` with `Order: 17`; and 1 superseded spec, `4w7d6s`, with no `Set`). Each keeps
     its existing `Id` and `Set`; `set` defaults to the `id6` when `- Set:` is absent. The order is
     the logged `- Order:` when present, otherwise the filename `NN` (OQ-26 correction: the legacy
     `NN` is a per-minute sequence, not an order). So `wvlk84` becomes `20260817-awphysical-17-wvlk84-...`
     (keeping `01` would collide with plan `cwjnj0`), and the id-less specs `20260818-1525-02` and
     `-03` keep `02` and `03`. `artifact_rename.py` (`--to-id6`) hardcodes `set_id=mint_id6,
     order=1`, so the migration or an updated helper MUST apply this rule instead.
   - PATH HISTORY OF A RENAMED RECORD (OQ-28). Step 3 moves the files and records the old-to-new
     mapping in the migration journal; step 4 writes the record's checkpoint with the OLD path,
     followed in the same append by one `rename` event (verb `rename`, `actor.tool: aw migrate
     metadata`) carrying the new path. Path history then shows both names, and an old citation
     resolves to the record.
   - CITATIONS (OQ-27). The migration rewrites every citation of the 34 old filenames in every
     scanned location: record bodies, `agent_workflows/`, `docs/`, `.aw/system/`, tests and
     `CHANGELOG.md`, widening the scan roots of
     `artifact_refs.plan_reference_rewrites_with_warnings` (`artifact_core.REFERENCE_SCAN_ROOTS`
     today omits the four non-record locations). Measured at r18: 1,940 citations in 419 files, 0
     ambiguity warnings, 402 of them in `## Workflow history` lines of 217 records. It NEVER edits the
     text that step 4 imports byte for byte (history lines, sidecar objects, legacy verdicts): step 4
     imports the ORIGINAL text, and `aw show --history` displays it with an old name resolved to the
     current one through path history. Deliberate examples of the old format (for example the
     legacy-name fixture in `tests/test_plans_rename_selectors.py` and code comments that describe
     the old grammar) are listed and left unchanged. The dry run reports the citation count per
     location and lists every citation it leaves.
   - After the cutover no artifact or walkthrough has a legacy-timestamp filename, and 4.6's filename
     mirror check holds with no grandfathering exception. Comms messages (7) and any template the plan
     leaves unrenamed are outside the mirror check. For a record with a non-timestamp, non-clustered
     name (such as a template the plan includes), the plan names the method that gives it an `id6`.
4. CONVERSION. For each artifact:
   - Parse it with the legacy loader (the phase-B `artifact_meta` legacy loader, moved into the
     migration, 4.3).
   - Write a `checkpoint` event (`seq` 0, `append` 0) that holds every field, including the LOCAL-clock
     `filename_date` and any known legacy `created_day` (4.2b), `last_history_day` (4.4),
     the records-root-relative `path` (4.2 PATH HISTORY; for a record that step 3 renamed, the OLD
     path, followed in the same append by the `rename` event of OQ-28), `short_description` from the
     inline value when present or otherwise from the description journal (4.2 SHORT DESCRIPTION,
     OQ-22), and, for a plan with a
     `Scope-Exceeded` bullet, `scope_result: exceeded` with parsed `out_of_scope_paths` and the raw
     text as `scope_exceeded_raw` (4.2c). Use the field names of 4.2 and 4.5c (`Kind` becomes `plan_role`). Parse
     `Item-Dependencies` into structured conditions. A value that cannot be parsed is a census
     refusal. The migration never stores it as an unparsed string.
   - Write a `legacy` event (`source: history`) for each raw history line, then one for each
     sidecar record of the artifact (step 2), in the layout of 4.2a. The migration can add
     `inferred-from-git` ordering from `git log -p`. History lines and sidecar objects are taken
     from the files as they were BEFORE step 3's citation rewrite, so they are imported byte for byte
     (OQ-27).
   - A staged prompt with no legacy metadata comment (6 `specflow` prompts at r18) takes its
     checkpoint `status` from its disposition directory and its `id`, `set` and `order` from its
     filename; the census lists each such record. Every other key of a legacy `aw-prompt` comment
     (`Created`, `Author`, `Targets`, `Concerns`, `Results`, `Results-go-to`, `Grounding`, `Goal`,
     `Reviews-spec`, `Basis`, `Relation`) becomes a log field or a recorded drop (4.2c), never body
     text, because a staged prompt has no visible non-prompt line (OQ-25).
   - Do NOT invent events of the types that spec `37am1y` adds (`finalize`, `turn`) for earlier work.
   - Move prose fields into body sections.
   - Write the new in-file mirror and banner (two-key `---` front matter plus `aw-managed` comment on artifacts, one-key `---` front matter plus `aw-managed` comment on walkthroughs, or the single leading `aw-managed-prompt` HTML comment with no `---` front matter on staged prompts, 4.1, OQ-25).
   - Delete the legacy bullet block (or legacy `aw-prompt` comment) and the `## Workflow history` section.

   For a review record, write one `review` event for each round into the SUBJECT's log instead,
   after the subject's legacy events (4.2a). Each
   event has `review_kind`, the legacy verdict unchanged, and the record's own `id6` as `review_ref`
   when the record has one (4.1a). Then rewrite the review FILE itself: replace its bullet block
   with `---` front matter holding `subject`, `subject_type` and, when K4 assigns one, `ref`; add the
   review banner of 4.1; and leave the `## Round <n>`, `### Findings` and `### Decisions` sections
   unchanged.

   4a. TERMINAL ARTIFACTS ARE ALSO MIGRATED, AS A NAMED ONE-TIME EXCEPTION. MAINTAINER DECISION,
   2026-09-25, during spec review (finding SR-002).
   - The repository forbids rewriting what an executed plan records (AGENTS.md: "Do NOT add commits to a plan
     already in `.aw/records/plans/executed/`", the wording on 2026-09-25; the current AGENTS.md
     states the rule as "Never change what a plan already in `.aw/records/plans/executed/` RECORDS", while permitting an appended dated note that points at later work).
     The `ipd-executed-gate` pre-commit hook (`agent_workflows/hooks/executed_transition_gate.py`) gates raw transitions INTO `executed` (exempting ordinary edits to an already-executed plan under the same `id`, `i4c0c3`). At the cutover commit, `HEAD` is in the legacy bullet-block format while `read_at(id6, "HEAD")` reads only the v2 log format (C9), so `HEAD` yields no v2 terminal state and both `executed_transition_gate` and `backlog_blocking_close_gate` treat every migrated terminal plan and release-blocking `done` backlog item as newly transitioned.
   - C9 (one format, no readers for two formats) does not permit terminal artifacts to stay in the old
     format. So this migration commit is the one deliberate exception. It rewrites every artifact in
     `executed/`, `superseded/`, `not-executed/`, `implemented/` and `done/` (2,828 files at round 5,
     1,055 at round 1), and it does not change their meaning. The same exception covers step 3's
     renames of terminal records (5 executed plans and 16 implemented or superseded specs) and its
     citation rewrites inside terminal bodies (OQ-26, OQ-27).
   - The same commit must also pass `backlog_blocking_close_gate` and the pre-push gate
     `aw attention --check --agent`, which fails closed (refuses the push) on metadata drift (AC-16).
   - Both commit hooks must accept the migration commit because of a positive marker that the migration writes
     in its journal (the same type of evidence that finalize leaves). They must NOT accept it
     because of `--no-verify`. After the cutover: `executed_transition_gate` still refuses every raw transition into `executed` that is neither a finalize append nor an orchestrator rollup-retirement append (spec `77tr3o`) (including replacing an executed file's `id`); `backlog_blocking_close_gate` still refuses an ungated `->done` transition; the 4.8 `meta/*.jsonl` append-only hook refuses any edit that rewrites or deletes existing events on a terminal log or appends an invalid transition, while accepting the appends that a terminal log allows (OQ-30): `turn` events (once spec `37am1y` is implemented); `rename` events with verb `archive`, `rename` or `group`, with the `set` of a changed `set` or `order` in the same append; `set` or `unset` of `short_description`; `note` events permitted by AGENTS.md; and `review` events. Status, attestations (`readiness`, `approval`, `coverage`), `scope_result`, `blocks_release` and checklist results stay frozen; spec `37am1y` adds the `evidence-changed-after-finalize` drift check.
   - The cutover commit amends the AGENTS.md rule to name this exception.
   - Rejected alternative: keep terminal artifacts in the old format. Rejected because it breaks C9
     and keeps two formats in the tree permanently.
5. CLEANUP. Delete `plans/STATUS.md`. Remove the INDEX ignore lines (plans, research, prompts) from
   the `.aw/.gitignore` template and from `placement_switch.py`. Delete the INDEX files from disk.
6. VERIFICATION. Run the automated round-trip check: every legacy field value (under its new name)
   and every raw history line must be recoverable from the logs. Confirm that `aw check meta` reports
   no findings, and run `aw sanitize --agent` on the staged cutover tree: about 87 sidecar records
   and every generated description become tracked here for the first time, so any `fail`
   diagnostic refuses `--apply` (AC-16). Then write the stamp `metadata_schema: 2`.
7. COMMIT. Commit with `aw commit --no-plan` and the migration's own list of paths. The one
   migration commit may also carry the cutover's code, test and documentation changes: `aw migrate
   metadata --apply --include-paths <path>...` names each extra repository file explicitly (including
   an explicitly named tracked file, or an existing non-ignored file, under the records root), and the
   migration stages those files together with its own paths BEFORE step 4a writes the terminal-commit
   marker, so the marker's `git write-tree` id covers them and the AC-16 hooks accept the commit
   through the marker without `--force` or `--no-verify`. Every named path is validated before
   anything is written: a path outside the repository, a path at or under the generated event-log
   directory `records_root / "meta"`, a directory, a git-ignored file, or a path neither tracked nor
   present on disk refuses the whole run. The list is journaled so a resume stages the same files.
   Without `--apply` the argument stages nothing. A path staged AFTER the marker changes the staged
   tree, so the marker no longer matches and the hooks refuse the commit.

After the cutover, the legacy readers exist ONLY in `migrations/m0001_metadata_v2.py`, and they do
not change. A later change deletes them when no supported version needs to migrate from 1.x (C9).

### 5.2a Any repository, any prior shape (C12; maintainer decision 2026-11-07)

Section 5.2 is written against this repository, which was the first input measured. C12 makes the
migration generic. These rules apply to EVERY repository, and where they conflict with a number or a
name in 5.2, these rules win and the 5.2 value is read as this repository's measurement.

1. ONE TOOL, THE SAME CODE EVERYWHERE. `aw migrate metadata` is the only entry point. It has no
   argument, configuration key or branch that selects a repository. A repository's own content is
   discovered at run time and reported in the census.
2. LAYOUT FIRST, IN THE SAME RUN. When the repository holds a legacy `.agents/` tree (C12 shapes (a)
   and (b)), the migration runs the existing transactional layout migration (`aw migrate-layout`,
   `layout_migration.MigrationManager`, to become `aw migrate layout`) as its first stage, in the
   same journal, so a failure in the metadata stage rolls back the layout stage too. The dry run
   shows both stages. A repository already on `.aw/` skips the stage and says so.
3. RESOLVE THE RECORDS ROOT THROUGH `project_context`, NEVER BY ASSUMING `.aw/records`. A companion
   or home backend (shape (e)) is migrated where its records live; the logs land next to them
   (AC-18). In phase B, the legacy loader also scans the `selectors.record_dirs` trees outside the
   records root and stores those files as `@repo/<repository-relative path>` until the layout stage
   moves them.
4. EVERY RECORD IT CAN FIND IS MIGRATED OR LISTED. A record with no bullet block and no id (shape
   (c)) gets a minted repository-unique `id6`, a `status` taken from its disposition directory (as
   5.2 step 4 already does for comment-less staged prompts), its title from its first `# ` line, and
   its Set and order by the 5.2 step 3 rule. A file the migration cannot classify as any record type
   is never silently skipped and never refused as a whole: the census lists it with the reason, and
   `--apply` leaves it untouched and reports it.
5. NO SIDECAR IS NORMAL. The 5.2 step 2 sidecar refusal applies ONLY when the repository's own
   writers would have produced a sidecar that is now missing. A repository whose records predate the
   sidecar, or that never ran a sidecar writer, migrates with no sidecar and the census says
   "no sidecar (none expected)" (shape (d)). The rule that decides "expected" is a property of the
   repository's records, computed and printed, not this repository's count.
6. MIGRATING ANOTHER REPOSITORY NEEDS NO MAINTAINER. 5.2's attended-cutover rules (sidecar-holding
   checkout, refusal in a linked worktree) still apply to every repository, but nothing in the
   migration requires the toolkit's maintainer or this repository to be present.
7. THE TOOL SHIPS BEFORE THE CUTOVER. The implementing Set builds and proves this tool (AC-42)
   before this repository's own cutover commit, because shipping the cutover with a migration proven
   only here would leave every other repository refused by 5.3 with an untested way out.

### 5.3 Every other command refuses an unmigrated repository

Every command that reads metadata checks `metadata_schema`. If the value is less than 2, the command
exits with a nonzero code and the message "run `aw migrate metadata`" (AC-11).

A repository with NO legacy records needs no migration (round 14, finding SR-902). When `aw install`
(or `aw setup`, which installs into several repositories) sets up a repository whose records tree contains no record with a bullet block or a
`## Workflow history` section, it writes `metadata_schema: 2` directly and starts in the log format.
An absent stamp on a repository that has legacy records means "unmigrated", never "new". Only the
migration (5.2 step 6) and this install case write the stamp.

### 5.4 Managed block, templates and documents

- Rewrite these to describe commands instead of field syntax:
  - the managed block in `engine.py` (the AGENTS.md text about attestations, `Status` fields,
    `- From-Backlog:`, `- Blocks-Release:`, and, added after round 1, the `- Coverage:` field syntax);
  - the repository-local AGENTS.md text below the managed block (`- Work-Kind:`,
    `- Release-Exempt-Kind:` and `-Ref:`, `- From-Spec:`, and the field syntax of the
    close-legitimacy rule);
  - 25 workflow files (the largest changes are in `plan-review.md`, `assess/templates/ipd.md`,
    `assess/templates/orchestrator-ipd.md`, `templates/plans-README.md`, `spec-review.md` and
    `plan-review-long/03-resolve-and-finalize.md`);
  - 5 records READMEs, `docs/artifact-lifecycles.md`, the `ipd_schema.py` section schema, and the
    ipd-spec reference documents;
  - the tracked prompt file that the migration uses to write short descriptions (OQ-22).

  (Found at round 2: `aw set` has no `--priority` option; only `aw backlog set` has one. Where a
  document needs a command that does not exist yet, the plan adds the command or names the
  type-specific command. A document must not describe a command that does not exist.)
- The YAML front matter of research records (`research_contract`) changes to the same two-key format.
- The cutover commit updates every `aw` option, help text and document that names the legacy `Kind`
  field (the plan role) to `plan_role`, the research `kind` to `research_kind`, and the prompt `Kind`
  to `prompt_kind` (4.2, findings SR-703 and SR-809). From the cutover, JSON output keys follow
  4.5c.

## 6. Size of the change and cost

Round-2 values, with round-1 values in square brackets. Measure them again when you write the plan.

| Area | Size | Work |
|---|---|---|
| Package modules that touch metadata | 49 of 208 [35] | Change them to use `artifact_meta`. Delete their own parsers. |
| Modules that parse history | 27 [about 13] | Replace the parsing with `history()`. |
| Code that reads metadata from filenames | about 20 places | One change: `artifact_naming` parses the clustered prefix ahead of the D177 `[.<ace>][.<model>]` facets (today `parse_clustered` returns no match for every D177 name) and exposes `ace` and `model` (OQ-32). Otherwise no change (C10). The about 8 places that do not use `artifact_naming` should change to use it when the plan touches them. |
| Code that reads git content | about 15 content readers (4.4 list) [6] | Change them to use `read_at` (4.4). |
| Tests | 680 test files; 268 of them have 2,607 matches for legacy strings [51 of 80; about 740] | Rewrite the test data with ONE shared record builder in phase B. Then the cutover changes the builder, not 268 files. |
| Documents and workflows | 44 documents that are not records, and 44 specs, mention the format | Rewrite the current documents. Leave historical specs unchanged as history. |
| Corpus | 4,435 tracked `.md` files under `.aw/records/` at r17 (4,382 at round 5) [about 1,990] | One scripted migration commit, including 34 cutover renames and about 1,940 citation rewrites (OQ-26, OQ-27). |
| Short descriptions | about 3,100 records | One cheap-model call per record, reused from the description journal on every later run (OQ-22). Cost per record is unmeasured; a small prompt trial comes first. |
| Deleted | 6 INDEX files, `STATUS.md`, the drift checks in `plans_index`, `research_index` and `prompts_index`, and 11 or more parsers | |

Benefits:
- one parser instead of 11 or more;
- no INDEX drift and no INDEX merge conflicts;
- tools write the attestations (readiness, review verdict, coverage);
- an explicit order, and a history that a clone contains;
- smaller reads of each artifact;
- indexed queries for every reader;
- path history, and a record of what each plan actually changed and how its V-items were verified,
  that a clone contains;


Costs:
- People can no longer see metadata other than `status` in the `.md` file. `aw show` shows it.
- A large refactor, mostly in `runner_shared.py` (52,534 lines at round 2), `check_engine.py`
  (10,905), `status_set.py` (4,571) and `attention.py` (5,066).
- A one-time migration of the full corpus, which has risk. The dry run, the round-trip check, the
  journal and one commit that can be reverted reduce this risk.
- A model cost for the short descriptions.

## 7. Suggested plan breakdown (for the IPD Set)

FACADE-FIRST ORDER (maintainer decision 2026-10-24, finding SR-103). This order replaces the round-1
order. In the round-1 order, steps 4 to 6 had to "land together on one branch". But the runner merges
each plan to `main` as soon as the plan is done, so no such branch exists. This order changes HOW the
work is sequenced. It does not change WHAT this spec decides. C9 is true at every commit (C10a),
because the disk has exactly one format until the cutover commit, and no caller ever has two readers.

PHASE A: build the single interface on today's format. Phase A is additive: it adds the new code and moves no caller to it.
1. The `artifact_meta` interface; the event schema (structured actor and parsed dependencies, 4.2);
   the field registry (OQ-1, 4.2c); the cache schema generated from the registry (4.5a, 4.5c);
   the SQLite cache and the loader contract (4.3, 4.5); and the LEGACY loader, which
   fills the cache from bullet blocks and history sections. Tests. No callers yet.
2. `aw show --history`, `aw show --format json` and `aw index rebuild`, served through the interface.
3. The migration chain framework and `m0001_metadata_v2`, with the dry run, the census (AC-20) and
   the round-trip check. Run it only on a COPY of this repository.
3a. (C12, 5.2a; added 2026-11-07) Make the migration generic and PROVE it on every prior shape:
   the anonymized real-shape fixture corpus (AC-42 shapes (a) to (e)), the layout stage chained in
   the same journal, records-root resolution through `project_context` in the phase-A cache and
   the migration alike, id minting and census listing for id-less and unclassifiable records, and
   the no-sidecar case. The phase-A cache built in step 1 must also serve shapes (a), (b) and (e),
   because phase B moves this toolkit's readers onto it and those readers run in every repository.
   This step is done before ANY phase-B reader move merges and before step 9.

Phase A step 1 also defines the `short_description`, `path` and `append` event fields (4.2) and
their cache tables (4.5a). The writers of path-bearing events start at the cutover commit (step 9),
because the legacy bullet-block format has no place for an `append` key or a path history; in phase B
the legacy loader projects only the current path. The description journal and the generation
prompt are built and trialled in phase A step 3, on the copy of the repository. Specs `37am1y` and
`bfuzs6` are implemented after this spec's cutover, through the registry (4.2c).

PHASE B: move every consumer to the interface, still on today's format. Each plan has one merge, and
the tests pass after each merge.

4. Writers. Change them to write through `artifact_meta`, which still writes bullets and history
   lines in phase B. First the `status_set` engine (`wy9aru`), then `specs`, `backlog`, `releases`,
   `ipd_authoring`, `artifact_rename`, `plans_refs`, `plan_readiness` and `readiness_recheck`,
   `set_records`, `coverage_record`, `prompts` (`aw prompts new`, `aw prompts set`), finalize and
   retirement.
5. Readers, a few modules in each plan: `selectors`, `check_engine`, the `attention` modules,
   `ipd_lint`, `runner_shared`, the runners, the `plans`, `research` and `prompts` modules,
   `artifact_audit`, `review_findings`, the hooks, and
   every reader of HEAD or staged content in 4.4, through `read_at`.
6. Test data. Move it to ONE shared record builder that writes through `artifact_meta`.
7. Delete the INDEX and STATUS code and every legacy parser outside `artifact_meta`. Add the AC-1
   test.

Each phase-B plan must name the behavior that its moved consumers had and the test that checks it.
Where two old readers disagreed, the plan must state which behavior it keeps (4.3).

PHASE C: change the storage and migrate the corpus, in one commit.
8. Documents, the managed block, templates and quickstarts, written for the commands after the
   cutover. They are part of the cutover commit and are not merged before it. Documents that describe
   log-based commands and `aw show` instead of field syntax would be wrong on a `main` that still uses
   the legacy format, and C10a forbids that.
9. One commit: change the `artifact_meta` loader and writer to use logs, move the legacy loader into
   `m0001`, run the migration on this repository, and write the `metadata_schema` stamp. Measure
   AC-13. A person attends this step, in the checkout that holds the sidecar (5.2 step 1), because a
   runner lane worktree has no sidecar. The code for this step is prepared and verified on a COPY in
   phase A, step 3, and on the AC-42 corpus in step 3a.

The first plan of phase A also SUPERSEDES `2vev8j` (OQ-4), so that the records are consistent before
any code changes.

AN APPROVED SPEC WRITTEN AFTER ROUND 1 CAN BE IMPLEMENTED DURING THE SET (section 9). If an
implementing plan of `k3yx72` or `4iyd78` adds a metadata field in phase B, it adds the field through
the `artifact_meta` registry, because by then `artifact_meta` owns every field.

The maintainer stops other work in the repository while this Set runs (2026-10-24). So phase B has
no risk of merge conflicts with other work. Phase B exists so that each step can be checked. It is not
for concurrency.

## 8. Open questions

- OQ-1 `[RESOLVED 2026-10-25 by the maintainer]` What is the exact field registry for each type? This applies especially to
  prompts (whose id is in an HTML comment today) and research (YAML today). 4.1a settles reviews. Owner:
  plan step 1, which decides it. RESOLVED 2026-10-25 by the user via /askme: plan step 1 decides the
  full registry from the AC-20 field census of the real repository, under normal plan review and
  approval. Measured 2026-10-25: 25 of 55 prompt files carry a one-line `<!-- aw-prompt: ... -->`
  metadata comment and 30 carry none; 161 of 166 research files carry YAML front matter. No reason
  was given.
- OQ-2 `[RESOLVED 2026-10-25 by the maintainer]` Which record types have front matter at all
  (walkthroughs, comms, research reference packages)? Owner: plan step 1, which decides it.
  RESOLVED 2026-10-25 by the user via /askme: walkthroughs only. Walkthroughs get an `id6`, front
  matter and an event log; comms messages and research companion data files stay unchanged and are
  excluded from `aw check meta`; 5.2 step 3 no longer gives them an `id6`. Research reference
  packages were not part of the question and stay with the plan. Measured 2026-10-25: 26
  walkthroughs (14 with a `- Id:` bullet), 11 tracked comms files (none with an id), 1 `.data/`
  directory with 3 files. No reason was given.
- OQ-3 `[RESOLVED 2026-10-25 by the maintainer]` Does `aw install` run migrations automatically after a confirmation, or does
  it only report them and require `aw migrate metadata`? Recommendation: report them, and require the
  explicit command. Owner: the maintainer. RESOLVED 2026-10-25 by the user via /askme: `aw install`
  asks for confirmation and runs a pending migration only when the person answers yes; with no
  terminal it only reports; `-y` does not count as yes. 5.1 now states this. No reason was given.
  FOLLOW-UP 2026-10-25 by the user via /askme: a separate `--migrate` option says yes without a
  terminal; `-y`/`--yes` keeps its current meaning only. No reason was given.
- OQ-4 `[RESOLVED 2026-10-24 by the maintainer]` `2vev8j` is SUPERSEDED, and its remaining rules are
  in this spec (4.2, 4.2a, 4.2b, 4.5; finding SR-102). The first plan of the implementing Set changes
  `2vev8j` to `superseded`, with a reference to this spec. It changes the 16 code and test files that
  refer to `2vev8j` so that they refer to this spec. It also moves the release-gate handoff of backlog
  `ms06pi` to this spec. (`ms06pi` graduated to `2vev8j`, which has `Blocks-Release: next`.) That plan
  must list `2vev8j` in its `Scope-Paths`.
- OQ-5 `[RESOLVED 2026-09-25 by the maintainer]` How do review records map to a per-`id6` log? See
  4.1a.
- OQ-6 `[RESOLVED 2026-09-25 by the maintainer]` Does the migration rewrite terminal-directory
  artifacts, despite the rule against edits? See 5.2 step 4a.
- OQ-7 `[RESOLVED 2026-10-24 by the maintainer]` Does SQLite or do the logs answer reads? SQLite is
  the only read path, and the logs fill it (C5a, 4.3, 4.5; finding SR-101).
- OQ-8 `[RESOLVED 2026-10-24 by the maintainer]` Build order: facade-first (section 7; finding
  SR-103).
- OQ-9 `[RESOLVED 2026-10-24 by the maintainer]` Iterative (refinement) reviews: typed review kinds,
  with legacy verdicts kept unchanged (the round-2 amendment in 4.1a; finding SR-104).
- OQ-10 `[RESOLVED 2026-10-25 by the maintainer]` Does the cache index run records? Yes, read-only
  (4.5b; finding SR-701).
- OQ-11 `[RESOLVED 2026-10-25 by the maintainer]` Does the migration rename `Kind` to `plan_role` in
  the logs? Yes. This cannot be reversed (4.2; finding SR-703).
- OQ-12 `[RESOLVED 2026-10-25 by the maintainer]` Which preflight conditions in 5.2 step 1 can
  `--force` override? Earlier wording was ambiguous. This spec stated that `--force` overrides only
  the unmerged-lane condition (and, in step 2, a missing sidecar). Owner: the maintainer. It did not
  block approval, because this was the stricter and safer reading. RESOLVED 2026-10-25 by the user
  via /askme: `--force` overrides all three preflight conditions (uncommitted changes in
  `.aw/records/`, a live run holding the integration lock, and a lane with unmerged plan changes).
  5.2 step 1 now states this and the consequence of each override. No reason was given.
- OQ-13 `[RESOLVED 2026-10-25 by the maintainer]` Three cutover questions found in round 9
  (findings SR-801 to SR-804), answered by the user via /askme: (a) walkthroughs carry `id` only and
  no status (4.1); (b) renames are a new `rename` event, and imported sidecar rename records stay
  `legacy` (4.2, 5.2 step 2); (c) sidecar records for an `id6` with no tracked record get no log and
  go to a gitignored export; sidecar records that repeat an inline line are kept, tagged
  `source: sidecar` (5.2 step 2). (b) cannot be reversed after the cutover. No reason was given.
- OQ-14 `[RESOLVED 2026-10-25 by the maintainer]` Three log-format questions found in round 10
  (findings SR-807 to SR-809), answered by the user via the question tool: (a) legacy events follow
  the checkpoint as `seq` 1..n and change no field (4.2a); (b) migrated events have the migration's
  `at` and keep the original day in `observed_day`; `last_history_at` uses the checkpoint's
  `last_history_day` until a post-cutover event exists (4.2, 4.4). The maintainer added: a day-only
  value was meant for filenames only, not for history or other metadata, and must not be written
  that way going forward (4.2 `at`); (c) research `kind` and prompt `Kind` become `research_kind` and
  `prompt_kind` (4.2, 4.5c). All three cannot be reversed after the cutover.

### OQ-15: Preserve declared graduation targets (SR-818)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Finding: SR-818
- Question: Must the model preserve explicit `Graduated-To` Set declarations as well as artifact lineage?
- Evidence: `.aw/records/specs/README.md` permits Set targets. `check_engine.graduation_cluster` distinguishes declared forward targets from reverse links. A declared Set without a linked child cannot be reconstructed from `lineage`.
- Recommendation: Preserve declared targets in the log and a typed graduation-target table. Derive navigation from both sources without inventing child links. Strength: strong.
- Alternative: Remove explicit declarations and use reverse child links only. This changes the public contract and loses information.
- Closes when: The maintainer chooses the preservation or breaking-change contract and the choice is reflected in 4.5a, diagrams and AC-24. The accepted preservation contract is now reflected there.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: Preserve explicit graduation Set declarations and individual artifact-origin links. Queries combine the two relationships without inventing child links, and checks report inconsistencies. No reason was given.

### OQ-16: Separate filename date from creation day (SR-819)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Finding: SR-819
- Question: Must the log retain filename date and actual creation day as separate fields?
- Evidence: `research_cmd.plan_new` uses a Set date for the filename and today's date for `created`. In this review, 28 research records have different values.
- Recommendation: Retain both day values separately. Use a creation timestamp only when known; do not invent one for migrated records. Strength: strong.
- Alternative: Retain one date and discard creation day. This changes research metadata and contradicts lossless migration.
- Closes when: The maintainer decides and 4.2b, 4.5a, diagrams and AC-19/AC-32 use the chosen meaning. The accepted separation is now reflected there.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: Preserve filename dates and creation information as separate facts. Retain known legacy creation days without inventing times, and use full creation timestamps for new records. No reason was given.

### OQ-17: Record every path change of an artifact (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Must the log record every change to an artifact's file path, including moves between lifecycle directories?
- Evidence: `artifacts.path` held only the current path; `rename` events stored basenames only (4.2); a transition that moves the file to another disposition directory recorded no path. Path history otherwise depends on `git log --follow`, which squash merges and shallow clones lose.
- Recommendation: Record every move with a records-root-relative path; index path history in the cache.
- Closes when: The maintainer decides, and 4.2, 4.5a, the diagrams and an acceptance criterion use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: record every move. Store only the NEW path on each event, because the previous path is the path of the previous path-bearing event in `seq` order (the `create` or `checkpoint` event carries the first path). Record who moved it: whether a human did, and otherwise the tool (for example `oc_runipd`) and the model (for example `gpt-6-astra-medium`), plus the timestamp. Reason given: "If it's tied to an Artifact, don't we only need the 'to' since the from is whatever the previous entry is?"

### OQ-18: Record what executing a plan actually did (round 15)

- Status: resolved
- Moved 2026-11-01 to spec `37am1y`, which now holds the full decision record.

### OQ-19: Where the short description is stored (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Where is the one-line short description that `aw attention --details` shows stored, given that 4.2 moves `Summary`, `Scope` and `Concern` into body prose?
- Evidence: `attention._extract_detail` reads the first of `Summary`, `Scope`, `Concern`, `Question`, `Title`, then the H1. The cache `artifacts` table had only `title`, so the details view would lose its source at the cutover.
- Recommendation: A tracked log field with a cache column.
- Closes when: The maintainer decides, and 4.2, 4.5a, the diagrams and an acceptance criterion use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: `short_description` is a tracked log field (one line, at most `MAX_DESCRIPTIVE_LEN` characters, written only by tools) and a column of the `artifacts` table, which `aw attention --details` and `aw find` read. The migration fills it once with today's fallback order. The maintainer asked why a lasting attribute is not stored in the `artifacts` table; the answer recorded here is that it IS an `artifacts` column, but that table is the disposable cache, so the tracked log holds the one durable copy. No further reason was given. CORRECTION 2026-10-26 (round 16): OQ-22 replaces the fallback-order fill with model generation through the description journal; the storage decision is unchanged.

### OQ-20: Token, cost and time granularity, and currencies (round 15)

- Status: resolved
- Moved 2026-11-01 to spec `37am1y`, which now holds the full decision record.

### OQ-21: How much of the runs tree the cache indexes (round 15)

- Status: resolved
- Moved 2026-11-01 to spec `bfuzs6`, which now holds the full decision record.

### OQ-22: How the migration fills `short_description` (round 16)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: How does the migration fill `short_description` when today's detail source is missing or longer than 300 characters?
- Evidence: the `attention._extract_detail` cascade over tracked non-review records gives Scope 1,726, Summary 1,305, Title 76, Concern 1, none 7; 1,402 sources exceed 300 characters (1,399 Scope, 3 Summary). Round 15 refused `--apply` on these, which would block the cutover permanently because most are terminal records.
- Recommendation: Fall back to the next source that fits.
- Closes when: The maintainer decides the generation mechanism, and 4.2, 5.2 and AC-36 use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: a cheap model generates a short description of at most 300 characters for EVERY record at migration, because most existing descriptions are poor. A prompt must require clear, concise, accurate, ASD-STE100-style text (without the vocabulary limit) that states what the record does, addresses or defines, with no superfluous information; for example a plan's description must not say that it is a plan. Reason given: "Most of the descriptions suck as they are anyways." FOLLOW-UP the same day via /askme, after the maintainer asked where a "deterministic" requirement came from (the reviewer had used the word loosely; the real rules are AC-10, a second run changes nothing, and 5.2 step 0, dry run by default): the migration keeps a gitignored DESCRIPTION JOURNAL with one entry per record id6 (text, model, prompt version, source digest); every run reuses each entry whose source digest still matches and calls the model only for missing or changed records, saving each result immediately, so a crash resumes without paying twice; the dry run also generates, so the maintainer reviews the real text before `--apply`, and `--apply` then makes no new call for unchanged records. The design of the journal is the maintainer's. No further reason was given.

### OQ-23: Where `turn` events are written (round 16)

- Status: resolved
- Moved 2026-11-01 to spec `37am1y`, which now holds the full decision record.

### OQ-24: How the log shows which events were written together (round 16)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: How can the loader verify the rules that require events in the same append?
- Evidence: `readiness`, `approval` and `finalize` rules require a same-append partner, but an event did not record its write.
- Recommendation: Add an append key.
- Closes when: 4.2, 4.3 loader validation and an acceptance criterion use it.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: every event carries `append`, the `seq` of the first event of its write. No reason was given. Irreversible after the cutover (log format).

### OQ-25: Staged prompt file mirror vs upload-ready prompt purity (round 17, SR-924)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Finding: SR-924
- Question: How do staged prompt files under `.aw/records/prompts/` carry their `id` and `status` mirror on disk without adding visible non-prompt lines?
- Evidence: Section 4.1 required visible four-line `---` YAML front matter on every artifact (defined in Section 0 to include prompts), while Diagram 4.9.4 named a "type-specific mirror". `AGENTS.md` ("Writing prompts for another AI"), `.aw/records/prompts/README.md:17-27`, and `agent_workflows/prompts.py:27-35` forbid YAML front matter on staged prompts because chat interfaces render it as visible text inside the prompt; across the 30 tracked staged prompts today, 24 carry `<!-- aw-prompt: ... -->`, 6 start directly with prompt text, and 0 carry YAML front matter.
- Recommendation: Mirror `id` and `status` inside a single leading HTML comment owned and parsed only by `artifact_meta`, with no visible `---` front matter. Strength: strong.
- Closes when: 4.1, 4.4, 4.5a, 4.6 and 5.2 step 4 state the HTML-comment mirror rule for staged prompts.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: keep staged prompts upload-ready by mirroring `id` and `status` (plus the pointer to `meta/<id6>.jsonl` and `aw show <id6>`) inside a single leading HTML comment owned and parsed only by `artifact_meta`, with no visible `---` front matter, while `prompt_kind`, `set`, `order` and history live in `meta/<id6>.jsonl`. No reason was given. Irreversible after the cutover (tracked prompt file format).

### OQ-26: Legacy `YYYYMMDD-HHMM-NN-<slug>` filenames at cutover (round 17, SR-925)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Finding: SR-925
- Question: How do the one-time cutover migration (5.2 step 3) and `aw check meta` (4.6) handle the 34 legacy `YYYYMMDD-HHMM-NN-<slug>` records (28 id-less specs and walkthroughs, plus 6 terminal plans and spec that already carry `- Id:` in-file)?
- Evidence: Six legacy `YYYYMMDD-HHMM-NN-<slug>` filenames start their slug with a 6-letter English word (`agents` twice, `assess`, `honest`, `prompt`, `mirror`) that `artifact_naming.parse_clustered` misreads as `set=HHMM, id6=<word>` unless `_LEGACY_TIMESTAMP_RE` (`\A\d{8}-\d{4}-\d{2}-`) is tested first, causing the spec's r9 count of 22 id-less records (14 specs, 8 walkthroughs) to undercount the actual 28 (17 specs, 11 walkthroughs). Six additional terminal records (`lus9ou`, `7qx7ys`, `8q6yr9` in `Set: plans-adopter` orders `00`, `06`, `07`; `4o5lt9`; `wvlk84` in `Set: awphysical`; and superseded spec `4w7d6s`) already carry `- Id:` in-file under legacy `YYYYMMDD-HHMM-NN-<slug>` filenames; 5.2 step 4a already rewrites all 6 files in the cutover commit, and `artifact_refs.plan_reference_rewrites_with_warnings` measures 46 citing files, 89 citation hits, and 0 ambiguity warnings across the repository.
- Recommendation: Rename all 34 legacy `YYYYMMDD-HHMM-NN-<slug>` records to canonical `YYYYMMDD-<set>-<NN>-<id6>-<slug>.<type>.md` filenames in 5.2 step 3 (minting new `id6` values for the 28 id-less specs/walkthroughs, preserving existing `Id`, `Set` [or `Id` when `Set` is absent], and `NN` for the 6 already-id'd terminal records, and rewriting inbound filename citations via `artifact_refs`), leaving zero legacy-timestamp filenames and zero grandfathering exceptions in 4.6. Strength: strong.
- Closes when: 1, 4.6, 4.9.6 and 5.2 step 3 state the corrected 28 + 6 = 34 counts, the `_LEGACY_TIMESTAMP_RE`-first rule, `Set`/`NN` preservation, and inbound citation rewrites.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: rename all 34 legacy `YYYYMMDD-HHMM-NN-<slug>` records to canonical `YYYYMMDD-<set>-<NN>-<id6>-<slug>.<type>.md` filenames during Step 3 of the one-time cutover commit (minting new `id6` values for the 28 id-less specs and walkthroughs, preserving existing `Id`, `Set` [or `Id` when `Set` is absent, as on `4o5lt9` and `4w7d6s`], and `NN` [including `00`, `06`, `07` on `plans-adopter`] for the 6 already-id'd terminal records, and rewriting inbound filename citations via `artifact_refs`), so zero legacy-timestamp filenames remain and Section 4.6's filename mirror check holds universally with no grandfathering exceptions. No reason was given. Irreversible after the cutover (tracked filenames and cross-record citations). CORRECTION 2026-10-31 (round 18, by the user via /askme): the 'preserving NN' premise was wrong for plan `wvlk84`: its filename `01` is the legacy per-minute sequence, while its logged metadata is `- Set: awphysical`, `- Order: 17`, and `awphysical-01` already belongs to plan `cwjnj0`. The user chose the logged order: a renamed record that already carries `- Order:` uses that order; otherwise it keeps the filename NN. `wvlk84` becomes `20260817-awphysical-17-wvlk84-...`. No reason was given.
### OQ-27: Citation rewrite scope for the cutover renames (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Which citations of the 34 renamed legacy filenames does the cutover rewrite?
- Evidence: measured 2026-10-31 with `artifact_refs.plan_reference_rewrites_with_warnings`: 1,940 hits in 419 files, 0 warnings; 402 of them in `## Workflow history` lines of 217 records, which 4.2a and AC-10 import byte for byte; the function's scan roots omit `agent_workflows/`, `docs/`, `.aw/system/` and `CHANGELOG.md` (37 further citing files); a few legacy names are deliberate examples (for example the fixture in `tests/test_plans_rename_selectors.py`).
- Recommendation: Rewrite everywhere; keep imported history exact.
- Closes when: 5.2 step 3, 4.2a and an acceptance criterion use the chosen scope.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: rewrite every citation in every scanned location, with the scan widened to `agent_workflows/`, `docs/`, `.aw/system/` and `CHANGELOG.md`; history lines and sidecar objects are imported in their original bytes, and `aw show --history` displays them with an old name resolved to the current one; deliberate examples of the old format are listed and left; the dry run reports counts per location. The user asked why the rewrite should not be everywhere: "It seems like having dirty references is worse than not."

### OQ-28: How the pre-rename path of a renamed legacy record is recorded (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: How does path history keep the old name of a record that the cutover renames?
- Evidence: the cutover rename ran before the checkpoint, so the first logged path was the new name and the old name was recorded nowhere.
- Recommendation: Checkpoint at the old path, then a rename event.
- Closes when: 4.2 PATH HISTORY, 5.2 steps 3 and 4 and AC-34 use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme, proposing the design: the migration checkpoint carries the OLD path, followed in the same append by one `rename` event to the new path with `actor.tool: aw migrate metadata`. The reviewer's alternative, a migration-only `legacy_path` field, was withdrawn. The user asked why the rename should not simply be recorded and imported. No further reason was given.

### OQ-29: What a hand `aw ipd finalize` of an orchestrator writes (round 18)

- Status: resolved
- Moved 2026-11-01 to spec `37am1y`, which now holds the full decision record.

### OQ-30: Which events a terminal log still accepts (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Is the round-17 list of events allowed on a terminal artifact's log complete?
- Evidence: round 17 allowed `turn`, `rename` with verb `archive`, `note` and `review`; `aw group plans` regroups plans of any status, and the short-description setter can write any record.
- Recommendation: Add regroup, rename and the short description.
- Closes when: 5.2 step 4a, spec `37am1y` TURN EVENTS, AC-16 use the list.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: a terminal log also accepts `rename` with verbs `rename` and `group` (with the `set` of a changed `set` or `order` in the same append), and a `set` or `unset` of `short_description`. Status, attestations (`readiness`, `approval`, `coverage`), `scope_result`, `blocks_release` and checklist results stay frozen. No reason was given.

### OQ-31: Safeguards for model-generated short descriptions (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: What safeguards does the migration's model generation of `short_description` require?
- Evidence: the model receives each record's full text, including adopted outside-LLM output; the Antigravity launcher runs with `--dangerously-skip-permissions` by default (`agy_runipd`), so injected text could make the agent use tools in the main checkout; the output was checked only for length and control characters before becoming a tracked public field; about 3,100 record texts go to the provider.
- Recommendation: Tool-less call plus sanitizer.
- Closes when: 4.2 SHORT DESCRIPTION, C8, 3c and AC-36 use the safeguards.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: the call grants no tool, file-system or network permission beyond the model request; the prompt presents record text as quoted data, never as instructions; each result must pass `refuse_unsafe_descriptive` and the leak sanitizer before it is journaled, otherwise the generation counts as failed; 3c states the residual injection risk and that full record text goes to the provider; an acceptance test plants an injection and a home-directory path. No reason was given.

### OQ-32: Are the D177 `ace` and `model` filename facets logged fields? (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Are the attributed filename facets `[.<ace>][.<model>]` of `DECISIONS.md` D177 logged fields with a filename mirror check?
- Evidence: C1 makes the log the only authority for aw-owned fields; the facets had no registry field; research already logs `model` (YAML) and mirrors it in the filename; `artifact_naming.parse_clustered` returns no match for D177 filenames today (measured on three tracked examples).
- Recommendation: Logged fields with a mirror.
- Closes when: 4.2c, 4.6, section 6 and an acceptance criterion use the rule.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: `ace` and `model` are registry fields for every record type that can carry the facets, migrated from the filename and checked by `aw check meta` as filename mirrors. No reason was given.

## 9. Compatibility with specs written after round 1

| Spec | Status at r11 | Relation |
|---|---|---|
| `2vev8j` artifact metadata storage | approved | This spec SUPERSEDES it (OQ-4). |
| `k3yx72` plan-review redesign | approved, gates 2.0.0 | Its section 12 maps itself onto this spec: `review-depth` becomes a field that the gate `review` event sets, each invocation writes one `review` event with a verdict, and its structural check compares replayed state. All six Stage 1 plans (orchestrator `tiwj2o`, children `3bwrfx`, `gv3smb`, `uiyoax`, `is2xiv`, and pilot `kk62qt`) are executed (r14), so `Review-Depth` is in the legacy schema (`ipd_schema.META_REVIEW_DEPTH`) ahead of Phase B and the migration must carry it. Stage 2 plans are not yet authored. Whichever spec is implemented second must agree with the other. Its plans must state which format they target. A gate `review` event carries `review_depth`, and replaying it sets the plan's `review_depth` field (4.2). |
| `4iyd78` quick pipeline | approved, gates 2.0.0 | Adds the `pipeline` field (4.2c). Its section 6.1 row "Plan `## Workflow history`: Kept" means that the AUDIT TRAIL is kept. Under this spec, the log holds that trail. If `4iyd78` is implemented first, its history writes go through `status_set` and are migrated like all others. |
| `wy9aru` canonical set dispatch | implemented | Its setter engine is where the writers change to use `artifact_meta` (4.8). The cutover retires the sidecar that it keeps, as its section 3a leaves to this spec. |
| `25kzda` runner (2.5e coverage record) | approved | The coverage record becomes an `op: coverage` attestation (4.4). The execution-record and run-index parts of this row moved to specs `37am1y` and `bfuzs6`. |
| `77tr3o` orchestrator rollup retirement | approved | `ipd_lifecycle.retire_orchestrator` retires an orchestrator plan to `executed` with no begin receipt, no code diff, and no E/V checkpoint or verifier turn; it writes the `transition` to `executed` (with `path` and any `unset` of `approval`) and no scope fields. How retirement relates to the `finalize` event (OQ-29) is specified in spec `37am1y`. |
| `18hh1u` spec and research synthesis | draft | Refinement reviews are typed (4.1a). Its new fields are not added to the registry now (4.2c). Its review records already exist on disk (18 at round 5, 24 at round 11 and at round 18) with `DECISIONS.md` D177 `[.<ace>][.<model>].review.md` filenames, and the migration and `artifact_meta` parse their clustered `(date, set, nn, id6)` prefix and convert them under 4.1a, whatever the status of `18hh1u` is. |
| `yfz5u9` multi-participant synthesis | draft | `DECISIONS.md` D177 fixes the attributed filename facet order `[.<ace>][.<model>].<type>.md` across all record types (matching research's existing `[.<model>].<kind>.md`), so filename mirror parsing extracts `(date, set, nn, id6)` before optional D177 attribution facets (4.6). Whichever spec is implemented second must make the research YAML keys of `yfz5u9` agree with the two-key front matter and C10. Its own `events.jsonl` is a RUN log (N4), not artifact metadata. The two are different by design and must stay different. |
| `1tx9t8` synthesis independent candidate | draft | Candidate 02 for `specflow`, already tracked on disk with a D177 `.codex.gpt-6-astra-medium.spec.md` filename (alongside 6 D177 `specflow` staged prompts). Proposed `aw synth` syntax and candidate outputs follow the two-key front matter (or staged-prompt HTML-comment mirror, OQ-25) and C10/D177 naming rules; adds no new registry fields at draft. |
| `89xjll` requirement IDs | implemented | No conflict. It exempts the C, P and F ids of this spec. |
| `tg80ht` spec-to-plan bridge | open (backlog) | Connects approved specs to runner dispatch and to IPD Set authoring. It automates the graduation of this spec into the implementing IPD Set and does not change the metadata schema. |

## Workflow history

- 2026-12-01 note (aw specs): wej4v0 E-01: 4.2 SHORT DESCRIPTION, 5.2 step 4, 4.9.6 node S4 and AC-36: keep a valid tool-written inline short description verbatim and skip the model for it; refuse an invalid one; --describe-limit 0 reuses the journal with no model call
- 2026-12-01 note (aw specs): 0p4b6x E-01: 5.2 step 1 and step 7, 4.9.6 node P and AC-27: --include-paths accepts explicitly named records-root files outside meta/; step-1 UNCOMMITTED exempts only named entries
- 2026-11-23 note (aw specs): jq82as E-01: add check_staged_log_append(id6) -> list[str] to 4.3 function list
- 2026-11-18 note (aw specs): cdglt1 E-03: add read_text(text, *, record_type=None) -> State to 4.3 function list
- 2026-11-17 note (aw specs): 6oi2nu: phase-B extra-root path form and derived id6 (D-1, D-3)
- 2026-11-17 note (aw specs): Amended 4.2 path-root sentence (plan 9qhtrc OQ-03): out_of_scope_paths and widened_paths (plus 37am1y changed_paths/from_path) are repository-relative while path stays records-root-relative; spec stays approved.
- 2026-11-07 note (aw specs): amended at maintainer direction 2026-11-07: new C12 [Must] (the migration migrates ANY repository from ANY prior format this toolkit has written, and the Set builds that tool), new 5.2a (generic rules; layout stage chained; records root via project_context; id-less records minted; no-sidecar is normal; tool ships before cutover), new AC-42 (anonymized real-shape corpus, shapes a-e, plus this repo), section 7 step 3a, and an honest limit. Trigger: phase-A cache returned 0 of 201 records on a copy of a .agents-layout repo. All 10 pending metastore plans demoted to to-review for re-review against this amendment.
- 2026-11-07 approved (aw set): Inherits the release-gate handoff of backlog ms06pi from superseded spec 2vev8j (4sd62s OQ-4; plan 7ehv8l). Status unchanged.

- 2026-11-05 note (aw specs): Amended 2026-11-02 on maintainer decision (plan cxxmyv OQ-01, via /askme): event key overrides (list of setter override flags) added to 4.2; aw specs set --date refused once metadata_schema is 2. Spec stays approved; the change is an additive event key decided by the maintainer.
- 2026-11-02 note (aw specs): Editorial fix after approval: removed a fragment ('the run') left in section 7 step 1 by the 2026-11-01 split; no requirement changed.
- 2026-11-02 approved (aw set, --by-human): Approved core store and migration after scope freeze and split

- 2026-11-01 note (aw specs): Seam check after the split (stop rule: only LOW findings means done): 2 HIGH (dangling evidence-changed-after-finalize requirement; finalize-event wording for scope_result) and 6 MEDIUM fixed; interim finalize scope fields made complete (scope_result, out_of_scope_paths, widened_paths in the executed append) with table scope_exceptions and AC-39(4); reserved ops refused until 37am1y registers their schemas; money rule removed from loader validation. All three specs pass aw specs check; 10 mermaid blocks render; 4.5a tables match diagrams.
- 2026-11-01 note (aw specs): Scope frozen and split by maintainer ruling 2026-10-31/11-01: execution record (finalize and turn event payloads, AW-ITEM per-item attribution, money amounts, tables changed_paths/plan_items/turns/turn_items, AC-35, AC-37, OQ-18/20/23/29, diagram 3) moved verbatim to spec 37am1y; run index (4.5b, nine run tables, AC-25, AC-38, OQ-21, diagram 4 run part, 4.9.8) moved verbatim to spec bfuzs6. This spec reserves the finalize and turn op names; until 37am1y ships, finalize writes scope_result and out_of_scope_paths as event-owned fields. Neither new spec gates 2.0.0.
- 2026-11-01 note (aw specs): /spec-review round 18 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-931..SR-941 FIXED on maintainer decisions OQ-26 correction (logged Order; wvlk84 -> awphysical-17), OQ-27 (rewrite citations everywhere; history imported exact), OQ-28 (checkpoint at old path then rename event), OQ-29 (finalize event for every finalized plan; only rollup retirement omits it), OQ-30 (terminal-log appends), OQ-31 (tool-less, sanitized description generation), OQ-32 (D177 ace/model logged fields); AC-40, AC-41 added; 32 tables cross-checked, 12 mermaid blocks render; no Readiness written
- 2026-10-31 note (aw specs): APPROVE WITH REVISIONS APPLIED; /spec-review round 17 (antigravity/unknown): SR-922..SR-930 FIXED on maintainer decisions OQ-25 (staged prompts keep upload-ready purity via single leading aw-managed-prompt HTML comment, no YAML front matter) and OQ-26 (rename all 34 legacy YYYYMMDD-HHMM-NN records to clustered form at cutover, testing _LEGACY_TIMESTAMP_RE before parse_clustered, preserving existing Set/NN on 6 already-id'd terminal records, and rewriting inbound citations via artifact_refs); turn events stay on adoptable lanes under try_adopt_fix_it_lane/answer_resume and flush on non-merging audit runs; turn_index as 1-based dispatch ordinal with Prompt-1 copy dedup and Diagram 3 turn_role alignment; post-cutover executed_transition_gate and terminal append rules; retire_orchestrator ->executed without finalize (77tr3o); 4.5c Subject-Type exception removed; D177 attributed filenames, read_at git-root/invalid-blob handling, and resolved project.json path; AC-7 C10 and 3c diff range aligned; 33 tables cross-checked, 12 mermaid blocks render; no Readiness written
- 2026-10-27 note (aw specs): /spec-review round 16 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): internal-consistency pass at maintainer request; APPROVE WITH REVISIONS APPLIED; SR-911..SR-921 FIXED on maintainer decisions OQ-22 (model-generated short descriptions via reusable description journal), OQ-23 (turn events in the lane, main for unmerged attempts, idempotent crash import), OQ-24 (append key); finalize diff from begin base to finalize tip; event-owned field rule unified; run tables re-derived from measured runs data with excluded classes; turn_index and log_suffix-derived turn_role; archive path verb and path-drift; legacy scope exceptions; stale prose in 0, C7, C8, N2, N4, 3c, 4.4, 4.8, 5.2, 5.4, 6, 7, 9 and ACs aligned; AC-39 added; 32 tables cross-checked, 12 mermaid blocks render; no Readiness written
- 2026-10-26 note (aw specs): /spec-review round 15 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-905..SR-910 FIXED on maintainer decisions OQ-17..OQ-21 via /askme: short_description tracked field and artifacts column; path history (new path only, actor and time on the event); tracked finalize event with changed paths, scope result and per-V-item verification; tracked per-turn tokens/time/cost with exact amounts and ISO 4217 currency, cache-only per-step rows, self-reported per-item split via AW-ITEM; full structured run index with no text bodies; 4.9.1 rewritten as five diagrams with full notes, 31 tables cross-checked, 12 mermaid blocks render; AC-34..AC-38 added; no Readiness written
- 2026-10-26 note (aw specs): /spec-review round 14 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-901 (approval attestation owned by the approved transition; same-append unset of approval/readiness), SR-902 (new repository stamped at install), SR-903 (lossless import exempt from the output-safety length refusal; 34 lines measured), SR-904 (k3yx72 compatibility row) all FIXED; no maintainer question needed; re-review keeps reviewed status; no Readiness written
- 2026-10-26 note (aw specs): APPROVE WITH REVISIONS APPLIED; /spec-review rounds 12 and 13 (Codex/unknown): SR-818 through SR-831 fixed; maintainer resolved OQ-15 and OQ-16 via /askme, preserving explicit graduation Set declarations alongside individual origin links and separating filename dates from creation information. Re-review keeps reviewed status; no human approval recorded.
- 2026-10-26 note (aw specs): /spec-review round 11 (antigravity/gemini-3.8-flash): APPROVE WITH REVISIONS APPLIED; SR-816..SR-817 FIXED (census and Section 9 compatibility alignment)
- 2026-10-26 note (aw specs): /spec-review round 10 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; internal-consistency pass; SR-807..SR-815 FIXED (maintainer decisions: legacy events after the checkpoint, migrated events timed at migration with observed_day and last_history_day and no day-only values outside filenames going forward, research_kind/prompt_kind); AC-32, OQ-14 added; all 10 mermaid blocks render; no Readiness written
- 2026-10-26 note (aw specs): /spec-review round 9 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-801..SR-806 FIXED (maintainer decisions via question tool: walkthroughs id-only no status, new op rename, sidecar orphan id6s to gitignored export, sidecar duplicates kept tagged source); AC-30, AC-31, OQ-13 added; no Readiness written
- 2026-10-25 note (aw specs): maintainer follow-up via /askme: --force no longer overrides the linked-worktree refusal, new --force-worktree does (5.2 step 1, 3c, AC-22); aw install --migrate says yes without a terminal and -y/--yes never starts a migration (5.1, OQ-3); 3c limit for --force past a live integration lock; new AC-27 (preflight overrides), AC-28 (install prompt, --migrate, -y), AC-29 (record types without logs); diagram 4.9.6 redrawn for the new preflight order; every ER entity carries a short description; all 10 mermaid blocks render with mermaid-cli 12.0.0 and ER columns were checked against 4.5a/4.5b; no reason was given
- 2026-10-25 note (aw specs): OQ-1, OQ-2, OQ-3 resolved by the maintainer via /askme: OQ-1 plan step 1 decides the registry from the AC-20 census; OQ-2 walkthroughs only get id6, front matter and a log (comms and .data files unchanged and excluded from aw check meta; 4.1, 4.6 and 5.2 step 3 updated); OQ-3 aw install asks before running a pending migration, reports only without a terminal, and -y does not count as yes (5.1 updated); no reason was given
- 2026-10-25 note (aw specs): OQ-12 resolved by the maintainer via /askme: `--force` overrides all three 5.2 step 1 preflight conditions; step 1 and diagram 4.9.6 updated to state this and the consequence of each override; no reason was given
- 2026-10-25 note (aw specs): proofread pass 3 (opencode/its_direct/pt3-claude-opus-5.5-1m-us) at maintainer request, against the pre-proofread text and the technical-artifact writing requirements: AC-1 fragment repaired (body-prose exclusion "never silently" restored); round-2 commit-count reference made explicit; P5 closure states (backlog done, plan executed); 3c inventory limit covers sections 1 and 6; K4 example sentence de-duplicated; 5.2 step 4a quotes both the 2026-09-25 and the current AGENTS.md wording of the executed-plan rule; "lifecycle record" replaced by the section 0 terms (artifact; non-review record in step 3 and diagram 4.9.6); no requirement, decision, identifier or measured value changed
- 2026-10-25 note (aw specs): proofread pass 2 (opencode/its_direct/pt3-claude-opus-5.5-1m-us) at maintainer request: full section-by-section comparison against the pre-proofread text (commit ad4e1cd98) and against the technical-artifact writing requirements; restored lost qualifiers (deterministic repair, crash case, isolated worktree, key/value parsers, round-1 bracket rule, cold-lane cost); reverted meaning drift (commit-count column, AC-13 cold OS cache, AC-17/AC-20 wording, P4, 5.2 --force scope, all writes lock, release_id6, hooks pure-append, yfz5u9 row, phase A additive); labelled 4.1a lists R1-R4 and K1-K6; one term per concept (artifact, blob sha, interface, mirror, review_kind); new section 0 terms; new OQ-12 (--force scope, non-blocking); diagram columns plan_role/branch/loaded_at added
- 2026-10-25 note (aw specs): proofread (opencode/its_direct/pt3-claude-opus-5.5-1m-us) at maintainer request, to ASD-STE100 Part 1 writing rules (no Part 2 dictionary): body rewritten for short active sentences and one term per concept; new section 0 defines terms (replay replaces fold); measurement labels tabulated in section 1; OQ-10/OQ-11 record the round-8 maintainer decisions; review_kind used for the review event key per 4.5c; owners added to open OQ-1..OQ-3; no requirement, decision, identifier or measured value changed; front matter and history untouched
- 2026-10-25 note (aw specs): /spec-review round 8 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-701..SR-709 FIXED (maintainer decisions D-20 index runs read-only, D-21 Kind->plan_role); new 4.5a cache schema, 4.5b run index, 4.5c naming rule; 4.3 ordered write and two-check staleness; AC-23..AC-26; diagrams redrawn; no Readiness written
- 2026-10-25 note (aw specs): diagrams: added informative section 4.9 (SQLite entity diagram; read, write, read_at, same-artifact merge, cutover migration and build-order flows) at maintainer request; no requirement changed; all 7 mermaid blocks render with mermaid-cli
- 2026-10-25 note (aw specs): /spec-review round 7 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-601 (refinement-only reviews must not satisfy ->reviewed; named the consumer and AC), SR-602 (counts) FIXED; no maintainer question needed; no Readiness written
- 2026-10-25 reviewed (aw set): /spec-review round 7: APPROVE WITH REVISIONS APPLIED; SR-601, SR-602 FIXED

- 2026-10-25 note (aw specs): /spec-review round 6 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-501..SR-504 all FIXED (SR-501 per-worktree cache placement measured, SR-502 nonexistent cleanup_lane_worktree, SR-503 full-match ID6_RE); no maintainer question needed; no Readiness written
- 2026-10-25 note (aw specs): /spec-review round 5 (antigravity/gemini-3.8-flash): APPROVE WITH REVISIONS APPLIED; SR-401..SR-407 all FIXED (SR-401 show-toplevel worktree keying, SR-402 read_at dual resolution, SR-403 worktree cache pruning, SR-404 review front matter ref key, SR-405 aw index aliases); no maintainer question needed; no Readiness written
- 2026-10-25 note (aw specs): /spec-review round 4 (antigravity/gemini-3.8-flash): APPROVE WITH REVISIONS APPLIED; SR-301..SR-308 all FIXED (SR-301 multi-review attribution via date/stem review_ref, SR-302 AC-14 alignment, SR-303 review banner template); no maintainer question needed; no Readiness written
- 2026-10-25 note (aw specs): /spec-review round 3 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-201..SR-208 all FIXED (SR-201 attended cutover in the sidecar-holding checkout, SR-202 per-file review verdict and round attribution); no maintainer question needed; no Readiness written
- 2026-10-25 note (aw specs): /spec-review round 2 (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-101..SR-114 all FIXED (SR-101 SQLite sole read path, SR-102 supersede 2vev8j, SR-103 facade-first, SR-104 typed review kinds, by maintainer decision 2026-10-24); no Readiness written
- 2026-09-26 same-status (aw set): Maintainer 2026-09-25: implementing this spec blocks the 2.0.0 release

- 2026-09-25 note (aw specs): /spec-review (opencode/its_direct/pt3-claude-opus-5.5-1m-us): APPROVE WITH REVISIONS APPLIED; SR-001..SR-013 FIXED; SR-001 (reviews logged in subject's log, new 4.1a) and SR-002 (terminal artifacts migrated as a named exception, 5.2 step 4a) decided by the maintainer; no Readiness written
- 2026-09-25 reviewed (aw set): /spec-review: APPROVE WITH REVISIONS APPLIED; SR-001..SR-013 all FIXED (SR-001, SR-002 by maintainer decision)

- 2026-09-25 to-review (aw specs): Authored from maintainer design discussion 2026-09-25
- 2026-09-25 created (aw specs): Move all aw artifact metadata and history into tracked per-artifact JSONL event logs at .aw/records/meta/<id6>.jsonl; compact front matter (id, status); gitignored SQLite index replaces INDEX.* and STATUS.md; hard cutover via aw migrate metadata
