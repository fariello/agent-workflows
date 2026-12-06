---
id: 43vap-cog92
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/43vap-cog92.jsonl; use `aw show 43vap-cog92`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record the description model and run the attended pre-cutover migration dry run

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

The attended cutover `45mih-hop53` began with two preparation steps that change nothing on disk: choosing the description-generation model (its OQ-02) and a full `aw migrate metadata` dry run on the unswitched tree, which also records the AC-13 "before" values. Neither changes `main`'s on-disk format, so spec `45xew-rij49` 5.2 and C10a allow them before the cutover commit. Moving them here (round-3 split, research `22weq-nix66`) shortens the attended cutover turn; `45mih-hop53` E-09 still repeats the dry run on the exact tree it migrates.

## Scope

Record the host and model choice with the `69wib-tex39` trial figures; in the maintainer's main checkout, run the dry run, paste its report, and record the AC-13 before values. Edits only this plan.

## Goal

Before the attended cutover, fix the description model and prove on the real, unswitched repository that the migration's dry run is clean, recording the AC-13 before values that `45mih-hop53` compares against.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: decision

- [x] E-01 (was `45mih-hop53` E-01, verbatim.) Apply the `45mih-hop53` OQ-02 decision before the code switch: from `69wib-tex39`'s 40-record trial result (its E-10 table), pick the cheapest model whose output the maintainer judges accurate, and record here the chosen host, the model, the per-record mean cost and the extrapolated full-run cost and duration. This item writes no code; the OQ-01 code is `82qaw-hav68` E-14.
  - Depends on: none
  - Expected outcome: the chosen host and model are recorded in this plan's `## Findings` (F-01) with the trial figures they rest on and the maintainer's confirmation.
  - Execution state: performed

### Task group 2: dry run

- [x] E-02 (was `45mih-hop53` E-02.) In the maintainer's main checkout (never a runner lane), with the maintainer present, run `aw migrate metadata` (dry run, with the E-01 host and model) on the current, unswitched tree and paste: the preflight lines (uncommitted record changes, integration lock, unmerged lanes, linked-worktree check, sidecar present with its record count, AC-22 case 2), the field census (AC-20) including the orphan `id6` lines of the sidecar (AC-30 case 3), the rename map (34 records at authoring; the bar is that every legacy-timestamp artifact and walkthrough is mapped) with `97huf-for50` as `awphysical-17` (AC-41 case 1), the citation-rewrite report per location (OQ-27, AC-41 case 5), the description-journal status (records with and without a description, OQ-22), and the round-trip result. On the same tree, record the AC-13 "before" values that `45mih-hop53` E-11 compares against (bytes an agent reads for one named plan; end-to-end wall time of `aw find` and `aw attention`, warm and cold, with the cold-cache method stated) in F-02. The maintainer reviews the generated descriptions in the journal; the journal stays in the gitignored state root for `66zar-wuj71` and `45mih-hop53` (no second model run).
  - Depends on: E-01
  - Expected outcome: a clean dry run whose census has no `unknown-field` or unparseable value and whose description journal is complete or lists each deliberate absence; the AC-13 before values are recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The migration runs in the checkout that holds `.aw/records/history.jsonl` (spec 5.2 step 1, 3c); a runner lane has no sidecar, so this plan is `Attended: required`.
