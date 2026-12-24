# .aw/records/research/

Durable research, technology surveys, and structured analysis that an agent relied on to support a
design or architecture decision, kept for provenance and cold-start handoff (GUIDING_PRINCIPLES P4).

**Before creating or editing a research artifact, read this README.** Use `aw research` (`new`,
`new-comparison`, `mv`, `set-assign`, `promote`), `aw adopt`, and `aw archive` rather than
hand-naming files or hand-editing `.aw/records/meta/<id6>.jsonl` or YAML front matter. When a
research document cites repository code or documentation, use durable anchors (`path::Symbol`,
`path#Heading`, or `path` "text"; line numbers are hints only) and verify citations with
`aw check citations`.

## Naming and identity

Research artifacts follow the grammar (spec
`.aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md`):

```
YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<ace>][.<model>].<kind>.md
```

- `YYYYMMDD`: the SET's canonical date (shared by every member of a set); each file also records
  its own `created` date in frontmatter.
- `<set-id>`: a short kebab cohort key that clusters a set in a name-sorted tree. A singleton is a
  set of one. ITS LENGTH IS BOUNDED (catalog invariant I-17, spec `53kus-woy60` N8): 14 characters or
  fewer is strongly preferred, over 14 is a WARNING, and over 24 is REFUSED, so `aw research new`
  and `aw group research` reject an over-length `--set` and `aw check` reports
  `check.setid-length-warn` / `check.setid-length-error`. Grandfathering is PER ARTIFACT against the
  `cutovers.setid_length` boundary stamped into `.aw/config/project.json` on install or update, so an
  older artifact keeps its long setid while a NEW one is judged. The intended consequence is that a
  new artifact may NOT join an existing long-setid topic after the cutover; regroup the topic under a
  shorter setid instead.
- `<NN>`: two-digit read/execute order within the set (`00` is the originating prompt).
- `<id6>`: the stable 6-character base36-lowercase citation handle. It NEVER changes, even when the
  file is renamed, re-slugged, regrouped, or moved to a shard. Cite research by its `<id6>`
  (word-boundary greppable as `\b<id6>\b`), resolved via the metadata cache.
- `<slug>`: a short descriptive kebab.
- `[.<ace>]`: an OPTIONAL Agent Coding Environment (ACE) authorship facet from Decision D177
  (specification `37jip-mej96` `R-90` to `R-94`), restricted to the closed tuple
  `ACES = ("opencode", "agy", "codex", "claude")` (`agent_workflows/artifact_naming.py::ACES`).
  An `<ace>` facet MUST be paired with `<model>`, because a single middle facet parses as `<model>`.
  Set it with `aw research new --ace <ace> --model <token>` or update/clear it with
  `aw research mv <id6> --ace <ace|->` (`aw research set-assign` preserves existing `.ace.` facets).
  `aw research add-model` refuses any token or `--normalize-from` spelling in `ACES`.
- `[.<model>]`: an OPTIONAL model authorship facet (also recorded in metadata); drawn from an open, data-driven vocabulary (packaged defaults + `.aw/config/research-models.toml`). An unrecognized model is recorded with an advisory warning; bless one via `aw research add-model <token>`.
- `<kind>`: MANDATORY, drawn from the enumerated vocabulary.

## Metadata Store fields and relations (`aw synth`)

Research records carry standard metadata fields in `.aw/records/meta/<id6>.jsonl` (specification `45xew-rij49`, amended by `37jip-mej96` `R-130`). `aw synth` writes these additional registered fields and lineage relations through owner verbs:

| Field or relation | Type / allowed values | Meaning |
| --- | --- | --- |
| `run_kind` | `spec`, `research` | Synthesis workflow kind that produced the record. |
| `run_role` | `brief`, `candidate`, `imported-candidate`, `alternative-synthesis`, `assessment`, `reconciliation`, `final` | Role of this research record inside a synthesis run. |
| `participant` | string | Roster label of the participant that authored or reviewed the record. |
| `revision` | non-negative integer | Monotonic revision counter for in-place revisions (never a boolean). |
| `identity_class` | `confirmed`, `echoed`, `unobservable`, `mismatch`, `unknown` | Host model-identity observation grade recorded by the dispatch runner. |
| `isolation` | `enforced`, `instruction-only` | Honest isolation grade of the Agent Coding Environment (ACE) dispatch. |
| `assurance` | `quick`, `thorough` | Synthesis assurance mode active when the record was produced. |
| `assessment_subject` | lineage relation (`<id6>`) | Links a research `assessment` record to the spec or research record it reviewed. |
| `reused_from` | lineage relation (`<id6>@r<k>`) | Links a copied candidate to an earlier run's revision (preserves `<id6>@r<k>` in `parent_raw` and resolves `<id6>` in `parent_id6`). |
| `supersedes` | lineage relation (`<id6>`) | Links a regenerated research candidate to the rejected candidate it replaces. |

