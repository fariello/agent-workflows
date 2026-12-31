# Agent Quickstart (`.aw/`)

This guide tells agents how to read and update tracked records under `.aw/records/`. The `aw-managed` HTML comment banner at the top of each managed record points here.

## Where metadata lives

Every tracked artifact (Implementation Plan Document or IPD, specification, backlog item, research document, release record, or staged prompt) and every walkthrough has a stable six-character identifier (`id6`) and a tracked, append-only JSON Lines (JSONL) event log at `.aw/records/meta/<id6>.jsonl`.

- **Single authority:** `.aw/records/meta/<id6>.jsonl` is the only source of truth for `aw`-owned metadata and event history.
- **Compact in-file mirror:** Each Markdown file keeps only a minimal mirror so people can identify the file and its status in raw views and diffs:
  - Standard artifacts (plans, specs, backlog items, releases, status-bearing research) start with two-key YAML front matter (`id` and `status`) followed by the `<!-- aw-managed: ... -->` banner.
  - Walkthroughs, roadmaps, and status-less research records start with one-key YAML front matter (`id` only) followed by the `<!-- aw-managed: ... -->` banner.
  - Staged prompts under `.aw/records/prompts/` have no `---` YAML front matter; line 1 is a single leading HTML comment (`<!-- aw-managed-prompt: id: <id6> | status: <status> . Pipeline metadata only; not part of the prompt. Metadata: .aw/records/meta/<id6>.jsonl -->`).
  - Review records under `.aw/records/reviews/` have no log of their own; their front matter carries `subject`, `subject_type`, and optional `ref`, and each review round is recorded as a `review` event in the subject's log.
- **No workflow history section:** Managed records do not carry a `## Workflow history` section. Read history with `aw show <id6> --history`.
- **Disposable cache:** `aw` serves metadata queries from the gitignored SQLite database `.aw/state/index.db`, built solely from `.aw/records/meta/*.jsonl`. Deleting `.aw/state/index.db` loses no data; `aw` rebuilds it automatically on the next read.

```mermaid
flowchart LR
    CMD["aw command"] --> LOG[".aw/records/meta/<id6>.jsonl (authority)"]
    LOG --> MIRROR["Markdown mirror and disposition directory"]
    LOG --> CACHE[".aw/state/index.db (disposable SQLite cache)"]
    CACHE --> READ["aw show / aw find / aw attention / aw check meta"]
```

## Hard rules

1. **Never hand-edit `.aw/records/meta/<id6>.jsonl`.** Append events only through `aw` commands.
2. **Never hand-edit in-file mirrors or banners.** Do not edit the `id`, `status`, `subject`, `subject_type`, or `ref` lines in front matter, the `<!-- aw-managed: ... -->` banner, or the `<!-- aw-managed-prompt: ... -->` comment.
3. **Never hand-name or hand-move managed records.** Do not rename files or move them across disposition directories (`pending/`, `executed/`, `done/`, `superseded/`, `not-executed/`) with `mv` or `git mv`. Use the owner command so the log, mirror, filename, and directory stay aligned.
4. **Never fabricate protected attestations.** Only `aw meta log-review` writes `readiness` and `review_depth`, only `aw ipd set approved <id6> --by-human` or `aw specs set <path> --status approved --by-human` writes `approval`, only `aw ipd coverage <id6>` writes `coverage`, and only `aw ipd finalize` writes `scope_result` and the `executed` transition.
5. **Commit through `aw commit`.** Always commit path-scoped changes with `aw commit <plan-id6> -- <paths>` (or `aw commit --no-plan -m "<message>" -- <paths>`). Never use `git add -A` or `git commit -a`.
6. **Mirror private scratch copies into tracked records.** If you keep plans (IPDs) or walkthroughs in a private, hidden, or tool-internal brain, memory, or scratch directory, you must also keep an exact, conventions-compliant copy under `.aw/records/plans/` (moved through the lifecycle) and `.aw/records/walkthroughs/`. The tracked copy is the source of truth and the private copy is disposable.

## Naming grammar and Set ID limits

Authoring verbs name tracked artifacts with the uniform grammar `YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md`:

- Plans (IPDs) cluster by Set with the `.ipd.md` type facet (`YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.ipd.md`).
- Narrative walkthroughs live under `.aw/records/walkthroughs/` with `...-walkthrough.md` filenames.
- Keep every Set ID short: `<= 14` characters is preferred, `> 14` characters warns (`check.setid-length-warn`), and `> 24` characters is refused (`check.setid-length-error`) by authoring verbs and `aw check`. Artifacts predating the repository's stamped cutover are grandfathered per artifact, so an existing long Set ID keeps working while a new artifact may not adopt one.

## Inspecting metadata and verifying drift

| Task | Command |
|---|---|
| Read current replayed metadata for one record | `aw show <id6> --format json` (add `--history` to include events; cannot combine with `--agent`) |
| Read sequence-ordered event history | `aw show <id6> --history` (add `--json`, `--format json`, or `--agent` for machine output) |
| Read full record content | `aw show <id6>` |
| Query records by type, Set, or status | `aw find [plans|specs|backlog|research|prompts|walkthroughs|releases]` |
| View cross-tree work needing attention | `aw attention` (add `--format json`, `--agent`, `--attended`, or `--no-attended`) |
| View the plans board | `aw ipd board` |
| Check mirrors, filenames, directories, and review rounds against logs | `aw check meta` |
| Preview or repair deterministic mirror drift | `aw meta repair <id6>` (dry-run; add `--apply` to write) |
| Force a cache rebuild | `aw index rebuild` (`aw index plans` is an alias with no `--check` flag and no generated `INDEX` files) |

## Which command writes which field