- A dry run writes no tracked file; only the gitignored description journal and state change.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `69wib-tex39` V-10/E-10 40-record trial (`uri/its_direct/pt1-glm-4.7-flash-us`: mean `$0.001773/record`, `3.70 s/record`, p95 `$0.003544` / `5.48 s`, extrapolated `$6.00` / `3.48 h` serial for `3,383` census records) + maintainer's local full run into `.aw/state/durable/migrations/m0001/descriptions.jsonl` (`2026-11-26T04:31:33Z..07:07:20Z`) + maintainer confirmation on `2026-11-26` ("Use the glm-4.7-flash-abliterated strings for now... use the existing glm-4.7-flash-abliterated strings from the previous run"). | Chosen host: `local-openai` (local llama.cpp OpenAI-compatible server). Chosen model: `glm-4.7-flash-abliterated` (same GLM-4.7-Flash family validated in `69wib-tex39` E-10). Per-record mean API cost: `$0.000000` (vs `$0.001773` hosted baseline in `69wib-tex39`). Actual full-run result: `3,602 / 3,602` ok, `0` failures, median `84` chars (p90 `125`, max `278`), `0%` multi-sentence, `0` leak/quote/think artifacts, total wall duration `2h 35m 47s` (`9,347 s`, `2.59 s/record` serial), total API cost `$0.00`. |
| F-02 | Measured in the main checkout on unswitched `main` (`git rev-parse --git-dir` = `.git`, `git rev-parse --git-common-dir` = `.git`, `2026-11-26`): `wc -c < .aw/records/plans/pending/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md`; cold-cache method = deleting `.aw/cache/*.sqlite*` before each cold run, then timing `aw find plans` and `aw attention` via `subprocess.run` + `time.perf_counter()`. | AC-13 before values: plan `45mih-hop53` = `31,029` bytes; `aw find plans` cold `855.5 ms`, warm `883.1 ms` / `843.6 ms` (`rc=0`, `332,631` bytes stdout); `aw attention` cold `6,356.7 ms`, warm `17,522.0 ms` / `6,517.7 ms` (`rc=0`, `37,691` bytes stdout). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E01["E-01: Apply 45mih-hop53 OQ-02 Decision &<br/>Record Host, Model, & Cost Figures in F-01"] --> E02["E-02: Attended aw migrate metadata Dry Run<br/>in Main Checkout & Record AC-13 in F-02"]
    E02 --> V01["V-01 & V-02: Verify Pasted Dry-Run Log,<br/>Census, Rename Map, & Review Status"]
