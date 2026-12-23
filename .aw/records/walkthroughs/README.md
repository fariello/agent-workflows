# .aw/records/walkthroughs/

Narrative execution walkthroughs documenting the implementation, verification, and testing results of executed plans.

**Before creating or editing a walkthrough, read this README.** Create new walkthroughs with `aw walkthrough new` (see "Creating a walkthrough" below) and update descriptions with `aw describe` rather than hand-naming files or hand-editing `.aw/records/meta/<id6>.jsonl` or YAML front matter. When a walkthrough cites repository code or documentation, use durable anchors (`path::Symbol`, `path#Heading`, or `path` "text"; line numbers are hints only) and verify citations with `aw check citations`.

Named with the uniform artifact grammar `YYYYMMDD-<setid>-NN-<id6>-<slug>.walkthrough.md` (the legacy `YYYYMMDD-HHMM-NN-<slug>-walkthrough.md` form is still read). `aw walkthrough new` mints a unique `id6`, derives the clustered filename, writes the one-key `id` front-matter mirror and `aw-managed` banner, and initializes `.aw/records/meta/<id6>.jsonl` with `target_id` pointing at the documented record. The `<id6>` in the filename identity slot is the walkthrough's OWN unique identity (DECISIONS.md D140): a walkthrough MUST mint its own `id6` there and MUST NOT reuse the `id6` of the plan it documents. `aw check`/`aw doctor` enforce this via the `check.id6-identity-slot` rule.

## Creating a walkthrough

Create a walkthrough with the tooled command rather than hand-authoring the file or its metadata log (delivered by Order 13 / `45mih-hop53`; available after `aw migrate metadata`):

```sh
aw walkthrough new --set <set> --order <nn> --target <id6> --slug <slug> [--summary "<one-line summary>"]
```

- `--set <set>`: the Set id the walkthrough clusters under (at most 24 characters; 14 or fewer strongly preferred).
- `--order <nn>`: the walkthrough's order within the Set.
- `--target <id6>`: the `id6` of the existing record the walkthrough documents (recorded as `target_id` in the walkthrough's metadata log).
- `--slug <slug>`: lowercase kebab-case filename slug.
- `--summary "<text>"`: optional one-line short description (at most 300 characters).

The command writes the walkthrough file with a one-key `id` front-matter mirror (walkthroughs carry no lifecycle status, per spec `45xew-rij49` 4.1) and initializes `.aw/records/meta/<id6>.jsonl`. Inspect walkthrough metadata and history with `aw show <id6>` and `aw show <id6> --history`, update its short description with `aw describe <id6> --summary "<text>" --apply`, and check or repair mirror alignment with `aw check meta` and `aw meta repair <id6>`; never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter mirror.

SETID LENGTH IS BOUNDED (catalog invariant I-17, spec `53kus-woy60` N8). A setid of 14 characters or
fewer is strongly preferred, a setid over 14 characters is a WARNING, and a setid over 24 characters
is REFUSED: the `--set`-taking verbs (`aw ipd scaffold`, `aw backlog new`, `aw research new`,
`aw group`) reject an over-length value, and `aw check` reports `check.setid-length-warn` /
`check.setid-length-error`. Grandfathering is PER ARTIFACT against the `cutovers.setid_length`
boundary stamped into `.aw/config/project.json` on install or update, so an artifact older than that
boundary keeps its long setid while a NEW artifact is judged. The intended consequence is that a new
artifact may NOT join an existing long-setid topic after the cutover; regroup the topic under a
shorter setid instead.

A walkthrough clusters under a Set via `--set` on `aw walkthrough new` (or `aw group`). Sharing a setid is not a collision because a setid is a shared cross-type topic label (DECISIONS D153 / spec `53kus-woy60` N1), so a walkthrough and a plan on the same topic legitimately share the token.


Walkthroughs are OPTIONAL and are not expected per executed plan. Most executed plans do not have one, and that is fine: the authoritative evidence that a plan was implemented and validated lives in the plan's own verification items (with pasted runner output), the run ledger, and the commit history, not here. Write a walkthrough only when a narrative of what actually happened during an execution adds material value beyond those records (for example, notable deviations from the plan, surprises, or a sequence worth preserving for handoff). Do not create one by default.

When a walkthrough is written, it may capture command logs, test results, and screenshots or recording paths. If an agent drafts a walkthrough in a private, hidden, or tool-internal scratch or "brain" space, the tracked copy here is the source of truth (see AGENTS.md); the private copy is disposable.

## Walkthroughs are never durable carriers

A walkthrough carries no lifecycle status and is not tracked in the attention contract (`tracked=False`). It is filename-only checked and nothing scans its contents for outstanding work, so an obligation recorded only in a walkthrough is invisible to every gate and will never be revisited.

Consequently, `Carrier-Evidence` explicitly refuses paths under the walkthroughs tree (both `.aw/records/walkthroughs/` and the legacy .agents/docs/walkthroughs/ directory). Leftover work, defects, or follow-ups discovered during execution must be handed off to an open backlog item (`aw backlog new`) or a child or follow-up plan, never parked in a walkthrough.

## Attention contract and Phase 3 admission verdict

Walkthroughs remain excluded from `aw attention` (`tracked=False`).

The implemented attention spec (`20260808-73wub-pof77-01`) Phase 3 requires four criteria for admission into the tracked attention view:
1. A real owner verb
2. A closed native status contract
3. A history contract
4. An exhaustive mapping from native status to attention class

The walkthroughs tree failed three measured criteria in that historical pre-cutover evaluation (and deliberately remains status-less after the metadata cutover, even though `aw walkthrough new` now owns creation and `.aw/records/meta/<id6>.jsonl` stores walkthrough metadata):
- Historical pre-cutover measurement (no owner verb): at the time of the Phase 3 check, no `aw walkthroughs` command existed to own writes or lifecycle transitions (`aw walkthrough new` now owns creation, with no lifecycle transition verbs).
- No closed native status contract: in the pre-cutover measurement, 22 of 25 files carried no quoted legacy `- Status:` line at all, while 3 files carried unparseable prose or quoted transcripts (`IN PROGRESS - Stage 1...`, `PROPOSAL for maintainer review...`, and a quoted `approved <- unchanged`). Under spec `45xew-rij49` 4.1, walkthroughs carry no `status` field in front matter or in their event log.
- No lifecycle history contract: in the pre-cutover measurement, 1 of 25 files carried a quoted legacy `## Workflow history` heading. Post-cutover walkthrough logs record creation, `set`/`unset`, `note`, and `rename` events, never `transition` events.

The fourth criterion (an exhaustive mapping) fails as a direct consequence of having no closed native status contract to map over.

Because walkthroughs are excluded from the attention board, running `aw attention <id6>` for a walkthrough artifact does not fail as a missing artifact or typo. Instead, `aw attention` identifies that the selector resolves to an artifact in an excluded tree, reports the exclusion reason, and points the operator to `aw find <id6>` to view the artifact.
