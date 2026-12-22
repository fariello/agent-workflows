# .aw/records/releases/

Release records: thin ship-gate anchors. A release record (`<...>.release.md`) names a planned
release (its `version` or the `next` sentinel), its `status` (`planned`, `blocked`, or `shipped`),
and its `short_description`. Other items declare they gate a release by setting `blocks_release`
through their owner commands (`--blocks-release <release-id6|next>` on `aw backlog new`,
`aw backlog set`, `aw ipd set`, or `aw specs set`; see `AGENTS.md`). This is a COMMITTED ship gate,
distinct from roadmaps (possibilities).

**Before creating or editing a release record, read this README.** Create, update, and transition
release records with `aw releases new`, `aw set`, and `aw describe` rather than hand-naming files or
hand-editing `.aw/records/meta/<id6>.jsonl` or YAML front matter.

Named by the uniform artifact-naming grammar with the release facet:
`YYYYMMDD-<setid>-NN-<id6>-<slug>.release.md` (a standalone release uses its `id6` as the setid,
`NN=01`).

All `aw`-owned metadata and event history live in `.aw/records/meta/<id6>.jsonl`, while the
`.release.md` file carries a compact two-key YAML front-matter mirror (`id` and `status`) and the
`<!-- aw-managed: ... -->` banner (no bullet metadata block and no `## Workflow history` section).
Inspect metadata and history with `aw show <id6>` and `aw show <id6> --history`, and update the
one-line description with `aw describe <id6> --summary "<text>" --apply`. Never hand-edit
`.aw/records/meta/<id6>.jsonl` or the front-matter mirror; use the `aw` verbs.

## The `aw releases` owner verb

Read and create release records with the `releases` owner verb (alias `release`):

```sh
aw releases                     # list every release record (bare = list)
aw releases list                # the same, explicitly
aw releases show                # the planned release + everything gating it (defaults to 'next')
aw releases show 60zop-sep21         # a specific release, by id6, version, or filename
aw releases new --version 2.1.0 --summary "why this release exists"          # preview only
aw releases new --version 2.1.0 --summary "why this release exists" --apply  # write it
```

`aw releases show` lists the LIVE items declaring `blocks_release` against that release. That
blocker set is the SAME one `aw attention` reports (both read it through one shared function over
the metadata store), so the two views cannot disagree.

`new` is preview-by-default: without `--apply` it writes nothing and prints the exact record it
would create. All three subcommands support `--json` (full structured JSON) and `--agent`
(`aw.agent/v1` JSONL); they exit 0 when clean and 2 on a usage error such as an unresolvable
selector.

To VALIDATE release records, use `aw check releases` (and `aw check meta` to verify log-to-mirror
alignment; repair deterministic drift with `aw meta repair <id6>`). There is deliberately no
`releases check` subcommand: a second validation entry point could drift from the canonical one.

## Release succession and the `next` sentinel

Exactly one release record should have status `planned` at a time (inspect with `aw releases list`
or `aw show <id6>`). The `next` sentinel resolves only in that state. When two or more records are
`planned`, `next` is ambiguous; when zero are `planned`, `next` is unresolvable and every
sentinel-gated record risks dangling.

Therefore, shipping a release requires two coordinated actions in the same change: mark the outgoing
record `shipped` via `aw set shipped <id6>` and create its successor record with
`aw releases new --version <X.Y.Z> --summary ... --apply`. The tooling enforces this sequence:
`aw set shipped` refuses if it would leave zero planned releases unless an explicit attested
override (`--allow-unresolvable-release-sentinel "<why>"`) is passed.