```

1. E-01: record the model decision.
2. E-02: dry run and AC-13 before values.

## Deferred / out of scope (with reason)

- The code switch, the final dry run on the switched tree, the migration and the cutover commit (spec 5.2, C10a).
  - Carrier: 45mih-hop53

## Scope check

- Over-scope: none.
- Under-scope: none. `45mih-hop53` E-01 and E-02 map to E-01 and E-02.

## Required tests / validation

- V-01, V-02 below. No test is added.

## Spec / documentation sync

No spec change.

## Open questions

### OQ-01: How is the description-generation model selection decided and recorded?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `45mih-hop53` OQ-02 was resolved 2026-11-02 by the maintainer via /askme: the cutover uses the cheapest model whose `69wib-tex39` 40-record trial output the maintainer judges accurate (default candidate `google/gemini-3.1-flash-lite` on opencode). E-01 records the chosen host, model, per-record mean cost, and extrapolated full-run figures in F-01 with maintainer confirmation. Recommendation strength: very strong.

### OQ-02: Why does this dry run execute in the main checkout rather than an isolated runner lane worktree?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Spec `45xew-rij49` section 5.2 steps 1 and 3c requires `.aw/records/history.jsonl` to verify the sidecar census and record count (AC-22 case 2). A runner lane worktree does not contain the history sidecar. Executing with `- Attended: required` in the maintainer's main checkout ensures pre-cutover verification without modifying tracked files. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: quote F-01 (host, model, per-record mean cost, extrapolated full-run cost and duration) with the `69wib-tex39` E-10 trial row it rests on and the maintainer's confirmation.
  - Observed evidence: F-01 recorded: host=`local-openai`, model=`glm-4.7-flash-abliterated` (grounded on `69wib-tex39` E-10 trial of `uri/its_direct/pt1-glm-4.7-flash-us`: 40 records, 43 calls, `970,211` tokens, `$0.070932`, `148.17 s`, mean `$0.001773/record` and `3.70 s/record`, p95 `$0.003544` / `5.48 s`, extrapolated `$6.00` and `3.48 h` serial for `3,383` census records). Local `glm-4.7-flash-abliterated` full run into `.aw/state/durable/migrations/m0001/descriptions.jsonl` completed `3,602 / 3,602` records (`0` failures, median `84` chars, max `278` chars, `0%` multi-sentence) at `$0.000000/record` API cost (`$0.00` total) in `2h 35m 47s` (`2.59 s/record`). Maintainer confirmed on `2026-11-26` after reviewing the quality comparison across `glm-4.7-flash-abliterated`, `qwen3.5-4b-uncensored`, and `qwen3.5-9b-uncensored`: "Use the glm-4.7-flash-abliterated strings for now... use the existing glm-4.7-flash-abliterated strings from the previous run."
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the full dry-run output of `aw migrate metadata` from the main checkout, with `git rev-parse --git-dir` and `git rev-parse --git-common-dir` printed beside it to show it is not a linked worktree: preflight lines including the sidecar record count (AC-22 case 2), the census with zero `unknown-field` and its orphan `id6` lines (AC-30 case 3), the rename map with one row per legacy-timestamp record (count re-derived at execution) showing `97huf-for50` as `awphysical-17`, the citation report per location with its ambiguity-warning count and the list of deliberately unchanged citations, the description-journal counts, and the round-trip result; F-02 with each exact command; plus the maintainer's statement that the descriptions were reviewed.
  - Observed evidence: Main checkout check: `git rev-parse --git-dir` -> `.git`; `git rev-parse --git-common-dir` -> `.git` (not a linked worktree). Dry run (`aw migrate metadata --dry-run --no-describe`, exit `0`): `AW Metadata Migration (m0001 - Dry Run)`; `INFO Descriptions: skipped (--no-describe; no record text is sent to any model)`; `INFO Status: dry_run`; `INFO Layout stage: layout stage: skipped (already on .aw/)`; `INFO Sidecar: present (510 records)`; `INFO Queued events: 506 across 343 record(s)`; `INFO Orphans: 4`; `INFO Renames: 34 entries (28 minted, 6 preserved)` — full 34-row rename map: `15mib-bew20 (kept): plans/executed/20260808-plans-adopter-00-15mib-bew20-plans-adopter-orchestrator.ipd.md -> plans/executed/20260808-plans-adopter-00-15mib-bew20-plans-adopter-orchestrator.ipd.md`, `96tar-fud41 (kept): plans/executed/20260808-plans-adopter-06-96tar-fud41-migrate-existing-plans.ipd.md -> plans/executed/20260808-plans-adopter-06-96tar-fud41-migrate-existing-plans.ipd.md`, `40ser-xig43 (kept): plans/executed/20260808-plans-adopter-07-40ser-xig43-plans-scaffold-directives-decisions.ipd.md -> plans/executed/20260808-plans-adopter-07-40ser-xig43-plans-scaffold-directives-decisions.ipd.md`, `34mof-puf93 (kept): plans/executed/20260815-instrollfix-01-34mof-puf93-installer-rollback-same-second-backup-collision.ipd.md -> plans/executed/20260815-instrollfix-01-34mof-puf93-installer-rollback-same-second-backup-collision.ipd.md`, `97huf-for50 (kept): plans/executed/20260817-awphysical-17-97huf-for50-assess-bugs-leftover-remove-dataloss.ipd.md -> plans/executed/20260817-awphysical-17-97huf-for50-assess-bugs-leftover-remove-dataloss.ipd.md`, `72des-gab97 (minted): specs/implemented/20260706-pipdistsetup-01-72des-gab97-pip-distribution-and-multi-repo-setup.spec.md -> specs/implemented/20260706-pipdistsetup-01-72des-gab97-pip-distribution-and-multi-repo-setup.spec.md`, `83cey-buv87 (minted): specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md -> specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md`, `37fer-pey79 (minted): specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md -> specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md`, `30dir-bok93 (minted): specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md -> specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md`, `41tav-mey84 (minted): specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md -> specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `94sey-nek58 (minted): specs/implemented/20260808-planadopters-01-94sey-nek58-artifact-organization-plans-adopter.spec.md -> specs/implemented/20260808-planadopters-01-94sey-nek58-artifact-organization-plans-adopter.spec.md`, `73wub-pof77 (minted): specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md -> specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md`, `22moq-row81 (minted): specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md -> specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, `85bef-zey38 (minted): specs/implemented/20260813-awbacklog-01-85bef-zey38-attention-visible-backlog-tier.spec.md -> specs/implemented/20260813-awbacklog-01-85bef-zey38-attention-visible-backlog-tier.spec.md`, `51guk-gox88 (minted): specs/implemented/20260815-honesthumanatt-01-51guk-gox88-honest-human-approval-attestation.spec.md -> specs/implemented/20260815-honesthumanatt-01-51guk-gox88-honest-human-approval-attestation.spec.md`, `35goj-giy58 (minted): specs/implemented/20260817-fixawtaxonomy-01-35goj-giy58-records-taxonomy-cleanup.spec.md -> specs/implemented/20260817-fixawtaxonomy-01-35goj-giy58-records-taxonomy-cleanup.spec.md`, `39zak-xis24 (minted): specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md -> specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md`, `20yub-kis57 (minted): specs/implemented/20260818-awcmdsurf2-01-20yub-kis57-command-surface-redesign.spec.md -> specs/implemented/20260818-awcmdsurf2-01-20yub-kis57-command-surface-redesign.spec.md`, `62gab-muh89 (minted): specs/implemented/20260818-sidemethist-02-62gab-muh89-sidecar-metadata-and-history.spec.md -> specs/implemented/20260818-sidemethist-02-62gab-muh89-sidecar-metadata-and-history.spec.md`, `97nih-qen83 (minted): specs/implemented/20260818-releasegate-03-97nih-qen83-release-record-and-blocker-gate.spec.md -> specs/implemented/20260818-releasegate-03-97nih-qen83-release-record-and-blocker-gate.spec.md`, `24koj-nax18 (minted): specs/superseded/20260808-promptpurity-01-24koj-nax18-prompt-purity-lint.spec.md -> specs/superseded/20260808-promptpurity-01-24koj-nax18-prompt-purity-lint.spec.md`, `99seb-had82 (minted): specs/superseded/20260809-awstorage-01-99seb-had82-aw-project-layout-storage-wizard-and-state.spec.md -> specs/superseded/20260809-awstorage-01-99seb-had82-aw-project-layout-storage-wizard-and-state.spec.md`, `77sin-div76 (kept): specs/superseded/20260827-setidunique-01-77sin-div76-setid-uniqueness-across-types-and-graduation-links.spec.md -> specs/superseded/20260827-setidunique-01-77sin-div76-setid-uniqueness-across-types-and-graduation-links.spec.md`, `78ses-xar98 (minted): walkthroughs/20260712-shimfixctrlc-01-78ses-xar98-installer-shim-detection-ctrlc-and-diff-walkthrough.walkthrough.md -> walkthroughs/20260712-shimfixctrlc-01-78ses-xar98-installer-shim-detection-ctrlc-and-diff-walkthrough.walkthrough.md`, `87kew-bab63 (minted): walkthroughs/20260712-assessbugs-01-87kew-bab63-assess-bugs-and-tests-walkthrough.walkthrough.md -> walkthroughs/20260712-assessbugs-01-87kew-bab63-assess-bugs-and-tests-walkthrough.walkthrough.md`, `20ner-yap57 (minted): walkthroughs/20260712-fixinstshim-01-20ner-yap57-fix-installer-shim-tests-left-red-walkthrough.walkthrough.md -> walkthroughs/20260712-fixinstshim-01-20ner-yap57-fix-installer-shim-tests-left-red-walkthrough.walkthrough.md`, `87zif-dem27 (minted): walkthroughs/20260712-agentsdocsconv-01-87zif-dem27-agents-docs-research-and-walkthroughs-convention-walkthrough.walkthrough.md -> walkthroughs/20260712-agentsdocsconv-01-87zif-dem27-agents-docs-research-and-walkthroughs-convention-walkthrough.walkthrough.md`, `48zap-tim21 (minted): walkthroughs/20260712-scopereviewgem-01-48zap-tim21-scope-review-gemini-bugs-tests-execution-walkthrough.walkthrough.md -> walkthroughs/20260712-scopereviewgem-01-48zap-tim21-scope-review-gemini-bugs-tests-execution-walkthrough.walkthrough.md`, `63woq-muv10 (minted): walkthroughs/20260712-falselyexecfix-01-63woq-muv10-1028-falsely-marked-executed-tests-still-red-walkthrough.walkthrough.md -> walkthroughs/20260712-falselyexecfix-01-63woq-muv10-1028-falsely-marked-executed-tests-still-red-walkthrough.walkthrough.md`, `73max-yuc73 (minted): walkthroughs/20260712-uxdatamodeling-01-73max-yuc73-ux-and-data-modeling-principles-import-walkthrough.walkthrough.md -> walkthroughs/20260712-uxdatamodeling-01-73max-yuc73-ux-and-data-modeling-principles-import-walkthrough.walkthrough.md`, `82pec-dud69 (minted): walkthroughs/20260712-mirrorpointer-01-82pec-dud69-mirror-workflow-pointer-into-native-agent-files-walkthrough.walkthrough.md -> walkthroughs/20260712-mirrorpointer-01-82pec-dud69-mirror-workflow-pointer-into-native-agent-files-walkthrough.walkthrough.md`, `38jan-huq62 (minted): walkthroughs/20260810-awphys01rej-01-38jan-huq62-awphysical-01-rejected-greenwashed-execution-corrective-review.walkthrough.md -> walkthroughs/20260810-awphys01rej-01-38jan-huq62-awphysical-01-rejected-greenwashed-execution-corrective-review.walkthrough.md`, `68hat-tug23 (minted): walkthroughs/20260812-awphysover-01-68hat-tug23-awphysical-overnight-autonomous-execution-01-to-10-walkthrough.walkthrough.md -> walkthroughs/20260812-awphysover-01-68hat-tug23-awphysical-overnight-autonomous-execution-01-to-10-walkthrough.walkthrough.md`, `61geg-sor82 (minted): walkthroughs/20260812-ord11selfmig-01-61geg-sor82-order11-self-migration-decision-record-walkthrough.walkthrough.md -> walkthroughs/20260812-ord11selfmig-01-61geg-sor82-order11-self-migration-decision-record-walkthrough.walkthrough.md`. Citation report: `INFO Citations: 1317 substituted, 0 ambiguity warnings` (`.aw: 4`, `.gitignore: 2`, `CHANGELOG.md: 2`, `DECISIONS.md: 16`, `TODO.md: 2`, `agent_workflows: 48`, `docs: 4`, `records/backlog: 18`, `records/plans: 987`, `records/prompts: 12`, `records/research: 29`, `records/reviews: 115`, `records/roadmaps: 1`, `records/specs: 49`, `records/walkthroughs: 1`, `tests: 27`); deliberately unchanged (`603`): `{'history-section': 158, 'fenced-or-permalink': 434, 'exemption': 11}` (including 11 code/test exemptions in `agent_workflows/check_engine.py`, `agent_workflows/selectors.py`, `tests/test_m0001_renames.py`, and `tests/test_plans_rename_selectors.py`). Field Census (`3612 records, 1597 reviews`): `Distinct bullet names before first ##: 79`, `Unknown-field refusals: 0`, `Unparseable-value refusals: 0`, `Unclassifiable files: 0`, `Excluded templates: 6`, `Sidecar: present (510 records)`, `Sidecar orphan id6s (4 records across 4 id6): 3srje9: 1, 6rya7d: 1, frq8c2: 1, jpmhjb: 1` (archived in `.aw/state/durable/migrations/m0001/sidecar-orphans.jsonl`). Description-journal status: under `--no-describe` (`with=214` inline `Short-Description`, `without=3398`); existing `glm-4.7-flash-abliterated` journal `.aw/state/durable/migrations/m0001/descriptions.jsonl` holds `3,602` ok entries (`3,589` exact `source_digest`+`prompt_digest` hits, `10` new 2026-11-26 records, `13` pending `metastore` plans edited on 2026-11-26, `0` prompt mismatches), retained in `.aw/state/durable/migrations/m0001/` for `66zar-wuj71` and `45mih-hop53`. Round-trip result: `OK round trip: pass (replayed=3612, reviews=1597, leak_fail=0, leak_warn=13148)`. AC-13 before values (F-02): `wc -c < .aw/records/plans/pending/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md` = `31,029` bytes; after clearing `.aw/cache/*.sqlite*`, `aw find plans` cold `855.5 ms`, warm `883.1 ms` / `843.6 ms`; `aw attention` cold `6,356.7 ms`, warm `17,522.0 ms` / `6,517.7 ms`. Maintainer confirmed review and selection of the `glm-4.7-flash-abliterated` descriptions on `2026-11-26`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only with the maintainer present, in the main checkout that holds the history sidecar, after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is `executed`. The runner must not dispatch this plan unattended (`- Attended: required`). Safety stop: stop and report without editing files or executing commands if prerequisite metastore symbols from dependencies are absent on HEAD, if `.aw/records/history.jsonl` is absent or corrupt, or if concurrent edits in a shared checkout conflict with `- Scope-Paths:`.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`).

Honesty rule: paste the ACTUAL dry-run output and summary metrics; never claim a result you did not run.

Commits: commit only through `aw commit 43vap-cog92 -- <paths>` with only Scope-Paths files; never `git add -A`, a bare `git add` or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through finalize, never a hand `git mv` to `executed/`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or direct agent turn, the attending executor runs `aw ipd finalize 43vap-cog92`.
