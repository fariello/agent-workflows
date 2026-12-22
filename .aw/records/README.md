# .aw/records/

The durable, TRACKED records for this repository: the typed artifacts that carry decisions,
plans, and findings forward. These ARE committed, alongside the code they describe.

This is NOT run scratch. Run records, verification evidence, and session logs from a
workflow run go to `.aw/workflow-artifacts/<workflow>/<RUN_ID>/`, which is gitignored and
local to one machine; `records/reviews/` is NOT that place, and neither is any other tree
here. If you are looking for somewhere to put a run's working material, it is
`.aw/workflow-artifacts/`, and its own README explains why that tree stays untracked (D92:
run records carry absolute home paths and session detail, and git history is permanent).

## The typed trees

**Read a tree's `README.md` before creating or editing any artifact in that tree.** Each tree README defines the owning `aw` commands, naming grammar, status lifecycle, and metadata-log ownership so you do not hand-name files or hand-edit metadata logs. When a technical artifact (`plans`, `specs`, `backlog`, `research`, `reviews`, `walkthroughs`, `prompts`, or `roadmaps`) cites repository code or documentation, use durable anchors (`path::Symbol`, `path#Heading`, or `path` "text"; line numbers are hints only) and verify citations with `aw check citations`.

Each tree owns one artifact type, named by the uniform grammar
`YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md`, and each has its own README with the details:

- **`plans/`** holds Implementation Plan Documents (`.ipd.md`) through their lifecycle
  buckets (`pending/`, `executed/`, `superseded/`, `not-executed/`, `reusable/`). See `plans/README.md`.
- **`specs/`** holds specifications (`.spec.md`): the contracts plans are reviewed against. See `specs/README.md`.
- **`backlog/`** holds lightweight backlog items (`.backlog.md`) by status. See `backlog/README.md`.
- **`reviews/`** holds typed review findings (`.review.md`), so an unfixed High or Blocker
  finding is a fact tooling can read rather than prose in a transcript. See `reviews/README.md`.
- **`research/`** holds immortalized research and reference material. See `research/README.md`.
- **`walkthroughs/`** holds narrative `...-walkthrough.md` accounts of how something was done. See `walkthroughs/README.md`.
- **`releases/`** holds release records (`.release.md`) that `Blocks-Release` gates resolve to. See `releases/README.md`.
- **`roadmaps/`** holds longer-horizon direction documents. See `roadmaps/README.md`.
- **`prompts/`** holds prompt artifacts through a lifecycle (see `prompts/README.md`);
  **`prompt-library/`** holds the standalone reusable prompt library (see `prompt-library/README.md`).
- **`comms/`** holds inter-agent messages. See `comms/README.md`.

Use the `aw` verbs to create, update, and move these records (`aw ipd`, `aw specs`, `aw backlog`,
`aw research`, `aw prompts`, `aw releases`, `aw walkthrough`, `aw index rebuild`, `aw archive`); do
not hand-name artifacts or hand-edit metadata logs.

## Tracked metadata-log store (`.aw/records/meta/`)

`.aw/records/meta/` is the tracked, append-only metadata-log store (`.aw/records/meta/<id6>.jsonl`,
spec `45xew-rij49`), not a typed artifact tree. Every `aw`-owned metadata field and lifecycle event
lives in its artifact's JSONL log; never hand-edit files in `.aw/records/meta/`. Inspect state and
history with `aw show <id6>` and `aw show <id6> --history`, validate alignment with `aw check meta`,
repair deterministic mirror drift with `aw meta repair <id6>`, and rebuild the gitignored local
SQLite metadata cache (`.aw/state/index.db`) on demand with `aw index rebuild`.

## The exceptions, which are deliberate

A few paths under this tree are NOT committed, and every one of them is named in the
framework-owned `.aw/.gitignore` rather than left to convention. Verify any of them with
`git check-ignore -v <path>`:

- `records/*/untracked/` lanes (for example `comms/untracked/`, `prompts/untracked/`) are
  box-local quarantine: a human promotes a reviewed copy into a tracked bucket with `git mv`.
- `records/runs/` is the IPD driver's per-run durable state.

The local metadata cache `.aw/state/index.db` is gitignored and disposable (rebuild it on demand
with `aw index rebuild`).

Everything else here is meant to be committed. Read a tree's `README.md` before creating, editing,
or moving anything in that tree: the mistake this front door exists to prevent is hand-editing
metadata or treating a tracked typed tree as a place to dump run output.