Do NOT hand-name or hand-maintain research files or the index. Use the `aw research` and
`aw archive` verbs (see `aw research --help`); the tool owns naming, the frontmatter, and the
metadata cache.

## States and layout

Research documents carry two distinct axes: per-document shelf status and set-level pipeline position. A research prompt carries no hot status; its pipeline position is derived.

### Shelf status

`status:` frontmatter, tool-owned for answer documents, is one of:

| State | Meaning | On disk |
|-------|---------|---------|
| `todo` (legacy `intake`) | landed, not yet triaged | hot root |
| `active` | informing in-flight work | hot root |
| `reference` | cold but it mattered (durable provenance) | `reference/YYYYMM/` monthly shard |
| `archive` | cold and just-in-case (dead-end, rejected) | `archive/YYYYMM/` monthly shard |

### Pipeline position

A derived, set-level position computed from set members, body presence, and status (`37jip-mej96` `R-97`):

| Position | Meaning |
|----------|---------|
| `unrun` | prompt exists, no landed response bodies |
| `partial` | one or more landed non-prompt bodies exist, and either no `reconciliation-report` / `findings` member is at `reference` or at least one landed member still has a hot status (`todo`, `active`, or legacy `intake`) |
| `synthesized` | at least one landed `reconciliation-report` or `findings` member is at normalized status `reference`, AND no landed member has a hot status (`todo`, `active`, or legacy `intake`) |

When a Set already has a finalized `reference` synthesis and a new `aw synth` run opens live `active` records under the same setid, the Set returns to `partial` until the new run finalizes to `reference`. Stale-state checking (`stale-state-to-promote` Trigger A) still flags `todo` (and legacy `intake`) members in Sets that hold a landed `reference` synthesis, while leaving live `active` members unflagged.

Hot states (`todo`/`active`) stay flat at this directory's root and cluster by name. Cold states
live in monthly `YYYYMM` shards. `aw research find` lists documents in every state, including
`reference` and `archive`, and `aw research pending` lists the prompts still waiting for an answer.

## The index

`aw index rebuild` rebuilds the local cache; `aw index <type>` is an alias, so `aw research index`
and `aw index research` do the same thing and print one notice saying so. The cache is the SQLite
database `.aw/state/index.db`, built only from the tracked research documents and their metadata. It
is gitignored and disposable: a command that finds it missing or out of date still answers from the
tracked files, and deleting it changes no command output. No command writes INDEX.json or
INDEX.md any more, and the checks that reported a missing or out of date INDEX file are gone.

History, in one sentence: the INDEX files were once committed, became gitignored local views after a
conflict in records/plans/INDEX.json aborted one lane's merge back on 2026-09-06, and were then
replaced by the cache.

`aw research index --check` runs the research content drift rules instead of rebuilding, and exits
nonzero on a finding, as `aw check research --all` would. The rules cover missing or invalid
frontmatter, repeated frontmatter keys (`research.frontmatter-key-repeated`), a name vs frontmatter
or metadata mismatch (covering both `model` and Decision D177 `ace` facets in both directions), a
dangling citation, a status-versus-tier mismatch (remediate with `aw research promote`),
and an orphaned companion directory. It is wireable into a pre-commit or CI gate. `aw research find
--id|--set|--topic|--status` answers queries from the cache without reading the corpus.

## Companion files

A research document may carry non-Markdown companion files (such as raw datasets, CSV tables, images, archives, or `aw synth` frozen run configuration, event-log copies, rendered prompts, findings, claims, and revision snapshots) in a sibling companion directory named `<doc-stem>.data/`, where `<doc-stem>` is the document filename without the `.md` extension.

The companion directory shares the document identity and sorts directly beside it. Running `aw research index --check` validates that every companion directory has an owning research document in the same directory and flags orphaned companion directories (`check.research-companion-orphaned`).

Mutation and lifecycle verbs automatically carry companion directories along with their owning documents:
- `aw research mv` and `aw research set-assign` rename the companion directory alongside the document and refuse to overwrite a colliding destination.
- `aw research promote` and `aw archive` move the companion directory alongside the document into the target shard.

## External artifacts

Externally-produced artifacts (for example an LLM's research output) are archived here verbatim;
their own punctuation and formatting are preserved, so the no-em-dash house rule that applies to
authored framework Markdown does not apply to a cited external artifact.

The canonical rationale for this convention lives in the spec named above; this README points to
it rather than restating it.