Most creation verbs preview by default; pass `--apply` to write files and initialize `.aw/records/meta/<id6>.jsonl` (`aw walkthrough new` writes immediately with no preview flag).

| Record or field | Owner command | Notes |
|---|---|---|
| Create a plan (IPD): `plan_role`, `set`, `order`, `priority`, `work_kind`, `scope_paths`, `attended`, `from_backlog`, `blocks_release`, `short_description` | `aw ipd scaffold --kind <child|orchestrator> --title "..." --set <set-id> --order <n> --priority <low|medium|high> --work-kind <kind> [--scope-paths <paths>] [--attended required] --apply` | Use `--from-backlog <id6>` to inherit `priority`, `work_kind`, and `blocks_release`; use `--attended required` strictly for live keyboard/terminal/desktop execution. |
| Plan status, `scope_paths`, `attended`, `from_spec`, `from_backlog`, `blocks_release`, `priority`, `work_kind`, notes | `aw ipd set <status> <id6>` (or `aw ipd set --attended <required|-> <id6>`) | Human approval requires `aw ipd set approved <id6> --by-human --message "<why>"`; use `--attended required` to mark a plan human-gated and `--attended -` to clear it. |
| Plan scope (`scope_paths`) | `aw ipd scope set|add|remove <id6> <path...>` | Declares repo-relative paths/pathspecs in the metadata log (required before `to-review` / `approved`). |
| Plan dependencies (`item_dependencies`) | `aw ipd dependencies set <id6> ...` | Replaces hand-edited dependency bullets. |
| Structured open questions (`aw.question/v2`, per `/aw-askme`) | `aw oq add <id6> --from-json <FILE|->`, `aw oq revise`, `aw oq list`, `aw oq show`, `aw oq resolve`, `aw oq defer`, `aw oq check` | Stores human-decision open questions in `.aw/records/meta/<id6>.jsonl`; leave `## Open questions` as `None.` when none remain (never legacy Markdown `### OQ-*` blocks). |
| Plan E/V ids and `highest_e_allocated` | `aw ipd sync <plan> --apply` | Assigns `E-NN`/`V-NN` ids and updates the allocation watermark. |
| Orchestrator coverage (`coverage`, `coverage_fingerprint`, `coverage_checked`) | `aw ipd coverage <id6>` | Only this command writes coverage attestations. |
| Terminal plan execution (`status: executed`, `scope_result`) | `aw ipd finalize <plan> --actor <actor> --message "<summary>" --apply` | Under `aw oc run` or `aw agy run`, the runner owns `begin` and `finalize`. |
| Review round, verdict, `readiness`, `review_depth` | `aw meta log-review <subject-id6> --round <n> --kind <gate|refinement> --verdict "<verdict>"` | Pass `--readiness` and `--review-depth` on `gate` rounds for plans. |
| Create or update a spec: `status`, `approval`, `gate_kind`, `gate_ref`, notes | `aw specs new`, `aw specs set <path> --status <status>`, `aw specs note` | Deferred specs require `--gate-kind` and `--gate-ref`; approval requires `--by-human`. |
| Create or update a backlog item: `priority`, `work_kind`, `blocks_release`, `gate_kind`, `gate_ref`, `release_exempt_kind`, `release_exempt_ref` | `aw backlog new`, `aw backlog set <status> <id6>` | Both `--priority` and `--work-kind` are required at creation. |
| Create, compare, find, regroup, rename, promote, or score research: `research_kind`, `model`, `status`, `outcome`, `consumed_by` | `aw research new`, `aw research new-comparison`, `aw research find`, `aw research set-assign`, `aw research mv`, `aw research promote`, `aw research set-outcome` | Use `aw adopt .aw/inbox/<file>` to adopt raw external drops after human confirmation; use `aw archive` to deep-shelve research. |
| Create or transition a staged prompt: `prompt_kind`, `status` | `aw prompts new`, `aw prompts set <status> <id6>` | `prompt_kind` is `run-once`, `research`, or `session-handoff`. |
| Create a walkthrough or release record | `aw walkthrough new`, `aw releases new` | Inspect releases with `aw releases list`, `aw releases show next`, and `aw releases readiness`. |
| Generic status transition | `aw set <type> <status> <selector>` | Delegates to the type's lifecycle rules. |
| One-line description (`short_description`) | `aw describe <id6> --summary "<text>" --apply` | Shown by `aw find` and `aw attention --details`. |
| Regroup, rename, or archive records (`set`, `order`, `slug`) | `aw group`, `aw rename`, `aw archive` (`aw group plans`, `aw rename plans`, `aw archive plans`) | Dry-run by default; pass `--apply` to execute. `aw archive plans` weekly-shards terminal plans. |

## Field naming rule

Logs, cache columns, and JSON output never use a bare `kind` field. Every kind or role name states what it classifies:

- `plan_role`: `child` or `orchestrator` (replaces the legacy plan `Kind` bullet)
- `research_kind`: research document variant such as `survey`, `findings`, or `research-report`
- `prompt_kind`: `run-once`, `research`, or `session-handoff`
- `work_kind`: `bug`, `feature`, `chore`, `security`, or `followup`
- `gate_kind`: blocking gate category (`artifact`, `decision`, `todo`, `issue`, `date`, `external`)
- `review_kind`: `gate` or `refinement`
- `release_exempt_kind`: release-gate exemption category

## Further reading

- `.aw/QUICKSTART.md`: human overview of the `.aw/` directory and daily workflow.
- `AGENTS.md`: repository-wide agent execution contract and rules.
- `.aw/system/workflows/index.md`: installed workflow catalog.
- `docs/artifact-lifecycles.md`: full lifecycle diagrams and status tables for every record type.
