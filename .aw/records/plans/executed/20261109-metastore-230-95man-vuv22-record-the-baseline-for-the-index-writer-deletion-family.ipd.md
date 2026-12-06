---
id: 95man-vuv22
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/95man-vuv22.jsonl; use `aw show 95man-vuv22`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record the baseline for the INDEX writer deletion family

> Reviewed and proofread per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (diagrams).

## Concern

The finishing item of `19bip-xat53` (E-17) compares the `aw check <type> --all` rule multisets and the `aw ipd board` output after the family's deletions against a baseline taken BEFORE any of them. `.aw/state/` is gitignored and does not travel between lane worktrees, so after the round-3 split the baseline must be committed in a plan file. This is the first part of the round-3 split of `19bip-xat53` (Order 42), carrying `19bip-xat53` E-01.

## Scope

run the read-only baseline commands, write their results into this plan's table F-29, and commit this plan file. EXCLUDES every code or test edit (Orders 231 to 237 of the split, and `19bip-xat53`).

## Goal

Commit, inside this plan, the pre-deletion outputs that `19bip-xat53` E-17 and Order 236 compare against, so the comparison survives the lane worktrees of the other parts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

The text of `19bip-xat53` E-01 is split across E-01 and E-02 here; together they equal it. Every other part of the family depends on this plan.

### Task group 1: baseline

- [x] E-01 Create `.aw/state/95man-vuv22/before/` (`mkdir -p .aw/state/95man-vuv22/before/`, never `/tmp`) on the unedited tree, then run each baseline command and save its stdout and exit code there: `aw check plans --all --agent` (`check-plans.jsonl`), `aw check research --all --agent` (`check-research.jsonl`), `aw check prompts --all --agent` (`check-prompts.jsonl`), their three rule-id multisets (`jq -r '(.diagnostics // [])[].rule' | sort | uniq -c` saved as `check-plans.multiset.txt`, `check-research.multiset.txt`, and `check-prompts.multiset.txt`), `aw find plans --agent` (`find-plans.jsonl`), `aw ipd board` (`board.txt`), the bare core gate summary line of `python3 -m pytest` (`pytest-core.txt`), and all six exit codes (`exit-codes.txt`).
  - Depends on: none
  - Expected outcome: all saved files exist under `.aw/state/95man-vuv22/before/`, and no file outside `.aw/state/` is modified.
  - Execution state: performed

- [x] E-02 Populate table `F-29` in `## Findings` with each command's exit code, the line count of `aw find plans --agent`, the line count and `sha256sum` of `board.txt`, and the core gate summary line; directly beneath table `F-29` under `### F-29 rule-id multisets` and `### F-29 board output`, insert the three full rule-id multisets and the verbatim `board.txt` inside fenced `text` code blocks (using Python `Path.read_text`/`write_text` from `.aw/state/95man-vuv22/before/` so `board.txt` is copied byte-for-byte without truncation). Run bare `aw sanitize --agent` (repo-root scan; takes no file argument), then commit this plan file through `aw commit 95man-vuv22 -- .aw/records/plans/pending/20261109-metastore-230-95man-vuv22-record-the-baseline-for-the-index-writer-deletion-family.ipd.md`; never `git add -A`, a bare `git add`, or `git commit -a`; never push.
  - Depends on: E-01
  - Expected outcome: table `F-29` and its `### F-29 rule-id multisets` and `### F-29 board output` fenced blocks hold every baseline value verbatim; `aw sanitize --agent` reports `"outcome":"clean"` and `"findings":0`; the commit lists only this plan file.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::check_content` calls `agent_workflows/plans_index.py::check_drift`, `agent_workflows/research_index.py::check_drift`, and (after `64bot-hey12`) `agent_workflows/prompts_index.py::check_drift` on the `--all` path.
- When `aw check <type> --all --agent` reports zero findings, the JSON envelope omits `"diagnostics"`, so `jq -r '(.diagnostics // [])[].rule'` is required instead of `.diagnostics[].rule`.
- `board.txt` captures `aw ipd board` before `95man-vuv22` finalizes, while `95man-vuv22` itself is still in `.aw/records/plans/pending/`; downstream comparisons (`60ver-fer14` V-02, `19bip-xat53` E-17) account for plans that moved disposition between `95man-vuv22` and the consumer run.
- Cite code by symbol (`path::Symbol`) or by a quoted content string, with a line number only appended as a hint (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-29 | (written by E-02) per-command exit codes, `aw find plans --agent` line count, `board.txt` line count and `sha256sum`, and `python3 -m pytest` summary line in this table, with the three full rule-id multisets under `### F-29 rule-id multisets` and the full `aw ipd board` output fenced under `### F-29 board output`, recorded before any deletion of the family | Downstream plans (`50zav-nuz48` V-02, `62yig-vex62` V-02, `59rik-mod47` V-02, `60ver-fer14` V-02, and `19bip-xat53` E-17) compare against `F-29` and its subsections. |

Baseline recorded 2026-11-23 on lane branch `aw/lane/95man-vuv22` at HEAD `0016badc09252f854c3a51d7f613127f2250c703` (unedited tree), run `run-20261124T000634Z-2966781`.

| Command | Exit code | Recorded value |
|---|---|---|
| `aw check plans --all --agent` | 1 | `"outcome":"findings"`, 46 diagnostics (multiset below) |
| `aw check research --all --agent` | 1 | `"outcome":"findings"`, 431 diagnostics (multiset below) |
| `aw check prompts --all --agent` | 1 | `"outcome":"findings"`, 13 diagnostics (multiset below) |
| `aw find plans --agent` | 0 | 1986 lines |
| `aw ipd board` | 0 | `board.txt` 2036 lines, `sha256sum` `a5f3b7d64b377c01cffd352a10b288eb202985600e3faad5c01c5f4963dac5f7` |
| `python3 -m pytest` (bare core gate) | 1 | `2898 passed, 1 skipped, 11 warnings in 148.92s (0:02:28)` (exit 1 is the core-tier wall-time budget only: "Core tier wall time: 148.93s exceeded budget of 30.00s.", host 1-minute load average 8.02 on 12 CPUs; no test failed) |

### F-29 rule-id multisets

`aw check plans --all --agent`:

```text
      1 check.collisions-not-checked
      1 check.ipd-dependency-findings-blocked
     41 check.lifecycle-transition-unvalidated
      1 check.plan-spec-link-missing
      2 check.spec-criteria-uncovered
```

`aw check research --all --agent`:

```text
     35 adopted-without-consumer
      1 check.collisions-not-checked
    358 dangling-citation
      1 name-invalid
     30 stale-state-to-promote
      2 status-tier-mismatch
      4 unrecognized-model
```

`aw check prompts --all --agent`:

```text
      1 check.collisions-not-checked
      6 check.name-nonconformant
      6 check.prompt-metadata-missing
```

### F-29 board output

```text
Total: 2015 plan/prompt file(s)

pending/ (109)
  to-review (37)
    .aw/records/plans/pending/20261119-wrapchecktypes-01-75yiv-tuq43-wrap-check-engine-check-types-in-artifact-meta-scan-once-and.ipd.md
    .aw/records/plans/pending/20261119-hoisttesttok-01-14wat-fiy61-hoist-generic-test-git-identity-tokens-into-leak-sanitizer.ipd.md
    .aw/records/plans/pending/20261119-skipreadme-01-39jug-vuj20-skip-readme-md-in-artifact-meta-check-freshness-records-root.ipd.md
    .aw/records/plans/pending/20261119-gitigncomp-01-46zov-jok45-ignore-companion-records-runs-via-git-info-exclude-in-m0001.ipd.md
    .aw/records/plans/pending/20261119-fixtestprop-01-21can-vuh60-fix-test-proposal-continuation-agy-and-test-proposal-continu.ipd.md
    .aw/records/plans/pending/20261119-fixroundparse-01-18qax-hay88-fix-load-legacy-review-round-parsing-to-match-anchored-headi.ipd.md
    .aw/records/plans/pending/20261119-awinstprojstg-01-57kiy-mew14-align-project-json-preview-parity-and-staging-when-git-polic.ipd.md
    .aw/records/plans/pending/20261119-movefailreset-01-56guz-dar85-move-runner-shared-fail-incomplete-status-reset-onto-artifac.ipd.md
    .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md
    .aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md
    .aw/records/plans/pending/20261121-awmetarepair-01-65ruq-ren27-verify-aw-meta-repair-subparser-description-and-required-lea.ipd.md
    .aw/records/plans/pending/20261121-joinrevlogs-01-96wev-not32-join-rev-mirrors-with-rev-log-states-in-artifact-meta-read-a.ipd.md
    .aw/records/plans/pending/20261121-fullautohide-01-95bof-wov89-preserve-completed-review-phase-across-full-auto-approval-an.ipd.md
    .aw/records/plans/pending/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md
    .aw/records/plans/pending/20261121-fullautoexec-01-16vaf-yaj82-route-auto-approved-orchestrator-ipds-to-orchestrate-instead.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-00-54vap-ran14-coordinate-six-dogfooding-bug-fixes-across-install-checkup-c.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-01-71poz-kov41-honor-no-interactive-in-aw-install-policy-update-checkpoint.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-03-90kur-tir39-handle-missing-local-ci-workflow-in-aw-checkup-instead-of-ra.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-05-98xev-jot55-fix-aw-doctor-stale-index-remediation-command-and-companion.ipd.md
    .aw/records/plans/pending/20261121-dogfood-bugs-06-90rar-toj28-emit-actionable-action-review-hint-when-reviews-is-combined.ipd.md
    .aw/records/plans/pending/20261121-fixh1codemod-01-37yov-xey14-map-h1-heading-titles-on-backlog-and-prompt-fixtures-in-fixt.ipd.md
    .aw/records/plans/pending/20261121-orchreadfix-01-95qoz-boy74-read-the-lane-copy-of-an-orchestrator-plan-in-the-review-rea.ipd.md
    .aw/records/plans/pending/20261121-relatrans-01-80qoj-soz30-relocate-legacy-untracked-lanes-during-to-aw-and-guard-migra.ipd.md
    .aw/records/plans/pending/20261121-fixbodyprose-01-39vuq-duf77-distinguish-full-record-literals-from-body-prose-in-fixture.ipd.md
    .aw/records/plans/pending/20261121-stalestopres-01-89sek-bur83-scrub-driver-restart-env-vars-and-ignore-stale-aw-invocation.ipd.md
    .aw/records/plans/pending/20261121-skipreadmefix-01-98dic-rid51-skip-legacy-agents-docs-readme-md-in-layout-migration-and-ve.ipd.md
    .aw/records/plans/pending/20261121-utf8planfix-01-27has-bay80-handle-non-utf-8-decode-errors-and-surface-incomplete-cache.ipd.md
    .aw/records/plans/pending/20261122-cliverbs-00-17vin-nan46-orchestrate-verb-first-top-level-cli-commands-and-unified-aw.ipd.md
    .aw/records/plans/pending/20261122-cliverbs-01-38xan-quv61-add-per-state-runner-profile-routing-path-host-fallback-and.ipd.md
    .aw/records/plans/pending/20261122-cliverbs-02-15vom-fum68-unify-read-only-views-under-aw-show-and-remove-aw-reviews-fo.ipd.md
    .aw/records/plans/pending/20261122-cliverbs-03-28fod-toq58-add-verb-first-top-level-cli-commands-review-exec-grad-appro.ipd.md
    .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md
    .aw/records/plans/pending/20261122-selectors-01-97dup-pot89-build-shared-normalized-selector-spec-parser-builder-and-dur.ipd.md
    .aw/records/plans/pending/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md
    .aw/records/plans/pending/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md
  reviewed (6)
    .aw/records/plans/pending/20261116-reverify-02-52hoh-kes43-implement-aw-agy-run-audit-via-shared-audit-runner-helper.ipd.md
    .aw/records/plans/pending/20261117-installmore-00-87wig-zuq82-package-gemini-quota-and-add-opt-in-aw-install-more-with-dis.ipd.md
    .aw/records/plans/pending/20261117-installmore-01-14nep-vod52-add-gemini-quota-cli-module-and-behavioral-tests-to-agent-wo.ipd.md
    .aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md
    .aw/records/plans/pending/20261117-reanswer-01-77nuq-com88-support-replacing-or-updating-unconsumed-answers-in-aw-runs.ipd.md
    .aw/records/plans/pending/20261122-rereviewux-01-34pis-dup46-clear-review-staleness-on-human-approval-and-add-aw-show-sta.ipd.md
  approved (65)
    .aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md
    .aw/records/plans/pending/20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md
    .aw/records/plans/pending/20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md
    .aw/records/plans/pending/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md
    .aw/records/plans/pending/20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md
    .aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md
    .aw/records/plans/pending/20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md
    .aw/records/plans/pending/20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md
    .aw/records/plans/pending/20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md
    .aw/records/plans/pending/20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md
    .aw/records/plans/pending/20261108-metastore-59-12roc-cim55-move-setter-byte-assertions-of-batches-s05-to-s07-onto-the-f.ipd.md
    .aw/records/plans/pending/20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md
    .aw/records/plans/pending/20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md
    .aw/records/plans/pending/20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md
    .aw/records/plans/pending/20261109-metastore-230-95man-vuv22-record-the-baseline-for-the-index-writer-deletion-family.ipd.md
    .aw/records/plans/pending/20261109-metastore-231-29vik-tan23-retarget-the-index-agent-record-tests-off-the-index-write-pa.ipd.md
    .aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md
    .aw/records/plans/pending/20261109-metastore-233-50zav-nuz48-delete-the-plans-index-writers-and-the-plans-archive-refresh.ipd.md
    .aw/records/plans/pending/20261109-metastore-234-62yig-vex62-delete-the-research-index-writers-and-the-research-archive-r.ipd.md
    .aw/records/plans/pending/20261109-metastore-235-59rik-mod47-delete-the-prompts-index-writers.ipd.md
    .aw/records/plans/pending/20261109-metastore-236-60ver-fer14-delete-the-unreachable-status-renderer.ipd.md
    .aw/records/plans/pending/20261109-metastore-237-79juq-xes15-delete-the-artifact-audit-in-process-index-cache.ipd.md
    .aw/records/plans/pending/20261109-metastore-238-84qom-woy65-record-the-baseline-for-the-remaining-metadata-regex-deletio.ipd.md
    .aw/records/plans/pending/20261109-metastore-239-19fab-but11-delete-the-check-engine-blob-and-status-parsers-and-retarget.ipd.md
    .aw/records/plans/pending/20261109-metastore-240-13bek-qod24-delete-the-named-check-engine-metadata-regex-patterns.ipd.md
    .aw/records/plans/pending/20261109-metastore-241-86tev-pen26-delete-the-inline-check-engine-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-242-26rex-woz99-delete-the-runner-shared-metadata-parsers-and-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-243-46fob-kek31-delete-the-status-set-and-releases-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-244-44nov-mod74-delete-the-plans-index-plans-refs-and-plans-archive-metadata.ipd.md
    .aw/records/plans/pending/20261109-metastore-245-25xad-vij97-delete-the-artifact-family-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-246-13cuh-mam42-delete-the-ipd-module-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-247-37zin-yiv18-delete-the-readiness-and-coverage-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-248-52xoq-bah65-delete-the-attention-review-and-research-metadata-regex-lite.ipd.md
    .aw/records/plans/pending/20261109-metastore-249-19wuv-reh71-delete-the-remaining-module-metadata-regex-literals.ipd.md
    .aw/records/plans/pending/20261109-metastore-250-91cud-qox70-inventory-the-docs-surface-and-start-the-cutover-docs-patch.ipd.md
    .aw/records/plans/pending/20261109-metastore-251-95voy-deb78-add-review-workflow-recorder-command-and-template-rewrites-t.ipd.md
    .aw/records/plans/pending/20261109-metastore-252-56gov-sed71-add-readme-docs-and-reference-document-rewrites-to-the-cutov.ipd.md
    .aw/records/plans/pending/20261109-metastore-253-58weg-ken38-add-kind-rename-and-quickstart-rewrites-to-the-cutover-docs.ipd.md
    .aw/records/plans/pending/20261109-metastore-254-43vap-cog92-record-the-description-model-and-run-the-attended-pre-cutove.ipd.md
    .aw/records/plans/pending/20261109-metastore-255-97mac-xac31-start-the-cutover-code-patch-with-the-log-format-loader-and.ipd.md
    .aw/records/plans/pending/20261109-metastore-256-37fac-dib97-add-the-log-only-writers-and-ledger-retirement-to-the-cutove.ipd.md
    .aw/records/plans/pending/20261109-metastore-257-70pav-qiq66-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md
    .aw/records/plans/pending/20261109-metastore-258-95jip-sef30-add-the-kind-option-renames-and-text-test-updates-to-the-cut.ipd.md
    .aw/records/plans/pending/20261109-metastore-259-95zux-yon85-write-the-post-cutover-acceptance-demonstration-script.ipd.md
    .aw/records/plans/pending/20261109-metastore-260-66zar-wuj71-rehearse-the-full-metadata-cutover-on-a-clone-with-the-prepa.ipd.md
    .aw/records/plans/pending/20261109-metastore-261-79xav-cud38-add-the-format-aware-field-assertion-helper-and-move-batch-s.ipd.md
    .aw/records/plans/pending/20261109-metastore-262-15tiy-dab45-move-setter-byte-assertions-of-batch-s01-onto-the-format-awa.ipd.md
    .aw/records/plans/pending/20261109-metastore-263-31qif-run48-move-setter-byte-assertions-of-batch-s11-except-question-vis.ipd.md
    .aw/records/plans/pending/20261109-metastore-264-49jax-fot10-move-setter-byte-assertions-of-batch-s12-first-eight-modules.ipd.md
    .aw/records/plans/pending/20261109-metastore-265-68rib-xan61-move-setter-byte-assertions-of-batch-s13-and-the-s11-and-s12.ipd.md
    .aw/records/plans/pending/20261109-metastore-270-10hud-cic12-move-setter-byte-assertions-of-batch-s08-onto-the-format-awa.ipd.md
    .aw/records/plans/pending/20261109-metastore-286-39daf-nis97-delete-the-prompts-and-runner-shared-metadata-adapters.ipd.md
    .aw/records/plans/pending/20261109-metastore-287-58dab-wuc96-move-parse-metadata-block-and-parse-metadata-comment-into-ar.ipd.md
    .aw/records/plans/pending/20261109-metastore-288-26gar-guj54-move-parse-frontmatter-into-artifact-meta-and-retarget-its-p.ipd.md
    .aw/records/plans/pending/20261109-metastore-289-69xaw-mah59-retarget-the-tests-that-still-call-parse-frontmatter.ipd.md
    .aw/records/plans/pending/20261109-metastore-290-13sef-zad18-delete-parse-frontmatter-and-move-the-history-grammar-into-a.ipd.md
    .aw/records/plans/pending/20261109-metastore-291-88buf-paq34-move-the-plan-readiness-backlog-and-setter-history-readers-o.ipd.md
    .aw/records/plans/pending/20261109-metastore-292-49muh-rif51-move-the-attention-history-readers-and-spec-status-re-and-de.ipd.md
    .aw/records/plans/pending/20261109-metastore-293-64mug-qat22-move-metadata-region-into-artifact-meta-and-retarget-the-gat.ipd.md
    .aw/records/plans/pending/20261109-metastore-294-64mar-tej41-delete-the-selectors-record-text-readers-and-rebind-the-runn.ipd.md
    .aw/records/plans/pending/20261109-metastore-295-66jaj-ney82-delete-the-prompts-text-readers-and-attention-frontmatter-bl.ipd.md
    .aw/records/plans/pending/20261109-metastore-296-82cac-rif14-delete-the-plans-record-text-readers-and-verify-the-subset-1.ipd.md
    .aw/records/plans/pending/20261109-metastore-297-51pen-dov24-delete-the-specs-record-text-readers.ipd.md
    .aw/records/plans/pending/20261109-metastore-298-55rap-hof49-move-the-backlog-parse-item-metadata-callers-onto-artifact-m.ipd.md
    .aw/records/plans/pending/20261109-metastore-299-60cix-dum52-remove-the-metadata-part-of-backlog-parse-item-and-verify-th.ipd.md
  (no status) (1)
    .aw/records/prompts/pending/20260810-spec12cross-01-78vos-zek81-awphysical-spec-to-reviewed-focus.prompt.md

executed/ (1835)
  executed (1815)
    .aw/records/plans/executed/20260630-docassess-00-27xuj-wor70-assess-documentation.ipd.md
    .aw/records/plans/executed/20260701-assessgenlens-00-32miq-sih59-add-generalization-assess-lens.ipd.md
    .aw/records/plans/executed/20260701-instignorepyc-00-65wiw-faw29-installer-ignore-pyc-and-gitignore-backups.ipd.md
    .aw/records/plans/executed/20260701-updforcepap-00-15dud-qes91-installer-update-framework-files-by-default.ipd.md
    .aw/records/plans/executed/20260703-docassess-00-45fem-zij40-assess-documentation.ipd.md
    .aw/records/plans/executed/20260703-assess-secrets-00-88xoz-rep26-assess-secrets.ipd.md
    .aw/records/plans/executed/20260704-advisepersona-00-85fax-pib29-advise-workflow-and-personas.ipd.md
    .aw/records/plans/executed/20260704-docassess-00-65nuq-jaq86-assess-documentation.ipd.md
    .aw/records/plans/executed/20260704-assessdoc01-00-68pic-hiz13-assess-documentation-2.ipd.md
    .aw/records/plans/executed/20260704-cmdsurfrd-00-87xoy-juc82-command-surface-redesign.ipd.md
    .aw/records/plans/executed/20260704-guidedtour-00-15bun-vuh27-guided-onboarding-tour.ipd.md
    .aw/records/plans/executed/20260704-lifecycwork-00-32haf-tun81-lifecycle-workflows.ipd.md
    .aw/records/plans/executed/20260704-self-tests-00-65cuk-vug43-self-tests-and-assess-all.ipd.md
    .aw/records/plans/executed/20260704-toolkitlistver-00-99paz-hiw65-toolkit-discovery-and-version.ipd.md
    .aw/records/plans/executed/20260704-veriflayer-00-82cec-zom86-verification-evidence-layer.ipd.md
    .aw/records/plans/executed/20260706-versioning-git-00-71nat-juq34-versioning-git-tag-semver.ipd.md
    .aw/records/plans/executed/20260707-pipdistcli-00-12jax-dum64-pip-distribution-cli-config-wizard.ipd.md
    .aw/records/plans/executed/20260708-run-checks-00-16xor-wur95-run-checks-windows-npm.ipd.md
    .aw/records/plans/executed/20260709-gitpreflight-00-11jax-tag46-interactive-git-workflow.ipd.md
    .aw/records/plans/executed/20260709-stdreadmes-00-38doj-wos62-target-directory-readmes.ipd.md
    .aw/records/plans/executed/20260710-plan-lifecycle-00-48vot-viq61-plan-lifecycle-superseded-notexecuted-dirs.ipd.md
    .aw/records/plans/executed/20260711-agents-tree-00-23xiz-vab98-agents-tree-directory-readmes.ipd.md
    .aw/records/plans/executed/20260711-docassess-00-92pez-pah72-assess-documentation.ipd.md
    .aw/records/plans/executed/20260711-aw-plans-00-57puk-vay90-aw-plans-status-board.ipd.md
    .aw/records/plans/executed/20260711-normfsfallback-00-26vim-weq10-normalizer-fstime-fallback-and-broader-scope.ipd.md
    .aw/records/plans/executed/20260711-plan-filename-00-23peg-zuy12-plan-filename-convention-hhmm-nn.ipd.md
    .aw/records/plans/executed/20260711-plan-status-00-63muz-mup78-plan-status-vocabulary-and-workflow-provenance.ipd.md
    .aw/records/plans/executed/20260711-relrev01-00-50qoc-yok14-release-review-terminal-decision-and-ci-verify.ipd.md
    .aw/records/plans/executed/20260711-revutclocal-00-91wip-jar97-timestamp-convention-utc-to-local.ipd.md
    .aw/records/plans/executed/20260712-agent-brain-00-17cox-mub47-agent-brain-dir-plan-and-walkthrough-mirroring.ipd.md
    .aw/records/plans/executed/20260712-agentexec-00-44mod-rec88-agent-execution-contract-in-pointer-block.ipd.md
    .aw/records/plans/executed/20260712-agents-docs-00-59baw-hav74-agents-docs-research-and-walkthroughs-convention.ipd.md
    .aw/records/plans/executed/20260712-assess-tests-00-95jit-say49-assess-tests.ipd.md
    .aw/records/plans/executed/20260712-assessbug01-00-92paw-wug68-assess-bugs-in-scripts.ipd.md
    .aw/records/plans/executed/20260712-auto-approved-00-17vuf-bus57-auto-approved-status-for-mechanical-correctives.ipd.md
    .aw/records/plans/executed/20260712-aw-cli-00-87sat-dex43-aw-cli-ux-ctrlc-setup-and-plan-names-verb.ipd.md
    .aw/records/plans/executed/20260712-aw-install-00-28cam-wud25-aw-install-missing-git-diagnostics-preflight.ipd.md
    .aw/records/plans/executed/20260712-consolref-00-16wov-jam86-consolidate-reference-material-and-docs-bucket-standard.ipd.md
    .aw/records/plans/executed/20260712-falsely-marked-00-46nuj-dox80-falsely-marked-executed-tests-still-red.ipd.md
    .aw/records/plans/executed/20260712-fix-installer-00-98bav-puc76-fix-installer-shim-tests-left-red.ipd.md
    .aw/records/plans/executed/20260712-gitdiagfix-00-56kun-zij24-git-diagnostics-untracked-and-in-sync-false-alarm.ipd.md
    .aw/records/plans/executed/20260712-installer-shim-00-24mox-baz78-installer-shim-detection-ctrlc-and-diff.ipd.md
    .aw/records/plans/executed/20260712-mirrorcga-00-55kat-juf33-mirror-workflow-pointer-into-native-agent-files.ipd.md
    .aw/records/plans/executed/20260712-preflight-gate-00-98haf-pir54-preflight-gate-verdict-free-and-conditional.ipd.md
    .aw/records/plans/executed/20260712-pypi-publish-00-48xik-wuy15-pypi-publish-doc-links-and-version-check.ipd.md
    .aw/records/plans/executed/20260712-releaseconsent-00-99rev-jop51-release-consent-decision-tree-and-candidate-tier.ipd.md
    .aw/records/plans/executed/20260712-relrev02-00-94quj-bim61-release-review-todo-and-pending-prompts.ipd.md
    .aw/records/plans/executed/20260712-scan-secrets-00-51quk-nog40-scan-secrets-history-line-offsets-refactor.ipd.md
    .aw/records/plans/executed/20260712-scope-review-00-92tis-wus30-scope-review-gemini-bugs-tests-execution.ipd.md
    .aw/records/plans/executed/20260712-stale-baked-00-54dib-jab95-stale-baked-version-and-release-rebake-gap.ipd.md
    .aw/records/plans/executed/20260712-unify-install-00-19tod-rum58-unify-install-orchestrator-single-source.ipd.md
    .aw/records/plans/executed/20260712-ux-and-00-68vem-sik22-ux-and-data-modeling-principles-import.ipd.md
    .aw/records/plans/executed/20260712-verifyexec-00-76jer-car49-verify-execution-workflow.ipd.md
    .aw/records/plans/executed/20260713-auto-parallel-00-89wob-yah88-auto-parallel-audit-lanes-shared-convention.ipd.md
    .aw/records/plans/executed/20260713-normalize-plan-00-16ciz-jev37-normalize-plan-names-test-date-flakiness.ipd.md
    .aw/records/plans/executed/20260715-agent-comms-00-41fog-fup53-agent-comms-portable-convention.ipd.md
    .aw/records/plans/executed/20260715-assess-bugs-00-17hid-ris33-assess-bugs.ipd.md
    .aw/records/plans/executed/20260715-docassess-00-11kiq-xag35-assess-documentation.ipd.md
    .aw/records/plans/executed/20260715-docsfix-00-99rot-caz17-docs-consistency-audit-corrections.ipd.md
    .aw/records/plans/executed/20260715-install-entry-00-66nah-mix25-install-entry-point-parity-commit-and-isolation.ipd.md
    .aw/records/plans/executed/20260715-plan-set-00-10zag-tun78-plan-set-order-frontmatter.ipd.md
    .aw/records/plans/executed/20260715-unifyreadiness-00-60het-xij76-unify-readiness-verdict-vocabulary.ipd.md
    .aw/records/plans/executed/20260717-agentcont-01-82xuj-gej20-whatnext-surveyor-workflow.ipd.md
    .aw/records/plans/executed/20260717-agentcont-03-40tah-kip57-handoff-workflow-session-continuity.ipd.md
    .aw/records/plans/executed/20260717-researchprompt-02-13vuz-yom14-scaffold-agents-prompts-staging-convention.ipd.md
    .aw/records/plans/executed/20260718-purge-personal-00-17dut-naw51-purge-personal-path-and-identity-leaks.ipd.md
    .aw/records/plans/executed/20260719-local-leaks-00-64meh-mik98-local-leaks-detection-capability.ipd.md
    .aw/records/plans/executed/20260720-assess-self-00-60pub-dut65-assess-self-documentation.ipd.md
    .aw/records/plans/executed/20260721-leak-sanitizer-00-56pac-biv93-leak-sanitizer-config-wizard.ipd.md
    .aw/records/plans/executed/20260721-leaksan01-00-44roc-viz85-leak-sanitizer-agent-rewire-and-optional-install.ipd.md
    .aw/records/plans/executed/20260721-per-workflow-00-99nuk-nug29-per-workflow-argument-hint-in-command-shims.ipd.md
    .aw/records/plans/executed/20260721-prompts-local-00-67xuf-qiv52-prompts-local-quarantine-lane.ipd.md
    .aw/records/plans/executed/20260721-relrev03-00-48qev-goq99-release-review-full-release-publishes-gh-release.ipd.md
    .aw/records/plans/executed/20260721-leaksanmigrate-00-34kaf-sat81-sanitizer-engine-and-local-leaks-migration.ipd.md
    .aw/records/plans/executed/20260721-self-contained-00-18peg-mej80-self-contained-interactive-questions-convention.ipd.md
    .aw/records/plans/executed/20260721-versionres-00-74fiq-wuh11-version-resolver-match-release-tags-only.ipd.md
    .aw/records/plans/executed/20260721-whatnext-chat-00-89com-wub19-whatnext-chat-history-todowrite-save-to-todo.ipd.md
    .aw/records/plans/executed/20260722-assess-and-00-32rim-fej17-assess-and-producers-closing-artifacts-report.ipd.md
    .aw/records/plans/executed/20260722-instsafe-06-49jop-bip62-deepen-interactive-questions-convention.ipd.md
    .aw/records/plans/executed/20260722-promptclarity-00-10gag-zup17-overwrite-prompt-clarity-and-input-validation.ipd.md
    .aw/records/plans/executed/20260723-instsafe-01-61sok-nab98-install-manifest-and-managed-sections-model.ipd.md
    .aw/records/plans/executed/20260723-instsafe-02-27tex-toh34-sectioned-managed-block-for-shared-files.ipd.md
    .aw/records/plans/executed/20260723-instsafe-03-46vez-zor94-untracked-safety-convention-and-tracking-warning.ipd.md
    .aw/records/plans/executed/20260723-instsafe-04-35yap-buz59-aw-uninstall-conservative.ipd.md
    .aw/records/plans/executed/20260723-instsafe-05-29fah-yuk43-external-install-and-skills-delivery-research-spec.ipd.md
    .aw/records/plans/executed/20260723-instsafe-07-26zov-tad66-clean-delta-and-tracking-modes-design-spec.ipd.md
    .aw/records/plans/executed/20260726-phase0harness-00-29nub-ged78-conformance-harness-phase0.ipd.md
    .aw/records/plans/executed/20260726-ipdcomplete-01-63jiq-zab50-ipd-checklist-and-completion-clause.ipd.md
    .aw/records/plans/executed/20260726-ipdcomplete-02-78cug-fuv44-ipd-spec-and-always-loaded-directive.ipd.md
    .aw/records/plans/executed/20260726-plan-review-00-91qah-zox90-plan-review-scope-ledger-wording.ipd.md
    .aw/records/plans/executed/20260727-dualchk-00-81mep-net57-dual-checklist-convention-orchestrator.ipd.md
    .aw/records/plans/executed/20260727-dualchk-01-56was-fog50-ipd-template-dual-checklist.ipd.md
    .aw/records/plans/executed/20260727-dualchk-02-25dis-meb32-plan-review-dual-checklist-duties.ipd.md
    .aw/records/plans/executed/20260727-dualchk-03-47nec-beg63-ipd-spec-and-orchestrator-template.ipd.md
    .aw/records/plans/executed/20260727-two-sets-00-86dos-yiz78-two-sets-prose-quality-fixes.ipd.md
    .aw/records/plans/executed/20260727-fixprodefects-00-99bom-duf32-untrack-artifacts-prose-corrections.ipd.md
    .aw/records/plans/executed/20260727-untrackwf-00-77saw-nes48-untrack-workflow-artifacts-orchestrator.ipd.md
    .aw/records/plans/executed/20260727-untrackwf-01-94duq-qeq70-untrack-policy-code-and-docs.ipd.md
    .aw/records/plans/executed/20260727-untrackwf-02-89mep-hif44-untrack-policy-runbooks.ipd.md
    .aw/records/plans/executed/20260727-untrackwf-03-80pew-huq70-migration-tool-and-remediation.ipd.md
    .aw/records/plans/executed/20260730-researchorg-00-37yef-goc81-research-org-orchestrator.ipd.md
    .aw/records/plans/executed/20260730-researchorg-01-68zed-quq84-research-naming-and-frontmatter-contract.ipd.md
    .aw/records/plans/executed/20260730-researchorg-02-47rig-goj95-aw-research-create-tool.ipd.md
    .aw/records/plans/executed/20260730-researchorg-03-15xux-woh71-research-index-generator.ipd.md
    .aw/records/plans/executed/20260730-researchorg-04-99buv-qon76-research-rename-and-refs-tool.ipd.md
    .aw/records/plans/executed/20260730-researchorg-05-80muj-kuy33-research-archival-and-states.ipd.md
    .aw/records/plans/executed/20260730-researchorg-06-84wot-ren99-migrate-existing-research.ipd.md
    .aw/records/plans/executed/20260730-researchorg-07-37pum-jax89-scaffold-directives-and-decision-updates.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-00-35xih-cix72-ipd-structure-orchestrator.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-01-71qov-pew98-canonical-ipd-schema.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-02-90toc-wis68-ipd-lint-parser-and-state-machine.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-03-75keq-puy80-ipd-scaffold-and-sync.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-04-82gah-yof46-templates-and-spec-and-defect-fixes.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-05-92coh-vuw56-review-preflight-and-enforcement.ipd.md
    .aw/records/plans/executed/20260802-ipdstruct-06-59zev-kec56-migrate-nonterminal-and-adopt.ipd.md
    .aw/records/plans/executed/20260807-verifyexec-01-26for-jim68-thorough-execution-verification-workflow.ipd.md
    .aw/records/plans/executed/20260808-0004-00-plans-adopter-orchestrator.ipd.md
    .aw/records/plans/executed/20260808-0004-06-migrate-existing-plans.ipd.md
    .aw/records/plans/executed/20260808-0004-07-plans-scaffold-directives-decisions.ipd.md
    .aw/records/plans/executed/20260808-attnview-00-51boj-sam71-attention-view-orchestrator.ipd.md
    .aw/records/plans/executed/20260808-attnview-01-56gat-piw43-phase0-contracts-and-fixtures.ipd.md
    .aw/records/plans/executed/20260808-attnview-02-29gax-yew70-aw-specs-owner-verbs.ipd.md
    .aw/records/plans/executed/20260808-attnview-03-35pad-kik37-aw-attention-scanner.ipd.md
    .aw/records/plans/executed/20260808-attnview-04-28bug-koj86-specs-migration.ipd.md
    .aw/records/plans/executed/20260808-attnview-05-20sor-fid11-whatnext-and-ci.ipd.md
    .aw/records/plans/executed/20260808-plansadopt-01-55nib-giv64-shared-artifact-core.ipd.md
    .aw/records/plans/executed/20260808-plansadopt-02-55xiy-kof21-plan-id-in-ipd-schema.ipd.md
    .aw/records/plans/executed/20260808-plansadopt-03-35fot-yov46-plans-manifest-and-check.ipd.md
    .aw/records/plans/executed/20260808-plansadopt-04-99hab-tat12-plans-regroup-and-refs.ipd.md
    .aw/records/plans/executed/20260808-plansadopt-05-86yud-kip28-plans-shards-and-archival.ipd.md
    .aw/records/plans/executed/20260809-awlayout-00-64toz-cab64-aw-project-layout-orchestrator.ipd.md
    .aw/records/plans/executed/20260809-awlayout-01-86xag-cob92-aw-context-and-logical-roots.ipd.md
    .aw/records/plans/executed/20260809-awlayout-02-49kuw-nug28-aw-home-project-identity-and-registry.ipd.md
    .aw/records/plans/executed/20260809-awlayout-03-69qom-dod42-records-backends-and-durability.ipd.md
    .aw/records/plans/executed/20260809-awlayout-04-30yox-puv56-install-update-policy-wizard.ipd.md
    .aw/records/plans/executed/20260809-awlayout-05-74xoj-koj75-system-config-state-layout-and-ownership.ipd.md
    .aw/records/plans/executed/20260809-awlayout-06-39xaf-sop47-operational-actions-and-install-history.ipd.md
    .aw/records/plans/executed/20260809-awlayout-07-84zog-bas84-action-workflow-and-status-integration.ipd.md
    .aw/records/plans/executed/20260809-awlayout-08-20gob-kut63-producing-workflow-record-routing.ipd.md
    .aw/records/plans/executed/20260809-awlayout-09-93gof-yip19-layout-migration-rollback-and-uninstall.ipd.md
    .aw/records/plans/executed/20260809-awlayout-10-12kam-map50-clean-delta-skills-and-host-gates.ipd.md
    .aw/records/plans/executed/20260809-awlayout-11-43yum-giy61-docs-release-and-end-to-end-cutover.ipd.md
    .aw/records/plans/executed/20260810-awphysical-00-16yoq-vuc11-physical-aw-hierarchy-and-migration-orchestrator.ipd.md
    .aw/records/plans/executed/20260810-awphysical-01-80fev-xag39-physical-root-ownership-and-git-policy-contract.ipd.md
    .aw/records/plans/executed/20260810-awphysical-02-51ruf-pif99-policy-schema-and-deterministic-context-resolution.ipd.md
    .aw/records/plans/executed/20260810-awphysical-03-51bag-zas16-wizard-presets-custom-placement-and-persistence.ipd.md
    .aw/records/plans/executed/20260810-awphysical-04-69sed-biz36-canonical-system-installation-and-source-checkout-mode.ipd.md
    .aw/records/plans/executed/20260810-awphysical-05-30der-nuw11-private-companion-attachment-and-durability.ipd.md
    .aw/records/plans/executed/20260810-awphysical-06-60fit-suc20-migration-inventory-and-mapping-tools.ipd.md
    .aw/records/plans/executed/20260810-awphysical-07-22wow-kun53-transactional-migration-rollback-and-resume.ipd.md
    .aw/records/plans/executed/20260810-awphysical-08-78yov-mek85-record-producers-and-legacy-reference-cutover.ipd.md
    .aw/records/plans/executed/20260810-awphysical-09-45wis-rub42-host-adapters-and-clean-delta-integration.ipd.md
    .aw/records/plans/executed/20260810-awphysical-10-13gux-cic66-post-migration-independent-audit.ipd.md
    .aw/records/plans/executed/20260810-awphysical-11-37woq-wuq61-agent-workflows-source-repository-self-migration.ipd.md
    .aw/records/plans/executed/20260810-awphysical-12-47pav-poy86-documentation-release-and-end-to-end-acceptance.ipd.md
    .aw/records/plans/executed/20260810-clianx-01-65yeq-fup73-cli-ux-exclude-alpha-help.ipd.md
    .aw/records/plans/executed/20260812-migdispo-01-25mov-ruv81-generalize-layout-migration-dispositions-and-entrypoint.ipd.md
    .aw/records/plans/executed/20260813-backlogtier-01-91kuv-jos62-attention-visible-backlog-tier.ipd.md
    .aw/records/plans/executed/20260813-ipdexechist-01-16muj-taj22-executed-history-lint-guard.ipd.md
    .aw/records/plans/executed/20260815-2156-01-installer-rollback-same-second-backup-collision.ipd.md
    .aw/records/plans/executed/20260815-humanapproval-01-16xos-cip33-by-human-attestation.ipd.md
    .aw/records/plans/executed/20260816-agyrun-01-44pig-guc34-agy-run-executor-validator.ipd.md
    .aw/records/plans/executed/20260816-awphysical-13-34xaq-ber92-awsystem-nested-layout-reconciliation.ipd.md
    .aw/records/plans/executed/20260816-awphysical-14-56feg-jit32-migration-move-not-copy.ipd.md
    .aw/records/plans/executed/20260816-awphysical-15-62geh-jev19-fresh-install-aw-target.ipd.md
    .aw/records/plans/executed/20260816-awphysical-16-34teb-kiq95-migrate-layout-wizard.ipd.md
    .aw/records/plans/executed/20260817-1357-01-assess-bugs-leftover-remove-dataloss.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-00-66pay-bez54-orchestrator.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-01-95kiw-fiy36-record-verbs-layout-aware.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-02-63pas-vad75-shipped-docs-and-agents-md.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-03-26yus-kuz41-release-mechanics.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-04-48vax-god10-install-uninstall-migration-safety.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-05-40gog-rec76-help-docstrings-manifest-deadcode.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-06-13bes-ziw31-cwd-climb-project-root.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-07-36pus-tec43-records-taxonomy-cleanup.ipd.md
    .aw/records/plans/executed/20260817-awretrofit-08-11sap-xew23-install-scaffolder-flat.ipd.md
    .aw/records/plans/executed/20260818-awcheck-00-27van-wir12-unified-check-and-validation-engine.ipd.md
    .aw/records/plans/executed/20260818-awcheck-01-29yeq-can99-unified-check-engine-core.ipd.md
    .aw/records/plans/executed/20260818-awcheck-02-98gur-soy99-cross-tree-id6-and-setid-collision-verifier.ipd.md
    .aw/records/plans/executed/20260818-awcheck-03-30qox-yeg56-legacy-flag-stale-message-fix-and-ipd-lint-name-conformity.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-00-29fam-tiy74-aw-command-surface-redesign-noun-verb-grammar-hard-cutover.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-01-33yeg-wuk72-type-noun-vocabulary-and-cross-cutting-verb-parser-scaffolding.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-02-91fit-vez20-read-verbs-find-search-index.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-03-27sox-dad68-mutation-verbs-rename-group-archive.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-04-95sif-sek47-merge-plans-into-ipd-and-rename-list-repos-and-todo-alias.ipd.md
    .aw/records/plans/executed/20260818-awcmdsurf-05-83ruy-qas82-hard-cutover-remove-old-verbs-and-sweep-references.ipd.md
    .aw/records/plans/executed/20260818-awcolor-01-20kor-pad42-256-color-pretty-output-across-all-aw-verbs-by-default-on-tt.ipd.md
    .aw/records/plans/executed/20260818-awdoctor-00-41kiw-nuw68-aw-doctor-and-attention-view-upgrades.ipd.md
    .aw/records/plans/executed/20260818-awdoctor-01-75cam-nit71-compact-attention-board-with-urgency-and-blocking-columns.ipd.md
    .aw/records/plans/executed/20260818-awdoctor-02-71puz-not41-attention-highlights-setup-needed-and-release-blockers.ipd.md
    .aw/records/plans/executed/20260818-awdoctor-03-89ceb-jop88-aw-doctor-deep-repo-inspector.ipd.md
    .aw/records/plans/executed/20260818-awhelp-00-59yuz-mey46-help-text-and-agent-facing-ux-overhaul.ipd.md
    .aw/records/plans/executed/20260818-awhelp-01-83ruf-vec38-rewrite-terse-and-jargon-help-strings.ipd.md
    .aw/records/plans/executed/20260818-awhelp-02-14zat-xak19-verbose-non-tty-agent-help-and-arg-hungry-verb-examples.ipd.md
    .aw/records/plans/executed/20260818-awhelp-03-76voj-jip68-json-output-and-documented-exit-codes-on-read-verbs.ipd.md
    .aw/records/plans/executed/20260818-awhelparg-01-67rim-puj99-rewrite-bare-help-token-to-help-in-argv-for-natural-ux.ipd.md
    .aw/records/plans/executed/20260818-awhistory-00-79bin-qaq62-global-history-sidecar-and-inline-metadata-slimming.ipd.md
    .aw/records/plans/executed/20260818-awhistory-01-72qic-xup45-global-history-jsonl-store-and-writer-module.ipd.md
    .aw/records/plans/executed/20260818-awhistory-02-21ved-tup95-route-status-writers-to-the-sidecar-and-slim-inline-history.ipd.md
    .aw/records/plans/executed/20260818-awhistory-03-73mah-roh43-inline-to-sidecar-migration-and-record-history-read-verb.ipd.md
    .aw/records/plans/executed/20260818-awlintmulti-01-29mig-kiv20-ipd-lint-accepts-multiple-files-and-defaults-to-all-pending.ipd.md
    .aw/records/plans/executed/20260818-awmigrename-01-85dir-puc76-aw-migrate-layout-optional-rename-on-migrate-to-the-type-md.ipd.md
    .aw/records/plans/executed/20260818-awnaming-00-15wij-tox98-awnaming-orchestrator.ipd.md
    .aw/records/plans/executed/20260818-awnaming-01-41sen-cab86-grammar-and-producers.ipd.md
    .aw/records/plans/executed/20260818-awnaming-02-32yam-yop52-rename-and-docs.ipd.md
    .aw/records/plans/executed/20260818-awrelease-00-73not-nif25-releases-record-class-and-blocks-release-gate.ipd.md
    .aw/records/plans/executed/20260818-awrelease-01-74mew-caf61-create-the-releases-record-class-and-tree.ipd.md
    .aw/records/plans/executed/20260818-awrelease-02-16woy-huz66-blocks-release-gate-field-parser-setter-and-validation.ipd.md
    .aw/records/plans/executed/20260818-awrelease-03-91hiv-riw65-document-blocks-release-vs-blocked-by-in-agents-md.ipd.md
    .aw/records/plans/executed/20260818-awresearchrev-01-69waf-ris61-review-and-harden-aw-research-command-surface.ipd.md
    .aw/records/plans/executed/20260818-awretrofit-09-19puh-cus86-managed-sections-regen.ipd.md
    .aw/records/plans/executed/20260818-awretrofit-10-43xiy-mic46-install-selfheal-and-shims.ipd.md
    .aw/records/plans/executed/20260818-awselect-00-50huy-dup54-universal-selectors-and-multi-target-and-aw-show-id6-resolut.ipd.md
    .aw/records/plans/executed/20260818-awselect-01-66wem-bum45-shared-selector-resolver-module.ipd.md
    .aw/records/plans/executed/20260818-awselect-02-78gis-bod29-aw-show-resolves-records-id6-and-status-selection.ipd.md
    .aw/records/plans/executed/20260818-awuntracked-01-73qof-yec77-rename-local-lanes-to-untracked-with-catch-all-gitignore.ipd.md
    .aw/records/plans/executed/20260819-awdoctorfix-01-98fuw-xuj89-attention-board-priority-labeled-blocker-columns-with-legend.ipd.md
    .aw/records/plans/executed/20260819-awdoctorfix-02-19kug-sok50-attention-board-shows-identity-stem-by-default-long-for-full.ipd.md
    .aw/records/plans/executed/20260819-awdoctorfix-03-73zag-sew94-attention-hides-for-history-less-trees-aw-doctor-source-repo.ipd.md
    .aw/records/plans/executed/20260819-awgitignore-01-20fey-soj47-consolidate-untracked-lane-gitignore-to-a-single-framework-o.ipd.md
    .aw/records/plans/executed/20260819-awuntrackedfix-01-17muc-qib67-actually-rename-local-lanes-to-untracked-on-both-layouts-ret.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-00-98dik-bag49-high-medium-open-backlog-remediation.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-01-86gop-wik95-ship-tools-awphysical-in-the-package-so-migrate-layout-works.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-02-39tam-mey14-install-time-split-brain-layout-guard.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-04-33bom-qeh25-aw-ipd-scaffold-enforces-clustering-grammar-and-requires-set.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-05-94mub-siv99-single-aw-slash-command-namespace-over-the-workflows.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-06-81nuz-xer91-research-topic-producer-workflow-drafts-a-handoff-prompt-int.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-07-28sah-map46-verify-and-regression-test-aw-layout-inventory-walk-honors-g.ipd.md
    .aw/records/plans/executed/20260819-medhighbacklog-09-43yum-bod91-migration-uninstall-sweep-untracked-stale-agents-litter.ipd.md
    .aw/records/plans/executed/20260819-killactledger-01-47tur-kik72-replace-the-action-ledger-with-a-self-explaining-setup-repo.ipd.md
    .aw/records/plans/executed/20260820-awinstallfix-01-46buv-nup33-atomic-install-wizard-no-writes-until-final-confirm-honest-a.ipd.md
    .aw/records/plans/executed/20260820-awuiux-01-53qiy-cug95-unify-severity-labels-in-term-p14-bracketed-fixed-width-cons.ipd.md
    .aw/records/plans/executed/20260820-awuninstallfix-01-19sih-yep66-complete-uninstall-remove-orphaned-config-state-gitignore-se.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-00-24qix-sux52-agent-workflows-optimal-architecture-program.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-01-25sus-nun38-canonical-workflow-schema-and-compiler.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-02-21cut-bix47-ledger-and-evidence-record-schemas-and-requirement-freeze.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-03-83kug-ret31-append-only-tamper-evident-run-ledger-store.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-04-28sux-wog38-evidence-capture-validators-completion-predicates-and-run-in.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-05-90xip-hut79-deterministic-run-state-machine-and-single-writer-engine.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-06-73yut-sik64-bounded-step-packets-outcome-envelopes-and-human-decision-ga.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-07-85dir-qop38-retry-correction-resume-cancel-crash-recovery-and-run-lifecy.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-08-34giy-cut86-verifier-roles-clean-packet-procedures-and-corrective-routin.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-09-12qay-yap23-isolation-hierarchy-concurrency-eligibility-and-merge-revali.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-10-76nub-zeg59-host-capability-evidence-registry-and-isolated-probes.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-11-39tar-xay93-generated-skills-host-adapters-and-agy-fresh-verifier.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-12-89faf-mir88-benchmark-corpus-seeded-tasks-and-preregistered-scoring.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-13-94xef-joc65-benchmark-runners-ablations-metrics-and-reports-offline.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-14-97kak-qiy30-migration-disposition-inventory-and-shared-family-migration.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-15-87pap-gub53-complex-orchestrated-workflow-migration.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-16-20jiw-ber81-compact-workflow-migration-generated-shims-and-promotion-gat.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-17-11gur-cim71-compatibility-contract-migration-rollback-and-deprecation.ipd.md
    .aw/records/plans/executed/20260821-awoptimize-18-96bac-ruy11-documentation-security-hardening-lifecycle-fixtures-and-rele.ipd.md
    .aw/records/plans/executed/20260822-awcliux-00-95quy-mav22-aw-cli-dual-audience-output-program.ipd.md
    .aw/records/plans/executed/20260822-awcliux-01-47sun-bap46-output-mode-contract-and-renderer-boundary.ipd.md
    .aw/records/plans/executed/20260822-awcliux-02-65hid-huz45-human-tty-information-design-and-256-color-system.ipd.md
    .aw/records/plans/executed/20260822-awcliux-03-38duj-qih87-token-efficient-agent-protocol-and-evidence-receipts.ipd.md
    .aw/records/plans/executed/20260822-awcliux-04-93bek-pum61-full-command-surface-migration-and-compatibility.ipd.md
    .aw/records/plans/executed/20260822-awcliux-05-34peb-gej78-output-conformance-harness-documentation-and-rollout.ipd.md
    .aw/records/plans/executed/20260822-highpback-00-48yaq-fax80-high-priority-backlog-2026-08-22-program.ipd.md
    .aw/records/plans/executed/20260822-highpback-02-35nod-pur80-fix-agy-run-py-false-error-on-sandboxed-write-to-file-reject.ipd.md
    .aw/records/plans/executed/20260822-highpback-03-23rih-xez41-deprecation-warning-for-per-workflow-slash-command-aliases.ipd.md
    .aw/records/plans/executed/20260822-highpback-04-51zic-xuf46-empty-loading-and-error-state-ux-shared-helper-and-conventio.ipd.md
    .aw/records/plans/executed/20260822-highpback-05-30tuz-sad91-empty-and-error-state-ux-surface-wide-rollout-and-tests.ipd.md
    .aw/records/plans/executed/20260822-highpback-06-15jac-jey50-ipd-right-sizing-rubric-in-review-workflows-and-authoring-gu.ipd.md
    .aw/records/plans/executed/20260822-highpback-07-80buj-toc28-ipd-right-sizing-mechanical-lint-heuristic.ipd.md
    .aw/records/plans/executed/20260823-archiveage-01-43non-jib79-support-age-duration-grammar-and-set-cohesive-archiving-swee.ipd.md
    .aw/records/plans/executed/20260823-fixstaleindex-01-65seb-xud22-corrective-parameterized-artifact-engine-stale-research-inde.ipd.md
    .aw/records/plans/executed/20260823-autoindex-01-15teq-faw40-automatic-manifest-index-refresh-on-status-transitions-and-a.ipd.md
    .aw/records/plans/executed/20260823-doctorremedy-01-95koy-qep67-doctor-actionable-remediation-commands-and-targeted-fixes.ipd.md
    .aw/records/plans/executed/20260823-execset-00-76fow-gej87-autonomous-ipd-set-execution-program.ipd.md
    .aw/records/plans/executed/20260823-execset-01-23rak-dif40-ipd-set-graph-compiler-and-execution-manifest.ipd.md
    .aw/records/plans/executed/20260823-execset-02-76gub-rov81-deferred-questions-autonomous-decisions-and-skip-records.ipd.md
    .aw/records/plans/executed/20260823-execset-03-45veg-qep52-parallel-scheduler-worktree-integration-and-model-routing.ipd.md
    .aw/records/plans/executed/20260823-execset-04-46nuk-jop18-host-session-adapters-and-capability-gated-launchers.ipd.md
    .aw/records/plans/executed/20260823-execset-05-71dud-pis80-exec-set-workflow-skill-shims-and-conformance-tests.ipd.md
    .aw/records/plans/executed/20260823-grouptypes-01-10wuh-beg11-universal-artifact-type-support-in-aw-group.ipd.md
    .aw/records/plans/executed/20260823-indexoutput-01-69xix-ten79-enhance-aw-index-cli-output-with-path-location-change-awaren.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-00-67paw-gur83-enforce-single-ipd-lifecycle-and-scope-gates-fail-closed.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-01-84qof-noy34-own-and-regression-test-the-65seb-xud22-xdg-config-isolation-resi.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-02-74set-jog30-canonical-scope-paths-allowlist-schema-and-grandfather-polic.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-03-44xay-vis40-aw-ipd-begin-fail-closed-execution-start-receipt.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-04-93quh-zoq35-aw-ipd-finalize-atomic-terminal-transaction.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-05-62hom-hab21-finalize-two-way-scope-reconciliation-unexpected-path-reason.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-06-72vir-voh28-aw-ipd-finalize-rollback-and-failure-semantics.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-07-63mic-roq75-remove-raw-terminal-transition-bypasses-and-strengthen-histo.ipd.md
    .aw/records/plans/executed/20260823-ipdgates-08-58nug-wut16-local-pre-commit-gate-on-plan-executed-transitions-verify-fi.ipd.md
    .aw/records/plans/executed/20260823-proclint-01-14mem-zos95-detect-process-violations-in-aw-check-and-aw-doctor-untooled.ipd.md
    .aw/records/plans/executed/20260823-renametypes-01-97rez-qem49-universal-artifact-type-support-in-aw-rename.ipd.md
    .aw/records/plans/executed/20260823-shardmonth-01-14xiy-vav19-transition-cold-archival-shards-from-weekly-to-monthly-yyyym.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-00-51fim-rev61-unify-artifact-file-finding-reference-matching-and-naming-on.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-01-48foh-kop83-canonical-artifact-naming-and-filename-grammar-authority.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-02-88voj-juv93-unified-selector-to-file-resolver.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-03-68fuf-sop72-unified-reference-matcher-rewriter-and-consistent-dangling-c.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-04-66her-rov12-additive-rename-and-regroup-history-ledger-on-the-workflow-s.ipd.md
    .aw/records/plans/executed/20260823-unifyfileio-05-14fiv-cej30-enforce-filename-identity-slot-id6-uniqueness-in-aw-check-an.ipd.md
    .aw/records/plans/executed/20260824-awinstensures-01-13biq-kus49-aw-install-ensures-records-runs-directory-is-gitignored.ipd.md
    .aw/records/plans/executed/20260824-awocrunner-00-20tih-quq29-graduate-the-opencode-ipd-runner-into-the-aw-oc-command-grou.ipd.md
    .aw/records/plans/executed/20260824-awocrunner-01-43suy-vin96-extract-runipd-core-into-the-agent-workflows-package-unchang.ipd.md
    .aw/records/plans/executed/20260824-awocrunner-02-48vog-nut32-add-aw-oc-opencode-subcommand-group-dispatching-to-the-packa.ipd.md
    .aw/records/plans/executed/20260824-awocrunner-03-61put-zov60-reduce-tools-ipdrunner-runipd-to-a-thin-compatibility-shim.ipd.md
    .aw/records/plans/executed/20260824-awocrunner-04-85vak-kin57-docs-sync-and-non-blocking-backlog-for-output-normalization.ipd.md
    .aw/records/plans/executed/20260824-awrenamebug-01-47van-hiw90-fix-aw-rename-order-slug-mangle-preserve-slug-when-order-cha.ipd.md
    .aw/records/plans/executed/20260824-ipdrbugs-01-55dij-fis78-fix-correctness-bugs-in-tools-ipdrunner-ipdrunner-py.ipd.md
    .aw/records/plans/executed/20260824-ipdrunner-01-20kok-nis49-harden-ipdrunner-process-lifecycle-dependency-validation-and.ipd.md
    .aw/records/plans/executed/20260824-reslife-00-56nej-dos78-research-lifecycle-reliability-tool-owned-state-outcome-prov.ipd.md
    .aw/records/plans/executed/20260824-reslife-01-50nec-bun25-structural-unrun-detection-and-tool-advanced-drift-checked-r.ipd.md
    .aw/records/plans/executed/20260824-reslife-02-14saq-zuf57-tooled-and-validated-research-outcome-and-consumed-by-proven.ipd.md
    .aw/records/plans/executed/20260824-reslife-03-80tig-rad41-attention-and-query-surfacing-for-research-pending-and-stale.ipd.md
    .aw/records/plans/executed/20260824-runipdbugs-01-86weq-hag40-fix-runipd-dependency-execution-gating-yaml-dependency-parsi.ipd.md
    .aw/records/plans/executed/20260824-runipdwd-01-63pux-cuk99-runipd-stall-watchdog-process-group-reaping-and-mmss-idle-fo.ipd.md
    .aw/records/plans/executed/20260824-ipdblockrel-00-44yab-cuw39-ipd-blocks-release-parity-schema-setter-and-check-validation.ipd.md
    .aw/records/plans/executed/20260824-ipdblockrel-01-93kog-weq56-add-blocks-release-to-ipd-schema-recognized-fields.ipd.md
    .aw/records/plans/executed/20260824-ipdblockrel-02-17rak-qud90-aw-ipd-set-blocks-release-and-shared-setter-fix-for-plans-an.ipd.md
    .aw/records/plans/executed/20260824-ipdblockrel-03-98koc-jeh15-aw-check-validates-plan-blocks-release-and-attention-surfaci.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-00-46ked-goh98-layered-defense-in-depth-for-reliable-agent-process-adherenc.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-01-58zug-boj19-phase-0-threat-model-assurance-classes-invariant-catalog-and.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-02-80raw-xed61-phase-1-versioned-policy-schema-and-shared-aw-check-format-j.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-03-36kuv-gah99-phase-2-atomic-aw-work-test-commit-finish-primitives-that-pr.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-04-15joj-tuk98-phase-3-event-derived-lifecycle-state-and-declared-file-scop.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-05-26xoc-nix32-phase-4-local-git-hooks-that-call-the-shared-checker-and-emi.ipd.md
    .aw/records/plans/executed/20260825-agentadhere-06-67yog-gaj47-phase-5-required-ci-and-protected-branch-enforcement-running.ipd.md
    .aw/records/plans/executed/20260825-beginscope-01-28deh-wed69-scope-aw-ipd-begin-baseline-dirty-check-to-the-plan-scope-pa.ipd.md
    .aw/records/plans/executed/20260825-bklggrad-00-18wix-naw92-backlog-release-gate-graduation-guard-a-blocking-backlog-ite.ipd.md
    .aw/records/plans/executed/20260825-bklggrad-01-70jiq-dep36-from-backlog-link-field-schema-recognition-on-ipds-and-backl.ipd.md
    .aw/records/plans/executed/20260825-bklggrad-02-67tam-vom76-shared-close-legitimacy-predicate-aw-backlog-set-done-fails.ipd.md
    .aw/records/plans/executed/20260825-bklggrad-03-98jiv-doc30-optional-opt-in-pre-commit-hook-wired-by-aw-install-that-ref.ipd.md
    .aw/records/plans/executed/20260825-installerskill-00-91tec-fiq34-wire-skill-package-emission-into-the-installer-run-path-acro.ipd.md
    .aw/records/plans/executed/20260825-installerskill-01-53yiv-suy70-emit-skill-package-adapter-bundle-from-install-all-across-ho.ipd.md
    .aw/records/plans/executed/20260825-runnernorm-00-55kaz-niv97-normalize-runner-interactive-output-and-graduate-remaining-t.ipd.md
    .aw/records/plans/executed/20260825-runnernorm-01-39how-yos11-extract-runipd-render-event-palette-heartbeat-into-a-shared.ipd.md
    .aw/records/plans/executed/20260825-runnernorm-02-22kiq-nok90-graduate-agy-run-sessions-view-and-pwatch-under-the-packaged.ipd.md
    .aw/records/plans/executed/20260825-selfcommit-00-95gak-xap67-records-mutating-commands-offer-to-commit-their-own-path-sco.ipd.md
    .aw/records/plans/executed/20260825-selfcommit-01-53mof-hab56-shared-commit-what-i-changed-helper-path-scoped-tty-gated-no.ipd.md
    .aw/records/plans/executed/20260825-selfcommit-02-48puy-fir16-adopt-the-self-commit-helper-across-aw-archive-group-rename.ipd.md
    .aw/records/plans/executed/20260826-specid6-01-88div-fin86-spec-id6-filenames-producer-emits-id6-clustered-names-checke.ipd.md
    .aw/records/plans/executed/20260827-driverfin-00-48zeb-vec94-aw-oc-agy-run-self-finalize-each-verified-ipd-and-isolate-ea.ipd.md
    .aw/records/plans/executed/20260827-driverfin-01-66daj-moq38-driver-self-finalizes-run-aw-ipd-begin-before-and-aw-ipd-fin.ipd.md
    .aw/records/plans/executed/20260827-driverfin-02-66saz-vam85-per-run-worktree-isolation-execute-each-ipd-in-its-own-git-w.ipd.md
    .aw/records/plans/executed/20260827-driverfin-03-82nuk-gez99-fail-closed-dirty-tree-integration-guard-and-merge-back-conf.ipd.md
    .aw/records/plans/executed/20260827-ipddeps-00-60pij-yek64-cross-ipd-dependency-tracking-mandatory-id6-grounded-item-de.ipd.md
    .aw/records/plans/executed/20260827-ipddeps-01-90sut-kay64-item-dependencies-schema-field-grammar-and-aw-ipd-dependenci.ipd.md
    .aw/records/plans/executed/20260827-ipddeps-02-75zec-yag10-shared-dependency-graph-predicate-and-check-ipd-dependency-r.ipd.md
    .aw/records/plans/executed/20260827-ipddeps-03-50neb-bam59-opt-in-commit-scoped-ipd-dependency-statement-gate-hook-dele.ipd.md
    .aw/records/plans/executed/20260827-rstodo-00-98saj-tan65-rename-research-status-intake-todo-intuitive-you-still-need.ipd.md
    .aw/records/plans/executed/20260827-rstodo-01-28fuq-tuh32-rename-the-intake-status-token-to-todo-across-the-research-c.ipd.md
    .aw/records/plans/executed/20260827-rstodo-02-47xis-hib92-migrate-existing-on-disk-research-docs-status-intake-todo-an.ipd.md
    .aw/records/plans/executed/20260827-xprio-00-58wim-vaw79-uniform-priority-field-low-medium-high-across-research-plans.ipd.md
    .aw/records/plans/executed/20260827-xprio-01-11het-haw85-add-recognized-but-optional-priority-to-the-ipd-schema-plus.ipd.md
    .aw/records/plans/executed/20260827-xprio-02-13ruc-ras65-add-priority-to-the-spec-contract-plus-aw-specs-set-and-atte.ipd.md
    .aw/records/plans/executed/20260827-xprio-03-60yij-guw98-add-priority-to-the-research-frontmatter-contract-plus-aw-re.ipd.md
    .aw/records/plans/executed/20260828-assessdocs-01-44zad-yox68-assess-documentation-fixes-correct-inaccurate-readme-contrib.ipd.md
    .aw/records/plans/executed/20260828-graduatetools-01-11zus-yis15-graduate-tools-agy-run-py-to-packaged-aw-agy-exec-non-collid.ipd.md
    .aw/records/plans/executed/20260828-tabcomp-00-94sud-cud43-comprehensive-shell-tab-completion-for-aw-across-bash-zsh-fi.ipd.md
    .aw/records/plans/executed/20260828-tabcomp-01-24yir-dig71-tab-completion-for-the-aw-cli-across-bash-zsh-fish-with-dyna.ipd.md
    .aw/records/plans/executed/20260828-tabcomp-02-80nox-tuj41-integrate-tab-completion-into-aw-install-wizard-and-cli-setu.ipd.md
    .aw/records/plans/executed/20260828-tabcomp-03-70cof-bud50-drop-in-auto-discovery-installation-wizard-integration-and-c.ipd.md
    .aw/records/plans/executed/20260828-wtiso-01-24waj-qug12-phase-0-freeze-state-taxonomy-characterization-and-adversari.ipd.md
    .aw/records/plans/executed/20260828-wtiso-07-66moy-pap31-phase-6-optional-os-sandbox-hard-enforcement-profile-host-ca.ipd.md
    .aw/records/plans/executed/20260829-awreleases-01-31sem-gud71-add-aw-releases-owner-verb-to-inspect-and-list-release-recor.ipd.md
    .aw/records/plans/executed/20260829-bkclose-01-12mer-tig48-the-runner-closes-a-backlog-item-when-it-executes-the-last-p.ipd.md
    .aw/records/plans/executed/20260829-bklgrad-01-34fux-siv85-backlog-graduated-status-plus-the-graduate-implement-execute.ipd.md
    .aw/records/plans/executed/20260829-cfgverbs-01-44cod-gik24-cli-verbs-aw-config-get-set-and-show-with-typed-schema-regis.ipd.md
    .aw/records/plans/executed/20260829-cfgverbs-02-81xiv-wuw27-cli-verbs-aw-config-add-remove-show-var-and-is-in-with-conf.ipd.md
    .aw/records/plans/executed/20260829-coauthor-01-92hez-vux13-installed-agent-contract-must-state-the-checkout-is-shared-a.ipd.md
    .aw/records/plans/executed/20260829-fullauto-01-62haf-ser76-structured-readiness-field-replaces-prose-matching-in-the-fu.ipd.md
    .aw/records/plans/executed/20260829-gatestale-01-85rer-biz97-a-terminal-plans-leaked-begin-receipt-must-not-drive-the-com.ipd.md
    .aw/records/plans/executed/20260829-lanename-01-41qum-pew47-finish-the-local-untracked-lane-rename-in-agent-facing-prose.ipd.md
    .aw/records/plans/executed/20260829-laneorphan-01-72voq-qan62-lane-allocation-adopts-or-attempt-scopes-instead-of-hard-fai.ipd.md
    .aw/records/plans/executed/20260829-lanetruth-00-81toc-jar90-runner-truth-alignment-the-runner-must-consume-what-the-repo.ipd.md
    .aw/records/plans/executed/20260829-lanetruth-01-22dup-cut82-make-a-nested-aw-in-a-lane-run-the-drivers-own-tooling-not-t.ipd.md
    .aw/records/plans/executed/20260829-lanetruth-02-38pot-jir54-scope-begins-dirty-gate-to-the-tree-the-turn-will-actually-e.ipd.md
    .aw/records/plans/executed/20260829-lanetruth-03-65buj-xek44-runner-preflight-must-consume-the-shared-item-dependencies-p.ipd.md
    .aw/records/plans/executed/20260829-ocsync-01-59tey-sor38-aw-oc-update-models-config-driven-model-pricing-sync-for-ope.ipd.md
    .aw/records/plans/executed/20260829-promptmint-01-99xuj-yas97-aw-prompts-new-mints-a-conforming-staged-prompt-and-the-rese.ipd.md
    .aw/records/plans/executed/20260829-reposcfg-01-39teb-heg41-migrate-user-config-schema-to-nested-repos-hierarchy-with-au.ipd.md
    .aw/records/plans/executed/20260829-revgate-01-57mir-sis78-typed-review-findings-artifact-review-facet-and-the-findings.ipd.md
    .aw/records/plans/executed/20260829-revgate-02-12qof-dog93-unfixed-findings-at-or-above-the-threshold-must-carry-a-bloc.ipd.md
    .aw/records/plans/executed/20260829-revgate-03-98det-qay16-block-dependents-of-a-plan-carrying-unresolved-gating-findin.ipd.md
    .aw/records/plans/executed/20260829-revgate-04-68sif-zek41-record-self-resolved-decisions-in-the-review-artifact-so-a-w.ipd.md
    .aw/records/plans/executed/20260829-collapseawrun-01-74koy-sar61-collapse-run-inspection-under-aw-runs-and-retire-the-aw-run.ipd.md
    .aw/records/plans/executed/20260829-runprofile-00-17yar-jow69-named-runner-profiles-and-collision-safe-run-as-dispatch.ipd.md
    .aw/records/plans/executed/20260829-runprofile-01-55mur-nob14-versioned-user-local-runner-profile-schema-and-resolution.ipd.md
    .aw/records/plans/executed/20260829-runprofile-02-83goj-huj21-opencode-profile-management-wizard-and-model-selector.ipd.md
    .aw/records/plans/executed/20260829-runprofile-03-10kok-jaw79-opencode-runner-model-variant-profile-and-durable-state-inte.ipd.md
    .aw/records/plans/executed/20260829-runprofile-04-95fox-tew89-host-neutral-run-as-dispatch-and-default-runner-routing.ipd.md
    .aw/records/plans/executed/20260829-runprofile-05-63fit-mey99-setup-wizard-integration-documentation-and-full-regression-p.ipd.md
    .aw/records/plans/executed/20260829-runstale-01-91may-fit23-read-time-liveness-projection-aw-runs-must-not-report-a-dead.ipd.md
    .aw/records/plans/executed/20260829-runstatus-01-71joj-deh77-live-sticky-statusline-for-runner-terminal-streaming.ipd.md
    .aw/records/plans/executed/20260829-runstop-00-97gob-hif73-runner-graceful-quit-protocol-adopt-spec-62zek-fof27.ipd.md
    .aw/records/plans/executed/20260829-runstop-01-70pef-tuz48-phase-0-the-shared-clean-shutdown-routine-reap-tree-release.ipd.md
    .aw/records/plans/executed/20260829-runstop-02-82say-nef23-phase-1-durable-monotonic-stop-request-flag-and-the-cooperat.ipd.md
    .aw/records/plans/executed/20260829-runstop-03-35rur-kez78-phase-2-levels-1-and-2-stop-after-call-stop-after-set-at-bet.ipd.md
    .aw/records/plans/executed/20260829-runstop-04-37ker-yiy32-phase-3-level-3-stop-now-at-the-next-observed-safe-checkpoin.ipd.md
    .aw/records/plans/executed/20260829-runstop-05-77jas-ceg78-phase-4-level-4-stop-now-force-with-unknown-outcome-and-resu.ipd.md
    .aw/records/plans/executed/20260829-runstop-06-13tig-nuq61-phase-5-trigger-ux-escalating-sigint-sigterm-and-the-aw-oc-a.ipd.md
    .aw/records/plans/executed/20260829-rununify-00-25fuk-xir76-unify-the-two-host-runners-onto-one-shared-runner-library-ph.ipd.md
    .aw/records/plans/executed/20260829-scopeattrib-01-47wew-dam97-finalize-attributes-only-paths-this-execution-owns-not-every.ipd.md
    .aw/records/plans/executed/20260829-stallfp-01-18wuv-bus80-stop-killing-healthy-turns-count-subagent-progress-toward-th.ipd.md
    .aw/records/plans/executed/20260829-terseout-01-81tiz-kob61-make-coding-agent-reporting-concise-across-opencode-agy-code.ipd.md
    .aw/records/plans/executed/20260829-testinvoke-01-39qem-qod93-tell-agents-to-run-the-suite-bare-never-n0-or-an-extra-q.ipd.md
    .aw/records/plans/executed/20260829-testinvoke-02-22pex-wap59-fix-tests-that-assert-against-live-repo-state-instead-of-a-f.ipd.md
    .aw/records/plans/executed/20260829-ttywedge-01-93vic-moj70-nested-aw-subprocesses-must-never-inherit-a-tty-and-finalize.ipd.md
    .aw/records/plans/executed/20260829-wkindname-00-93sok-geg93-one-work-nature-field-name-across-backlog-plans-and-specs.ipd.md
    .aw/records/plans/executed/20260829-wkindname-01-76ben-hen46-rename-backlog-s-kind-field-to-work-kind-and-migrate-the-exi.ipd.md
    .aw/records/plans/executed/20260829-wkindname-02-78dur-sej19-add-the-recognized-but-optional-work-kind-field-to-ipds-and.ipd.md
    .aw/records/plans/executed/20260830-attcompact-01-18tiz-pin40-compact-attention-board-layout-with-continuous-sections-and.ipd.md
    .aw/records/plans/executed/20260830-attdetails-01-98coh-xep92-add-details-flag-to-aw-attention-to-surface-item-summary-and.ipd.md
    .aw/records/plans/executed/20260830-atttype-01-52goz-ror99-add-type-flag-to-aw-attention-for-single-and-multi-type-arti.ipd.md
    .aw/records/plans/executed/20260830-attux-01-14pen-rav73-deduplicate-release-blockers-move-setup-notice-and-legend-to.ipd.md
    .aw/records/plans/executed/20260830-boxstat-01-76tep-dam49-boxed-rounded-border-statusline-layout-with-split-token-metr.ipd.md
    .aw/records/plans/executed/20260830-boxstat-02-72fud-set62-statusline-column-layout-with-action-and-artifact-category-a.ipd.md
    .aw/records/plans/executed/20260830-exittbl-01-62wed-ruq88-formatted-exit-summary-table-for-runner-with-metrics-and-sig.ipd.md
    .aw/records/plans/executed/20260830-hostcap-01-39bij-ram60-extend-the-shipped-sandbox-capability-contract-with-the-runn.ipd.md
    .aw/records/plans/executed/20260830-locksafe-01-22pik-raj19-one-cross-platform-file-lock-via-filelock-replacing-every-ra.ipd.md
    .aw/records/plans/executed/20260830-runcodes-01-68nec-ber27-the-deterministic-run-finding-code-vocabulary-over-the-shipp.ipd.md
    .aw/records/plans/executed/20260830-runmixed-01-32dap-xoq69-the-mixed-type-confirmation-gate-and-the-runner-facing-selec.ipd.md
    .aw/records/plans/executed/20260830-runtrail-01-38huh-fuv41-immutable-aw-run-and-aw-item-commit-trailers-on-the-shipped.ipd.md
    .aw/records/plans/executed/20260830-sessrot-01-37dej-rem31-rotate-sessions-after-max-items-per-session-to-prevent-conte.ipd.md
    .aw/records/plans/executed/20260830-timefmt-01-56xaf-pem73-elapsed-time-formatting-in-statusbar-and-resume-starting-tim.ipd.md
    .aw/records/plans/executed/20260831-apprvguard-01-90cig-mux28-aw-set-approved-must-refuse-a-plan-whose-newest-review-verdi.ipd.md
    .aw/records/plans/executed/20260831-novalnomerge-01-16yut-com62-decouple-self-finalize-from-the-verifier-turn-and-earn-integ.ipd.md
    .aw/records/plans/executed/20260831-resumedupe-01-66cav-sud16-route-a-resumed-turn-whose-lane-already-holds-its-work-to-ve.ipd.md
    .aw/records/plans/executed/20260831-setgraph-01-79wej-qag52-parse-the-orchestrator-child-table-robustly-instead-of-silen.ipd.md
    .aw/records/plans/executed/20260831-worksequence-01-80bup-tip78-rename-attention-to-aw-next-and-add-an-explicit-order-by-inc.ipd.md
    .aw/records/plans/executed/20260901-ctlroot-01-17sat-dow46-anchor-control-state-on-the-checkout-not-the-cwd-close-dh0un.ipd.md
    .aw/records/plans/executed/20260901-findpaths-01-24zir-tud98-update-cli-output-contract-and-aw-find-to-emit-plain-token-e.ipd.md
    .aw/records/plans/executed/20260901-lanectn-00-10rub-kiy41-worker-lane-containment-adopt-spec-50wuq-buw14.ipd.md
    .aw/records/plans/executed/20260901-lanectn-01-10zif-ruz32-lane-relative-prompt-and-closed-loop-submission-collection.ipd.md
    .aw/records/plans/executed/20260901-lanectn-02-43qeb-fip42-lane-input-materialization-with-a-sealed-manifest-and-clean.ipd.md
    .aw/records/plans/executed/20260901-lanectn-03-39ror-suw71-per-host-permission-posture-and-driver-side-turn-bounds.ipd.md
    .aw/records/plans/executed/20260901-lanectn-04-63tes-sec10-bounded-missing-input-repair-without-original-checkout-acces.ipd.md
    .aw/records/plans/executed/20260901-lanectn-05-92vuf-rav62-retention-preserve-a-lane-holding-unclassifiable-content.ipd.md
    .aw/records/plans/executed/20260901-lanectn-06-25zuw-vic93-shared-containment-predicates-and-their-fail-loud-discipline.ipd.md
    .aw/records/plans/executed/20260901-ocvariant-01-51hit-hoh42-add-variant-flag-to-aw-oc-run-for-forwarding-model-reasoning.ipd.md
    .aw/records/plans/executed/20260901-wslayout-00-60vaf-qeb84-unified-workspace-hierarchy-and-install-time-layout-emission.ipd.md
    .aw/records/plans/executed/20260901-wslayout-01-83hon-gez78-core-layout-model-and-json-schema-in-layout-py.ipd.md
    .aw/records/plans/executed/20260901-wslayout-02-26het-gif24-consolidate-artifact-types-py-and-selectors-py-into-layout-m.ipd.md
    .aw/records/plans/executed/20260901-wslayout-03-83doy-ziw59-consolidate-record-producers-py-and-project-schema-py-into-l.ipd.md
    .aw/records/plans/executed/20260901-wslayout-04-40dub-tam60-install-time-layout-json-and-schema-emission-in-engine-py.ipd.md
    .aw/records/plans/executed/20260901-wslayout-05-97hag-wup16-add-aw-layout-cli-command-and-workspace-health-check-rule.ipd.md
    .aw/records/plans/executed/20260903-runcodes-02-81bor-guv86-unverifiable-ok-aggregate-neutrality-within-its-two-spec-con.ipd.md
    .aw/records/plans/executed/20260903-runcodes-03-40wot-beh99-bounds-check-the-retry-budget-at-the-spec-s-0-10-on-the-ship.ipd.md
    .aw/records/plans/executed/20260903-runflags-01-59reh-rip26-wire-the-spec-2-1-run-flag-surface-onto-both-host-runners.ipd.md
    .aw/records/plans/executed/20260903-runorder-01-88ruy-joy12-honor-the-operator-s-typed-run-order-and-announce-every-reor.ipd.md
    .aw/records/plans/executed/20260903-rununify-01-86vog-wib51-delete-the-already-extracted-re-forks-and-make-the-anti-re-f.ipd.md
    .aw/records/plans/executed/20260903-rununify-02-46fix-faq80-extract-the-34-common-symbols-into-a-shared-runner-library-p.ipd.md
    .aw/records/plans/executed/20260904-revsweep-01-91kat-jer88-document-the-reviews-selector-and-add-the-aw-host-review-ali.ipd.md
    .aw/records/plans/executed/20260904-revsweep-02-51hac-gij23-one-shared-needs-review-predicate-and-the-draft-admission-ga.ipd.md
    .aw/records/plans/executed/20260904-revsweep-03-63dan-juy45-make-the-review-record-artifact-neutral-with-subject-id-and.ipd.md
    .aw/records/plans/executed/20260904-revsweep-04-27xuw-yag50-spec-review-and-the-attested-to-review-to-reviewed-transitio.ipd.md
    .aw/records/plans/executed/20260904-revsweep-05-22mut-gek28-rename-the-plan-named-review-gating-predicates-to-subject-ne.ipd.md
    .aw/records/plans/executed/20260905-runprofile-06-82zeg-mic81-let-the-verifier-turn-resolve-its-own-profile.ipd.md
    .aw/records/plans/executed/20260905-skilldigest-01-64pew-gep81-remove-the-per-package-verify-digest-py-scripts-and-prove-th.ipd.md
    .aw/records/plans/executed/20260906-attorder-01-37koz-zup17-multi-attribute-sorting-and-tty-table-sort-preservation-in-a.ipd.md
    .aw/records/plans/executed/20260906-attorderfix-01-41zuh-jis34-honor-explicit-ordering-in-the-non-colored-attention-board-a.ipd.md
    .aw/records/plans/executed/20260906-hostdefault-01-72pas-xoz18-move-the-verification-default-into-the-per-host-runner-regis.ipd.md
    .aw/records/plans/executed/20260906-hostdefault-02-56hip-xaj94-wire-the-resolved-verification-decision-into-both-host-drive.ipd.md
    .aw/records/plans/executed/20260906-idxuntrack-01-84yew-xut70-stop-committing-the-generated-index-manifests-while-keeping.ipd.md
    .aw/records/plans/executed/20260906-idxuntrack-02-65sib-toz42-untrack-the-four-generated-index-manifests-and-reconcile-sta.ipd.md
    .aw/records/plans/executed/20260906-integpath-00-73rur-yux63-make-the-lane-to-main-integration-path-survive-transient-con.ipd.md
    .aw/records/plans/executed/20260906-integpath-01-78yow-woc65-teach-the-executed-transition-gate-to-recognize-a-legitimate.ipd.md
    .aw/records/plans/executed/20260906-integpath-02-56pah-vup83-extract-the-integration-refusal-and-dirty-overlap-check-into.ipd.md
    .aw/records/plans/executed/20260906-integpath-03-23cok-mih99-add-the-integration-deferral-ladder-so-transient-dirt-does-n.ipd.md
    .aw/records/plans/executed/20260906-integpath-04-44wux-qiz50-add-an-integrate-verb-and-make-resume-merge-finished-lanes-i.ipd.md
    .aw/records/plans/executed/20260906-orchretire-00-37sah-piw87-runner-owned-orchestrator-retirement-adopt-spec-95mon-hep29.ipd.md
    .aw/records/plans/executed/20260906-orchretire-01-76tud-dat71-the-shared-on-disk-set-completeness-decision-predicate.ipd.md
    .aw/records/plans/executed/20260906-orchretire-02-69sir-fof11-the-runner-owned-orchestrator-retirement-transition.ipd.md
    .aw/records/plans/executed/20260906-orchretire-03-74son-qip74-wire-both-host-dispatch-paths-and-correct-the-documented-cla.ipd.md
    .aw/records/plans/executed/20260906-runsverify-01-73zub-veb62-refuse-an-unresolvable-aw-runs-target-instead-of-silently-re.ipd.md
    .aw/records/plans/executed/20260906-scopeattr-01-70fuq-nos46-attribute-a-scope-audit-to-the-execution-s-own-commits-inste.ipd.md
    .aw/records/plans/executed/20260906-streamfmt-01-78jim-foc28-structured-live-event-stream-formatting-and-verbosity-tiers.ipd.md
    .aw/records/plans/executed/20260906-sysproto-01-94rof-nav89-suppress-synthetic-system-protocol-messages-in-run-streams.ipd.md
    .aw/records/plans/executed/20260907-depreview-01-79boq-raf31-read-a-dependency-target-s-status-field-instead-of-its-direc.ipd.md
    .aw/records/plans/executed/20260907-dirtybase-01-28wun-bip93-guard-the-ungated-dirty-base-cases-43qeb-fip42-leaves-open-untrac.ipd.md
    .aw/records/plans/executed/20260907-durablecapture-01-77fuj-dij49-require-a-durable-carrier-for-an-unfixed-defect-an-ipd-names.ipd.md
    .aw/records/plans/executed/20260907-integpath-05-85zop-yaj88-verify-the-whole-set-against-both-measured-incidents-and-rec.ipd.md
    .aw/records/plans/executed/20260907-mergedirty-01-41yob-jav30-widen-the-pre-merge-dirty-check-to-every-path-the-merge-woul.ipd.md
    .aw/records/plans/executed/20260907-orchprobe-00-40von-vez38-detect-and-surface-orchestrator-only-work-that-the-runner-wo.ipd.md
    .aw/records/plans/executed/20260907-orchprobe-01-47sav-zer94-surface-a-per-item-refusal-reason-and-its-remedy-in-the-run.ipd.md
    .aw/records/plans/executed/20260907-orchprobe-02-69qiw-huk95-cache-an-orchestrator-probe-verdict-against-a-content-digest.ipd.md
    .aw/records/plans/executed/20260907-orchprobe-03-53heq-pic48-probe-every-queued-orchestrator-for-uncovered-work-before-th.ipd.md
    .aw/records/plans/executed/20260907-specvis-01-93gar-yeh27-announce-declared-spec-edits-on-both-hosts-at-run-start-and.ipd.md
    .aw/records/plans/executed/20260907-streamfx-01-27ron-vic88-align-think-prefix-and-remove-redundant-stream-status-glyphs.ipd.md
    .aw/records/plans/executed/20260907-streamfx-02-99soh-rod91-compact-stream-prefixes-merge-reason-into-think-rename-subag.ipd.md
    .aw/records/plans/executed/20260908-actmodel-01-20jej-fom75-decide-the-unit-a-model-attaches-to-before-building-per-acti.ipd.md
    .aw/records/plans/executed/20260908-actorparen-01-58vog-kom81-reject-an-unparseable-actor-at-the-setter-instead-of-wedging.ipd.md
    .aw/records/plans/executed/20260908-auditshare-01-64bof-puw74-extract-the-run-viewer-artifact-audit-into-one-shared-module.ipd.md
    .aw/records/plans/executed/20260908-awinbox-01-61soy-seh38-add-aw-adopt-to-file-a-raw-inbox-drop-into-a-typed-records-t.ipd.md
    .aw/records/plans/executed/20260908-awinbox-02-13not-xay60-count-waiting-aw-inbox-drops-in-aw-attention-by-listing-the.ipd.md
    .aw/records/plans/executed/20260908-bklgkind-01-90var-rek28-give-aw-backlog-set-the-work-kind-and-priority-setters-its-p.ipd.md
    .aw/records/plans/executed/20260908-commitguard-00-23rec-dem11-commit-path-safety-wire-the-existing-gates-and-make-the-tool.ipd.md
    .aw/records/plans/executed/20260908-commitguard-01-99gid-nim11-wire-the-four-unwired-gates-and-install-the-missing-pre-push.ipd.md
    .aw/records/plans/executed/20260908-commitguard-02-52qoz-biz65-add-a-plan-less-aw-commit-and-land-the-ruled-must-wording.ipd.md
    .aw/records/plans/executed/20260908-defreport-01-33har-xoy25-require-an-affirmative-or-negative-defect-report-from-every.ipd.md
    .aw/records/plans/executed/20260908-depblock-01-50fog-jax22-distinguish-not-ready-yet-from-can-never-be-ready-so-a-trans.ipd.md
    .aw/records/plans/executed/20260908-depclosure-01-67kox-kak36-build-the-with-dependencies-transitive-closure-expansion-bef.ipd.md
    .aw/records/plans/executed/20260908-depverb-01-89duq-jac70-refuse-a-dangling-dependency-target-pre-write-and-add-a-remo.ipd.md
    .aw/records/plans/executed/20260908-discclass-01-15gog-puf24-classify-a-run-record-versus-artifact-difference-by-directio.ipd.md
    .aw/records/plans/executed/20260908-durablecapture-02-23nez-zab52-scan-the-releases-tree-the-attention-contract-already-declar.ipd.md
    .aw/records/plans/executed/20260908-durablecapture-03-54nir-rav74-close-the-todo-md-trap-so-work-written-there-cannot-vanish-a.ipd.md
    .aw/records/plans/executed/20260908-finalback-01-77tin-nad45-send-a-refused-finalize-back-to-the-same-agent-with-the-gate.ipd.md
    .aw/records/plans/executed/20260908-findtier-01-59pij-juz99-add-a-filename-first-tier-to-aw-find-as-a-candidate-filter-u.ipd.md
    .aw/records/plans/executed/20260908-findtier-02-35gic-teh45-report-every-record-whose-declared-id-or-set-is-absent-from.ipd.md
    .aw/records/plans/executed/20260908-gatejrnl-01-43paf-tox43-stop-the-executed-transition-gate-firing-on-a-follow-up-edit.ipd.md
    .aw/records/plans/executed/20260908-gatepin-01-84rek-jar51-pin-the-approval-gate-corpus-test-to-named-id6s-so-a-legitim.ipd.md
    .aw/records/plans/executed/20260908-graduate-00-54kig-mav63-show-what-a-source-already-graduated-to-before-authoring-ano.ipd.md
    .aw/records/plans/executed/20260908-graduate-01-99sur-pad41-report-every-existing-plan-for-a-source-before-a-tenth-is-au.ipd.md
    .aw/records/plans/executed/20260908-graduate-02-26jis-der60-make-a-spec-or-backlog-selector-reachable-for-the-plan-actio.ipd.md
    .aw/records/plans/executed/20260908-groupord-01-23tub-baq26-preserve-each-plan-order-in-aw-group-the-way-aw-rename-alrea.ipd.md
    .aw/records/plans/executed/20260908-hardreach-01-36riy-guj55-give-the-hardened-execution-profile-a-request-path-or-record.ipd.md
    .aw/records/plans/executed/20260908-hookretry-01-55qih-yed22-retry-once-inside-the-isolated-commit-when-a-hook-rewrote-ou.ipd.md
    .aw/records/plans/executed/20260908-id6integ-01-33tem-rom28-mint-id6-against-the-unified-inventory-and-close-d140-s-decl.ipd.md
    .aw/records/plans/executed/20260908-id6integ-02-87muw-vax54-surface-an-id6-collision-on-the-lookup-surfaces-instead-of-r.ipd.md
    .aw/records/plans/executed/20260908-idcapture-01-66vip-yit47-bound-identity-extraction-to-the-metadata-region-so-a-quoted.ipd.md
    .aw/records/plans/executed/20260908-instdiff-01-42bin-bok55-show-generated-skill-members-in-aw-install-diff-so-the-previ.ipd.md
    .aw/records/plans/executed/20260908-integearn-03-20bon-pen51-ask-the-agent-to-adjudicate-a-failing-suite-instead-of-refus.ipd.md
    .aw/records/plans/executed/20260908-integearn-04-98xit-miy78-report-a-run-whose-work-never-landed-as-not-done-in-red-from.ipd.md
    .aw/records/plans/executed/20260908-integearn-05-35yok-xib64-give-the-adjudicating-agent-a-parallel-pre-work-suite-baseli.ipd.md
    .aw/records/plans/executed/20260908-lanestrand-01-28har-haj56-report-every-stranded-lane-in-aw-attention-and-fail-its-chec.ipd.md
    .aw/records/plans/executed/20260908-lcpolicy-01-70pim-wob95-specify-the-lifecycle-automation-policy-before-any-verb-impl.ipd.md
    .aw/records/plans/executed/20260908-ledgerhonest-01-95ney-jux46-say-plainly-that-no-driver-run-writes-a-ledger-instead-of-re.ipd.md
    .aw/records/plans/executed/20260908-lintreach-01-54vor-paz95-run-the-ipd-lint-family-from-the-repo-wide-sweep-so-a-lint-r.ipd.md
    .aw/records/plans/executed/20260908-nogitmsg-01-88jas-biy10-offer-the-install-when-the-no-project-message-lands-in-a-git.ipd.md
    .aw/records/plans/executed/20260908-nopush-01-60baj-rag88-decide-what-run-no-push-enforcement-means-before-binding-it.ipd.md
    .aw/records/plans/executed/20260908-rcptstale-01-45feg-toh77-decide-what-a-frozen-begin-base-means-once-main-has-moved-an.ipd.md
    .aw/records/plans/executed/20260908-rdattest-02-92muw-hih25-make-the-auto-approve-predicate-require-the-review-evidence.ipd.md
    .aw/records/plans/executed/20260908-retrytier-01-16yut-dam79-add-the-repository-policy-tier-of-the-retry-budget-precedenc.ipd.md
    .aw/records/plans/executed/20260908-retrywire-01-71kiv-tin73-spend-the-frozen-retry-budget-on-a-retryable-failure-so-the.ipd.md
    .aw/records/plans/executed/20260908-reverify-01-35zuz-baj30-run-the-existing-verifier-prompt-against-an-already-executed.ipd.md
    .aw/records/plans/executed/20260908-roleadv-01-36res-fev61-state-the-runner-owns-begin-finalize-role-at-turn-start-inst.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-00-97kar-sop54-run-analytics-telemetry-cache-spa-and-data-sharing-orchestra.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-01-83xuk-zow83-canonical-run-root-analytics-namespace-and-discovery-isolati.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-02-50muk-wav49-privacy-safe-incremental-per-run-analytics-cache.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-03-17far-cah71-cross-host-resource-telemetry-schema-collector-and-sampling.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-04-94zat-fuk31-opencode-and-agy-runner-telemetry-lifecycle-integration.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-05-82mav-yiq42-normalized-run-ingestion-fact-schema-and-conservation-checks.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-06-84sok-jay26-activity-taxonomy-effective-dated-pricing-statistics-and-fin.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-07-96suf-foz50-self-contained-offline-analytics-spa-and-report-bundle.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-08-34mub-hud84-agent-friendly-aw-runs-analyze-and-query-interface.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-09-75yig-dek22-sanitized-export-explicit-submission-and-setup-wizard-contro.ipd.md
    .aw/records/plans/executed/20260908-runanalytics-10-65yax-tep37-integration-fixtures-documentation-packaging-and-regression.ipd.md
    .aw/records/plans/executed/20260908-runghostid-01-44moj-big65-emit-a-refusal-record-when-an-orchestrator-is-deferred-so-a.ipd.md
    .aw/records/plans/executed/20260908-runnerbugs-01-53yaj-bem32-runner-correctness-and-safety-bug-fixes-for-oc-runipd-and-ag.ipd.md
    .aw/records/plans/executed/20260908-runnerlayer-00-49rup-kix26-make-the-two-host-drivers-peers-by-re-homing-the-host-neutra.ipd.md
    .aw/records/plans/executed/20260908-runnerlayer-01-14hew-qoz99-classify-all-47-oc-to-agy-imported-names-as-host-neutral-or.ipd.md
    .aw/records/plans/executed/20260908-runnerlayer-02-14kiy-fip96-re-home-the-host-neutral-names-into-runner-shared-in-reviewa.ipd.md
    .aw/records/plans/executed/20260908-runnoop-00-23ruk-qaz33-report-every-matched-artifact-s-disposition-instead-of-exiti.ipd.md
    .aw/records/plans/executed/20260908-runnoop-01-49bah-vox50-split-reviewed-out-of-the-run-success-bar-so-an-approval-blo.ipd.md
    .aw/records/plans/executed/20260908-runnoop-02-16kep-yed59-report-a-per-artifact-disposition-line-and-reason-for-every.ipd.md
    .aw/records/plans/executed/20260908-runnoop-03-16nix-red33-print-an-end-of-run-disposition-summary-with-per-disposition.ipd.md
    .aw/records/plans/executed/20260908-runrecon-01-72jeg-zot19-point-a-driver-run-at-the-verb-that-can-help-it-instead-of-f.ipd.md
    .aw/records/plans/executed/20260908-runrecon-02-45gaj-raq34-reconcile-a-crashed-step-from-its-own-recorded-outcome-inste.ipd.md
    .aw/records/plans/executed/20260908-runtrailwire-01-39xok-bew39-wire-the-run-ownership-trailers-the-runner-already-writes-no.ipd.md
    .aw/records/plans/executed/20260908-runverdict-05-88qit-gec28-map-the-verifier-verdict-through-one-fail-closed-table-so-a.ipd.md
    .aw/records/plans/executed/20260908-runverdict-05-14sos-qoq82-consume-the-verifier-evidence-the-runner-already-asks-for-an.ipd.md
    .aw/records/plans/executed/20260908-runverdict-06-70woj-kaz56-distinguish-verification-that-never-ran-from-verification-th.ipd.md
    .aw/records/plans/executed/20260908-runverdict-07-10huh-kam89-freeze-the-resolved-model-identity-and-rate-card-into-the-ru.ipd.md
    .aw/records/plans/executed/20260908-runviewdisc-02-53tut-bik69-stop-flagging-an-interrupted-item-as-a-status-discrepancy-wh.ipd.md
    .aw/records/plans/executed/20260908-selfmdialect-01-67raw-bec34-teach-the-selector-both-front-matter-dialects-so-research-me.ipd.md
    .aw/records/plans/executed/20260908-setidhard-02-39rez-moq17-add-the-graduated-to-forward-link-and-its-dangling-check-mir.ipd.md
    .aw/records/plans/executed/20260908-specdirs-00-13sik-geg15-give-specs-the-lifecycle-subdirs-every-other-lifecycle-beari.ipd.md
    .aw/records/plans/executed/20260908-specdirs-01-46vec-hon61-make-every-spec-reader-recursive-so-a-spec-in-a-subdir-canno.ipd.md
    .aw/records/plans/executed/20260908-specdirs-02-13qud-bej32-migrate-the-28-specs-into-status-subdirs-and-make-location-a.ipd.md
    .aw/records/plans/executed/20260908-specfresh-01-54tub-yas34-re-measure-spec-76hik-sih74-s-infrastructure-paragraph-and-stop-i.ipd.md
    .aw/records/plans/executed/20260908-specreq-01-61rem-zor80-decide-whether-spec-requirements-get-machine-readable-tracki.ipd.md
    .aw/records/plans/executed/20260908-stopdisc-01-89zex-cox55-name-the-stop-levels-where-an-operator-actually-meets-them-t.ipd.md
    .aw/records/plans/executed/20260908-ttyflags-01-61qak-miw18-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md
    .aw/records/plans/executed/20260908-wtisoptr-01-48fir-fac97-retire-the-stale-wtiso-ownership-claims-so-five-pointers-and.ipd.md
    .aw/records/plans/executed/20260909-askmefix-01-13dad-bim50-fix-the-four-measured-defects-in-askme-so-a-question-the-hum.ipd.md
    .aw/records/plans/executed/20260910-planprio-00-88rem-riv45-require-priority-and-work-kind-on-a-plan-going-forward-grand.ipd.md
    .aw/records/plans/executed/20260910-planprio-01-17mox-xoc89-emit-priority-and-work-kind-on-scaffold-and-enforce-them-at.ipd.md
    .aw/records/plans/executed/20260910-planprio-02-53xok-kof21-backfill-priority-and-work-kind-on-the-84-pending-plans-that.ipd.md
    .aw/records/plans/executed/20260910-planprio-03-24xap-tar18-decide-and-record-priority-and-work-kind-for-the-20-pending.ipd.md
    .aw/records/plans/executed/20260910-rdyrecheck-01-39vic-bis53-re-evaluate-a-stale-no-go-readiness-whose-recorded-cause-is.ipd.md
    .aw/records/plans/executed/20260910-setidfix-01-42zuv-wuv57-re-scope-check-setid-collision-to-its-within-type-half-and-s.ipd.md
    .aw/records/plans/executed/20260910-setidfix-02-60kix-cag14-resolve-a-setid-within-the-requested-type-and-report-candida.ipd.md
    .aw/records/plans/executed/20260910-setterguard-01-59maw-rop82-extend-the-shipped-confirmation-refusal-to-the-interactive-p.ipd.md
    .aw/records/plans/executed/20260910-setterguard-02-36hub-bih34-stop-losing-a-deliberate-history-message-write-it-on-a-same.ipd.md
    .aw/records/plans/executed/20260911-nobugship-00-27zav-diy29-make-the-no-known-bugs-release-rule-durable-instead-of-oral.ipd.md
    .aw/records/plans/executed/20260911-nobugship-01-18qov-pac72-record-the-no-known-bugs-rule-in-the-contributor-rules-and-t.ipd.md
    .aw/records/plans/executed/20260911-nobugship-02-46qeb-guw92-default-blocks-release-on-a-bug-at-creation-and-preserve-it.ipd.md
    .aw/records/plans/executed/20260911-nobugship-03-11cij-qiv81-enforce-a-live-bug-carrying-a-release-gate-in-aw-check-and-b.ipd.md
    .aw/records/plans/executed/20260912-compargs-01-13pug-yov93-complete-a-command-s-own-arguments-instead-of-falling-throug.ipd.md
    .aw/records/plans/executed/20260912-compinert-01-26cij-zaw10-report-and-remediate-a-completion-install-that-cannot-take-e.ipd.md
    .aw/records/plans/executed/20260912-doctorprobe-01-21fur-xuc18-fix-aw-doctor-s-environment-probe-it-reads-three-nonexistent.ipd.md
    .aw/records/plans/executed/20260912-migleftover-01-26fit-coj80-stop-install-to-aw-leaving-a-permanent-split-brain-classify.ipd.md
    .aw/records/plans/executed/20260912-stalecrit-01-55zaz-noc66-re-derive-a-plan-s-target-population-at-execution-time-inste.ipd.md
    .aw/records/plans/executed/20260912-verstamp-01-96gen-gem19-stop-stamping-a-stale-version-into-every-target-the-installe.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-00-16bok-jas40-deliver-order-07-s-run-scratch-relocation-to-the-shipped-sur.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-01-64wov-kiz41-retarget-the-installer-and-stop-creating-a-repo-root-run-scr.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-02-48nom-wiq43-ignore-aw-workflow-artifacts-from-the-framework-owned-gitign.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-03-87xeg-gaq29-rewrite-the-86-stale-workflow-artifacts-references-in-the-sh.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-04-63naz-quj77-replace-the-two-readmes-that-state-the-opposite-of-the-track.ipd.md
    .aw/records/plans/executed/20260912-wfartifacts-05-72muy-qag88-migrate-an-existing-install-s-committed-run-records-into-aw.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-00-22quq-giw62-stop-a-dirty-main-tree-from-blocking-a-run-and-let-git-be-th.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-01-37god-baq45-delete-the-pre-launch-dirty-tree-refusal-and-report-it-as-a.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-02-27pag-siq85-let-git-decide-a-merge-back-instead-of-predicting-it-with-a.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-03-79yuh-rod24-close-a-backlog-item-inside-the-lane-so-nothing-writes-to-th.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-04-64yor-yes38-retire-an-orchestrator-in-a-coordinator-owned-throwaway-work.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-05-51dec-bug42-isolate-a-review-turn-in-a-worktree-too-so-no-turn-writes-to.ipd.md
    .aw/records/plans/executed/20260913-dirtygates-06-34roz-bib41-stop-a-failed-orchestrator-retirement-leaving-regenerated-in.ipd.md
    .aw/records/plans/executed/20260913-specsweep-01-88yeq-jaq70-register-type-on-both-runners-so-a-spec-sweep-is-operator-re.ipd.md
    .aw/records/plans/executed/20260914-scopeexact-01-45jav-jab67-attribute-finalize-s-committed-half-by-the-run-record-s-exac.ipd.md
    .aw/records/plans/executed/20260915-rununify-03-83seh-wew76-lift-the-48-non-conflicting-shared-runner-symbols-into-runne.ipd.md
    .aw/records/plans/executed/20260915-rununify-04-10mey-yew84-parameterize-the-8-host-label-symbols-and-lift-them-to-runne.ipd.md
    .aw/records/plans/executed/20260915-rununify-05-74gon-boh52-resolve-the-two-genuine-behavior-conflicts-union-the-session.ipd.md
    .aw/records/plans/executed/20260915-rununify-06-27map-vos14-unify-the-plan-record-type-and-its-two-readers-overriding-th.ipd.md
    .aw/records/plans/executed/20260915-rununify-07-27non-yej59-split-execute-item-into-a-shared-core-and-a-thin-host-hook.ipd.md
    .aw/records/plans/executed/20260915-rununify-08-14cuf-wip63-split-run-queue-into-a-shared-core-and-a-thin-host-hook.ipd.md
    .aw/records/plans/executed/20260915-rununify-09-86zix-vig62-split-initialize-run-into-a-shared-core-and-a-thin-host-hook.ipd.md
    .aw/records/plans/executed/20260915-rununify-10-52tov-tey49-split-build-parser-into-a-shared-core-and-a-thin-host-hook.ipd.md
    .aw/records/plans/executed/20260915-rununify-11-23gob-feg26-split-main-into-a-shared-core-and-a-thin-host-hook.ipd.md
    .aw/records/plans/executed/20260916-lanectn-07-21ren-wif52-demonstrate-the-whole-set-acceptance-criteria-of-spec-50wuq-buw14.ipd.md
    .aw/records/plans/executed/20260917-attcor-01-83tuz-din21-attention-view-correctness-and-drift-audit-fixes.ipd.md
    .aw/records/plans/executed/20260917-attperf-01-56zoq-bof91-attention-view-and-stranded-lane-drift-performance-optimizat.ipd.md
    .aw/records/plans/executed/20260917-attsel-01-63pem-zir15-make-a-selector-that-matches-no-artifact-say-so-instead-of-p.ipd.md
    .aw/records/plans/executed/20260917-finidem-01-42sux-ciq36-make-the-driver-finalize-idempotent-and-tell-a-consumed-rece.ipd.md
    .aw/records/plans/executed/20260917-gate-contract-01-66kib-qek79-stop-the-plan-gate-execution-contract-from-prescribing-a-han.ipd.md
    .aw/records/plans/executed/20260917-hostdedup-00-78cor-rem47-collapse-the-remaining-runner-fork-so-a-new-host-is-a-descri.ipd.md
    .aw/records/plans/executed/20260917-hostdedup-01-54zay-qid96-lift-the-seventeen-byte-identical-runner-symbols-into-runner.ipd.md
    .aw/records/plans/executed/20260917-hostdedup-03-52juv-has64-prove-the-descriptor-seam-by-adding-a-third-host-with-no-new.ipd.md
    .aw/records/plans/executed/20260917-laneign-01-78vig-nof54-stop-a-gitignored-build-artifact-from-making-every-lane-uncl.ipd.md
    .aw/records/plans/executed/20260917-laneorph-00-64nen-kop13-drain-and-prevent-orphaned-lane-worktrees.ipd.md
    .aw/records/plans/executed/20260917-laneorph-01-97jan-wud58-fix-lane-reclaim-so-a-merged-lane-is-reclaimable-and-torn-do.ipd.md
    .aw/records/plans/executed/20260917-laneorph-02-22nan-zoc51-triage-the-fourteen-lane-branches-holding-unmerged-commits.ipd.md
    .aw/records/plans/executed/20260917-lanesuite-01-65ken-jov71-make-the-suite-green-inside-a-lane-by-controlling-the-execut.ipd.md
    .aw/records/plans/executed/20260917-metgap-01-49zeg-bah57-stop-the-analytics-metric-list-advertising-two-metrics-nothi.ipd.md
    .aw/records/plans/executed/20260917-rcptwiden-01-89tiv-pec73-let-a-finalize-accept-a-widened-scope-paths-with-a-recorded.ipd.md
    .aw/records/plans/executed/20260917-revladder-01-47juw-piy62-give-the-review-integration-path-the-deferral-ladder-the-exe.ipd.md
    .aw/records/plans/executed/20260917-spahermetic-01-76cuz-fop52-make-the-leak-sanitizer-bundle-tests-hermetic-so-they-do-not.ipd.md
    .aw/records/plans/executed/20260917-stranrep-01-27riw-gat65-make-the-stranded-lane-report-tell-the-truth-content-landed.ipd.md
    .aw/records/plans/executed/20260918-citeanchor-01-99sok-xoj73-require-symbol-and-content-anchors-in-ipd-citations-because.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-00-16giv-jav88-cross-artifact-lifecycle-symbols-and-ansi-status-styling-one.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-01-92viv-kuy19-re-review-spec-40guz-bip54-against-the-shipped-61qak-miw18-flag-surfac.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-02-60dub-wiq60-land-the-stdlib-only-lifecycle-style-resolver-with-exhaustiv.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-03-47pas-hax28-resolve-color-depth-once-in-term-py-and-add-the-authored-16.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-04-46feg-zex38-add-the-term-lifecycle-rendering-helpers-and-the-capability.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-05-16viz-qob77-convert-attention-py-to-the-shared-resolver-with-identical-s.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-06-98doy-rax27-convert-indexes-status-commands-lint-views-and-run-viewers-t.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-07-34yut-qek52-convert-both-runner-displays-and-render-stream-lifecycle-row.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-08-98pix-dor86-amend-spec-76hik-sih74-section-5-6-and-ship-the-canonical-legend.ipd.md
    .aw/records/plans/executed/20260919-lifeglyph-09-54xir-miz64-unify-the-three-divergent-should-color-implementations-and-s.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-00-25hiy-hut28-make-an-orchestrator-checklist-a-typed-child-tracking-row-so.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-01-42fap-nob10-land-the-typed-child-tracking-row-grammar-and-its-one-shared.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-02-11cak-roh25-wire-the-shape-check-into-plan-review-as-a-bounded-repair-lo.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-03-79gac-huz48-wire-the-shape-check-into-both-runners-ahead-of-the-probe-an.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-04-72fit-por69-migrate-every-pending-orchestrator-checklist-to-the-typed-ro.ipd.md
    .aw/records/plans/executed/20260919-orchtyped-05-15zez-yar31-prove-the-composed-control-on-the-merged-result-across-all-f.ipd.md
    .aw/records/plans/executed/20260919-reaskscore-00-52yut-pap24-stop-a-completed-turn-being-scored-as-partial-and-cascading.ipd.md
    .aw/records/plans/executed/20260919-reaskscore-01-87rot-woq37-rescore-the-disposition-after-a-defect-re-ask-whose-recollec.ipd.md
    .aw/records/plans/executed/20260919-reaskscore-02-16dat-zez82-record-a-host-truncated-agy-turn-as-truncated-instead-of-acc.ipd.md
    .aw/records/plans/executed/20260919-reaskscore-03-86cun-tej34-retry-a-turn-that-provably-attempted-nothing-instead-of-bloc.ipd.md
    .aw/records/plans/executed/20260919-reaskscore-04-57cab-zaq25-prove-the-composed-reaskscore-fix-against-both-measured-shap.ipd.md
    .aw/records/plans/executed/20260919-stopcrash-01-72wox-qoj78-record-a-level-3-checkpoint-stop-instead-of-crashing-on-a-mi.ipd.md
    .aw/records/plans/executed/20260920-commitguard-03-14giv-fug82-perform-the-set-wide-honesty-comparison-across-both-children.ipd.md
    .aw/records/plans/executed/20260920-cutoverfix-01-84hec-pum54-resolve-previous-cutovers-from-install-history.ipd.md
    .aw/records/plans/executed/20260920-gatewire-01-33wow-caf98-act-on-the-integration-refusal-answer-at-the-turn-seam-so-a.ipd.md
    .aw/records/plans/executed/20260920-graduate-03-39paz-qor61-verify-the-source-to-plan-index-the-single-enumeration-and-t.ipd.md
    .aw/records/plans/executed/20260920-promptid6-01-76pux-ber13-mint-an-id6-for-staged-prompts-and-migrate-the-prompts-tree.ipd.md
    .aw/records/plans/executed/20260920-setidlen-01-90noc-joc23-enforce-setid-length-bounds-and-dynamic-cutover.ipd.md
    .aw/records/plans/executed/20260920-specdirs-03-12jut-voy45-build-one-shared-record-placement-library-and-adopt-it-in-ev.ipd.md
    .aw/records/plans/executed/20260920-specdirs-04-21dow-pik21-verify-the-browse-affordance-arrived-and-that-nothing-readin.ipd.md
    .aw/records/plans/executed/20260921-hostdedup-04-75dus-puc97-verify-the-hostdedup-set-against-all-six-completion-criteria.ipd.md
    .aw/records/plans/executed/20260921-laneorph-03-73car-tad86-verify-the-laneorph-set-s-combined-outcome-from-the-main-che.ipd.md
    .aw/records/plans/executed/20260921-reaskscore-05-62pih-vor50-close-the-reaskscore-set-receipt-check-57cab-zaq25-and-transition.ipd.md
    .aw/records/plans/executed/20260921-runresidue-01-46yem-jud73-close-the-runner-unification-residue-share-the-last-forked-s.ipd.md
    .aw/records/plans/executed/20260921-rununify-12-89zez-zig66-verify-the-rununify-set-against-the-maintainer-s-one-shared.ipd.md
    .aw/records/plans/executed/20260922-gateinert-01-50wez-sow66-make-a-usable-not-mine-gate-answer-actually-release-the-inte.ipd.md
    .aw/records/plans/executed/20260922-laneraceplan-01-26yav-rus35-stop-a-bulk-front-matter-backfill-racing-its-own-run-by-re-d.ipd.md
    .aw/records/plans/executed/20260922-revalbase-01-92nor-hoz76-subtract-the-measured-suite-baseline-before-declaring-combin.ipd.md
    .aw/records/plans/executed/20260922-runconcur-01-10yan-tas65-refuse-a-second-concurrent-unattended-driver-in-one-checkout.ipd.md
    .aw/records/plans/executed/20260922-stalemerge-01-67ray-pac11-tell-a-cross-run-adjacency-conflict-from-a-real-failure-of-t.ipd.md
    .aw/records/plans/executed/20260923-envhermet-00-14gim-kiv61-fix-the-turn-bounds-ambient-env-defect-once-and-stop-it-bein.ipd.md
    .aw/records/plans/executed/20260923-envhermet-01-11kus-pix21-make-the-turn-bounds-policy-assertions-read-the-constructed.ipd.md
    .aw/records/plans/executed/20260923-envhermet-02-41gih-mug81-give-aw-backlog-new-a-near-duplicate-guard-so-one-defect-can.ipd.md
    .aw/records/plans/executed/20260923-gateci-01-18xov-wep65-make-the-release-gate-rule-family-reachable-from-a-per-type.ipd.md
    .aw/records/plans/executed/20260923-histresid-01-64jow-dak59-close-the-three-surviving-history-provenance-holes-the-vhbvw.ipd.md
    .aw/records/plans/executed/20260923-intgzero-01-36wem-zaz61-teach-the-write-time-records-integrity-self-check-the-zero-c.ipd.md
    .aw/records/plans/executed/20260923-lanecli-01-99fut-mij16-make-a-lane-worktree-measure-its-own-code-by-giving-the-cli.ipd.md
    .aw/records/plans/executed/20260923-movehalf-01-91fus-hiw57-refuse-or-expand-a-directory-argument-in-the-commit-path-so.ipd.md
    .aw/records/plans/executed/20260923-orchretire-01-69mah-cuq26-stop-orchestrator-retirement-ticking-unperformed-items-by-ma.ipd.md
    .aw/records/plans/executed/20260923-rolevac-01-73vif-cam54-make-the-worker-role-guard-test-able-to-fail-again-after-the.ipd.md
    .aw/records/plans/executed/20260923-verdshadow-01-37pes-bow14-stop-a-metadata-only-setter-write-from-shadowing-a-plan-s-re.ipd.md
    .aw/records/plans/executed/20260924-collpop-01-79zef-men57-make-aw-check-and-aw-doctor-report-one-collision-population.ipd.md
    .aw/records/plans/executed/20260924-commsbroker-00-13reh-kom34-agent-comms-broker-set-payload-blind-nudge-broker-discovery.ipd.md
    .aw/records/plans/executed/20260924-commsbroker-01-51ciy-duk31-payload-blind-opt-in-opencode-comms-broker-that-nudges-a-tar.ipd.md
    .aw/records/plans/executed/20260924-commsbroker-02-84qay-vok35-comms-broker-discovery-registry-of-live-opencode-targets-fil.ipd.md
    .aw/records/plans/executed/20260924-commsbroker-03-51tuh-fin96-agent-side-comms-ack-writing-and-per-message-status-aggregat.ipd.md
    .aw/records/plans/executed/20260924-ctrlstate-01-94vik-pay24-keep-per-machine-control-state-in-repo-and-gitignored-and-ig.ipd.md
    .aw/records/plans/executed/20260924-followgen-01-56dez-jud36-remove-the-never-built-follow-generated-run-flag-because-not.ipd.md
    .aw/records/plans/executed/20260924-gatesev-01-73qiz-wuy53-make-aw-commit-and-aw-work-begin-block-only-on-error-severit.ipd.md
    .aw/records/plans/executed/20260924-historder-01-51fov-giy11-stop-inferring-workflow-history-order-from-line-position-in.ipd.md
    .aw/records/plans/executed/20260924-intrecon-01-37ruy-pew62-rewire-reconcile-item-on-interrupt-into-execute-item-core-an.ipd.md
    .aw/records/plans/executed/20260924-laneawpin-01-37rob-yoz44-make-aw-detect-when-it-is-running-a-different-checkout-s-cod.ipd.md
    .aw/records/plans/executed/20260924-liftaudit-01-86fej-rew65-audit-every-symbol-lifted-by-70a2059f-and-54zay-qid96-against-its.ipd.md
    .aw/records/plans/executed/20260924-mergeskip-01-80yij-rot41-stop-the-runner-re-dispatching-an-approved-plan-whose-lane-w.ipd.md
    .aw/records/plans/executed/20260924-nopushflag-01-68fom-buh40-remove-the-unshipped-supports-deny-push-flag-and-the-three-u.ipd.md
    .aw/records/plans/executed/20260924-placelib-01-74jeb-zah88-make-one-lifecycle-subdir-table-the-only-source-every-placem.ipd.md
    .aw/records/plans/executed/20260924-promptadopt-01-68cub-siw37-make-staged-prompts-a-full-artifact-organization-and-attenti.ipd.md
    .aw/records/plans/executed/20260924-recovone-01-73rib-qok90-give-classify-recovery-disposition-build-verify-and-continue.ipd.md
    .aw/records/plans/executed/20260924-resstatus-01-62pin-xan53-split-research-pipeline-position-from-shelf-status-so-a-prom.ipd.md
    .aw/records/plans/executed/20260924-roleattest-01-42fuj-suf84-require-a-positive-driver-attestation-for-the-terminal-final.ipd.md
    .aw/records/plans/executed/20260924-scopeglob-01-79des-rak86-make-scope-match-honor-the-suffix-after-so-a-declared-scope.ipd.md
    .aw/records/plans/executed/20260924-sectfreeze-01-52duw-vub69-stop-managed-agents-md-sections-freezing-after-a-tracked-edi.ipd.md
    .aw/records/plans/executed/20260924-specpause-01-72bir-bef11-pause-for-explicit-acknowledgement-before-a-run-that-declare.ipd.md
    .aw/records/plans/executed/20260924-specrpt-01-56juk-sub85-make-the-end-of-run-spec-edit-report-read-the-record-execute.ipd.md
    .aw/records/plans/executed/20260924-statusvocab-00-90foj-say71-make-a-run-status-name-its-refusing-authority-and-make-an-an.ipd.md
    .aw/records/plans/executed/20260924-statusvocab-01-41bat-kec37-rename-the-terminal-status-vocabulary-so-a-label-names-its-r.ipd.md
    .aw/records/plans/executed/20260924-statusvocab-02-65rux-zus45-send-back-an-answerable-finalize-refusal-instead-of-failing.ipd.md
    .aw/records/plans/executed/20260924-statusvocab-03-63soc-tik61-show-whether-each-item-landed-in-main-and-amend-the-specs-th.ipd.md
    .aw/records/plans/executed/20260924-untrackrec-01-27sux-zeq27-add-a-repository-untracked-records-backend-git-ignored-in-tr.ipd.md
    .aw/records/plans/executed/20260924-verdictread-01-83fiq-tof22-classify-a-review-history-record-by-its-structure-not-by-rev.ipd.md
    .aw/records/plans/executed/20260924-viewerguard-01-15zom-des60-guard-test-run-viewer-against-reading-the-live-runs-tree.ipd.md
    .aw/records/plans/executed/20260924-wfprune-01-85zin-zap43-prune-aged-workflow-artifacts-run-dirs-with-a-dry-run-by-def.ipd.md
    .aw/records/plans/executed/20260925-agyinstall-01-92yaz-yut47-install-the-unified-aw-router-skill-and-full-antigravity-ski.ipd.md
    .aw/records/plans/executed/20260925-agyprofile-01-15jof-pag25-add-aw-agy-profile-writer-verbs-and-a-defaults-validate-writ.ipd.md
    .aw/records/plans/executed/20260925-carrierauth-01-55nuj-zit85-scaffold-plans-that-pass-the-durable-carrier-gate-refuse-wal.ipd.md
    .aw/records/plans/executed/20260925-citesym-01-15jot-puw27-tell-reviewers-to-re-locate-drifted-citations-by-symbol-befo.ipd.md
    .aw/records/plans/executed/20260925-cmdsurf-01-63zoq-vek90-declare-the-five-aw-oc-profile-commands-and-restore-the-whol.ipd.md
    .aw/records/plans/executed/20260925-doctorhint-01-34fih-nuw12-make-every-aw-doctor-remediation-command-runnable-as-printed.ipd.md
    .aw/records/plans/executed/20260925-doctorleak-01-52jof-mob72-make-aw-doctor-report-a-found-leak-instead-of-a-probe-crash.ipd.md
    .aw/records/plans/executed/20260925-fencegate-01-89cih-juf83-make-the-executed-transition-hook-read-only-the-plan-s-own-s.ipd.md
    .aw/records/plans/executed/20260925-findonce-01-62qup-paq20-make-aw-find-read-each-matched-record-once-instead-of-rescan.ipd.md
    .aw/records/plans/executed/20260925-forkresid-01-96dub-bex43-share-the-lane-reclaim-prompt-and-the-deferred-integration-a.ipd.md
    .aw/records/plans/executed/20260925-gatekinds-01-43sig-guc84-make-the-release-gating-work-kind-set-configurable-per-repos.ipd.md
    .aw/records/plans/executed/20260925-gatesame-01-52tub-qeq33-compare-release-gates-by-the-release-they-resolve-to-not-by.ipd.md
    .aw/records/plans/executed/20260925-intrmeta-01-87ros-daw93-persist-session-id-cost-and-tokens-for-an-interrupted-execut.ipd.md
    .aw/records/plans/executed/20260925-isoperact-01-64bid-zeq91-make-worktree-isolation-configurable-per-action-type-in-repo.ipd.md
    .aw/records/plans/executed/20260925-lanevocab-01-73jap-rib23-scope-a-lane-input-revision-to-its-turn-so-a-shared-sweep-la.ipd.md
    .aw/records/plans/executed/20260925-m105term-01-76cap-nuy42-make-ipd-m105-see-a-non-terminal-status-sitting-in-a-termina.ipd.md
    .aw/records/plans/executed/20260925-revcommit-01-17pig-nid71-record-a-driver-side-review-output-commit-in-the-plan-s-own.ipd.md
    .aw/records/plans/executed/20260925-rollbackdead-01-22wun-bog82-make-finalize-rollback-restore-the-recorded-index-entry-inst.ipd.md
    .aw/records/plans/executed/20260925-setprompt-01-29ser-xod36-teach-the-layout-migration-preflight-that-agents-skills-and.ipd.md
    .aw/records/plans/executed/20260925-setprompt-02-28qaq-fex42-remember-answers-to-aw-install-policy-prompts-and-default-th.ipd.md
    .aw/records/plans/executed/20260925-smallfix-01-54sat-pec49-five-small-cleanups-runner-parser-seam-stale-runner-comment.ipd.md
    .aw/records/plans/executed/20260925-specfb-01-12miz-bed39-let-aw-specs-set-record-and-inherit-from-backlog-on-both-spe.ipd.md
    .aw/records/plans/executed/20260925-upgrehearse-01-22suz-xoz33-restore-the-upgrade-rehearsal-safety-tests-and-graduate-the.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-01-66cad-wek13-route-the-runners-action-derivation-through-one-public-reade.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-02-45fob-suf16-carry-spec-and-backlog-artifacts-as-typed-queue-entries-and.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-03-43dok-caf63-refuse-the-whole-run-at-freeze-time-on-an-undetermined-actio.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-04-27def-mim45-dispatch-a-to-review-spec-to-the-spec-review-and-advance-it.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-05-85niz-xez46-dispatch-an-approved-spec-as-a-report-only-production-action.ipd.md
    .aw/records/plans/executed/20260926-artdispatch-06-25map-kup37-dispatch-an-open-backlog-item-as-a-report-only-production-ac.ipd.md
    .aw/records/plans/executed/20260926-attemptfacts-01-34qit-haz34-record-the-lane-s-own-head-and-status-on-an-isolated-attempt.ipd.md
    .aw/records/plans/executed/20260926-attemptkeys-01-80fog-kej70-correct-the-turn-correction-packet-docstring-and-document-th.ipd.md
    .aw/records/plans/executed/20260926-backedge-01-71hen-wuk40-make-reviewed-to-to-review-a-legal-backward-plan-edge-so-aw.ipd.md
    .aw/records/plans/executed/20260926-bklgdryrun-01-96foh-yep33-honor-dry-run-on-the-status-spelling-of-aw-backlog-set-and-a.ipd.md
    .aw/records/plans/executed/20260926-carrierauth-02-55daf-xan46-lead-the-discharged-carrier-refusal-with-a-pasteable-carrier.ipd.md
    .aw/records/plans/executed/20260926-carrierwarn-01-21xoz-nij91-warn-at-transition-time-when-a-terminal-carrier-leaves-anoth.ipd.md
    .aw/records/plans/executed/20260926-closescope-01-75vuy-bib72-require-an-executed-carrier-before-a-release-blocking-backlo.ipd.md
    .aw/records/plans/executed/20260926-commitmsg-01-78hab-pox30-derive-aw-commit-s-default-message-as-work-id6-plan-title-in.ipd.md
    .aw/records/plans/executed/20260926-deepclean-01-58zev-fuh36-stop-aw-uninstall-deep-calling-the-framework-s-own-regenerab.ipd.md
    .aw/records/plans/executed/20260926-doctorhint-02-35jot-wiq94-make-the-status-untooled-remediation-clear-its-own-finding-b.ipd.md
    .aw/records/plans/executed/20260926-doctorleak-02-91mut-taq34-make-aw-doctor-report-how-many-files-the-leak-sanitizer-actu.ipd.md
    .aw/records/plans/executed/20260926-fixawfind-01-65neb-hiq83-make-aw-find-honor-status-id-and-set-for-every-record-type-a.ipd.md
    .aw/records/plans/executed/20260926-fencegate-02-91jem-sub22-bound-check-engine-status-reads-and-is-retired-to-the-metada.ipd.md
    .aw/records/plans/executed/20260926-finlockwait-01-13geq-tus77-make-finalize-wait-for-a-briefly-held-writer-lock-and-retry.ipd.md
    .aw/records/plans/executed/20260926-frombacklog-01-16xeb-ver48-make-every-from-backlog-reader-agree-on-the-absent-sentinels.ipd.md
    .aw/records/plans/executed/20260926-gateansrec-01-53hon-yiw39-record-whether-a-gate-answer-actually-released-the-lane-besi.ipd.md
    .aw/records/plans/executed/20260926-gradtravers-01-14meq-mok87-make-aw-graduation-surface-a-source-s-own-graduated-to-sets.ipd.md
    .aw/records/plans/executed/20260926-grouptest-01-39reh-maj30-outcome-test-that-every-aw-group-backend-enforces-the-setid.ipd.md
    .aw/records/plans/executed/20260926-oqproof-01-56jem-peb45-require-plan-review-to-prove-a-chosen-mechanism-works-before.ipd.md
    .aw/records/plans/executed/20260926-orchreason-01-76toy-kof61-give-an-orchestrator-whose-children-merely-await-approval-it.ipd.md
    .aw/records/plans/executed/20260926-partition-01-24bis-yop84-add-aw-partition-command-to-cluster-dependent-plans-into-bal.ipd.md
    .aw/records/plans/executed/20260926-partition-02-83zir-fec33-defer-unmet-dependencies-in-runner-queue-and-wait-for-in-fli.ipd.md
    .aw/records/plans/executed/20260926-partition-03-24foc-mac92-close-24bis-yop84-execution-gaps-shared-edge-parser-dead-depth-fa.ipd.md
    .aw/records/plans/executed/20260926-partition-04-98cuf-hej36-finalize-24bis-yop84-and-24foc-mac92-through-a-runner-with-pasted-evid.ipd.md
    .aw/records/plans/executed/20260926-planpathtype-01-13bos-des77-make-resolve-plan-path-fail-closed-on-a-non-plan-path-a-ment.ipd.md
    .aw/records/plans/executed/20260926-planstale-01-24pey-dox93-refuse-to-dispatch-an-approved-plan-whose-declared-records-s.ipd.md
    .aw/records/plans/executed/20260926-promptren-01-65sab-ven42-rename-the-grandfathered-legacy-named-staged-prompts-onto-th.ipd.md
    .aw/records/plans/executed/20260926-rafactmodel-01-60qas-dep94-report-the-recorded-model-in-run-analytics-facts-including-d.ipd.md
    .aw/records/plans/executed/20260926-renamescan-01-95jaq-woj17-make-aw-rename-rewrite-citations-in-reviews-and-tests-withou.ipd.md
    .aw/records/plans/executed/20260926-rendrop-01-96yiw-non64-preserve-unrecognized-metadata-bullets-when-backlog-records.ipd.md
    .aw/records/plans/executed/20260926-researchsel-01-27ger-tiy64-route-the-research-mutating-verbs-through-the-one-selector-r.ipd.md
    .aw/records/plans/executed/20260926-restorecov-01-91qic-mow45-restore-the-outcome-tests-of-the-deleted-executed-transition.ipd.md
    .aw/records/plans/executed/20260926-restorecov-02-64jaj-qar31-restore-the-outcome-tests-of-the-deleted-lane-input-manifest.ipd.md
    .aw/records/plans/executed/20260926-runsrepo-01-53beh-vow13-accept-repo-as-an-alias-of-dir-on-aw-runs-so-the-run-footer.ipd.md
    .aw/records/plans/executed/20260926-setprompt-03-13cec-div54-default-the-unattended-install-time-leftover-disposition-to.ipd.md
    .aw/records/plans/executed/20260926-slowvis-01-98doy-daw83-make-slow-marked-tests-visible-ci-runs-them-the-default-run.ipd.md
    .aw/records/plans/executed/20260926-spec25kfix-01-33jam-xug87-correct-spec-76hik-sih74-s-claim-that-nothing-passes-the-aw-run-a.ipd.md
    .aw/records/plans/executed/20260926-specsread-01-95fap-dos49-emit-a-zero-checked-count-in-the-agent-record-instead-of-dro.ipd.md
    .aw/records/plans/executed/20260926-srcguard-01-46woz-kip83-delete-the-tests-that-pin-production-source-text-or-structur.ipd.md
    .aw/records/plans/executed/20260926-staledocs-01-73giq-day97-mark-the-retracted-non-tty-jsonl-cutover-as-retracted-in-the.ipd.md
    .aw/records/plans/executed/20260926-staledocs-03-55cur-tiz51-delete-the-stale-interim-blocks-release-note-from-the-2-0-0.ipd.md
    .aw/records/plans/executed/20260926-statuslayout-01-92vum-sec64-make-aw-status-use-the-content-aware-split-brain-detector-so.ipd.md
    .aw/records/plans/executed/20260926-testhyg-01-15dam-jad88-declare-the-execution-role-in-the-ten-undeclared-test-classe.ipd.md
    .aw/records/plans/executed/20260926-testhyg-02-52mow-fer78-route-the-remaining-raw-agent-workflows-subprocess-spawns-in.ipd.md
    .aw/records/plans/executed/20260926-trailread-01-15goj-neb82-stamp-aw-run-and-aw-item-trailers-on-the-agent-s-own-aw-comm.ipd.md
    .aw/records/plans/executed/20260926-trailread-02-43yiy-kow46-make-finalize-read-aw-run-and-aw-item-trailers-so-a-committe.ipd.md
    .aw/records/plans/executed/20260926-turnbudget-01-51yat-nah20-state-the-per-turn-budget-in-the-shared-execute-prompt.ipd.md
    .aw/records/plans/executed/20260926-upgrehearse-02-33taf-yim90-stop-the-upgrade-rehearsal-calling-the-live-agents-skills-in.ipd.md
    .aw/records/plans/executed/20260926-upgrehearse-03-81suz-gud11-make-the-upgrade-rehearsal-install-with-the-checkout-under-t.ipd.md
    .aw/records/plans/executed/20260926-wintty-01-38gop-quz95-treat-a-windows-nul-stdin-as-non-interactive-at-the-human-at.ipd.md
    .aw/records/plans/executed/20260926-wkthid6-01-68bub-ret15-mint-a-walkthrough-s-own-id6-in-write-walkthrough-add-the-wa.ipd.md
    .aw/records/plans/executed/20260927-mergeagent-01-25baj-zij25-send-a-merge-back-conflict-back-to-the-same-agent-to-resolve.ipd.md
    .aw/records/plans/executed/20260927-runsdash-01-15mod-gof35-drill-down-run-analytics-dashboard-for-aw-runs-analyze.ipd.md
    .aw/records/plans/executed/20260927-uniwait-01-70sev-xit58-make-the-five-contention-waits-share-one-policy-check-every.ipd.md
    .aw/records/plans/executed/20260927-readpromptlane-01-65zin-cow15-read-the-prompt-lifecycle-lane-in-aw-find-so-its-status-colu.ipd.md
    .aw/records/plans/executed/20260928-frozenregion-01-67vev-yaj13-key-the-begin-receipt-on-each-e-v-item-s-whole-action-block.ipd.md
    .aw/records/plans/executed/20260928-specjoinfix-01-40qad-ked18-flag-a-plan-that-cites-a-spec-id6-without-carrying-from-spec.ipd.md
    .aw/records/plans/executed/20260928-fixagentsrdme-01-26pek-max69-make-the-shipped-records-root-readme-template-describe-the-t.ipd.md
    .aw/records/plans/executed/20260928-fixrendercrash-01-32mat-gad89-make-an-aw-agent-v1-field-projection-preserve-every-per-kind.ipd.md
    .aw/records/plans/executed/20260928-fixfalsifiednt-01-25jak-guj19-correct-13not-xay60-s-falsified-non-tty-claims-by-appended-note-a.ipd.md
    .aw/records/plans/executed/20260928-fixslowawdir-01-51ron-wib51-remove-the-install-emitted-layout-artifacts-on-uninstall-so.ipd.md
    .aw/records/plans/executed/20260928-fixresorder-01-92koq-jus11-preserve-each-research-record-order-in-aw-group-research-the.ipd.md
    .aw/records/plans/executed/20260928-guardmalformed-01-20woc-zug50-guard-item-reached-success-against-a-malformed-queue-entry-s.ipd.md
    .aw/records/plans/executed/20260928-wirehostpref-01-97yen-vuy70-wire-the-host-capability-preflight-into-the-one-shared-dispa.ipd.md
    .aw/records/plans/executed/20260928-speccovercheck-01-29sik-ruh52-cross-check-a-spec-s-acceptance-criteria-against-the-coverag.ipd.md
    .aw/records/plans/executed/20260928-fixplanrev-01-81bad-wuy34-make-spec-76hik-sih74-section-5-5-the-canonical-home-of-the-0-10.ipd.md
    .aw/records/plans/executed/20260928-quadraticcar-01-18kun-wov51-document-the-per-item-carrier-scanners-as-single-item-only-a.ipd.md
    .aw/records/plans/executed/20260928-backlognewa-01-68gev-woh89-refuse-an-unsafe-summary-at-backlog-creation-instead-of-writ.ipd.md
    .aw/records/plans/executed/20260928-fixstalever-01-87guj-him54-pin-the-cleared-no-go-verdict-shape-in-the-default-suite-and.ipd.md
    .aw/records/plans/executed/20260928-attnblind-01-86tef-qic15-make-the-unclassified-tree-drift-fire-for-a-records-tree-and.ipd.md
    .aw/records/plans/executed/20260928-exitsummaryfix-01-30suv-vaf93-say-no-work-performed-in-the-exit-summary-table-for-a-run-th.ipd.md
    .aw/records/plans/executed/20260928-fixfalseyfc-01-49dab-mob40-correct-the-falsey-force-color-wording-in-the-published-colo.ipd.md
    .aw/records/plans/executed/20260928-bklghist-01-13qok-duz48-close-the-surviving-history-provenance-holes-close-on-answer.ipd.md
    .aw/records/plans/executed/20260928-resumead-01-18kik-cut36-declare-aw-runs-resume-by-its-measured-behavior-a-read-whose.ipd.md
    .aw/records/plans/executed/20260928-ffrefremedy-01-11mok-mar87-give-the-contended-fast-forward-refusal-a-tooled-remedy-roll.ipd.md
    .aw/records/plans/executed/20260928-commitscope-01-43dug-beg77-reach-the-sanctioned-out-of-scope-escape-from-aw-commit-by-s.ipd.md
    .aw/records/plans/executed/20260928-docremfall-01-10kip-rod17-stop-the-remediation-fallback-asserting-a-per-file-frontmatt.ipd.md
    .aw/records/plans/executed/20260928-drvident-01-39ziv-jaw74-make-the-driver-identity-contract-enforced-by-a-test-and-a-r.ipd.md
    .aw/records/plans/executed/20260928-eventcountbf-01-61xuh-xav83-make-an-analytics-cache-entry-rebuild-when-the-producer-s-me.ipd.md
    .aw/records/plans/executed/20260928-prefstructrec-01-29ham-tuq73-prefer-a-finding-s-structured-recovery-over-the-generic-reme.ipd.md
    .aw/records/plans/executed/20260928-findtier-01-16juk-rab15-pin-the-name-versus-metadata-set-agreement-the-trimmed-suite.ipd.md
    .aw/records/plans/executed/20260928-finstruct-01-88duk-tut17-carry-finalize-s-structured-findings-across-the-subprocess-b.ipd.md
    .aw/records/plans/executed/20260928-foreignmerge-01-25yit-guw49-refuse-a-foreign-merge-instead-of-aborting-it-during-lane-in.ipd.md
    .aw/records/plans/executed/20260928-fixdoubleexp-01-77deg-mog59-render-one-authoritative-reason-per-unmet-dependency-and-res.ipd.md
    .aw/records/plans/executed/20260928-gatedir-01-23paw-rey13-split-the-setter-s-gate-tree-from-its-move-tree-with-an-expl.ipd.md
    .aw/records/plans/executed/20260928-gatefollows-01-60yaf-moh51-default-the-release-gate-when-a-bug-transitions-into-a-live.ipd.md
    .aw/records/plans/executed/20260928-gatequote-01-32dut-fen58-bound-the-last-unbounded-metadata-reader-in-the-executed-tra.ipd.md
    .aw/records/plans/executed/20260928-instdiff-01-20hic-juq80-factor-the-only-when-absent-scaffolding-into-a-declarative-m.ipd.md
    .aw/records/plans/executed/20260928-fixreapcon-01-89yuv-quk77-pin-the-shared-reaper-s-keyword-contract-with-a-protocol-so.ipd.md
    .aw/records/plans/executed/20260928-lifecycledup-01-28kuz-vuy67-report-an-artifact-identity-present-at-more-than-one-lifecyc.ipd.md
    .aw/records/plans/executed/20260928-lifecycledup-02-52net-qaq67-refuse-a-lane-integration-that-would-leave-a-plan-at-two-lif.ipd.md
    .aw/records/plans/executed/20260928-fixfalsified-01-98net-hur15-amend-61qak-miw18-s-falsified-engine-premise-with-a-history-note.ipd.md
    .aw/records/plans/executed/20260928-wiredrivers-01-38tom-dom94-wire-both-drivers-run-exit-code-to-run-evidence-aggregate-ru.ipd.md
    .aw/records/plans/executed/20260928-modelvocab-01-59gar-sov59-make-the-research-model-vocabulary-an-open-data-driven-set-w.ipd.md
    .aw/records/plans/executed/20260928-regexfix-01-98dog-kas43-make-the-mutating-hooks-verbatim-preservation-exclusion-name.ipd.md
    .aw/records/plans/executed/20260928-fixrunviewclir-01-15won-nox15-resolve-aw-runs-repo-root-by-climbing-to-the-project-root-on.ipd.md
    .aw/records/plans/executed/20260928-fixstrcrash-01-98yed-meq73-coerce-source-to-path-so-aw-install-setup-source-cannot-cras.ipd.md
    .aw/records/plans/executed/20260928-fixsigintstate-01-21wez-sus64-record-the-in-flight-item-interrupted-at-the-terminal-sigint.ipd.md
    .aw/records/plans/executed/20260928-setterhintecho-01-45vam-gum67-make-the-setter-refusal-hints-echo-a-command-that-actually-r.ipd.md
    .aw/records/plans/executed/20260928-fixsessresumis-01-37fux-ran93-make-supports-session-resume-true-for-both-hosts-by-probing.ipd.md
    .aw/records/plans/executed/20260928-probeprose-01-26maf-vet84-widen-the-orchestrator-coverage-probe-payload-and-its-cache.ipd.md
    .aw/records/plans/executed/20260928-reattclose-01-61beh-xoj48-perform-a-deferred-re-attempt-s-backlog-close-in-a-coordinat.ipd.md
    .aw/records/plans/executed/20260928-relexempt-01-76war-xos50-make-a-release-gate-exemption-expressible-as-a-typed-atteste.ipd.md
    .aw/records/plans/executed/20260928-resvocab-01-99yew-tuj98-finish-the-aw-set-research-vocabulary-fix-accept-the-intake.ipd.md
    .aw/records/plans/executed/20260928-runidcollide-01-43tin-ruv65-lift-the-collision-free-run-directory-mint-into-runner-share.ipd.md
    .aw/records/plans/executed/20260928-planu23v2fix-01-60foy-hux67-record-the-v-02-contradiction-on-64yor-yes38-and-make-a-review-ro.ipd.md
    .aw/records/plans/executed/20260928-selfmdialect-02-45guk-sew55-restore-the-outcome-coverage-of-the-two-dialect-selector-rea.ipd.md
    .aw/records/plans/executed/20260928-setidxtype-01-28muj-xuv20-pin-the-cross-type-setid-silence-96nad-baw84-reported-and-retire.ipd.md
    .aw/records/plans/executed/20260928-strandwt-01-64faw-cey19-say-no-worktree-remains-on-a-stranded-lane-row-whose-recorde.ipd.md
    .aw/records/plans/executed/20260928-structpin-01-48kez-wah69-restate-the-surviving-code-structure-pins-as-behavioral-inva.ipd.md
    .aw/records/plans/executed/20260928-structpin-02-27cuy-jam48-refuse-a-new-code-structure-pin-in-tests-at-author-time-inst.ipd.md
    .aw/records/plans/executed/20260928-suppressnarrow-01-13ges-mim75-narrow-the-broad-suppress-exception-blocks-in-execute-item-c.ipd.md
    .aw/records/plans/executed/20260928-ttytwoaxes-01-73rav-xar90-route-every-interactivity-decision-through-one-resolver-with.ipd.md
    .aw/records/plans/executed/20260928-ttytwoaxes-02-16mek-kub44-add-the-interactive-no-interactive-flag-pair-over-the-shippe.ipd.md
    .aw/records/plans/executed/20260928-opencodecross-01-55cav-ren87-make-a-cross-tree-or-zero-output-opencode-turn-observable-in.ipd.md
    .aw/records/plans/executed/20260928-testlocality-01-66xeg-hop49-decide-the-standing-convention-for-a-test-whose-property-dep.ipd.md
    .aw/records/plans/executed/20260928-typeaudit-01-51hum-haw53-audit-runner-queue-artifacts-by-type-and-action.ipd.md
    .aw/records/plans/executed/20260928-typeerrs-01-69foh-kid16-fix-the-bound-expiry-reaper-reap-annotation-and-record-that.ipd.md
    .aw/records/plans/executed/20260928-typepart-01-20vag-qat86-require-artifact-type-flag-in-aw-partition-and-support-backl.ipd.md
    .aw/records/plans/executed/20260928-wfartgrowth-01-16kag-dop91-re-point-architecture-md-s-two-retired-repo-root-run-scratch.ipd.md
    .aw/records/plans/executed/20260928-specdocflag-01-35xet-jij58-document-the-per-host-verification-flag-contract-in-spec-25k.ipd.md
    .aw/records/plans/executed/20260928-retargetun-01-98hos-bub13-retarget-the-untrack-tool-onto-the-run-scratch-migration-and.ipd.md
    .aw/records/plans/executed/20260928-guardrefork-01-10nok-fek70-guard-the-already-landed-output-mode-flags-lift-so-the-fork.ipd.md
    .aw/records/plans/executed/20260928-stdinpinnested-01-65cot-zob59-pin-and-stdin-deny-the-two-nested-aw-launches-in-the-release.ipd.md
    .aw/records/plans/executed/20260928-runviewbtf-01-10guz-zen27-normalize-every-execution-report-cell-the-run-viewer-parses.ipd.md
    .aw/records/plans/executed/20260928-fixrunshowexit-01-90ceh-zer47-return-exit-corrupted-ledger-from-the-three-run-readers-that.ipd.md
    .aw/records/plans/executed/20260928-fixdivact-01-42raw-biz47-delete-the-two-dead-divergent-full-auto-constants-from-runne.ipd.md
    .aw/records/plans/executed/20260928-parserconflict-01-46mey-rem57-make-a-duplicate-aw-cli-option-definition-fail-loudly-instea.ipd.md
    .aw/records/plans/executed/20260929-fixtestcoupl-01-10tib-don60-restore-the-drain-test-s-real-branch-coverage-which-an-inter.ipd.md
    .aw/records/plans/executed/20260929-r55amendv03-01-47xoz-rij16-reconcile-97jan-wud58-s-v-03-gitignored-refusal-wording-with-the.ipd.md
    .aw/records/plans/executed/20260929-fixcliover-01-69nuh-yoz59-stop-the-check-cli-overwriting-a-finding-s-structured-recove.ipd.md
    .aw/records/plans/executed/20260929-fixhostlabel-01-15har-yat89-inject-the-host-label-into-process-backlog-close-so-an-agy-r.ipd.md
    .aw/records/plans/executed/20260929-fixmalformed-01-39hac-qeh93-guard-the-disposition-renderers-against-a-malformed-queue-en.ipd.md
    .aw/records/plans/executed/20260929-gitcommitfence-01-54biw-jav61-prove-the-git-commit-helper-commit-prompt-fence-holds-and-st.ipd.md
    .aw/records/plans/executed/20260929-hostprobeev-01-51sik-rib72-decide-emits-structured-tool-events-by-an-executed-probe-of.ipd.md
    .aw/records/plans/executed/20260929-fixprogdenom-01-29yib-yug98-display-the-matched-artifact-count-in-the-progress-denominat.ipd.md
    .aw/records/plans/executed/20260929-setdocsyesflag-01-47gik-puc23-document-the-setter-confirmation-and-commit-semantics-accura.ipd.md
    .aw/records/plans/executed/20260929-fixauditcache-01-77bay-doq40-make-the-artifact-audit-index-cache-see-a-change-its-directo.ipd.md
    .aw/records/plans/executed/20260929-fixdepdisp-01-70feg-zeg88-give-the-dependency-disposition-a-typed-in-queue-signal-inst.ipd.md
    .aw/records/plans/executed/20260929-fixtablepad-01-14tun-vaz31-measure-run-summary-table-cells-by-visible-columns-so-a-vari.ipd.md
    .aw/records/plans/executed/20260929-abandonedref-01-31vin-gip86-keep-an-abandoned-coordinator-commit-reachable-under-a-retai.ipd.md
    .aw/records/plans/executed/20260929-namebannerdir-01-13kor-nog67-name-the-direction-the-pre-work-suite-baseline-prohibition-f.ipd.md
    .aw/records/plans/executed/20260929-agentemitswp-01-35fub-nar59-pin-every-declared-machine-surface-with-an-executed-conforma.ipd.md
    .aw/records/plans/executed/20260929-fixdanglespec-01-15tep-zas96-correct-the-two-dangling-spec-path-citations-in-live-source.ipd.md
    .aw/records/plans/executed/20260929-anycarrier-01-88tuc-bid27-make-the-handoff-arm-require-every-same-gate-carrier-execute.ipd.md
    .aw/records/plans/executed/20260929-attselratify-01-82qoq-zim38-ratify-the-aw-attention-no-match-exit-contract-by-publishing.ipd.md
    .aw/records/plans/executed/20260929-awrenamesel-00-96xiw-dek38-make-every-mutating-artifact-verb-accept-the-one-universal-s.ipd.md
    .aw/records/plans/executed/20260929-awrenamesel-01-20beh-zes43-confine-a-path-selector-to-the-requested-type-tree-so-a-muta.ipd.md
    .aw/records/plans/executed/20260929-awrenamesel-02-53fuh-wus22-route-the-plans-rename-and-group-backends-through-the-shared.ipd.md
    .aw/records/plans/executed/20260929-awrenamesel-03-39soq-sex41-give-the-archive-plans-matcher-the-shared-selector-vocabular.ipd.md
    .aw/records/plans/executed/20260929-awrenamesel-04-25qeb-nur82-derive-the-rename-hint-type-from-where-the-record-lives-so-t.ipd.md
    .aw/records/plans/executed/20260929-guaranteefix-01-10tej-faj89-stop-spec-76hik-sih74-claiming-commit-gateway-enforcement-nothing.ipd.md
    .aw/records/plans/executed/20260929-hostdedup02-01-11cow-wac11-lift-the-two-remaining-liftable-host-integrate-shells-into-r.ipd.md
    .aw/records/plans/executed/20260929-bklgdupemsg-01-95vib-neh93-name-the-other-file-in-aw-backlog-check-s-id-duplicate-findi.ipd.md
    .aw/records/plans/executed/20260929-fixprecheck-01-26bav-yej17-make-finalize-precheck-report-the-wedged-finalize-journal-it.ipd.md
    .aw/records/plans/executed/20260929-fixoccontrad-01-69dax-mus36-refuse-a-contradictory-verification-flag-pair-on-oc-run-as-a.ipd.md
    .aw/records/plans/executed/20260929-scopedriftlane-01-15zuh-kux38-restore-check-scope-drift-behavioral-coverage-on-a-shared-la.ipd.md
    .aw/records/plans/executed/20260929-checkinfotally-01-76sax-xum72-tally-aw-check-findings-by-registered-severity-so-an-advisor.ipd.md
    .aw/records/plans/executed/20260929-explicitdirfix-01-29mos-rap94-make-an-explicit-dir-at-a-non-aw-directory-report-cannot-run.ipd.md
    .aw/records/plans/executed/20260929-commitscope-02-91xif-mey62-give-aw-commit-the-attested-scope-reason-escape-the-contract.ipd.md
    .aw/records/plans/executed/20260929-checkplansdr-01-44yek-noc17-group-the-check-findings-report-by-rule-and-severity-so-an-a.ipd.md
    .aw/records/plans/executed/20260929-deadshared-01-64waz-red63-close-the-dead-divergent-shared-recovery-copies-item-verify.ipd.md
    .aw/records/plans/executed/20260929-defpass-01-36ban-foy13-state-the-deferral-passthrough-s-real-reachability-and-stop.ipd.md
    .aw/records/plans/executed/20260929-denypush-00-34fak-xiv71-decide-and-if-approved-build-a-landlock-backed-network-denia.ipd.md
    .aw/records/plans/executed/20260929-denypush-01-83mez-zus27-record-the-measured-landlock-feasibility-and-amend-spec-25kz.ipd.md
    .aw/records/plans/executed/20260929-denypush-02-96wur-yiy40-add-a-probed-supports-deny-remote-ssh-push-capability-provin.ipd.md
    .aw/records/plans/executed/20260929-denypush-03-88sij-xay22-file-the-carrier-for-host-granular-network-filtering-and-clo.ipd.md
    .aw/records/plans/executed/20260929-destshadow-01-69nix-xip39-make-an-argparse-dest-that-shadows-a-subcommand-an-executed.ipd.md
    .aw/records/plans/executed/20260929-destshadow-02-52dav-mon25-stop-the-runs-family-flags-being-silently-discarded-when-the.ipd.md
    .aw/records/plans/executed/20260929-devalrun-01-79gad-sir67-make-the-deferral-ladder-honor-its-injected-validation-runne.ipd.md
    .aw/records/plans/executed/20260929-dirarg-01-95mir-zuj26-make-the-commit-gateway-s-directory-argument-refusal-reachab.ipd.md
    .aw/records/plans/executed/20260929-abortpartfix-01-92hev-sec52-pin-the-run-abort-partition-to-the-spec-action-text-instead.ipd.md
    .aw/records/plans/executed/20260929-driftsel-01-10maf-bin38-emit-a-degraded-attention-item-for-a-malformed-artifact-so-e.ipd.md
    .aw/records/plans/executed/20260929-fixjsonstdout-01-21not-wox78-keep-the-nested-plans-index-refresh-off-a-machine-readable-f.ipd.md
    .aw/records/plans/executed/20260929-runrecdormant-01-92cak-noj29-restore-the-deleted-run-recovery-and-aw-run-ledger-cli-outco.ipd.md
    .aw/records/plans/executed/20260929-exit3three-01-68nix-tir73-retire-the-human-no-project-exit-3-into-the-published-three.ipd.md
    .aw/records/plans/executed/20260929-fixrenamefm-01-95pav-voz56-write-research-frontmatter-set-order-model-and-kind-in-the-s.ipd.md
    .aw/records/plans/executed/20260929-fbcardinal-01-88raj-fiy50-make-the-from-backlog-value-grammar-single-valued-in-fact-on.ipd.md
    .aw/records/plans/executed/20260929-fixreperr-01-11her-rof44-make-write-report-tolerate-a-malformed-queue-entry-so-the-ru.ipd.md
    .aw/records/plans/executed/20260929-findtier-03-79fud-weq66-state-the-canonical-no-error-added-proof-shape-in-the-review.ipd.md
    .aw/records/plans/executed/20260929-scopadriftsil-01-75vic-kot72-audit-the-lane-an-execution-actually-ran-in-so-an-attempt-sc.ipd.md
    .aw/records/plans/executed/20260929-fix8descgaps-01-92wax-koc48-give-the-eight-description-gap-subparsers-a-fuller-authored.ipd.md
    .aw/records/plans/executed/20260929-gatebypass-01-17qar-gop87-run-the-shared-release-gate-close-predicate-on-the-positiona.ipd.md
    .aw/records/plans/executed/20260929-fixqueuekey-01-45cer-keg97-refuse-a-manifest-absent-queue-id-ahead-of-durable-state-and.ipd.md
    .aw/records/plans/executed/20260929-runlogmkdir-01-13rob-can31-guarantee-a-run-directory-s-log-and-prompt-parents-exist-ins.ipd.md
    .aw/records/plans/executed/20260929-decipromgate-01-56boy-yiv11-refuse-to-promote-ipd-c801-to-a-gating-severity-and-fix-the.ipd.md
    .aw/records/plans/executed/20260929-scaffoldcon-01-21naj-qug99-make-the-scaffolded-orchestrator-skeleton-conform-to-the-typ.ipd.md
    .aw/records/plans/executed/20260929-bindpretrans-01-96ruh-tor56-bind-spec-76hik-sih74-s-three-pre-transition-ipd-exec-finding-cod.ipd.md
    .aw/records/plans/executed/20260929-id6slotgate-01-40caq-cav13-retire-the-walkthrough-identity-slot-defect-unpin-the-census.ipd.md
    .aw/records/plans/executed/20260929-idcapture-02-80zic-med94-bound-the-three-surviving-unbounded-identity-readers-to-the.ipd.md
    .aw/records/plans/executed/20260929-bugblockruling-01-84qop-mog91-make-a-plan-targeted-ruling-carry-a-durable-per-target-artif.ipd.md
    .aw/records/plans/executed/20260929-clearstale-01-44fuy-nes98-clear-the-two-stale-escalations-by-amending-the-review-recor.ipd.md
    .aw/records/plans/executed/20260929-ipdsetback-01-23sus-kod91-route-plan-status-transitions-through-the-shared-lifecycle-p.ipd.md
    .aw/records/plans/executed/20260929-admitnonplan-01-41gof-ked97-admit-a-non-plan-dependency-target-into-the-with-dependencie.ipd.md
    .aw/records/plans/executed/20260929-planfixdate-01-26kec-mix28-resolve-a-plan-filename-date-from-the-name-before-inventing.ipd.md
    .aw/records/plans/executed/20260929-fixstalecount-01-62tov-haz69-correct-the-stale-aw-find-wtiso-count-in-the-one-live-guidance-site.ipd.md
    .aw/records/plans/executed/20260929-statuslinepad-01-36ces-toj84-measure-every-statusline-box-column-in-visible-terminal-colu.ipd.md
    .aw/records/plans/executed/20260929-lanedangling-01-39jak-mex15-find-a-torn-down-lane-s-commits-in-dangling-objects-before-d.ipd.md
    .aw/records/plans/executed/20260929-lcnotice-01-36tam-viv57-name-the-live-corpus-read-in-the-failure-report-and-refuse-t.ipd.md
    .aw/records/plans/executed/20260929-stalecompwarn-01-71bif-dov31-report-a-stale-installed-tab-completion-to-a-user-who-never.ipd.md
    .aw/records/plans/executed/20260929-unifydepshapes-01-48puf-nag56-give-every-dependency-block-producer-the-recovery-hint-by-th.ipd.md
    .aw/records/plans/executed/20260929-fixipdlintpath-01-65nuc-huf32-make-aw-ipd-lint-all-root-resolve-a-root-instead-of-crashing.ipd.md
    .aw/records/plans/executed/20260929-rejustifysuite-01-71xis-nex88-re-justify-run-suite-check-s-primary-checkout-contract-on-th.ipd.md
    .aw/records/plans/executed/20260929-evidecontract-01-53cex-hoh78-make-v-item-test-evidence-survive-test-reorganization-demand.ipd.md
    .aw/records/plans/executed/20260929-evidecontract-02-36xog-puz67-give-row-level-test-evidence-a-sound-repeatable-driver-and-f.ipd.md
    .aw/records/plans/executed/20260929-optanywhere-01-63joy-jug80-accept-options-anywhere-among-positional-arguments-on-every.ipd.md
    .aw/records/plans/executed/20260929-fixtermfloor-01-22wak-xeb82-key-the-derive-plan-status-baseline-by-plan-id6-so-a-termina.ipd.md
    .aw/records/plans/executed/20260929-posgate-01-51moz-cob77-close-the-residue-plan-17qar-gop87-leaves-when-it-gates-the-posit.ipd.md
    .aw/records/plans/executed/20260929-fixrunscolors-01-45fez-mer31-resolve-the-attention-run-column-through-the-shared-lifecycl.ipd.md
    .aw/records/plans/executed/20260929-injectsumnew-00-92xef-fiz79-refuse-an-unsafe-descriptive-value-at-spec-and-release-creat.ipd.md
    .aw/records/plans/executed/20260929-injectsumnew-01-61map-sum98-refuse-an-unsafe-descriptive-value-at-every-specs-and-releas.ipd.md
    .aw/records/plans/executed/20260929-injectsumnew-02-33coy-xiy45-confine-the-derived-filename-so-a-specs-date-cannot-write-ou.ipd.md
    .aw/records/plans/executed/20260929-injectsumnew-03-71duq-cev18-give-the-specs-and-releases-checkers-the-unsafe-descriptive.ipd.md
    .aw/records/plans/executed/20260929-redoclist-01-86puz-zun72-delete-the-dead-ast-freeze-exemption-tables-so-the-two-docst.ipd.md
    .aw/records/plans/executed/20260929-refusechildat0-01-28hes-wot14-refuse-a-kind-child-at-order-0-in-aw-group-and-aw-rename-by.ipd.md
    .aw/records/plans/executed/20260929-wirefields-01-86nop-cug35-wire-fields-onto-the-shared-output-mode-parents-so-every-age.ipd.md
    .aw/records/plans/executed/20260929-auditpathleak-01-73mer-faz62-pin-the-leak-detector-fixture-inputs-as-location-independent.ipd.md
    .aw/records/plans/executed/20260929-rdyabsent-01-72ran-yaf42-record-the-no-backfill-decision-by-pinning-absence-as-the-co.ipd.md
    .aw/records/plans/executed/20260929-reattclose-02-19vun-mab33-perform-the-retired-lane-backlog-close-in-a-coordinator-owne.ipd.md
    .aw/records/plans/executed/20260929-refusalleak-01-63qew-jay86-redact-absolute-paths-at-the-one-refusal-writer-so-every-ref.ipd.md
    .aw/records/plans/executed/20260929-relnextres-01-87var-far79-resolve-the-release-sentinel-through-a-typed-explicit-succes.ipd.md
    .aw/records/plans/executed/20260929-fixcrashmal-01-77gor-dap43-render-a-malformed-queue-entry-as-an-honest-row-so-the-run-s.ipd.md
    .aw/records/plans/executed/20260929-specrotfix-01-47giw-gos49-repoint-the-dead-spec-76hik-sih74-quoted-string-citation-at-the-s.ipd.md
    .aw/records/plans/executed/20260929-secbound-01-25xun-son70-give-the-suite-one-bounded-section-extractor-that-refuses-in.ipd.md
    .aw/records/plans/executed/20260929-secbound-02-31get-ruc20-convert-the-measured-unbounded-section-sites-onto-the-bounde.ipd.md
    .aw/records/plans/executed/20260929-selnarrow-01-81kin-puf33-document-the-two-match-selector-narrowing-sites-as-independe.ipd.md
    .aw/records/plans/executed/20260929-selquiet-01-35xon-haf92-make-aw-find-refuse-a-zero-match-selector-with-exit-2-exempt.ipd.md
    .aw/records/plans/executed/20260929-sevtruth-01-78tem-cud62-report-each-finding-s-real-severity-in-the-doctor-and-attent.ipd.md
    .aw/records/plans/executed/20260929-specmintid6-01-56qun-giz41-mint-an-id6-for-the-two-live-legacy-specs-so-they-are-reacha.ipd.md
    .aw/records/plans/executed/20260929-specfin7ck-01-30yew-qir17-close-the-r6-1-porcelain-fork-and-refresh-spec-50wuq-buw14-s-two.ipd.md
    .aw/records/plans/executed/20260929-specfin7ck-02-46tuy-yen43-re-verify-the-changed-criteria-and-hand-spec-50wuq-buw14-to-the-m.ipd.md
    .aw/records/plans/executed/20260929-speckwfix-01-73tib-zij31-correct-spec-69pev-qin86-s-stale-claim-that-aw-check-reviews-fail.ipd.md
    .aw/records/plans/executed/20260929-strandexit-01-89riy-cum27-make-a-stranded-run-exit-nonzero-so-the-process-code-stops-c.ipd.md
    .aw/records/plans/executed/20260929-toolevtext-01-38tub-sif56-make-capture-command-s-output-text-contract-explicit-and-tes.ipd.md
    .aw/records/plans/executed/20260929-treegap-01-65nud-kon22-answer-an-id6-that-lives-in-a-deliberately-untracked-records.ipd.md
    .aw/records/plans/executed/20260929-guardagentrec-01-34waz-cab90-degrade-an-invalid-aw-agent-v1-record-into-a-conforming-erro.ipd.md
    .aw/records/plans/executed/20260929-specscountfix-01-58xin-fur48-report-the-examined-count-on-the-human-specs-check-surface-s.ipd.md
    .aw/records/plans/executed/20260929-verbdouble-01-62vus-com18-fix-the-shipped-doubled-verb-remedy-and-pin-the-whole-class.ipd.md
    .aw/records/plans/executed/20260929-vreach-01-50pub-jev33-catch-a-v-item-whose-demanded-runtime-demonstration-no-code.ipd.md
    .aw/records/plans/executed/20260929-warnadvisory-01-64vuv-ciq76-document-the-severity-tier-contract-so-warning-is-not-mistak.ipd.md
    .aw/records/plans/executed/20260929-wlockbudget-01-48mib-guk20-render-the-now-fail-closed-writer-lock-refusal-as-an-outcome.ipd.md
    .aw/records/plans/executed/20260929-fixstoptrig-01-96nav-zas16-restore-the-sigterm-and-terminal-rung-end-to-end-stop-covera.ipd.md
    .aw/records/plans/executed/20260929-fixid6dash-01-70xav-yow72-read-a-prompt-s-id6-from-its-metadata-comment-and-filename-s.ipd.md
    .aw/records/plans/executed/20260929-fixrenderhint-01-94yih-bef72-stop-the-cli-printing-the-retracted-non-tty-auto-switch-prom.ipd.md
    .aw/records/plans/executed/20260929-fixcitations-01-44mim-hix28-report-a-dangling-record-citation-in-packaged-source-as-a-ch.ipd.md
    .aw/records/plans/executed/20260930-specguardbyte-01-96ves-yur18-make-spec-76hik-sih74-section-4-2-byte-equality-promise-true-agai.ipd.md
    .aw/records/plans/executed/20260930-packagingguard-01-37kiy-jek58-restore-a-behavioral-wheel-ship-vs-dev-packaging-guard-and-c.ipd.md
    .aw/records/plans/executed/20260930-fixstalemarker-01-63guk-toh70-correct-the-managed-suite-instruction-s-stale-marker-filter.ipd.md
    .aw/records/plans/executed/20260930-fixipdlintdate-01-57sap-tav20-flag-a-present-but-unparseable-date-instead-of-letting-it-re.ipd.md
    .aw/records/plans/executed/20260930-jsonleakfix-01-36yap-kag43-give-the-json-surface-one-declared-leak-posture-and-sanitize.ipd.md
    .aw/records/plans/executed/20260930-validatemetad-01-58puw-diq85-flag-a-duplicated-metadata-bullet-and-a-non-blocked-or-unsaf.ipd.md
    .aw/records/plans/executed/20260930-gradplainmov-01-86qoc-red37-grade-the-plain-moved-scope-target-finding-as-advisory-and-p.ipd.md
    .aw/records/plans/executed/20260930-advisoryhdr-01-85seq-vez94-stop-the-commit-and-work-begin-advisory-heading-hardcoding-w.ipd.md
    .aw/records/plans/executed/20260930-attmodel-00-96fub-git25-record-the-resolved-model-per-attempt-so-run-analytics-can-c.ipd.md
    .aw/records/plans/executed/20260930-attmodel-01-98mab-hak26-record-the-frozen-launch-model-on-every-attempt-so-a-per-att.ipd.md
    .aw/records/plans/executed/20260930-attmodel-02-79kuh-peq78-observe-the-model-the-opencode-host-actually-used-for-a-turn.ipd.md
    .aw/records/plans/executed/20260930-attmodel-03-50hog-yod86-read-the-per-attempt-model-in-analytics-and-the-dashboard-so.ipd.md
    .aw/records/plans/executed/20260930-awinbox-03-34zac-dux11-re-land-the-inbox-waiting-drops-counter-that-never-reached-m.ipd.md
    .aw/records/plans/executed/20260930-backlogsidecar-01-27hun-kez24-write-the-history-sidecar-event-only-after-the-durable-recor.ipd.md
    .aw/records/plans/executed/20260930-explicitdirfix-02-85vey-miw13-decide-and-implement-explicit-dir-resolution-semantics-for-a.ipd.md
    .aw/records/plans/executed/20260930-stalecomment-01-47fux-zut32-refresh-the-stale-crash-workaround-comment-in-run-analytics.ipd.md
    .aw/records/plans/executed/20260930-deprenonce-01-35xos-vuv35-print-each-unmet-dependency-s-reason-once-by-stripping-the-r.ipd.md
    .aw/records/plans/executed/20260930-sweepstatus-01-46fan-dar37-sweep-the-status-token-readers-for-a-dead-comparison-the-sta.ipd.md
    .aw/records/plans/executed/20260930-resumeverif-01-30huv-hov48-document-the-resume-subcommand-verification-flag-asymmetry-i.ipd.md
    .aw/records/plans/executed/20260930-dispreach-01-78kiv-rap17-report-the-runs-the-filters-excluded-instead-of-answering-a.ipd.md
    .aw/records/plans/executed/20260930-dispreach-02-30wif-hog83-give-aw-set-dry-run-the-same-per-artifact-noop-disposition-i.ipd.md
    .aw/records/plans/executed/20260930-guardreclaim-01-28dag-wox48-guard-the-interrupt-path-merged-lane-reclaim-decision-order.ipd.md
    .aw/records/plans/executed/20260930-exitcontract-01-24wuq-kok31-make-exit-contract-load-bearing-a-tree-wide-usage-error-floo.ipd.md
    .aw/records/plans/executed/20260930-restturnbound-01-90jiw-six29-restore-behavioral-turn-bound-coverage-so-spec-50wuq-buw14-a10-a1.ipd.md
    .aw/records/plans/executed/20260930-adoptmypygate-01-44xas-how77-adopt-mypy-as-a-narrowed-high-signal-static-type-gate-in-ci.ipd.md
    .aw/records/plans/executed/20260930-fixrunbound-01-74xaw-dig41-enforce-taskpacket-max-output-bytes-in-run-worker-process-so.ipd.md
    .aw/records/plans/executed/20260930-gateatrest-01-18goy-qaq98-record-a-satisfying-close-evidence-citation-durably-on-the-b.ipd.md
    .aw/records/plans/executed/20260930-gateatrest-02-69cey-kep21-give-the-release-gate-close-backstop-an-at-rest-whole-tree-a.ipd.md
    .aw/records/plans/executed/20260930-runviewhost-01-66wap-xip72-resolve-the-run-viewer-and-dashboard-host-labels-from-the-ho.ipd.md
    .aw/records/plans/executed/20260930-restoredocs-01-20qar-zuc97-restore-the-docs-check-and-docs-render-test-coverage-deleted.ipd.md
    .aw/records/plans/executed/20260930-histlabel-01-14vad-yom31-give-the-shared-backlog-history-writer-its-transition-label.ipd.md
    .aw/records/plans/executed/20260930-boundstrand-01-31tef-dah95-bound-the-stranded-lane-drift-detail-to-the-section-8-8-desc.ipd.md
    .aw/records/plans/executed/20260930-id6slotgate-02-15juw-ham67-pin-the-identity-slot-pass-to-the-terminal-inclusive-corpus.ipd.md
    .aw/records/plans/executed/20260930-docscitetrim-01-88rak-joq76-repoint-or-retire-the-dangling-test-file-citations-in-publis.ipd.md
    .aw/records/plans/executed/20260930-isoraced-01-24vey-yix33-stop-the-isolated-commit-s-compare-and-swap-exhaustion-from.ipd.md
    .aw/records/plans/executed/20260930-restoreord-01-34joz-sin20-restore-the-order-preservation-regression-guard-for-aw-group.ipd.md
    .aw/records/plans/executed/20260930-lifegate-00-90pez-tac26-replace-the-location-plus-token-lifecycle-gate-with-one-plan.ipd.md
    .aw/records/plans/executed/20260930-lifegate-01-79yoz-woh76-record-the-machine-in-driver-lock-and-add-the-plan-scoped-li.ipd.md
    .aw/records/plans/executed/20260930-lifegate-02-13sej-kiz72-delete-the-driver-token-and-the-location-guess-and-check-the.ipd.md
    .aw/records/plans/executed/20260930-lifegate-03-60ton-hiy38-nudge-toward-the-lane-when-begin-or-finalize-runs-in-main-wh.ipd.md
    .aw/records/plans/executed/20260930-malgate-00-30dak-qeb87-apply-p15-to-the-existing-gates-audit-every-anti-malice-chec.ipd.md
    .aw/records/plans/executed/20260930-malgate-01-70wuk-cag59-record-the-p15-gate-audit-every-anti-malice-mechanism-with-i.ipd.md
    .aw/records/plans/executed/20260930-malgate-02-33zec-zus68-delete-the-five-unowned-raising-predicates-in-wtiso-gate-and.ipd.md
    .aw/records/plans/executed/20260930-malgate-03-56kip-yoh65-reframe-every-determined-same-user-and-malicious-agent-justi.ipd.md
    .aw/records/plans/executed/20260930-gateaccepts-01-97guk-cox12-distinguish-a-lane-that-provably-submitted-nothing-from-one.ipd.md
    .aw/records/plans/executed/20260930-possetmsg-01-69tay-pod97-refuse-an-unsafe-descriptive-value-at-the-shared-cross-tree.ipd.md
    .aw/records/plans/executed/20260930-obsevcont-01-47rap-wit47-make-a-v-item-s-indented-multi-line-observed-evidence-count.ipd.md
    .aw/records/plans/executed/20260930-fixstaleclaims-01-69dep-mon90-correct-the-stale-trailer-consumption-claims-in-run-evidence.ipd.md
    .aw/records/plans/executed/20260930-hollowcolorpin-01-30yew-hip84-honor-a-pinned-color-depth-in-the-lifecycle-renderer-instead.ipd.md
    .aw/records/plans/executed/20260930-pollrungclear-01-18daf-gag72-teach-the-integration-poll-rung-that-a-mid-merge-base-is-not.ipd.md
    .aw/records/plans/executed/20260930-padvisible-01-63zig-zun54-promote-the-private-visible-width-padding-helper-to-one-shar.ipd.md
    .aw/records/plans/executed/20260930-staleguardcit-01-42nat-god39-correct-the-should-color-guard-citation-block-so-every-guard.ipd.md
    .aw/records/plans/executed/20260930-gatebacklog-01-10jus-xuc85-gate-the-runner-s-in-lane-backlog-close-against-main-with-a.ipd.md
    .aw/records/plans/executed/20260930-specretrymap-01-87gek-bag43-give-spec-76hik-sih74-5-5-s-retry-classes-one-declared-mapping-on.ipd.md
    .aw/records/plans/executed/20260930-readmestale-01-14ham-weq41-give-the-framework-generated-records-root-readme-a-known-shi.ipd.md
    .aw/records/plans/executed/20260930-rederiveguard-01-73fer-map93-restore-the-anti-widening-guard-that-keeps-a-release-gate-of.ipd.md
    .aw/records/plans/executed/20260930-relwriteempty-01-82ren-buh20-make-the-releases-metadata-line-writers-tolerate-an-empty-va.ipd.md
    .aw/records/plans/executed/20260930-reqids-00-40nob-xor54-decide-and-build-the-spec-requirement-id-convention-that-spe.ipd.md
    .aw/records/plans/executed/20260930-reqids-01-42qoz-sic39-specify-the-spec-requirement-id-addressing-convention-and-th.ipd.md
    .aw/records/plans/executed/20260930-reqids-02-49cod-cab33-build-the-requirement-id-parser-and-wire-spec-plan-trace-int.ipd.md
    .aw/records/plans/executed/20260930-fixpathstale-01-72jos-bup93-refuse-a-finalize-against-a-plan-path-the-runner-knows-may-b.ipd.md
    .aw/records/plans/executed/20260930-runexitvocab-01-22gog-zav72-scope-the-published-three-state-exit-claim-to-the-surface-it.ipd.md
    .aw/records/plans/executed/20260930-runsexits-01-66muq-siz62-declare-runs-next-and-runs-status-by-their-measured-exit-cod.ipd.md
    .aw/records/plans/executed/20260930-runverdict-01-65taw-qox74-advertise-the-verifier-verdict-tokens-the-runner-actually-ac.ipd.md
    .aw/records/plans/executed/20260930-runverdict-08-57jef-wud42-extract-the-tool-calls-a-verifier-turn-actually-made-from-it.ipd.md
    .aw/records/plans/executed/20260930-runverdict-09-68cim-yop26-record-the-verifier-corroboration-verdict-on-the-attempt-and.ipd.md
    .aw/records/plans/executed/20260930-runviewdisc-03-24xaw-huz95-retire-the-redundant-status-tolerance-enumeration-in-artifac.ipd.md
    .aw/records/plans/executed/20260930-runwire-00-78nug-xiw26-wire-the-run-state-machine-into-the-host-runners.ipd.md
    .aw/records/plans/executed/20260930-runwire-01-14kis-moh84-map-the-driver-item-status-vocabulary-onto-run-state-through.ipd.md
    .aw/records/plans/executed/20260930-runwire-02-66vum-veq61-enforce-verifier-session-independence-and-verifier-state-aut.ipd.md
    .aw/records/plans/executed/20260930-measuredreadid-01-38suy-hoj73-retire-the-two-host-read-id-re-exports-onto-a-self-evidencin.ipd.md
    .aw/records/plans/executed/20260930-measuredreadid-01-58zon-fax37-resolve-the-two-read-id-re-exports-in-the-host-runners-again.ipd.md
    .aw/records/plans/executed/20260930-hostdedupdup-01-62nor-kir15-enforce-the-no-duplicate-top-level-definition-property-in-ci.ipd.md
    .aw/records/plans/executed/20260930-fixuntrailersc-01-88yaf-xib71-record-the-disregarded-out-of-scope-paths-in-the-plan-s-perm.ipd.md
    .aw/records/plans/executed/20260930-sevreg-01-95xec-tik61-register-the-five-unregistered-live-drift-rules-with-recorde.ipd.md
    .aw/records/plans/executed/20260930-sevvocab-01-76tix-qaq65-translate-leak-sanitizer-severities-into-the-canonical-vocab.ipd.md
    .aw/records/plans/executed/20260930-statuscov-01-82boy-hif29-honor-the-ascii-single-byte-guarantee-in-the-runner-statusli.ipd.md
    .aw/records/plans/executed/20260930-statuscov-02-50web-vuy80-restore-behavioral-coverage-of-the-statusline-surface-the-su.ipd.md
    .aw/records/plans/executed/20260930-strandhead-01-38gic-pir37-put-the-stranded-review-shape-into-the-outcome-word-ladder-s.ipd.md
    .aw/records/plans/executed/20260930-structpin-03-80tep-zin93-delete-the-two-redundant-length-literals-that-restate-a-neig.ipd.md
    .aw/records/plans/executed/20260930-tsvagent-01-62dob-moq70-route-the-three-surviving-tsv-agent-surfaces-onto-aw-agent-v.ipd.md
    .aw/records/plans/executed/20260930-boundreach-01-12fov-pux88-make-a-run-finding-code-s-bound-binding-mean-a-run-can-reach.ipd.md
    .aw/records/plans/executed/20260930-vresultvocab-01-42def-ger72-state-the-accepted-validation-result-vocabulary-where-an-aut.ipd.md
    .aw/records/plans/executed/20260930-fullautomsgdef-01-96bof-waq26-give-the-host-invariant-full-auto-approval-message-one-defin.ipd.md
    .aw/records/plans/executed/20260930-auditlost-01-25dux-baz13-build-a-reproducible-lost-guard-census-over-the-two-suite-tr.ipd.md
    .aw/records/plans/executed/20260930-migrate35cold-01-38doy-tuj61-migrate-the-35-cold-status-research-docs-from-the-hot-root-i.ipd.md
    .aw/records/plans/executed/20260930-migrate35cold-02-16yad-pih35-detect-a-research-doc-whose-status-tier-contradicts-its-on-d.ipd.md
    .aw/records/plans/executed/20260930-scanconst-01-87fec-tom84-report-divergent-module-level-constants-in-the-runner-fork-s.ipd.md
    .aw/records/plans/executed/20261001-guaranteerun-01-89cis-puj66-guarantee-the-run-directory-outcomes-parent-at-the-one-site.ipd.md
    .aw/records/plans/executed/20261001-permtimeout-01-46him-nuz28-record-that-stdout-permission-detection-is-impossible-keep-t.ipd.md
    .aw/records/plans/executed/20261001-exitcodescope-01-11pov-pin65-decide-and-publish-what-exit-contract-means-a-returned-code.ipd.md
    .aw/records/plans/executed/20261001-docmeasuredtab-01-12jow-biy48-document-the-table-driven-test-convention-as-the-measured-ho.ipd.md
    .aw/records/plans/executed/20261001-utcdatealign-01-34sip-fob64-unify-every-artifact-history-date-onto-the-utc-clock-ruled-b.ipd.md
    .aw/records/plans/executed/20261001-checkdetailbd-01-73nih-yug51-bring-every-carrier-obligation-check-detail-inside-the-secti.ipd.md
    .aw/records/plans/executed/20261001-fixyamlnewline-01-70muw-kiw26-refuse-an-unsafe-descriptive-value-at-every-research-write-p.ipd.md
    .aw/records/plans/executed/20261001-fixspecnonrec-01-15xov-qec26-make-agy-run-resolve-spec-recursive-with-ignored-path-filter.ipd.md
    .aw/records/plans/executed/20261001-fixauditcache-02-24waz-fes48-close-the-artifact-audit-cache-s-blindness-to-an-in-place-re.ipd.md
    .aw/records/plans/executed/20261001-fixauditcache-02-65ces-ced10-restore-the-artifact-audit-verdict-coverage-as-outcome-tests.ipd.md
    .aw/records/plans/executed/20261001-fixauditcache-03-66xud-dun53-evict-one-entry-from-the-artifact-audit-index-cache-instead.ipd.md
    .aw/records/plans/executed/20261001-fixwinhomeleak-01-98zar-taw26-make-aw-sanitize-fix-rewrite-the-windows-home-class-it-alrea.ipd.md
    .aw/records/plans/executed/20261001-backlogutcg-01-72jaw-qej51-give-the-utc-history-date-ruling-a-durable-cross-spelling-gu.ipd.md
    .aw/records/plans/executed/20261001-anycarrier-02-61qis-tig23-correct-the-three-shipped-handoff-prose-sites-to-state-the-a.ipd.md
    .aw/records/plans/executed/20261001-guaranteefix-02-85fop-rev98-stop-spec-76hik-sih74-5-2-guarantee-rows-1-and-3-claiming-push-de.ipd.md
    .aw/records/plans/executed/20261001-backlogtrans-01-35fev-jow40-give-backlog-items-an-enumerated-transition-table-so-an-ille.ipd.md
    .aw/records/plans/executed/20261001-brgate-01-81hoj-war85-bound-every-blocks-release-reader-and-writer-to-the-metadata.ipd.md
    .aw/records/plans/executed/20261001-unifyhomepath-01-21vam-qiv27-hold-the-three-home-path-regexes-as-one-datum-shared-by-agen.ipd.md
    .aw/records/plans/executed/20261001-destshadow-03-76fos-zuv82-refuse-at-parser-build-an-argparse-dest-that-shadows-an-ance.ipd.md
    .aw/records/plans/executed/20261001-fixplandatefb-01-73vas-bid68-give-the-archive-verb-s-plan-date-the-same-filename-tiers-th.ipd.md
    .aw/records/plans/executed/20261001-fix7agentcrash-01-30dut-maj70-give-the-seven-aw-config-verbs-a-working-schema-valid-agent.ipd.md
    .aw/records/plans/executed/20261001-awrenamegroup-00-43ruc-vep99-make-aw-rename-and-aw-group-honour-json-and-agent-across-eve.ipd.md
    .aw/records/plans/executed/20261001-awrenamegroup-01-12def-koc97-carry-the-rename-and-group-facts-out-of-the-backends-in-a-ty.ipd.md
    .aw/records/plans/executed/20261001-awrenamegroup-02-51jag-ted34-emit-the-aw-agent-v1-payload-once-at-the-rename-and-group-di.ipd.md
    .aw/records/plans/executed/20261001-awrenamegroup-03-49niw-reb52-silence-the-nested-index-refresh-and-pin-the-machine-surface.ipd.md
    .aw/records/plans/executed/20261001-emptyscope-01-31rut-ras68-warn-and-record-when-an-execution-modified-none-of-its-decla.ipd.md
    .aw/records/plans/executed/20261001-sanitizesel-01-50tek-jot85-stop-a-home-path-selector-crashing-the-attention-runs-and-pa.ipd.md
    .aw/records/plans/executed/20261001-exitblocked-01-96kos-caf52-make-a-step-s-running-state-durable-so-the-unknown-outcome-r.ipd.md
    .aw/records/plans/executed/20261001-fixreceiptterm-01-64fik-gev13-pin-both-suppressors-of-the-terminal-plan-scope-drift-silenc.ipd.md
    .aw/records/plans/executed/20261001-fbkfix-01-26vuz-kag83-make-the-execute-item-core-driver-module-fallbacks-either-wo.ipd.md
    .aw/records/plans/executed/20261001-unifhistclock-01-51qun-vot58-converge-the-eight-duplicate-history-clock-reports-onto-the.ipd.md
    .aw/records/plans/executed/20261001-strikeseven-01-47gof-muh49-strike-the-seven-dangling-norunnerimporttests-citations-and.ipd.md
    .aw/records/plans/executed/20261001-fixmissingdrv-00-27cix-xan48-decide-what-survives-of-the-dormant-conformance-harness-and.ipd.md
    .aw/records/plans/executed/20261001-fixmissingdrv-01-73vix-kah22-revive-the-dormant-conformance-matrix-as-a-live-structural-g.ipd.md
    .aw/records/plans/executed/20261001-fixmissingdrv-02-77kim-vok40-restore-the-renderer-level-output-quality-gates-so-the-four.ipd.md
    .aw/records/plans/executed/20261001-fixpreviewbug-01-98nin-bat19-stop-a-no-apply-finalize-preview-completing-the-committed-in.ipd.md
    .aw/records/plans/executed/20261001-backlogdupmeta-01-56riz-wih91-detect-a-duplicated-single-valued-metadata-bullet-on-a-spec.ipd.md
    .aw/records/plans/executed/20261001-specimplstatus-01-22noz-pas97-transition-spec-69pev-qin86-to-implemented-through-implementing-w.ipd.md
    .aw/records/plans/executed/20261001-fixnextpaging-01-64zok-fax76-preserve-a-summary-s-next-paging-continuation-through-a-fiel.ipd.md
    .aw/records/plans/executed/20261001-boundstderr-01-71ruf-div45-bound-stderr-against-max-output-bytes-with-a-per-stream-cap.ipd.md
    .aw/records/plans/executed/20261001-markdownescape-01-72nay-vig93-escape-markdown-metacharacters-in-the-attention-board-s-deta.ipd.md
    .aw/records/plans/executed/20261001-validateresdat-01-92bag-joj93-validate-the-research-date-against-the-grammar-it-fills-so-a.ipd.md
    .aw/records/plans/executed/20261001-receiptrec-01-69sar-dic27-record-the-allocated-lane-in-the-begin-receipt-so-the-scope.ipd.md
    .aw/records/plans/executed/20261001-auditclosed-01-70tiy-zog93-audit-the-already-closed-release-gated-backlog-items-the-sta.ipd.md
    .aw/records/plans/executed/20261001-netnsfilter-00-60tuh-rat89-build-host-granular-outbound-egress-filtering-as-a-probed-no.ipd.md
    .aw/records/plans/executed/20261001-netnsfilter-01-69cug-tox26-probe-host-granular-egress-filtering-by-attempt-two-sided-an.ipd.md
    .aw/records/plans/executed/20261001-netnsfilter-02-71reb-has35-build-the-egress-policy-and-the-parent-owned-filtering-broke.ipd.md
    .aw/records/plans/executed/20261001-orchnonzeroord-01-81deh-tet60-refuse-an-orchestrator-at-a-nonzero-order-in-aw-group-and-aw.ipd.md
    .aw/records/plans/executed/20261001-scopeaudit-01-11heh-buw71-decide-the-scope-not-audited-advisory-s-severity-on-a-measur.ipd.md
    .aw/records/plans/executed/20261001-restlayering-01-24hez-kag40-restore-the-backlog-close-delegation-and-host-independence-g.ipd.md
    .aw/records/plans/executed/20261001-docverboseflag-01-91kug-toq73-wire-verbose-onto-the-shared-output-mode-parents-and-sanitiz.ipd.md
    .aw/records/plans/executed/20261001-deadfuncdel-01-88puz-duw12-delete-the-dead-cli-completion-configured-and-prove-no-calle.ipd.md
    .aw/records/plans/executed/20261001-killseven-01-11xim-zis27-strike-the-seven-dangling-test-run-flag-surface-citations-in.ipd.md
    .aw/records/plans/executed/20261001-rdyreq-01-75zux-dap64-require-the-readiness-field-at-reviewed-and-approved-ipd-m11.ipd.md
    .aw/records/plans/executed/20261001-rulingcarrier-01-35xes-xeh76-make-a-maintainer-ruling-s-existing-typed-reference-actually.ipd.md
    .aw/records/plans/executed/20261001-runviewdisc-04-51nuf-bat79-close-the-substantially-complete-audit-tolerance-question-on.ipd.md
    .aw/records/plans/executed/20261001-specrotfix-02-74mef-suc95-retarget-the-surviving-stale-spec-76hik-sih74-line-anchors-onto-s.ipd.md
    .aw/records/plans/executed/20261001-secbound-03-87guv-yut79-refuse-a-new-marker-located-unbounded-section-slice-in-tests.ipd.md
    .aw/records/plans/executed/20261001-setdisp-00-84toq-seh68-unify-the-forked-aw-backlog-set-and-aw-specs-set-dispatch-pa.ipd.md
    .aw/records/plans/executed/20261001-setdisp-01-80sot-goq78-deduplicate-the-two-self-commit-helpers-and-the-two-from-bac.ipd.md
    .aw/records/plans/executed/20261001-setdisp-02-25raq-cuw45-build-the-cross-spelling-differential-harness-that-makes-eve.ipd.md
    .aw/records/plans/executed/20261001-setdisp-03-56xoz-kij74-close-the-two-measured-positional-specs-set-gate-bypasses-by.ipd.md
    .aw/records/plans/executed/20261001-setdisp-04-23rag-kut30-make-aw-specs-set-status-a-thin-adapter-delegating-to-the-sh.ipd.md
    .aw/records/plans/executed/20261001-setdisp-05-92viv-cov53-make-aw-backlog-set-status-a-thin-adapter-delegating-to-the.ipd.md
    .aw/records/plans/executed/20261001-fixqrokiedate-01-91jax-pad38-repair-the-26zov-tad66-plan-s-fabricated-filename-date-and-the-th.ipd.md
    .aw/records/plans/executed/20261001-orchrowone-01-24tuf-yin75-hold-the-orchestrator-row-grammar-as-one-datum-and-render-th.ipd.md
    .aw/records/plans/executed/20261001-fixhelpclaim-01-87gib-maj15-replace-the-false-exit-code-claim-in-the-config-get-help-wit.ipd.md
    .aw/records/plans/executed/20261001-verremand-01-35zak-muf43-remand-verification-evidence-refusals-and-verification-failu.ipd.md
    .aw/records/plans/executed/20261001-anchorecord-01-99muh-toh58-anchor-the-lane-owner-record-on-the-checkout-so-an-in-lane-r.ipd.md
    .aw/records/plans/executed/20261001-extendagentmut-01-99zab-zog87-drive-every-mutation-class-machine-surface-in-an-isolated-pr.ipd.md
    .aw/records/plans/executed/20261001-fixagentbare-01-44juc-vuk51-make-aw-find-agent-emit-a-real-aw-agent-v1-record-stream-so.ipd.md
    .aw/records/plans/executed/20261002-fixsetassign-01-24rip-wop75-confine-the-research-set-assign-destination-so-a-date-cannot.ipd.md
    .aw/records/plans/executed/20261002-outerclosefix-01-26kiv-jeq27-make-the-outer-backlog-close-predicate-judge-spec-carriers-i.ipd.md
    .aw/records/plans/executed/20261002-bidisafetyfix-01-93quf-jux73-widen-the-section-8-8-control-character-predicate-to-reject.ipd.md
    .aw/records/plans/executed/20261002-restcov-01-50yat-qax25-restore-behavioral-test-coverage-for-the-release-readiness-g.ipd.md
    .aw/records/plans/executed/20261002-fixracepar-01-81wap-yam72-replace-the-two-wall-clock-lock-wait-thresholds-with-a-hands.ipd.md
    .aw/records/plans/executed/20261002-derivedeselect-01-89jip-tey10-derive-the-deselect-notice-s-category-list-from-the-run-s-ow.ipd.md
    .aw/records/plans/executed/20261002-fixsweptinput-01-16keq-fex94-cut-the-statusline-swept-input-sweep-to-a-pairwise-covering.ipd.md
    .aw/records/plans/executed/20261002-fixdoccount-01-30ber-jof41-correct-the-token-control-escape-hatch-count-in-docs-cli-age.ipd.md
    .aw/records/plans/executed/20261002-agymodel-01-97tov-sop49-record-the-model-the-antigravity-host-ran-which-today-is-nei.ipd.md
    .aw/records/plans/executed/20261002-awinbox-04-50fes-jad28-give-an-explicit-agent-consumer-the-inbox-waiting-drops-coun.ipd.md
    .aw/records/plans/executed/20261002-awrenamesel-05-43zex-wef46-run-the-whole-set-end-state-consistency-check-for-the-univer.ipd.md
    .aw/records/plans/executed/20261002-backlogtrans-02-35jet-siv91-decide-whether-any-backlog-status-transition-needs-an-author.ipd.md
    .aw/records/plans/executed/20261002-backlogtrans-03-51xom-fev30-refuse-a-staged-hand-edited-illegal-backlog-status-transitio.ipd.md
    .aw/records/plans/executed/20261002-brokenpipe-01-76puv-rew89-make-every-stdout-surface-exit-cleanly-on-a-closed-pipe-with.ipd.md
    .aw/records/plans/executed/20261002-carriergate-01-25tox-bit72-decide-whether-a-carried-open-question-gates-its-plan-and-re.ipd.md
    .aw/records/plans/executed/20261002-anchorlanehead-01-77mud-jut89-anchor-the-lane-landing-predicate-s-target-on-the-checkout-s.ipd.md
    .aw/records/plans/executed/20261002-fixcheckerrule-01-23wix-ric68-give-the-research-checker-the-unsafe-descriptive-field-rule.ipd.md
    .aw/records/plans/executed/20261002-declabsent-01-43wun-hoj56-restore-the-declared-but-absent-cli-leaf-gate-deleted-in-the.ipd.md
    .aw/records/plans/executed/20261002-dirsilent-00-42dim-sih70-stop-the-silent-dir-and-bare-cwd-under-report-across-every-r.ipd.md
    .aw/records/plans/executed/20261002-dirsilent-01-62koj-gup94-add-the-shared-non-surveyable-root-refusal-primitive-every-r.ipd.md
    .aw/records/plans/executed/20261002-dirsilent-02-95hud-sox91-convert-the-two-fail-closed-validators-specs-check-and-backl.ipd.md
    .aw/records/plans/executed/20261002-dirsilent-03-98kik-jeg54-route-the-six-resolver-bypass-sites-through-resolve-verb-rep.ipd.md
    .aw/records/plans/executed/20261002-dirsilent-04-63fig-tik40-split-the-shared-read-write-helpers-and-convert-the-remainin.ipd.md
    .aw/records/plans/executed/20261002-backlogutcfix-01-15xij-qoh23-read-the-staleness-age-marker-from-the-utc-clock-so-one-hist.ipd.md
    .aw/records/plans/executed/20261002-reqreach-01-36rig-sif22-record-the-runtime-demonstration-reachability-property-of-re.ipd.md
    .aw/records/plans/executed/20261002-gateatrest-03-28kit-buc82-delete-the-dead-backlog-done-dirs-helper-from-check-engine.ipd.md
    .aw/records/plans/executed/20261002-gateresolve-01-43qoz-poy43-resolve-a-typed-gate-ref-against-its-target-so-a-gate-cannot.ipd.md
    .aw/records/plans/executed/20261002-persistclose-01-39raz-xit32-persist-a-portable-close-evidence-citation-on-both-setter-sp.ipd.md
    .aw/records/plans/executed/20261002-hangcpu-01-97meb-tur65-make-the-per-test-hang-guard-measure-cpu-time-so-machine-loa.ipd.md
    .aw/records/plans/executed/20261002-histdedup-01-91das-dub95-deduplicate-the-same-status-history-record-on-the-aw-backlog.ipd.md
    .aw/records/plans/executed/20261002-hostcapgate-00-90bud-cuz36-make-the-probed-runner-safety-capabilities-gate-a-real-actio.ipd.md
    .aw/records/plans/executed/20261002-hostcapgate-01-38zuk-kep21-freeze-one-host-capability-descriptor-per-run-and-stop-re-pr.ipd.md
    .aw/records/plans/executed/20261002-hostcapgate-02-38jok-kat46-require-the-probed-fresh-verifier-capability-for-the-execute.ipd.md
    .aw/records/plans/executed/20261002-hostcite-01-50zeh-nif35-re-anchor-runner-shared-s-host-file-line-citations-by-symbol.ipd.md
    .aw/records/plans/executed/20261002-dupkeyreport-01-73wat-zaz36-report-a-repeated-research-front-matter-key-instead-of-silen.ipd.md
    .aw/records/plans/executed/20261002-fixdateparity-01-86kab-gug26-stamp-the-scaffold-s-draft-history-record-from-the-utc-clock.ipd.md
    .aw/records/plans/executed/20261002-refusedeatest-01-89kax-kij97-refuse-a-dead-legacy-status-comparison-at-author-time-scoped.ipd.md
    .aw/records/plans/executed/20261002-hostconstdedup-01-81mot-vif82-triage-the-ten-host-invariant-duplicated-constants-share-the.ipd.md
    .aw/records/plans/executed/20261002-addreachrule-01-33kes-yah81-put-the-runtime-demonstration-reachability-rule-in-the-scaff.ipd.md
    .aw/records/plans/executed/20261002-lanedangling-02-67soc-mik48-restore-a-behavioral-stdlib-only-guard-for-worktree-lease-an.ipd.md
    .aw/records/plans/executed/20261002-bareawupg-01-64moy-tob30-emit-a-conformant-agent-record-from-the-bare-aw-upgrade-test.ipd.md
    .aw/records/plans/executed/20261002-limitreach-01-77vef-xuk23-make-limit-honest-on-aw-check-and-aw-search-under-agent-and.ipd.md
    .aw/records/plans/executed/20261002-restsecpack-00-30rox-yaw82-restore-the-security-hardening-and-packaging-boundary-covera.ipd.md
    .aw/records/plans/executed/20261002-restsecpack-01-52jax-quc39-restore-the-security-hardening-boundary-coverage-as-outcome.ipd.md
    .aw/records/plans/executed/20261002-restsecpack-02-60red-nud25-restore-the-packaging-boundary-coverage-the-wheel-guard-does.ipd.md
    .aw/records/plans/executed/20261002-fixdatedisagr-01-97wuv-qoh60-report-a-plan-filename-date-that-disagrees-with-its-own-date.ipd.md
    .aw/records/plans/executed/20261002-spec21askalias-01-77riq-god63-decide-whether-on-conflict-s-undeclared-ask-value-is-a-decla.ipd.md
    .aw/records/plans/executed/20261002-negorder-01-29rez-mac77-refuse-an-out-of-grammar-order-in-aw-group-and-aw-rename-and.ipd.md
    .aw/records/plans/executed/20261002-depthladder-01-91pag-san87-guard-the-256-16-none-lifecycle-color-depth-ladder-by-observ.ipd.md
    .aw/records/plans/executed/20261002-backlogsettz-01-62joq-pay64-keep-the-lifecycle-transition-gate-s-coverage-when-the-utc-h.ipd.md
    .aw/records/plans/executed/20261002-awresfix-01-39viq-bed35-make-aw-research-new-comparison-honor-summary-by-composing-t.ipd.md
    .aw/records/plans/executed/20261002-advisoryhist-01-90baz-kat76-report-the-grandfathered-release-gate-close-population-throu.ipd.md
    .aw/records/plans/executed/20261002-deciderend-01-33teh-xas97-render-the-section-5-lifecycle-glyph-in-the-run-summary-tabl.ipd.md
    .aw/records/plans/executed/20261002-promptsset-01-99qoq-nah38-register-the-aw-prompts-set-subparser-and-bound-the-prompts.ipd.md
    .aw/records/plans/executed/20261002-configepilog-01-51raz-tim77-drop-the-retracted-non-tty-auto-switch-clause-from-19-cli-py.ipd.md
    .aw/records/plans/executed/20261002-rdyclosed-01-78fir-rat34-make-the-auto-approve-predicate-refuse-an-absent-readiness-f.ipd.md
    .aw/records/plans/executed/20261002-runclidoc-01-71rud-qux38-make-run-cli-s-module-docstring-agree-with-its-own-module-by.ipd.md
    .aw/records/plans/executed/20261002-runledger-01-43cud-sec96-decide-whether-a-driver-run-writes-a-hash-chained-ledger-and.ipd.md
    .aw/records/plans/executed/20261002-runverdict-10-91gaq-qek83-route-run-dashboard-s-two-per-host-tool-call-readers-through.ipd.md
    .aw/records/plans/executed/20261002-runverdict-11-11faz-tos29-decide-that-an-uncorroborated-verifier-turn-never-refuses-in.ipd.md
    .aw/records/plans/executed/20261002-scoperewrite-01-10wac-hap97-decide-and-implement-whether-a-status-transition-rewrites-ci.ipd.md
    .aw/records/plans/executed/20261002-setdispgate-01-75nej-yat30-run-the-shared-evidence-predicate-on-the-positional-aw-specs.ipd.md
    .aw/records/plans/executed/20261002-setdispgate-02-26xic-yoy47-validate-the-typed-gate-pair-in-the-shared-engine-so-both-aw.ipd.md
    .aw/records/plans/executed/20261002-restprivdoc-01-88gux-tif47-restore-the-run-analytics-privacy-doc-and-lifecycle-legend-h.ipd.md
    .aw/records/plans/executed/20261002-structpin-05-53moq-xoj27-delete-the-redundant-len-swept-24-count-literal-from-the-ter.ipd.md
    .aw/records/plans/executed/20261002-structpin-06-99bih-feh57-delete-the-last-dead-census-table-lane-integration-moved-and.ipd.md
    .aw/records/plans/executed/20261002-boundlenfix-01-29wej-hij32-split-the-section-8-8-descriptive-length-bound-into-a-one-li.ipd.md
    .aw/records/plans/executed/20261002-markfieldsv-01-53diz-bey20-relocate-the-two-live-tree-check-end-to-end-flag-tests-to-li.ipd.md
    .aw/records/plans/executed/20261002-wiredocsgate-01-37gos-dik57-wire-the-documentation-checks-into-the-release-readiness-gat.ipd.md
    .aw/records/plans/executed/20261002-utclocalfix-01-37cap-dek91-put-the-gitignored-history-sidecar-on-the-utc-clock-so-one-e.ipd.md
    .aw/records/plans/executed/20261002-finidemguard-01-83war-vux16-restore-the-reusable-plan-fail-open-guard-for-plan-already-f.ipd.md
    .aw/records/plans/executed/20261002-uonrjgcite-01-52nem-tac31-sweep-the-40guz-bip54-criteria-for-stale-citations-and-uncovered.ipd.md
    .aw/records/plans/executed/20261002-fixunknownkey-01-31deb-wut21-remove-partition-s-unreachable-unknown-key-from-both-machine.ipd.md
    .aw/records/plans/executed/20261002-fixcheckengine-01-97vaz-sap72-make-every-check-engine-finding-field-repo-relative-at-the-e.ipd.md
    .aw/records/plans/executed/20261002-runpolicydoc-01-82zev-jow34-restore-the-two-truncated-run-policy-flags-doc-comment-lines.ipd.md
    .aw/records/plans/executed/20261002-docexempttree-01-23jey-yon48-publish-the-excluded-tree-selector-answer-as-the-third-zero.ipd.md
    .aw/records/plans/executed/20261002-fixjsonforward-01-34yib-tej76-thread-the-resolved-outputcontext-into-the-leak-sanitizer-so.ipd.md
    .aw/records/plans/executed/20261002-hoistrefuse-01-16san-yuc91-hoist-the-duplicated-descriptive-refusal-helper-into-attenti.ipd.md
    .aw/records/plans/executed/20261004-gradcover-00-27zuw-hot45-make-graduation-hand-off-only-orchestrator-plans-that-are-re.ipd.md
    .aw/records/plans/executed/20261004-gradcover-01-10sob-wiq40-amend-the-run-retirement-conformance-and-ipd-specs-for-orche.ipd.md
    .aw/records/plans/executed/20261004-gradcover-02-66zag-kat16-make-the-coverage-probe-quote-the-work-it-found-and-credit-w.ipd.md
    .aw/records/plans/executed/20261004-gradcover-03-24fod-sut42-add-one-shared-orchestrator-review-readiness-check-and-the-a.ipd.md
    .aw/records/plans/executed/20261004-gradcover-04-58qop-muj91-run-the-coverage-probe-only-where-a-run-can-retire-an-orches.ipd.md
    .aw/records/plans/executed/20261004-gradcover-05-38tuz-foh82-refuse-aw-ipd-set-to-review-reviewed-and-approved-for-an-orc.ipd.md
    .aw/records/plans/executed/20261004-gradcover-06-38zij-cin49-check-the-whole-set-before-a-production-action-hands-off-a-b.ipd.md
    .aw/records/plans/executed/20261004-gradcover-07-11wiv-nen26-send-a-refused-production-or-review-action-back-for-bounded.ipd.md
    .aw/records/plans/executed/20261004-gradcover-08-27kob-kox26-let-a-production-action-resume-an-unfinished-handoff-instead.ipd.md
    .aw/records/plans/executed/20261004-gradcover-09-78wah-suc91-re-check-every-pending-orchestrator-and-send-the-failing-one.ipd.md
    .aw/records/plans/executed/20261004-gradcover-10-61faj-cof29-refuse-aw-backlog-set-graduated-and-aw-specs-set-implementin.ipd.md
    .aw/records/plans/executed/20261004-gradcover-11-81qib-foj41-state-the-orchestrator-coverage-rule-in-the-production-promp.ipd.md
    .aw/records/plans/executed/20261004-gradcover-12-82dag-feq78-prove-end-to-end-that-a-graduation-yields-an-orchestrator-th.ipd.md
    .aw/records/plans/executed/20261004-gradcover-13-42tuz-wuf50-stop-the-from-spec-nudge-for-a-plan-that-declares-no-spec-so.ipd.md
    .aw/records/plans/executed/20261006-instbugs-00-53pum-kut29-fix-the-fresh-target-install-and-research-tooling-defects-fo.ipd.md
    .aw/records/plans/executed/20261006-instbugs-01-43pit-joc57-report-the-version-of-the-build-that-is-actually-executing-a.ipd.md
    .aw/records/plans/executed/20261006-instbugs-02-88keh-qit91-make-the-install-consent-plan-show-real-paths-and-the-tracki.ipd.md
    .aw/records/plans/executed/20261006-instbugs-03-15qut-jub13-write-each-install-state-record-once-in-the-state-class-the.ipd.md
    .aw/records/plans/executed/20261006-instbugs-04-32kod-hes46-make-the-post-install-report-match-what-was-written-staged-c.ipd.md
    .aw/records/plans/executed/20261006-instbugs-05-68bap-fep58-install-the-inbox-lane-and-its-tracked-readme-into-every-tar.ipd.md
    .aw/records/plans/executed/20261006-instbugs-06-76bor-sid24-remove-retired-paths-statuses-and-naming-rules-from-installe.ipd.md
    .aw/records/plans/executed/20261006-instbugs-07-25buy-sen69-make-the-managed-agents-md-block-target-neutral-and-refuse-d.ipd.md
    .aw/records/plans/executed/20261006-instbugs-08-79baq-hic27-make-research-index-check-catch-order-kind-and-model-mismatc.ipd.md
    .aw/records/plans/executed/20261006-instbugs-09-38zoz-nav37-give-atomically-written-records-the-normal-umask-mode-instea.ipd.md
    .aw/records/plans/executed/20261006-instbugs-10-62qam-kiv97-number-the-first-non-prompt-document-in-a-new-research-set-0.ipd.md
    .aw/records/plans/executed/20261006-instbugs-11-56jow-hox48-prove-the-whole-set-with-one-fresh-install-regression-over-a.ipd.md
    .aw/records/plans/executed/20261006-runfresh-00-89biw-pin57-keep-a-long-run-on-the-toolkit-code-its-own-children-have-la.ipd.md
    .aw/records/plans/executed/20261006-runfresh-01-40wus-hud45-amend-the-run-spec-so-a-run-restarts-on-the-toolkit-code-its.ipd.md
    .aw/records/plans/executed/20261006-runfresh-02-99zit-coq84-detect-when-an-integrated-item-changed-the-toolkit-code-the.ipd.md
    .aw/records/plans/executed/20261006-runfresh-03-18vut-tiq97-restart-the-runner-on-the-current-code-between-items-and-res.ipd.md
    .aw/records/plans/executed/20261006-runfresh-04-46das-rag19-record-the-findings-when-a-finalize-or-retirement-lint-refus.ipd.md
    .aw/records/plans/executed/20261006-runfresh-05-33nun-dah77-prove-a-run-that-changes-its-own-linter-retires-its-orchestr.ipd.md
    .aw/records/plans/executed/20261006-runfresh-06-30jor-nug22-never-report-a-coverage-answer-as-recorded-when-it-was-not-w.ipd.md
    .aw/records/plans/executed/20261007-dirsilent-05-97vuf-guk39-route-the-noun-verb-backend-adapter-through-resolve-verb-rep.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-00-44mep-nir54-fix-first-send-agent-caused-run-failures-back-to-the-agent-i.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-01-87ric-cus70-rewrite-spec-76hik-sih74-run-failure-policy-as-fix-first-with-onl.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-02-81vik-han78-let-an-agent-propose-a-gate-tool-or-approach-change-and-land.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-03-25meb-fun28-send-one-shared-fix-it-message-that-names-what-failed-and-sa.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-04-70sez-qaf21-give-fix-it-turns-for-a-crashed-stalled-or-unstarted-agent-t.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-05-12bej-zeq39-give-fix-it-turns-for-hook-refusals-and-a-red-suite-at-final.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-06-61jex-fod77-send-out-of-scope-edits-back-as-revert-or-justify-and-record.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-07-18fuk-faj77-detect-untooled-status-changes-and-hook-skipping-commits-in.ipd.md
    .aw/records/plans/executed/20261007-fixfirst-08-81puc-kac21-prove-fix-first-end-to-end-with-one-scripted-run-per-failure.ipd.md
    .aw/records/plans/executed/20261007-lanegc-01-26qih-quy95-remove-a-lane-once-its-work-is-on-main-at-run-end-and-on-dem.ipd.md
    .aw/records/plans/executed/20261007-lanegc-02-81cop-gid51-name-the-real-reason-a-review-turn-failed-instead-of-blaming.ipd.md
    .aw/records/plans/executed/20261007-orchfix-01-78deb-zef19-treat-a-retired-child-as-finished-in-orchestrator-review-rea.ipd.md
    .aw/records/plans/executed/20261007-setbatch-01-19taq-qev72-ask-before-applying-the-rest-of-a-status-batch-when-some-pla.ipd.md
    .aw/records/plans/executed/20261007-setdisp-06-16fiv-tec99-audit-the-five-setdisp-children-together-and-run-the-set-lev.ipd.md
    .aw/records/plans/executed/20261007-setrefuse-01-58hat-yer23-clarify-and-style-status-refusal-messages-and-orchestrator-r.ipd.md
    .aw/records/plans/executed/20261010-partset-01-30miy-dup52-keep-each-set-s-orchestrator-with-its-children-in-aw-partiti.ipd.md
    .aw/records/plans/executed/20261011-retiretestpin-01-46dug-yiw77-record-retirement-of-the-runner-shared-module-level-import-p.ipd.md
    .aw/records/plans/executed/20261011-fixtypecheck-01-89boy-heg87-confirm-render-stream-py-typecheck-fix-and-guard-the-non-dic.ipd.md
    .aw/records/plans/executed/20261011-retirecits-01-75god-cih80-retire-dangling-citations-of-deleted-code-pin-tests-in-runne.ipd.md
    .aw/records/plans/executed/20261011-retireescap-01-52jik-zox38-retire-the-redundant-escape-detail-calls-on-drift-details-wh.ipd.md
    .aw/records/plans/executed/20261011-permtimeout-02-84fog-pif47-on-a-maintainer-delete-ruling-remove-the-never-armed-permiss.ipd.md
    .aw/records/plans/executed/20261011-permtimeout-02-40sos-xik51-deny-the-interactive-question-permission-on-non-isolated-una.ipd.md
    .aw/records/plans/executed/20261011-fixgrand-01-22mam-pot96-verify-grandfatheringandcheckertests-passes-on-the-72wad-nit19-sp.ipd.md
    .aw/records/plans/executed/20261011-reconcilelegac-01-77gub-giz17-reconcile-the-runner-s-live-failed-safely-writers-with-spec.ipd.md
    .aw/records/plans/executed/20261011-testunreachbnd-01-22qab-vot10-make-the-unreachable-binding-perturbation-test-select-a-meas.ipd.md
    .aw/records/plans/executed/20261011-cleantestcites-01-66rox-ciy74-triage-and-resolve-the-24-dangling-test-citations-attributab.ipd.md
    .aw/records/plans/executed/20261011-agentfindings-01-78koc-gez66-add-an-additive-per-severity-breakdown-beside-the-aw-agent-v.ipd.md
    .aw/records/plans/executed/20261011-fixutcdate-01-35fut-pah24-put-the-coverage-record-and-proposal-fallback-history-writer.ipd.md
    .aw/records/plans/executed/20261011-guaranteefix-03-52box-xam86-state-spec-76hik-sih74-5-2-guarantee-row-4-enforcement-status-wor.ipd.md
    .aw/records/plans/executed/20261011-reconciletest-01-25gec-maz23-reconcile-test-must-not-refuse-matrix-docstring-with-order-0.ipd.md
    .aw/records/plans/executed/20261011-fixstatushang-01-92yid-nob89-verify-the-statusline-swept-inputs-hang-is-closed-by-16keq-fex94.ipd.md
    .aw/records/plans/executed/20261011-evidpend-01-71huh-key51-require-an-executed-plan-when-a-backlog-close-cites-a-plan-a.ipd.md
    .aw/records/plans/executed/20261011-justifyrexp-01-96suh-god93-justify-agy-runipd-re-exports-by-its-same-name-idiom-and-rec.ipd.md
    .aw/records/plans/executed/20261011-ipdrunnerfix-01-19rut-kem69-repair-and-collect-the-tools-ipdrunner-shim-tests.ipd.md
    .aw/records/plans/executed/20261011-indexagent-01-98zes-cet61-aw-index-write-path-emits-an-aw-agent-v1-record-under-agent.ipd.md
    .aw/records/plans/executed/20261011-trackdangling-00-77rih-bep48-retire-or-repoint-the-residual-unowned-19313eed-dangling-tes.ipd.md
    .aw/records/plans/executed/20261011-trackdangling-01-13gin-wec89-retire-or-repoint-the-residual-dangling-test-citations-in-ru.ipd.md
    .aw/records/plans/executed/20261011-trackdangling-02-34sud-fec81-retire-or-repoint-the-dangling-test-citations-in-the-host-dr.ipd.md
    .aw/records/plans/executed/20261011-trackdangling-03-85weg-kaj33-retire-or-repoint-the-dangling-test-citations-in-the-non-run.ipd.md
    .aw/records/plans/executed/20261011-trackdangling-04-79zeq-zeq68-reconcile-the-shipped-source-dangling-census-and-file-the-un.ipd.md
    .aw/records/plans/executed/20261011-checkrulelive-01-29gud-xik14-add-an-advisory-check-rule-flagging-shipped-source-comments.ipd.md
    .aw/records/plans/executed/20261011-widenfilter-01-13soc-per61-widen-the-handoff-arm-so-every-from-backlog-carrier-gated-or.ipd.md
    .aw/records/plans/executed/20261011-restorecli-01-74pew-gin69-verify-the-41kap-yah27-restoration-discharged-18bem-heb92-and-pin-that.ipd.md
    .aw/records/plans/executed/20261011-livesweep-01-61ded-ras65-make-the-live-per-leaf-conformance-sweep-a-non-vacuous-fact.ipd.md
    .aw/records/plans/executed/20261011-fixspecvalid-01-64sop-zay89-verify-specs-validate-spec-accepts-spec-72wad-nit19-and-close-the.ipd.md
    .aw/records/plans/executed/20261011-shardglobfix-01-64zuw-diy64-make-agy-run-resolve-ipd-recursive-so-sharded-plans-resolve.ipd.md
    .aw/records/plans/executed/20261011-tools2tests-01-63way-mew13-relocate-tools-test-agy-run-py-into-tests-and-gate-against-u.ipd.md
    .aw/records/plans/executed/20261011-humancheckcnt-01-80cuy-qiv10-report-examined-counts-on-the-human-check-surfaces-of-backlo.ipd.md
    .aw/records/plans/executed/20261011-runexitvocab-02-12xem-vut36-retarget-the-two-stale-severity-tier-citations-left-pointing.ipd.md
    .aw/records/plans/executed/20261011-runledger-02-88jen-vof33-make-run-suite-check-s-captured-ledger-records-schema-valid.ipd.md
    .aw/records/plans/executed/20261011-runverdict-12-87hop-bur10-resolve-the-antigravity-tool-name-through-one-shared-precede.ipd.md
    .aw/records/plans/executed/20261011-scoperewrite-02-18nit-muh29-guard-aw-rename-group-citation-rewrites-against-in-flight-be.ipd.md
    .aw/records/plans/executed/20261011-setdispfork-01-89ruv-mak22-collapse-the-residual-cli-main-set-dispatch-fork-so-both-spe.ipd.md
    .aw/records/plans/executed/20261011-structpin-07-91ves-muc21-delete-the-redundant-len-terminal-states-canonical-14-count.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-00-82rij-fut49-audit-and-mutation-prove-behavioral-coverage-across-the-unci.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-01-89zuw-xoj42-add-a-reproducible-uncited-deleted-file-inventory-to-the-los.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-02-54vov-mew16-add-a-deleted-test-replay-harness-that-runs-a-trim-deleted-t.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-03-57wap-yaz80-add-a-worktree-isolated-mutation-probe-that-reports-whether.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-04-15dav-coy50-add-a-coverage-differential-that-finds-production-lines-only.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-05-72qij-max83-run-the-uncited-file-audit-and-record-each-file-s-verdict-an.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-06-41zas-yop31-derive-the-asserted-production-property-for-each-lost-guard.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-07-60yik-nez87-mutation-prove-the-derived-properties-on-a-bounded-probe-bud.ipd.md
    .aw/records/plans/executed/20261011-uncitedaudit-08-94dor-xuk14-file-each-unguarded-or-regressed-property-as-grouped-backlog.ipd.md
    .aw/records/plans/executed/20261011-uonrjgcite-02-90qor-peq13-give-40guz-bip54-criterion-a5-s-golden-output-clause-a-committed.ipd.md
    .aw/records/plans/executed/20261011-reconcileptr-01-37jet-wir99-reconcile-the-long-form-live-artifact-rubric-bullet-to-the-v.ipd.md
    .aw/records/plans/executed/20261011-ocprofilel-01-77guq-baf15-verify-the-five-aw-oc-profile-leaves-stay-declared-and-the-w.ipd.md
    .aw/records/plans/executed/20261011-sigtermexit-01-36had-bow81-make-aw-pwatch-return-143-on-sigterm-while-keeping-exit-0-on.ipd.md
    .aw/records/plans/executed/20261012-fixkeyerr-01-39ric-rer39-confirm-and-harden-the-collision-guard-mutation-test-against.ipd.md
    .aw/records/plans/executed/20261012-fixreadinv-01-39zod-dew99-make-the-readiness-invariant-tests-plan-fixture-hermetic-so.ipd.md
    .aw/records/plans/executed/20261012-specreplan-01-34fef-kix83-give-an-implementing-spec-with-uncited-non-deferred-trace-id.ipd.md
    .aw/records/plans/executed/20261012-setrefusalword-01-82xek-quz91-settle-the-gate-summary-refusal-wording-on-the-shared-descri.ipd.md
    .aw/records/plans/executed/20261012-globalcaps-01-99sak-diy81-add-global-fix-it-turn-caps-per-artifact-per-set-and-per-run.ipd.md
    .aw/records/plans/executed/20261012-reconcilefail-01-18sab-pam85-declare-one-outcome-word-arm-per-status-token-so-canonical-f.ipd.md
    .aw/records/plans/executed/20261012-fixmuttest-01-36ter-yam32-make-the-collision-guard-mutation-test-independent-of-the-fr.ipd.md
    .aw/records/plans/executed/20261012-runnprobeuc-01-98kuf-vuz18-opt-in-memo-seam-for-runner-safety-probes-in-capability-test.ipd.md
    .aw/records/plans/executed/20261012-binddateread-01-42hey-tof41-widen-spec-98nux-gon70-section-4-4-to-bind-date-readers-to-the-cl.ipd.md
    .aw/records/plans/executed/20261012-reconcileverif-01-24nem-gof82-remove-dead-verdict-pre-seeds-and-prove-the-verdict-comes-fr.ipd.md
    .aw/records/plans/executed/20261012-fallbacks4none-01-72geh-pam34-give-the-four-none-defaulted-execute-item-core-bindings-work.ipd.md
    .aw/records/plans/executed/20261012-gitidfix-01-22kay-dam46-guard-the-real-checkout-s-git-config-against-test-identity-l.ipd.md
    .aw/records/plans/executed/20261012-argparsesilent-01-12xoj-nar57-emit-an-aw-agent-v1-cannot-run-record-when-argparse-or-an-ea.ipd.md
    .aw/records/plans/executed/20261012-agentident-01-64var-nep99-mark-every-aw-made-commit-as-agent-made-with-an-agent-commit.ipd.md
    .aw/records/plans/executed/20261012-brgate-02-23wuv-mis88-bound-the-six-sibling-releases-line-writers-strip-to-the-met.ipd.md
    .aw/records/plans/executed/20261012-containturns-01-33doc-muj44-contain-agent-turn-writes-to-the-operator-s-user-config.ipd.md
    .aw/records/plans/executed/20261012-carriergate-01-77jeb-tid40-pass-the-parsed-edge-s-id6-to-the-runner-review-findings-dep.ipd.md
    .aw/records/plans/executed/20261012-cihealth-00-91fig-cok22-see-ci-fail-again-and-keep-it-from-going-unseen.ipd.md
    .aw/records/plans/executed/20261012-cihealth-01-62tew-bom35-make-ci-pass-again-on-every-leg.ipd.md
    .aw/records/plans/executed/20261012-cihealth-02-24coq-bop80-run-a-periodic-checkup-every-n-commits-and-show-its-result.ipd.md
    .aw/records/plans/executed/20261012-cihealth-03-36guv-mow72-stop-starting-new-run-work-when-ci-has-not-passed-in-n-commi.ipd.md
    .aw/records/plans/executed/20261012-cihealth-04-45waf-bat75-refuse-to-merge-a-lane-that-makes-a-spec-line-pointer-stale.ipd.md
    .aw/records/plans/executed/20261012-cleancfg-01-31hox-req54-write-clean-target-project-config-and-install-state-under-aw.ipd.md
    .aw/records/plans/executed/20261012-closemsg-01-72yep-cus57-explain-why-each-backlog-item-is-still-open-at-run-end-and-c.ipd.md
    .aw/records/plans/executed/20261012-fixcoldepthpin-01-44wig-pif26-generic-color-axis-honors-the-color-depth-pin.ipd.md
    .aw/records/plans/executed/20261012-refreshcomment-01-17gup-rez19-refresh-the-run-analytics-cli-query-summary-comment-now-that.ipd.md
    .aw/records/plans/executed/20261012-hostrunnermask-01-63vob-moh27-correct-host-runner-redaction-docstrings-to-say-detected-and.ipd.md
    .aw/records/plans/executed/20261012-redactcasefold-01-34muk-wag74-case-fold-redactionpolicy-sensitive-key-matching.ipd.md
    .aw/records/plans/executed/20261012-gradfix-00-89bip-zuv40-stop-backlog-graduation-runs-from-failing-on-already-finishe.ipd.md
    .aw/records/plans/executed/20261012-gradfix-01-53kiy-buw79-close-a-backlog-item-whose-carriers-are-all-executed-instead.ipd.md
    .aw/records/plans/executed/20261012-gradfix-02-75joz-pod46-take-the-graduation-baseline-from-the-same-commit-the-lane-i.ipd.md
    .aw/records/plans/executed/20261012-addlivecorpus-01-37giy-dow52-make-the-continuation-verdict-neutrality-corpus-test-accept.ipd.md
    .aw/records/plans/executed/20261012-histdedup-02-84wan-gut72-bound-the-workflow-history-block-by-one-shared-rule.ipd.md
    .aw/records/plans/executed/20261012-histdedup-03-59gaw-wup61-refuse-a-backlog-item-whose-workflow-history-block-holds-no.ipd.md
    .aw/records/plans/executed/20261012-histdedup-04-62hiz-kis25-migrate-the-read-only-history-consumers-onto-the-shared-hist.ipd.md
    .aw/records/plans/executed/20261012-hostcite-02-69mur-cin48-resolve-python-source-file-line-offsets-in-comments-and-docs.ipd.md
    .aw/records/plans/executed/20261012-hostcite-03-76rov-het73-re-anchor-the-live-stale-python-source-file-line-citations-t.ipd.md
    .aw/records/plans/executed/20261012-fixinvoutc-01-46moz-kob43-correct-research-record-45siz-sav74-outcome-from-invalid-answered.ipd.md
    .aw/records/plans/executed/20261012-sanitizefix-01-91cak-xex43-emit-a-structured-record-from-aw-sanitize-s-fix-branch-and-i.ipd.md
    .aw/records/plans/executed/20261012-fixescapemv-01-94xeq-nap43-refuse-out-of-repository-destinations-in-the-shared-git-mv-f.ipd.md
    .aw/records/plans/executed/20261012-awrunsemptyst-01-89xer-roz85-aw-runs-empty-state-agent-emits-an-aw-agent-v1-summary-recor.ipd.md
    .aw/records/plans/executed/20261012-gqyoldgate-01-52bec-bot85-gate-worker-output-evidence-on-the-canonical-secret-scanner.ipd.md
    .aw/records/plans/executed/20261012-markdcslive-01-57xuf-quz94-mark-danglingcommitsearchtests-real-corpus-arm-livecorpus.ipd.md
    .aw/records/plans/executed/20261012-resttestcov-01-55rew-cux50-restore-behavioral-test-coverage-for-manifest-entry-is-selec.ipd.md
    .aw/records/plans/executed/20261012-deadrunplan-01-72kiz-don82-delete-dead-cli-run-plan-names-argv-reserialization-and-its.ipd.md
    .aw/records/plans/executed/20261012-fixstalltime-01-34jor-pok83-make-the-active-child-stall-watchdog-test-robust-to-interpre.ipd.md
    .aw/records/plans/executed/20261012-newgatevocab-01-51tij-bos25-validate-the-typed-gate-pair-at-creation-so-aw-backlog-new-r.ipd.md
    .aw/records/plans/executed/20261012-awfindlimit-01-43woc-xak29-make-aw-find-limit-bound-the-human-row-listing-and-say-how-m.ipd.md
    .aw/records/plans/executed/20261012-clirootgate-01-48kan-wus93-family-root-agent-conformance-gate-for-every-cli-subparser-r.ipd.md
    .aw/records/plans/executed/20261012-fixconfigexcl-01-31zaw-huc96-route-aw-config-exclude-subcommand-less-refusal-through-the.ipd.md
    .aw/records/plans/executed/20261012-fixpreflight-01-79muk-sip79-pin-that-a-disabled-distinct-session-guard-makes-the-execute.ipd.md
    .aw/records/plans/executed/20261012-unifyrenderers-01-44sub-qek13-unify-the-repo-relative-path-renderers-behind-one-name-only.ipd.md
    .aw/records/plans/executed/20261012-ipdlintfix-01-88mem-fiz28-prove-build-report-yields-go-with-the-subprocess-gates-live.ipd.md
    .aw/records/plans/executed/20261012-gitmvreloc-01-44dus-fin61-keep-the-staged-git-mv-rename-when-aw-set-does-not-commit.ipd.md
    .aw/records/plans/executed/20261012-rescomp-01-33juw-zon88-give-research-documents-a-companion-directory-that-index-mv.ipd.md
    .aw/records/plans/executed/20261012-runclileak-01-50bad-pih81-redact-run-cli-human-mode-output-so-it-matches-the-machine-s.ipd.md
    .aw/records/plans/executed/20261012-runledger-03-52buf-teg82-add-aw-run-init-the-one-writer-of-a-conformant-ledger-header.ipd.md
    .aw/records/plans/executed/20261012-runverdict-13-39sis-yad33-count-an-antigravity-subagent-step-as-a-delegation-so-a-dele.ipd.md
    .aw/records/plans/executed/20261012-runverdict-13-64vuq-vid36-count-an-antigravity-failed-tool-step-as-an-errored-observat.ipd.md
    .aw/records/plans/executed/20261012-specrotfix-03-95gav-rag40-make-the-spec-anchor-detector-honest-enough-to-gate-fix-the.ipd.md
    .aw/records/plans/executed/20261012-scoperewrite-03-74nop-jop96-teach-the-status-agnostic-glob-spelling-for-record-scope-pat.ipd.md
    .aw/records/plans/executed/20261012-selquiet-02-69fov-xuz24-make-reviews-decisions-record-history-graduation-and-ipd-rec.ipd.md
    .aw/records/plans/executed/20261012-suiteeff-00-26nux-zub90-stop-wasting-full-test-suites-one-cached-bounded-serialized.ipd.md
    .aw/records/plans/executed/20261012-suiteeff-01-94nif-xoh82-stop-launching-the-runner-suite-baseline-when-nothing-will-c.ipd.md
    .aw/records/plans/executed/20261012-suiteeff-02-31pef-puk64-add-aw-suite-one-full-suite-entry-point-with-a-tree-keyed-re.ipd.md
    .aw/records/plans/executed/20261012-suiteeff-03-53sag-mew62-serialize-full-suites-machine-wide-with-a-lock-whose-wait-th.ipd.md
    .aw/records/plans/executed/20261012-suiteeff-04-71jah-cod53-measure-coverage-based-test-selection-on-real-main-steps-and.ipd.md
    .aw/records/plans/executed/20261012-toolidfail-01-56sez-hen74-make-a-tool-identity-mismatch-fail-only-the-item-instead-of.ipd.md
    .aw/records/plans/executed/20261012-fixtestssetup-01-14fej-tim75-verify-and-close-tests-test-scope-exceeded-py-setup-mint-dri.ipd.md
    .aw/records/plans/executed/20261012-fixstalepath-01-70xij-zim64-update-stale-agents-prompt-path-assertion-in-test-tracking-w.ipd.md
    .aw/records/plans/executed/20261012-inertgates-01-62pom-xam35-give-the-generated-drift-workflow-disposition-and-capability.ipd.md
    .aw/records/plans/executed/20261012-inertgates-02-24bad-zec78-add-a-read-only-aw-releases-readiness-command-that-renders-t.ipd.md
    .aw/records/plans/executed/20261012-checkunreach-01-62kum-vay44-behaviorally-gate-that-every-leaf-declaring-a-shared-common.ipd.md
    .aw/records/plans/executed/20261012-loadsens-01-82tap-qer89-classify-the-two-load-sensitive-suite-nodes-and-close-the-re.ipd.md
    .aw/records/plans/executed/20261012-specimplclose-01-72tew-sox53-surface-a-graduated-backlog-item-that-becomes-closable-when.ipd.md
    .aw/records/plans/executed/20261012-fixsevhard-01-32qaq-jed64-pin-doctor-machine-diagnostic-severity-preservation-with-reg.ipd.md
    .aw/records/plans/executed/20261012-renamemissfac-01-69qik-vuy30-rewrite-facet-less-stem-citations-on-rename-guarded-against.ipd.md
    .aw/records/plans/executed/20261012-restoresig-01-30buv-civ86-triage-and-restore-the-residual-behavioral-coverage-of-the-d.ipd.md
    .aw/records/plans/executed/20261013-hookbypassfix-01-92zaq-feh62-proposal-from-91jax-pad38-in-agent-workflows-runner-shared-py-che.ipd.md
    .aw/records/plans/executed/20261014-restorepwatch-01-53kec-nej74-restore-behavioral-pty-coverage-of-pwatch-no-color-suppressi.ipd.md
    .aw/records/plans/executed/20261014-restorerecord-01-45pug-wid28-restore-behavioral-coverage-of-record-checkpoint-stop-git-st.ipd.md
    .aw/records/plans/executed/20261014-restoreround-01-25fop-ciw50-restore-behavioral-round-trip-coverage-of-build-clustered-na.ipd.md
    .aw/records/plans/executed/20261014-renameskiprm-01-17zef-nos29-scan-readme-md-files-for-citation-rewrites-on-rename-and-gro.ipd.md
    .aw/records/plans/executed/20261014-failgaterefus-01-12rix-kes68-discriminate-live-fail-gate-items-by-attempt-failure-and-out.ipd.md
    .aw/records/plans/executed/20261014-restteststop-01-34but-bad28-restore-behavioral-tests-that-bare-stop-and-audit-are-not-re.ipd.md
    .aw/records/plans/executed/20261014-inertmanifest-01-48jok-gat15-wire-the-release-artifact-manifest-gate-to-validate-the-work.ipd.md
    .aw/records/plans/executed/20261014-triagetrunagy-01-93jug-qot17-verify-and-close-test-runagy-triage-relocation-and-collectio.ipd.md
    .aw/records/plans/executed/20261014-restorerouting-01-71yun-daw64-restore-behavioral-coverage-of-aw-commit-routing-through-the.ipd.md
    .aw/records/plans/executed/20261014-runnonemptyst-01-61hog-zur74-aw-runs-non-empty-agent-stream-and-refusals-emit-aw-agent-v1.ipd.md
    .aw/records/plans/executed/20261014-fixfieldsflag-01-55jum-tog55-honor-the-shared-fields-flag-in-parser-usage-refusals-under.ipd.md
    .aw/records/plans/executed/20261014-retireunpro-01-72ped-mad48-retire-unproven-supported-booleans-from-the-conformance-host.ipd.md
    .aw/records/plans/executed/20261014-fixsuitetmp-01-54zos-zic51-stop-project-root-climb-at-temp-roots-so-stray-tmp-aw-or-tmp.ipd.md
    .aw/records/plans/executed/20261014-fixconftestxd-01-83yej-fuy79-keep-conftest-pytest-xdist-auto-num-workers-optional-under-p.ipd.md
    .aw/records/plans/executed/20261014-restoredrift-01-25xur-zob50-restore-behavioral-coverage-of-the-repository-plans-recogniz.ipd.md
    .aw/records/plans/executed/20261014-restlintcheck-01-64kun-xom10-restore-behavioral-coverage-that-lint-file-and-check-durable.ipd.md
    .aw/records/plans/executed/20261014-restoree2e-01-40mac-zuk20-restore-behavioral-coverage-of-approved-orchestrator-end-to.ipd.md
    .aw/records/plans/executed/20261014-restlifecycle-01-73fut-coz86-restore-behavioral-coverage-of-the-lifecycle-notice-and-driv.ipd.md
    .aw/records/plans/executed/20261014-askmeplain-01-97yew-pic96-make-askme-handle-current-and-rewrite-this-question-requests.ipd.md
    .aw/records/plans/executed/20261014-fixfields-01-47wiq-dek29-honor-the-shared-fields-projection-under-agent-across-the-ni.ipd.md
    .aw/records/plans/executed/20261014-fixscenbind-01-28hij-mux66-repair-scenario-token-bindings-relocate-test-awphysical-tool.ipd.md
    .aw/records/plans/executed/20261014-restqueueexit-01-77yaq-caz40-restore-behavioral-coverage-that-run-queue-exits-nonzero-on.ipd.md
    .aw/records/plans/executed/20261014-showdiscconfig-01-92xam-vuc38-surface-discarded-agent-user-config-changes-per-run-in-aw-ru.ipd.md
    .aw/records/plans/executed/20261014-cleancfg-03-28vip-xis57-preserve-project-json-policy-keys-cutover-dates-and-local-js.ipd.md
    .aw/records/plans/executed/20261014-restoreparity-01-97feg-cih38-restore-behavioral-coverage-of-aw-check-findings-parity-betw.ipd.md
    .aw/records/plans/executed/20261014-restorecov2-01-14tuf-bab22-restore-behavioral-coverage-that-evaluate-clean-base-does-no.ipd.md
    .aw/records/plans/executed/20261014-restorerefcov-01-97qub-pak87-restore-behavioral-coverage-of-retire-refused-to-orch-reason.ipd.md
    .aw/records/plans/executed/20261014-evidpend-02-21cow-zar75-require-executed-plans-in-carrier-evidence-and-implemented-s.ipd.md
    .aw/records/plans/executed/20261014-striphyphens-01-54kut-zen71-strip-trailing-hyphens-after-slug-slice-in-hand-formatted-ba.ipd.md
    .aw/records/plans/executed/20261014-fixwrapbulleto-01-13res-nek92-keep-wrapped-prose-bullet-and-paragraph-continuations-in-una.ipd.md
    .aw/records/plans/executed/20261014-restwizcov-01-39nax-cov20-restore-behavioral-coverage-of-runner-profile-wizard-discove.ipd.md
    .aw/records/plans/executed/20261014-restcoverzero-01-85kaz-sam51-restore-behavioral-coverage-that-check-release-gate-consiste.ipd.md
    .aw/records/plans/executed/20261014-idxjsonroot-01-71nur-yus61-remove-absolute-repo-root-from-aw-index-check-json-data-whil.ipd.md
    .aw/records/plans/executed/20261014-indexallexit-01-47xoz-mok17-emit-one-aggregate-aw-agent-v1-record-for-aw-index-all-acros.ipd.md
    .aw/records/plans/executed/20261014-indexmissdir-01-16dod-nop82-refuse-aw-index-write-path-with-cannot-run-when-records-dire.ipd.md
    .aw/records/plans/executed/20261014-fixfivejson-01-38tuh-sas68-honor-the-shared-json-flag-across-the-five-non-json-leaves-a.ipd.md
    .aw/records/plans/executed/20261014-restexitcode-01-62don-vuj43-restore-behavioral-coverage-that-the-suite-exit-code-not-the.ipd.md
    .aw/records/plans/executed/20261014-verifierfail-01-96pos-req57-classify-and-remand-verifier-transport-failures-under-verifi.ipd.md
    .aw/records/plans/executed/20261014-fixdriverstate-01-95hip-gek61-wire-corrupt-run-state-exit-4-in-driver-runs-and-align-spec.ipd.md
    .aw/records/plans/executed/20261014-restcovag-01-35yej-xup60-restore-behavioral-coverage-of-the-agy-runipd-skip-permissio.ipd.md
    .aw/records/plans/executed/20261014-routeconfig-01-36not-fiz70-route-project-context-user-config-reads-through-config-confi.ipd.md
    .aw/records/plans/executed/20261014-fixgitadd-01-76suf-saf55-document-staged-rename-filtering-in-commit-backlog-transitio.ipd.md
    .aw/records/plans/executed/20261014-fixrefusals-01-89rij-jed84-emit-aw-agent-v1-cannot-run-records-on-remaining-handler-usa.ipd.md
    .aw/records/plans/executed/20261014-restorejsoncov-01-15raj-jun25-restore-behavioral-coverage-of-the-run-cli-emit-error-machin.ipd.md
    .aw/records/plans/executed/20261014-restselcov-01-96bur-pox88-restore-behavioral-coverage-of-selector-setid-precedence-ove.ipd.md
    .aw/records/plans/executed/20261014-fixtestfinal-01-63wih-veg89-pass-dir-in-test-finalize-sendback-e2e-scaffold-and-bound-fi.ipd.md
    .aw/records/plans/executed/20261014-restrevabs-01-23quz-ven68-restore-behavioral-coverage-that-reviews-is-a-type-noun-with.ipd.md
    .aw/records/plans/executed/20261014-restoredrvpin-01-71buv-ker13-restore-behavioral-coverage-of-driver-begin-child-env-pin-an.ipd.md
    .aw/records/plans/executed/20261014-fixgitaddrn-01-87dap-med24-filter-staged-rename-sources-in-commit-spec-transition-outpu.ipd.md
    .aw/records/plans/executed/20261014-promptidxword-01-64xun-sud68-report-up-to-date-and-partial-update-outcomes-in-aw-index-pr.ipd.md
    .aw/records/plans/executed/20261014-blockcolorfix-01-88kin-hum76-give-the-blocked-outcome-word-its-own-orange-208-color-inste.ipd.md
    .aw/records/plans/executed/20261014-restoreparse-01-15gac-zit14-restore-behavioral-coverage-of-parse-plan-file-and-front-mat.ipd.md
    .aw/records/plans/executed/20261014-adoptshared-01-90bov-cak69-adopt-the-shared-repo-relative-posix-renderer-across-the-rem.ipd.md
    .aw/records/plans/executed/20261014-reqids-03-36mam-wuz77-enforce-the-deferred-id-implemented-gate-and-transition-spec.ipd.md
    .aw/records/plans/executed/20261014-runledger-04-67var-beh67-amend-spec-76hik-sih74-1-2-step-8-and-5-1-to-scope-the-hash-chain.ipd.md
    .aw/records/plans/executed/20261014-runledger-05-91nuv-mos59-add-ledger-leaves-to-live-safe-leaves-once-aw-run-init-lands.ipd.md
    .aw/records/plans/executed/20261014-runledger-05-38wok-vis82-write-requirement-set-on-aw-run-init-and-add-aw-run-verify-f.ipd.md
    .aw/records/plans/executed/20261014-runledger-06-64rak-ziv35-classify-and-render-ledger-only-run-directories-in-aw-runs-v.ipd.md
    .aw/records/plans/executed/20261014-runledger-07-38dog-moc70-persist-workflow-beside-ledger-on-aw-run-init-and-verify-wor.ipd.md
    .aw/records/plans/executed/20261014-containawhome-01-45nin-ziw24-contain-incidental-agent-turn-writes-to-aw-home-while-preser.ipd.md
    .aw/records/plans/executed/20261014-restoreid6cov-01-27bez-jux23-restore-behavioral-coverage-of-global-id6s-quoted-id-over-co.ipd.md
    .aw/records/plans/executed/20261014-specrotfix-05-29kum-gat15-verify-and-close-the-source-anchors-agent-crash-fix-and-add.ipd.md
    .aw/records/plans/executed/20261014-selquiet-03-25baq-siy63-make-aw-show-refuse-a-zero-match-selector-with-exit-2-and-dr.ipd.md
    .aw/records/plans/executed/20261014-restorescan-01-91diq-qac84-restore-behavioral-coverage-of-scan-roots-classification-com.ipd.md
    .aw/records/plans/executed/20261014-structpin-08-93zug-cof47-replace-the-three-bare-vocabulary-count-literals-in-test-run.ipd.md
    .aw/records/plans/executed/20261014-fixselfren-01-73hak-cos63-refuse-renaming-or-regrouping-an-in-flight-plan-holding-a-be.ipd.md
    .aw/records/plans/executed/20261014-fixrunnerwhy-01-35soj-fof35-pass-decision-reason-and-inventory-detail-when-close-already.ipd.md
    .aw/records/plans/executed/20261014-restoresespref-01-69sab-boh84-restore-behavioral-coverage-of-ses-preference-over-an-earlie.ipd.md
    .aw/records/plans/executed/20261014-sigterm143-01-98xoz-seq17-make-the-aw-runners-table-dashboard-return-143-on-sigterm-wh.ipd.md
    .aw/records/plans/executed/20261014-consumeread-01-24beq-bir51-consume-the-release-readiness-report-in-release-review-secti.ipd.md
    .aw/records/plans/executed/20261014-fixstaleids-01-25fuf-hah34-replace-stale-and-non-resolving-owner-plan-ids-in-spec-25kzd.ipd.md
    .aw/records/plans/executed/20261014-restcovid-01-39fog-xag77-restore-behavioral-coverage-of-evaluate-clean-base-identical.ipd.md
    .aw/records/plans/executed/20261014-restperfgate-01-69caj-sug47-restore-behavioral-coverage-of-perform-gate-answer-baseline.ipd.md
    .aw/records/plans/executed/20261014-rawescbyp-01-62beq-tof99-raw-sgr-escapes-in-pwatch-runners-monitor-and-render-stream.ipd.md
    .aw/records/plans/executed/20261014-restintstderr-01-71kew-jiz66-restore-behavioral-coverage-of-oc-runipd-main-interrupt-stde.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-00-69yiy-coz81-make-clean-target-installs-leave-zero-agent-workflows-files.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-01-45jic-huq42-route-every-records-reader-and-writer-through-one-records-ro.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-02-20tav-pej34-route-every-system-bundle-reader-through-one-system-root-acc.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-03-35hob-zes19-recognize-a-clean-target-project-with-no-in-repo-aw-includin.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-04-62ses-suh21-put-clean-target-run-state-and-isolated-worktrees-under-aw-h.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-05-63dij-pay47-make-a-clean-target-install-write-nothing-into-the-target-an.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-06-84qad-cuw46-make-uninstall-remove-clean-target-home-trees-keeping-record.ipd.md
    .aw/records/plans/executed/20261015-cleantgt-07-85kaz-jew42-prove-clean-target-zero-target-delta-end-to-end-through-ordi.ipd.md
    .aw/records/plans/executed/20261015-rereview-01-16qix-nih81-let-aw-oc-review-and-aw-agy-review-re-review-a-reviewed-or-a.ipd.md
    .aw/records/plans/executed/20261015-rereview-02-45hes-hab67-flag-a-reviewed-or-approved-plan-whose-review-may-be-stale-a.ipd.md
    .aw/records/plans/executed/20261016-restcovfix-01-80kub-nev77-restore-behavioral-test-coverage-for-run-migrate-layout.ipd.md
    .aw/records/plans/executed/20261016-fixrelcrash-01-90kut-jeb24-govern-and-regression-test-the-work-begin-plan-path-relativi.ipd.md
    .aw/records/plans/executed/20261016-setmutatesrev-01-69voc-duk57-aw-set-refuses-a-review-record-instead-of-writing-a-lifecycl.ipd.md
    .aw/records/plans/executed/20261016-askmeplain-02-43qag-vaz74-run-live-askme-interactive-trials-per-host-model-and-record.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-00-21waf-jic34-relocate-project-config-and-retire-the-old-footprint-on-a-cr.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-01-52nov-rew44-refuse-a-cross-placement-policy-write-at-every-entry-point-a.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-02-35hud-taq76-pure-placement-switch-planner-with-blockers-and-per-item-mov.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-03-33tux-rem26-retire-the-old-placement-s-aw-owned-footprint-after-a-placem.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-04-71zaw-voj12-journaled-placement-switch-executor-with-verify-authority-fl.ipd.md
    .aw/records/plans/executed/20261016-cfgreloc-05-79yor-yub53-wire-the-placement-switch-into-aw-install-behind-an-explicit.ipd.md
    .aw/records/plans/executed/20261016-cleantgt-01-97tud-yog24-make-clean-target-recognition-setup-tolerate-a-zero-delta-re.ipd.md
    .aw/records/plans/executed/20261016-cleantgt-08-35mab-bop49-reverse-map-record-files-under-aw-home-to-their-owning-repos.ipd.md
    .aw/records/plans/executed/20261016-cleantgt-09-59kef-pov82-repair-the-two-red-home-backend-tests-in-test-records-root-a.ipd.md
    .aw/records/plans/executed/20261016-cleantgt-09-99cek-dun35-map-record-files-under-a-companion-records-root-to-their-own.ipd.md
    .aw/records/plans/executed/20261016-cmpreloc-00-60mag-xik36-support-placement-switches-into-and-out-of-the-public-target.ipd.md
    .aw/records/plans/executed/20261016-cmpreloc-01-15wok-fut56-extend-the-placement-switch-planner-to-companion-pairs.ipd.md
    .aw/records/plans/executed/20261016-cmpreloc-02-60vuf-gew81-execute-companion-placement-switches-with-companion-staging.ipd.md
    .aw/records/plans/executed/20261016-cmpreloc-03-35tuq-bez99-make-companion-placement-switches-reachable-from-aw-install.ipd.md
    .aw/records/plans/executed/20261016-fixhardcoded-01-30pah-tud29-decouple-test-home-records-runner-discovery-from-the-live-re.ipd.md
    .aw/records/plans/executed/20261016-rbswitch-00-72pid-ras65-stop-a-records-backend-change-from-orphaning-the-existing-re.ipd.md
    .aw/records/plans/executed/20261016-rbswitch-01-79yej-qug83-refuse-a-records-root-switch-at-every-install-entry-point-an.ipd.md
    .aw/records/plans/executed/20261016-rbswitch-02-52fan-cit98-records-only-relocation-in-the-placement-switch-planner-and.ipd.md
    .aw/records/plans/executed/20261016-rbswitch-03-90kex-pep28-wire-records-only-relocation-into-aw-install-relocate-with-e.ipd.md
    .aw/records/plans/executed/20261016-runledger-01-44hah-her20-run-init-agent-honors-fields-projection.ipd.md
    .aw/records/plans/executed/20261016-runledger-02-73tey-soq24-runs-decisions-questions-emit-structured-machine-output-runs.ipd.md
    .aw/records/plans/executed/20261016-testprune-00-96taz-pav58-prune-consolidate-and-speed-up-the-test-suite-to-a-full-reta.ipd.md
    .aw/records/plans/executed/20261016-testprune-01-21viz-yam91-build-the-test-classification-and-per-test-coverage-tooling.ipd.md
    .aw/records/plans/executed/20261016-testprune-02-90puh-qax82-delete-tests-that-pin-code-structure-names-or-architecture-r.ipd.md
    .aw/records/plans/executed/20261016-testprune-03-73mux-bor41-consolidate-duplicate-marginal-and-combinatorial-tests-into.ipd.md
    .aw/records/plans/executed/20261016-testprune-04-66dom-few65-speed-up-the-slowest-tests-and-shared-fixtures-so-the-retain.ipd.md
    .aw/records/plans/executed/20261016-testprune-05-85jeb-hey25-prove-the-pruned-suite-still-catches-regressions-with-covera.ipd.md
    .aw/records/plans/executed/20261016-testtier-01-22bek-doq45-split-the-suite-into-a-marker-selected-core-tier-under-30s-a.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-00-66kox-qer88-carry-the-uncited-trim-audit-carrier-needed-outcomes-to-reso.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-01-37goy-yez86-restore-the-deleted-benchmark-runners-and-reports-tests-and.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-02-16siv-gan62-restore-the-env-limited-run-evidence-completion-tests-with-a.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-03-31peb-zix81-re-measure-surviving-reach-for-every-rollup-key-and-pass-sha.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-04-38tet-bim59-classify-each-test-name-the-recreated-files-did-not-restore.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-05-90hiw-yim46-mutation-probe-the-reached-rollup-properties-on-a-bounded-bu.ipd.md
    .aw/records/plans/executed/20261016-trimcarry-06-48wup-sij97-file-grouped-backlog-items-for-every-rollup-gap-and-reconcil.ipd.md
    .aw/records/plans/executed/20261016-consumeread-02-40zim-wub91-release-readiness-report-a-gate-whose-input-files-are-absent.ipd.md
    .aw/records/plans/executed/20261016-consumeread-03-59san-nuq45-installer-stamps-the-resolved-version-into-the-installed-ind.ipd.md
    .aw/records/plans/executed/20261016-consumeread-04-38tar-nid62-release-readiness-disposition-a-managed-repo-s-own-workflow.ipd.md
    .aw/records/plans/executed/20261017-restcompattest-01-53fis-fih56-restore-behavioral-test-coverage-for-compat-migration.ipd.md
    .aw/records/plans/executed/20261017-loadawarebud-01-63yik-sac66-make-the-core-tier-wall-time-budget-load-aware-and-name-a-bu.ipd.md
    .aw/records/plans/executed/20261017-fixnewlinejso-01-63fem-bud37-fix-trailing-newline-inconsistency-for-project-json-during-f.ipd.md
    .aw/records/plans/executed/20261017-testexpect-01-24ron-gog13-derive-the-private-target-install-commit-expectation-instead.ipd.md
    .aw/records/plans/executed/20261017-fixhardcode-01-23foy-ruk28-eliminate-hardcoded-file-count-in-test-case-l-and-verify-der.ipd.md
    .aw/records/plans/executed/20261017-sterilizestdin-01-55yes-cik17-sterilize-stdin-in-clineverleakstheinteractivityoverridetest.ipd.md
    .aw/records/plans/executed/20261017-fix2ndinstcl-01-81bid-poq68-make-the-install-wizard-write-project-json-and-local-json-wi.ipd.md
    .aw/records/plans/executed/20261017-printreclass-01-92zec-fap37-print-reclassified-refusal-reason-on-unmeasured-integration.ipd.md
    .aw/records/plans/executed/20261017-fixtestcit-01-76mus-riz74-replace-the-nonexistent-tests-test-foo-py-example-citation-i.ipd.md
    .aw/records/plans/executed/20261017-fixruncliaerr-01-35zef-fag73-run-cli-agent-error-payloads-become-aw-agent-v1-error-record.ipd.md
    .aw/records/plans/executed/20261017-fixabsolutep-01-43dad-xoc39-render-the-aw-runs-not-a-ledger-refusal-message-with-a-repo.ipd.md
    .aw/records/plans/executed/20261017-conftestwt-01-59guq-vov39-prove-every-runner-revalidation-seam-reports-an-all-green-ov.ipd.md
    .aw/records/plans/executed/20261017-fixmypygate-01-79wox-qur28-verify-the-mypy-gate-fix-for-comms-broker-engine-and-ipd-aut.ipd.md
    .aw/records/plans/executed/20261017-fixpayloads-01-89vib-xut42-run-cli-agent-success-payloads-become-aw-agent-v1-result-rec.ipd.md
    .aw/records/plans/executed/20261017-coretier30s-01-53jok-rim41-budget-only-post-merge-red-defers-as-unmeasured.ipd.md
    .aw/records/plans/executed/20261017-awagentv1bd-01-22jab-gap48-decide-the-aw-agent-v1-protocol-boundary-for-run-cli-wide-ex.ipd.md
    .aw/records/plans/executed/20261017-order15clistd-01-82qoj-rat85-feed-interactive-stdin-in-order15clitests-legacy-migration-a.ipd.md
    .aw/records/plans/executed/20261017-awptrstale-01-54piq-quv20-keep-this-repo-s-agents-md-section-records-in-step-with-join.ipd.md
    .aw/records/plans/executed/20261017-qchan-00-26sek-zah36-let-runner-turns-ask-the-maintainer-and-take-answers-while-t.ipd.md
    .aw/records/plans/executed/20261017-qchan-01-68qag-qum61-carry-emergent-questions-in-the-worker-outcome-file-with-dri.ipd.md
    .aw/records/plans/executed/20261017-qchan-02-57xaf-ruv70-park-a-questioning-item-non-terminally-and-keep-the-queue-mo.ipd.md
    .aw/records/plans/executed/20261017-qchan-03-19niq-dom55-write-a-per-run-question-and-answer-inbox-through-one-shared.ipd.md
    .aw/records/plans/executed/20261017-qchan-04-86das-vup34-consume-answers-at-dispatch-checkpoints-and-resume-the-parke.ipd.md
    .aw/records/plans/executed/20261017-qchan-05-69nak-wat53-add-aw-runs-answer-to-answer-a-live-or-finished-run-s-questi.ipd.md
    .aw/records/plans/executed/20261017-qchan-06-90gug-dit65-make-parked-questions-visible-mid-run-in-the-statusline-a-be.ipd.md
    .aw/records/plans/executed/20261017-qchan-07-21deb-ney65-sweep-pre-existing-open-questions-before-dispatch.ipd.md
    .aw/records/plans/executed/20261017-qchan-08-51mex-qej74-deduplicate-and-order-questions-ask-at-the-drain-bound-round.ipd.md
    .aw/records/plans/executed/20261017-qchan-09-47qut-giz22-add-the-notification-channel-core-with-user-level-config-san.ipd.md
    .aw/records/plans/executed/20261017-qchan-10-48jup-fez64-add-a-standard-library-two-way-telegram-channel.ipd.md
    .aw/records/plans/executed/20261017-qchan-11-34cun-fux65-add-aw-notify-setup-test-status-and-listen.ipd.md
    .aw/records/plans/executed/20261017-qchan-12-87mac-riv24-show-question-groups-in-notification-and-chat-channels.ipd.md
    .aw/records/plans/executed/20261017-trimgap-00-47zow-pec12-restore-behavioral-test-coverage-for-the-residual-trim-audit.ipd.md
    .aw/records/plans/executed/20261017-trimgap-02-16daf-zuz31-restore-behavioral-test-coverage-for-run-analytics-cli-analy.ipd.md
    .aw/records/plans/executed/20261017-trimgap-04-46pip-yub60-restore-behavioral-test-coverage-for-run-analytics-taxonomy.ipd.md
    .aw/records/plans/executed/20261017-trimgap-05-13coh-kam58-restore-behavioral-test-coverage-for-run-packet-step-packets.ipd.md
    .aw/records/plans/executed/20261017-trimgap-06-28yaj-wum41-restore-behavioral-test-coverage-for-run-analytics-submit-tr.ipd.md
    .aw/records/plans/executed/20261017-trimgap-07-87nis-dac67-restore-behavioral-test-coverage-for-run-analytics-export.ipd.md
    .aw/records/plans/executed/20261017-trimgap-08-70siw-vib15-restore-behavioral-test-coverage-for-migration-complex-coord.ipd.md
    .aw/records/plans/executed/20261017-trimgap-09-91yah-qer89-restore-behavioral-test-coverage-for-engine-py-opt-in-hooks.ipd.md
    .aw/records/plans/executed/20261017-trimgap-10-21huc-pug58-restore-behavioral-test-coverage-for-lifecycle-fixtures-matr.ipd.md
    .aw/records/plans/executed/20261017-trimgap-11-80cof-yug17-restore-behavioral-test-coverage-for-migration-compact-contr.ipd.md
    .aw/records/plans/executed/20261017-trimgap-12-99dan-but91-restore-behavioral-test-coverage-for-migration-inventory-dis.ipd.md
    .aw/records/plans/executed/20261017-trimgap-13-42zat-xeb56-restore-behavioral-test-coverage-for-clean-delta-adapter-man.ipd.md
    .aw/records/plans/executed/20261017-trimgap-14-78ger-kam43-restore-behavioral-test-coverage-for-run-gates-human-decisio.ipd.md
    .aw/records/plans/executed/20261017-trimgap-15-50zax-rak23-restore-behavioral-test-coverage-for-run-analytics-telemetry.ipd.md
    .aw/records/plans/executed/20261017-trimgap-16-15bej-faj33-restore-behavioral-test-coverage-for-run-analytics-wizard-re.ipd.md
    .aw/records/plans/executed/20261017-trimgap-17-91xuj-yew70-restore-behavioral-test-coverage-for-the-set-executor-worktr.ipd.md
    .aw/records/plans/executed/20261017-trimgap-18-38yam-saf80-restore-behavioral-test-coverage-for-check-engine-layout-dep.ipd.md
    .aw/records/plans/executed/20261017-trimgap-19-62peg-tib19-restore-behavioral-test-coverage-for-benchmark-manifest-corp.ipd.md
    .aw/records/plans/executed/20261017-trimgap-20-59bug-ged30-restore-behavioral-test-coverage-for-layout-migration-litter.ipd.md
    .aw/records/plans/executed/20261017-trimgap-21-17rex-jot43-restore-behavioral-test-coverage-for-agy-cli-surfaces-term-c.ipd.md
    .aw/records/plans/executed/20261017-trimgap-22-95pen-haf74-restore-behavioral-test-coverage-for-rename-history-selector.ipd.md
    .aw/records/plans/executed/20261017-trimgap-23-37kuc-xez96-restore-the-stranded-run-and-dispatchable-work-tests-of-test.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-00-66gux-buz27-probe-the-319-budget-exhausted-rollup-keys-and-carry-every-u.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-01-74fes-qeh57-re-measure-head-reach-for-the-319-budget-exhausted-keys-and.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-02-48kup-jag22-mutation-probe-the-budget-exhausted-keys-with-small-survivin.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-03-46dot-miz53-mutation-probe-the-budget-exhausted-keys-with-large-survivin.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-04-14kac-roq32-mutation-probe-the-subprocess-only-budget-exhausted-keys.ipd.md
    .aw/records/plans/executed/20261017-trimprobe-05-78jog-hoz87-file-restore-backlog-items-for-every-non-guarded-probed-key.ipd.md
    .aw/records/plans/executed/20261017-fixbudgetred-01-53rup-mic16-prove-end-to-end-that-a-budget-only-post-merge-red-is-never.ipd.md
    .aw/records/plans/executed/20261017-fixtimedout-01-43duj-jen45-await-detached-baseline-thread-in-suitebaselinemodegatetests.ipd.md
    .aw/records/plans/executed/20261017-fixunbound-01-69tew-jow40-fix-unboundlocalerror-on-policycancellederror-in-cli-run-ins.ipd.md
    .aw/records/plans/executed/20261023-fixloadflake-01-89wor-gep24-diagnose-and-fix-the-load-sensitive-flake-in-selffinalizewir.ipd.md
    .aw/records/plans/executed/20261023-askmeplain-03-97yak-hak53-stop-bare-askme-from-scanning-the-repository-for-other-autho.ipd.md
    .aw/records/plans/executed/20261023-askmeplain-04-41gay-kuv83-record-only-the-reason-the-user-gave-check-the-premises-it-r.ipd.md
    .aw/records/plans/executed/20261023-askmeplain-05-58mav-ded13-make-askme-refuse-to-treat-a-code-comment-or-code-default-as.ipd.md
    .aw/records/plans/executed/20261023-askmeplain-06-20yay-jez96-make-a-plain-text-use-askme-reply-rewrite-the-outstanding-qu.ipd.md
    .aw/records/plans/executed/20261023-askmeplain-07-20kur-fos84-make-askme-write-each-answer-to-the-record-before-asking-the.ipd.md
    .aw/records/plans/executed/20261023-fixtestflak-01-66ruk-zon49-prove-and-harden-the-core-tier-gate-suite-tests-against-mach.ipd.md
    .aw/records/plans/executed/20261023-fixcachestart-01-60sob-yuq47-isolate-tests-test-suite-cache-py-from-the-machine-wide-suit.ipd.md
    .aw/records/plans/executed/20261023-oqappends-01-78jes-zum74-record-oq-answer-appends-the-pre-flight-answer-to-existing-o.ipd.md
    .aw/records/plans/executed/20261023-prodfixit-01-52van-qoq53-give-a-stalled-crashed-or-unstarted-backlog-or-spec-producti.ipd.md
    .aw/records/plans/executed/20261023-quickpipe-01-95fog-buf90-specify-the-quick-pipeline-for-small-changes-before-any-verb.ipd.md
    .aw/records/plans/executed/20261023-revcost-01-48qub-met19-record-review-readiness-on-review-attempts-and-close-the-okj.ipd.md
    .aw/records/plans/executed/20261023-trimgap-24-33moq-kov96-verify-and-lock-behavioral-coverage-for-run-analytics-findin.ipd.md
    .aw/records/plans/executed/20261023-trimgap-24-35vug-voj30-restore-behavioral-test-coverage-for-benchmark-corpus-load-c.ipd.md
    .aw/records/plans/executed/20261023-trimgap-25-83rah-nan35-probe-then-restore-core-tier-behavioral-coverage-for-ipd-lif.ipd.md
    .aw/records/plans/executed/20261023-trimgap-25-83wiz-mez62-restore-behavioral-coverage-for-the-attention-board-shared-g.ipd.md
    .aw/records/plans/executed/20261023-trimgap-25-44zob-gux61-verify-and-lock-behavioral-coverage-for-run-analytics-teleme.ipd.md
    .aw/records/plans/executed/20261023-trimgap-25-78yup-rim13-restore-behavioral-test-coverage-for-benchmark-manifest-dige.ipd.md
    .aw/records/plans/executed/20261023-trimgap-26-26quh-cid70-resolve-probe-applicability-for-run-analytics-spa-keys-and-l.ipd.md
    .aw/records/plans/executed/20261023-trimgap-26-65qox-rej49-restore-behavioral-test-coverage-for-the-run-evidence-git-pr.ipd.md
    .aw/records/plans/executed/20261023-trimgap-27-44diw-nuc34-restore-behavioral-test-coverage-for-check-engine-review-fin.ipd.md
    .aw/records/plans/executed/20261023-trimgap-27-66gaj-ciq25-lock-record-history-rename-ledger-mutation-coverage-into-the.ipd.md
    .aw/records/plans/executed/20261023-trimgap-28-74sas-vun63-lock-ipd-lint-lint-file-and-check-item-dependencies-dependen.ipd.md
    .aw/records/plans/executed/20261023-trimgap-29-99zok-fip70-restore-behavioral-coverage-for-benchmark-ablation-cell-key.ipd.md
    .aw/records/plans/executed/20261023-trimgap-29-36zey-zid66-probe-then-restore-core-tier-behavioral-coverage-for-config.ipd.md
    .aw/records/plans/executed/20261023-trimgap-29-31tiy-moc15-probe-then-restore-core-tier-behavioral-coverage-for-runner.ipd.md
    .aw/records/plans/executed/20261023-trimgap-30-46juv-bop66-restore-the-commit-refusal-diagnosis-and-mutation-verb-contr.ipd.md
    .aw/records/plans/executed/20261023-trimgap-31-82zej-jav18-restore-behavioral-coverage-for-residual-render-and-citation.ipd.md
    .aw/records/plans/executed/20261023-trimgap-32-70puq-jek32-restore-behavioral-coverage-for-residual-runner-lane-storage.ipd.md
    .aw/records/plans/executed/20261023-trimgap-33-63sut-bec68-restore-behavioral-coverage-for-agent-record-validation-id6.ipd.md
    .aw/records/plans/executed/20261023-trimgap-34-60qun-qoz91-verify-and-record-the-core-tier-guard-for-the-24-residual-ke.ipd.md
    .aw/records/plans/executed/20261023-trimgap-35-21xog-zos33-verify-and-lock-behavioral-coverage-for-run-analytics-teleme.ipd.md
    .aw/records/plans/executed/20261023-trimgap-36-32nuy-six79-reconcile-load-corpus-docstring-with-its-seed-directory-name.ipd.md
    .aw/records/plans/executed/20261023-trimgap-37-82vur-veg11-lock-trialresult-to-dict-and-runneradapter-adapter-digest-be.ipd.md
    .aw/records/plans/executed/20261023-gateslotfix-01-85dem-fec70-verify-and-lock-in-the-gate-suite-slot-isolation-fix-in-test.ipd.md
    .aw/records/plans/executed/20261024-revsteps-00-46zoq-jix14-build-stage-1-of-the-runner-driven-tiered-plan-review-and-ru.ipd.md
    .aw/records/plans/executed/20261024-revsteps-01-17wuj-buc76-split-plan-review-into-step-files-with-a-section-map-round-l.ipd.md
    .aw/records/plans/executed/20261024-revsteps-02-34xuv-kep69-add-the-review-depth-field-pre-pass-tier-facts-and-run-state.ipd.md
    .aw/records/plans/executed/20261024-revsteps-04-87poz-yew40-drive-a-plan-review-as-a-tiered-sequence-of-prompts-in-one-s.ipd.md
    .aw/records/plans/executed/20261024-revsteps-05-89mir-deq42-add-the-aw-review-re-review-marker-runner-triggers-and-the-b.ipd.md
    .aw/records/plans/executed/20261024-revsteps-09-53kuj-pem47-run-the-review-pilot-against-the-current-plan-review-and-rec.ipd.md
    .aw/records/plans/executed/20261025-writestd-00-36pan-qib80-adopt-the-technical-artifact-writing-standard-spec-26suj-qic41.ipd.md
    .aw/records/plans/executed/20261025-writestd-01-66pih-max52-ship-the-writing-standard-file-and-point-prompt-33kuq-hot28-at-it.ipd.md
    .aw/records/plans/executed/20261025-writestd-02-70buk-jov71-add-the-writing-standard-paragraph-to-the-agents-md-managed.ipd.md
    .aw/records/plans/executed/20261025-writestd-03-12ruw-yiv58-report-em-and-en-dashes-as-info-advisories-in-ipd-lint-specs.ipd.md
    .aw/records/plans/executed/20261025-writestd-04-15xad-qos36-point-the-spec-backlog-and-plan-generators-at-the-writing-st.ipd.md
    .aw/records/plans/executed/20261025-writestd-05-26seb-xor44-point-the-runner-authoring-and-review-prompts-at-the-writing.ipd.md
    .aw/records/plans/executed/20261025-writestd-06-11baq-ziv89-point-the-authoring-and-review-workflow-bodies-at-the-writin.ipd.md
    .aw/records/plans/executed/20261025-writestd-07-98juc-mec69-sweep-live-specs-against-the-writing-standard.ipd.md
    .aw/records/plans/executed/20261025-writestd-08-24kum-quv38-sweep-live-backlog-items-against-the-writing-standard.ipd.md
    .aw/records/plans/executed/20261025-writestd-09-77fus-woz20-sweep-pending-and-reusable-plans-against-the-writing-standar.ipd.md
    .aw/records/plans/executed/20261102-metastore-01-90gik-kaf87-supersede-spec-98nux-gon70-and-re-home-backlog-32yis-qef80-s-release-g.ipd.md
    .aw/records/plans/executed/20261102-metastore-02-96jav-hug94-build-the-artifact-meta-core-registry-event-schema-append-ke.ipd.md
    .aw/records/plans/executed/20261102-metastore-03-90pak-fox29-serve-aw-show-history-aw-show-format-json-and-aw-index-rebui.ipd.md
    .aw/records/plans/executed/20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md
    .aw/records/plans/executed/20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md
    .aw/records/plans/executed/20261102-metastore-06-24nef-poc55-move-the-status-set-setter-engine-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md
    .aw/records/plans/executed/20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md
    .aw/records/plans/executed/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md
    .aw/records/plans/executed/20261105-legacyfin-01-60vux-heg35-finalize-and-lint-legacy-plans-git-derived-baseline-legacy-f.ipd.md
    .aw/records/plans/executed/20261106-legacyfin-02-75wun-hin58-finish-legacy-plans-end-to-end-annotated-header-values-migra.ipd.md
    .aw/records/plans/executed/20261107-metastore-14-80xut-tec30-make-aw-migrate-metadata-migrate-any-repository-from-any-pri.ipd.md
    .aw/records/plans/executed/20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md
    .aw/records/plans/executed/20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md
    .aw/records/plans/executed/20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md
    .aw/records/plans/executed/20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md
    .aw/records/plans/executed/20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md
    .aw/records/plans/executed/20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md
    .aw/records/plans/executed/20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md
    .aw/records/plans/executed/20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md
    .aw/records/plans/executed/20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md
    .aw/records/plans/executed/20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md
    .aw/records/plans/executed/20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md
    .aw/records/plans/executed/20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md
    .aw/records/plans/executed/20261107-metastore-27-73pow-yes18-move-selectors-aw-find-aw-ipd-board-and-status-set-reads-ont.ipd.md
    .aw/records/plans/executed/20261107-metastore-28-44ham-gex85-move-the-attention-and-ipd-lint-reads-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261107-metastore-29-53jar-sak21-move-the-check-engine-identity-set-date-and-from-spec-reader.ipd.md
    .aw/records/plans/executed/20261107-metastore-30-43fen-fuf97-move-the-check-engine-plan-rule-and-review-readers-onto-arti.ipd.md
    .aw/records/plans/executed/20261107-metastore-31-17gud-saw96-move-the-check-engine-release-gate-and-from-backlog-readers.ipd.md
    .aw/records/plans/executed/20261107-metastore-32-68vug-guv22-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md
    .aw/records/plans/executed/20261107-metastore-33-24rin-mum75-move-the-check-engine-hook-and-setter-git-content-readers-on.ipd.md
    .aw/records/plans/executed/20261107-metastore-34-32tof-cad26-pin-the-runner-reads-and-move-the-runner-selection-and-git-c.ipd.md
    .aw/records/plans/executed/20261107-metastore-35-65day-wot35-move-the-plans-research-and-prompts-module-reads-onto-artifa.ipd.md
    .aw/records/plans/executed/20261107-metastore-36-83cuk-dib25-move-the-review-orchestration-production-check-and-work-modu.ipd.md
    .aw/records/plans/executed/20261107-metastore-37-60yas-fez88-add-the-shared-test-record-builder-and-convert-the-tracked-r.ipd.md
    .aw/records/plans/executed/20261107-metastore-38-84zas-hez80-move-backlog-release-gate-check-engine-production-and-setter.ipd.md
    .aw/records/plans/executed/20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md
    .aw/records/plans/executed/20261107-metastore-40-89vid-yez61-move-runner-family-reader-record-surface-review-and-unmatche.ipd.md
    .aw/records/plans/executed/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md
    .aw/records/plans/executed/20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md
    .aw/records/plans/executed/20261108-metastore-49-71jup-kup65-build-and-prove-the-test-fixture-codemod.ipd.md
    .aw/records/plans/executed/20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-100-19bix-maw70-build-the-m0001-terminal-commit-marker-index-cleanup-step-an.ipd.md
    .aw/records/plans/executed/20261109-metastore-101-26rom-xas30-build-the-migration-chain-the-metadata-schema-stamp-and-the.ipd.md
    .aw/records/plans/executed/20261109-metastore-102-67vug-yag62-build-the-five-shape-migration-fixture-corpus-from-a-structu.ipd.md
    .aw/records/plans/executed/20261109-metastore-103-26jom-vux12-make-the-artifact-meta-cache-scan-every-record-tree-and-give.ipd.md
    .aw/records/plans/executed/20261109-metastore-104-39juq-niq31-make-m0001-discover-its-inputs-and-convert-id-less-records.ipd.md
    .aw/records/plans/executed/20261109-metastore-105-54fem-qug23-chain-the-layout-migration-as-stage-one-of-aw-migrate-metada.ipd.md
    .aw/records/plans/executed/20261109-metastore-106-67qer-dak83-build-the-m0001-short-description-validation.ipd.md
    .aw/records/plans/executed/20261109-metastore-120-11cex-suw20-move-the-specs-create-note-and-migrate-writers-onto-artifact.ipd.md
    .aw/records/plans/executed/20261109-metastore-121-78tuf-gow22-move-the-backlog-create-and-note-writers-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-122-66mej-hay91-move-the-research-create-and-setter-writers-onto-artifact-me.ipd.md
    .aw/records/plans/executed/20261109-metastore-123-52zis-zud33-move-the-plan-scaffold-plan-sync-and-prompt-create-writers-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-124-43mik-bep28-write-short-description-at-creation-for-backlog-specs-and-re.ipd.md
    .aw/records/plans/executed/20261109-metastore-125-47vex-vut46-write-short-description-at-creation-for-research-and-adopt.ipd.md
    .aw/records/plans/executed/20261109-metastore-126-74nuq-siq95-add-summary-to-aw-ipd-scaffold-and-aw-prompts-new.ipd.md
    .aw/records/plans/executed/20261109-metastore-127-15rok-rug17-move-the-artifact-rename-field-writers-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-128-30xob-jaj38-move-the-plans-refs-regroup-field-writers-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-129-53hos-rir27-move-the-research-refs-move-and-set-assign-field-writers-ont.ipd.md
    .aw/records/plans/executed/20261109-metastore-130-81qat-qiv71-move-the-readiness-re-check-and-coverage-writers-onto-artifa.ipd.md
    .aw/records/plans/executed/20261109-metastore-131-89nej-rud58-apply-the-repository-root-path-rule-to-the-finalize-scope-pa.ipd.md
    .aw/records/plans/executed/20261109-metastore-132-66das-ser29-write-the-finalize-scope-fields-in-the-executed-append.ipd.md
    .aw/records/plans/executed/20261109-metastore-133-84jom-mef45-prove-the-phase-b-writers-keep-different-record-merges-confl.ipd.md
    .aw/records/plans/executed/20261109-metastore-134-33jud-pub66-move-the-releases-create-and-line-setter-writers-onto-artifa.ipd.md
    .aw/records/plans/executed/20261109-metastore-135-13dec-mav54-move-the-adopt-and-set-records-create-and-setter-writers-ont.ipd.md
    .aw/records/plans/executed/20261109-metastore-136-20jez-pep11-add-the-aw-describe-short-description-setter.ipd.md
    .aw/records/plans/executed/20261109-metastore-140-77zot-vet48-add-aw-check-meta-and-aw-meta-repair-over-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-141-49mop-nok44-add-the-staged-meta-log-append-hook-over-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-142-83buh-hej55-pin-and-move-the-selectors-and-aw-find-reads-onto-artifact-m.ipd.md
    .aw/records/plans/executed/20261109-metastore-143-46bim-yof35-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md
    .aw/records/plans/executed/20261109-metastore-144-14vav-xod50-add-the-one-record-skip-list-in-layout-and-use-it-in-check-e.ipd.md
    .aw/records/plans/executed/20261109-metastore-145-43joc-dup13-save-the-read-at-split-baseline-and-move-the-check-engine-an.ipd.md
    .aw/records/plans/executed/20261109-metastore-146-52vuj-duy94-move-the-setter-staleness-lifecycle-and-runner-merge-path-gi.ipd.md
    .aw/records/plans/executed/20261109-metastore-147-78woz-rog60-pin-the-runner-reads-and-move-the-runner-selection-reads-ont.ipd.md
    .aw/records/plans/executed/20261109-metastore-148-77rat-mas57-move-the-plans-module-reads-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-149-68xam-maf19-move-the-review-findings-audit-and-reviews-module-reads-onto.ipd.md
    .aw/records/plans/executed/20261109-metastore-150-42xob-nuz23-move-the-review-sequence-tier-rereview-and-orchestrator-read.ipd.md
    .aw/records/plans/executed/20261109-metastore-151-29yeh-naf93-pin-and-move-the-ipd-lint-metadata-reads-onto-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-152-66nem-yer61-move-the-runner-execution-reads-onto-artifact-meta-and-add-t.ipd.md
    .aw/records/plans/executed/20261109-metastore-153-46vuy-hot73-move-the-research-and-prompts-module-reads-onto-artifact-met.ipd.md
    .aw/records/plans/executed/20261109-metastore-154-37bac-vix63-move-the-production-checks-work-cmd-and-artifact-adopt-reads.ipd.md
    .aw/records/plans/executed/20261109-metastore-170-87jur-xix51-capture-the-test-baselines-and-build-the-shared-test-record.ipd.md
    .aw/records/plans/executed/20261109-metastore-171-11xep-nat18-test-the-shared-test-record-builder.ipd.md
    .aw/records/plans/executed/20261109-metastore-172-42wej-qug30-build-the-fixture-codemod-detector-rewriter-and-equivalence.ipd.md
    .aw/records/plans/executed/20261109-metastore-173-96joc-von20-test-the-fixture-codemod-rewrite-invalid-input-dry-run-idemp.ipd.md
    .aw/records/plans/executed/20261109-metastore-174-90mud-par96-move-the-attnview-spec-fixture-consumers-onto-the-record-bui.ipd.md
    .aw/records/plans/executed/20261109-metastore-175-34sam-fop96-move-backlog-release-gate-and-check-test-data-chunk-1-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-176-39kof-bes18-move-backlog-release-gate-and-check-test-data-chunk-2-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-177-12tow-bit68-move-backlog-release-gate-and-check-test-data-chunk-3-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-178-70cat-sug55-move-backlog-release-gate-and-check-test-data-chunk-4-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-179-94vow-geb22-move-backlog-release-gate-and-check-test-data-chunk-5-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-180-86tev-gas31-move-backlog-release-gate-and-check-test-data-chunk-6-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-181-93puv-cid96-move-backlog-release-gate-and-check-test-data-chunk-7-of-7-o.ipd.md
    .aw/records/plans/executed/20261109-metastore-182-12qud-jez31-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-1.ipd.md
    .aw/records/plans/executed/20261109-metastore-183-41fot-saw33-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-2.ipd.md
    .aw/records/plans/executed/20261109-metastore-184-97gap-vin66-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-3.ipd.md
    .aw/records/plans/executed/20261109-metastore-185-39bab-vod14-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-4.ipd.md
    .aw/records/plans/executed/20261109-metastore-186-69miw-pas13-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-5.ipd.md
    .aw/records/plans/executed/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md
    .aw/records/plans/executed/20261109-metastore-188-27zad-pax81-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-7.ipd.md
    .aw/records/plans/executed/20261109-metastore-189-50fif-xay89-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-8.ipd.md
    .aw/records/plans/executed/20261109-metastore-190-29hen-cew77-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-9.ipd.md
    .aw/records/plans/executed/20261109-metastore-191-17vaw-bep60-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-1.ipd.md
    .aw/records/plans/executed/20261109-metastore-192-42sam-nux14-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-193-30rud-peh73-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-194-49pip-dud35-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-196-84jiv-yus94-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-197-14xir-hiy66-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-198-49rok-mit51-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-199-44kev-meg37-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-200-26vak-tev16-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-201-58hix-jeb46-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-202-83kac-kuf55-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md
    .aw/records/plans/executed/20261109-metastore-203-57cok-moh41-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-204-23qob-saf81-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-205-31qow-dan34-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-206-76biw-yuz29-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-207-26heg-neq47-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-208-61nug-woc10-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md
    .aw/records/plans/executed/20261109-metastore-210-82rep-tez77-move-second-half-unmatched-test-data-chunk-1-of-3-onto-the-r.ipd.md
    .aw/records/plans/executed/20261109-metastore-211-71pug-bit14-move-second-half-unmatched-test-data-chunk-2-of-3-onto-the-r.ipd.md
    .aw/records/plans/executed/20261109-metastore-212-60yan-mik96-move-second-half-unmatched-test-data-chunk-3-of-3-onto-the-r.ipd.md
    .aw/records/plans/executed/20261109-metastore-213-65zas-wum87-retire-five-converted-attnview-spec-fixtures.ipd.md
    .aw/records/plans/executed/20261109-metastore-214-89vug-yos98-retire-four-converted-attnview-spec-fixtures-and-update-the.ipd.md
    .aw/records/plans/executed/20261109-metastore-215-42fun-zan21-delete-orphaned-record-building-helpers-in-test-modules-outs.ipd.md
    .aw/records/plans/executed/20261109-metastore-216-93rer-tuc90-test-that-the-fixture-codemod-refuses-each-static-reason-cod.ipd.md
    .aw/records/plans/executed/20261109-metastore-217-34wiy-pef74-generate-the-conforming-orchestrator-fixture-from-the-shared.ipd.md
    .aw/records/plans/executed/20261109-metastore-220-37koj-qic33-make-the-typed-aw-index-spellings-aliases-of-aw-index-rebuil.ipd.md
    .aw/records/plans/executed/20261109-metastore-221-85bek-qan38-stop-the-finalize-transaction-regenerating-the-plans-index.ipd.md
    .aw/records/plans/executed/20261109-metastore-222-59qot-zuh18-stop-status-set-and-the-generic-rename-and-group-regeneratin.ipd.md
    .aw/records/plans/executed/20261109-metastore-223-69qes-suh15-stop-research-commands-plan-renames-and-adopt-regenerating-i.ipd.md
    .aw/records/plans/executed/20261109-metastore-224-40bic-mav34-delete-the-stale-index-rules-from-the-registry-and-the-check.ipd.md
    .aw/records/plans/executed/20261109-metastore-225-72jan-waw55-delete-the-stale-index-remediation-from-doctor.ipd.md
    .aw/records/plans/executed/20261109-metastore-226-86boh-nek94-update-the-index-statements-in-the-user-documents-and-the-ch.ipd.md
    .aw/records/plans/executed/20261109-metastore-227-41zox-yub52-update-the-index-paragraphs-in-the-plans-and-research-readme.ipd.md
    .aw/records/plans/executed/20261109-metastore-228-38rej-ven98-record-the-baseline-for-the-index-alias-and-stale-index-fami.ipd.md
    .aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md
    .aw/records/plans/executed/20261109-metastore-266-28wum-fon85-build-the-dormant-post-cutover-gates-for-log-format-records.ipd.md
    .aw/records/plans/executed/20261109-metastore-267-63wuw-yup46-build-the-dormant-post-cutover-readers-and-event-overrides.ipd.md
    .aw/records/plans/executed/20261109-metastore-268-76wad-sax64-build-the-dormant-reviews-record-and-walkthrough-new-command.ipd.md
    .aw/records/plans/executed/20261109-metastore-269-50hof-pes59-write-dormant-rename-events-for-log-format-rename-group-and.ipd.md
    .aw/records/plans/executed/20261109-metastore-280-87gaf-tes26-baseline-the-65fan-nod14-family-and-copy-the-releases-value-write.ipd.md
    .aw/records/plans/executed/20261109-metastore-281-12vuj-vek10-copy-the-backlog-and-research-value-writers-and-retarget-the.ipd.md
    .aw/records/plans/executed/20261109-metastore-282-23pim-nin82-retarget-the-value-writer-tests-part-1-to-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-283-40caq-taq55-retarget-the-value-writer-tests-part-2-to-artifact-meta.ipd.md
    .aw/records/plans/executed/20261109-metastore-284-36tez-qaz18-delete-the-original-value-writers-and-update-their-comment-s.ipd.md
    .aw/records/plans/executed/20261109-metastore-285-69jeq-cok91-delete-the-plans-refs-and-artifact-rename-metadata-adapters.ipd.md
    .aw/records/plans/executed/20261115-ocsync-02-85zog-vuv83-aw-oc-update-models-multi-harness-model-discovery-config-pop.ipd.md
    .aw/records/plans/executed/20261117-ac42verify-01-12puh-nes79-verify-ac-42-aw-find-aw-attention-parity-and-clone-migration.ipd.md
    .aw/records/plans/executed/20261119-optmzm0001scan-01-56bev-fem28-optimize-m0001-rename-id-minting-citation-scan-prefiltering.ipd.md
    .aw/records/plans/executed/20261119-fixpromptmap-01-45fas-xam41-preserve-prompt-kind-and-created-day-in-artifact-meta-load-l.ipd.md
    .aw/records/plans/executed/20261121-specv2legacy-01-92raj-fiw59-validate-v2-log-backed-specs-against-artifact-meta-state-in.ipd.md
    .aw/records/plans/executed/20261121-layoutinvfix-01-54ges-fiq48-route-legacy-workflow-artifacts-to-aw-workflow-artifacts-in.ipd.md
    .aw/records/plans/executed/20261121-dryrunmutates-01-57yuy-yub77-preserve-dry-run-and-non-interactive-invariants-in-legacy-aw.ipd.md
    .aw/records/plans/executed/20261121-truncwordbound-01-78wic-qiy99-truncate-proposal-summaries-on-word-boundaries-in-perform-co.ipd.md
    .aw/records/plans/executed/20261121-finddropsleg-01-48kin-fup93-return-migrated-legacy-research-records-lacking-a-kind-facet.ipd.md
    .aw/records/plans/executed/20261121-lanestranddef-01-66mud-wop75-land-agent-filed-defect-backlog-items-on-main-when-a-lane-st.ipd.md
    .aw/records/plans/executed/20261121-agy-skills-01-36xat-kob71-emit-agents-skills-packages-for-all-manifest-workflows-sync.ipd.md
    .aw/records/plans/executed/20261121-polldepsflag-01-60guf-cah10-add-poll-for-deps-duration-flag-to-aw-agy-run-and-aw-oc-run.ipd.md
    .aw/records/plans/executed/20261121-companion-bugs-00-87kiv-dor41-fix-public-target-private-companion-records-split-brain-cont.ipd.md
    .aw/records/plans/executed/20261121-companion-bugs-01-50fag-vax19-companion-storage-layout-git-detection-target-containment-an.ipd.md
    .aw/records/plans/executed/20261121-companion-bugs-02-55gam-fin80-unified-companion-records-resolution-across-doctor-check-eng.ipd.md
    .aw/records/plans/executed/20261121-companion-bugs-03-34fez-wij12-companion-safe-runner-prompts-record-routing-and-public-targ.ipd.md
    .aw/records/plans/executed/20261121-skiplegacy-01-54hiv-was43-skip-legacy-agents-non-record-directories-in-attention-fallb.ipd.md
    .aw/records/plans/executed/20261121-m0001convert-01-47wuc-bex33-support-status-less-research-records-with-id-only-mirrors-in.ipd.md
    .aw/records/plans/executed/20261121-artcorefix-01-67ber-hid73-invalidate-artifact-core-get-ignored-dirs-cache-when-aw-giti.ipd.md
    .aw/records/plans/executed/20261122-resumewmodel-01-60keh-poc18-allow-resuming-a-run-with-a-different-model-or-runner.ipd.md
  (no status) (20)
    .aw/records/prompts/executed/20260722-tokenrefarch-01-97xud-jup67-token-efficient-managed-sections-research-prompt.prompt.md
    .aw/records/prompts/executed/20260725-archclean-01-82zab-yiz56-aw-delivery-and-clean-delta.prompt.md
    .aw/records/prompts/executed/20260725-hostresprobe-01-87wab-nub49-external-delivery-host-probe.prompt.md
    .aw/records/prompts/executed/20260727-untrackwfart-01-58zuf-jac96-untrack-workflow-artifacts.prompt.md
    .aw/records/prompts/executed/20260730-ipdchecklist-01-34zit-ruj34-checklist-placement-and-instruction-audit.prompt.md
    .aw/records/prompts/executed/20260803-hardnipd-01-54maw-vic14-revise-ipd-structure-set.prompt.md
    .aw/records/prompts/executed/20260808-awspecreview-01-52xiz-sif98-attention-registry-spec-external-review.prompt.md
    .aw/records/prompts/executed/20260810-awphysresidfix-01-56ped-gic75-awphysical-residual-reconciliation.prompt.md
    .aw/records/prompts/executed/20260810-gemvalid-01-96poh-diz49-gemini-actually-validate-playbook.prompt.md
    .aw/records/prompts/executed/20260810-awphysicalspec-01-86xaj-nem23-awphysical-superseding-spec-and-set-reconciliation.prompt.md
    .aw/records/prompts/executed/20260813-awslashns-01-99nay-fay51-aw-namespace-slash-command-research.prompt.md
    .aw/records/prompts/executed/20260828-awworktreeiso-01-20fon-cey76-research-worktree-isolation-state-model.prompt.md
    .aw/records/prompts/executed/20260829-sessionalloc-01-81goy-qen55-session-allocation-policy.prompt.md
    .aw/records/prompts/executed/20260920-plainlang-01-39nam-roq91-plain-language-reporting-instructions.prompt.md
    .aw/records/prompts/executed/20261015-testprune-03-10fed-xip69-core-and-thorough-test-tiers.prompt.md
    .aw/records/prompts/executed/20261015-testprune-04-63foz-gok27-prune-consolidate-speed-up-tests.prompt.md
    .aw/records/prompts/executed/20261018-revsteps-02-45yew-zom72-runs-analyze-review-cost.prompt.md
    .aw/records/prompts/executed/20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md
    .aw/records/prompts/executed/20261024-specflow-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md
    .aw/records/prompts/executed/20261024-specflow-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md

superseded/ (53)
  superseded (50)
    .aw/records/prompts/superseded/20260717-sessionhandoff-01-14bih-wof68-session-handoff-resume-here.prompt.md
    .aw/records/plans/superseded/20260807-ipd-history-01-50zem-kog41-ipd-lifecycle-history-tracking.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-02-40fib-cat11-run-ledger-and-evidence-contract.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-03-36tim-yek87-deterministic-workflow-runtime.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-04-60puw-vop99-independent-verification-and-orchestration.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-05-36miq-sod33-host-adapters-skills-and-capability-registry.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-06-26kod-fef47-behavioral-benchmark-and-regression-harness.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-07-96xot-yiw39-workflow-family-migration.ipd.md
    .aw/records/plans/superseded/20260821-awoptimize-08-58koh-ham94-compatibility-documentation-and-cutover.ipd.md
    .aw/records/plans/superseded/20260823-ipdfidelity-01-77saw-zoh82-corrective-enforce-single-ipd-lifecycle-and-scope-gates.ipd.md
    .aw/records/plans/superseded/20260824-runipdsess-01-70pid-zoc42-runipd-prints-same-session-continuation-hint-on-exit.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-00-31zak-ked78-worktree-isolation-driver-owned-control-plane-adopt-research.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-02-83soz-xef26-phase-1-stop-the-deadlock-and-silent-loss-in-lane-only-worke.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-03-49tov-xit60-phase-2-move-lifecycle-authority-into-the-driver-driver-crea.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-04-46gir-foh77-phase-3-one-typed-executioncontext-pathresolver-keyed-by-git.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-05-55fey-kov10-phase-4-relocate-runtime-machine-state-out-of-the-repo-to-an.ipd.md
    .aw/records/plans/superseded/20260828-wtiso-06-86juy-git27-phase-5-real-candidate-merge-integration-full-crash-recovery.ipd.md
    .aw/records/plans/superseded/20260829-findidx-01-13bit-nig43-aw-find-resolves-selectors-index-first-with-a-fail-safe-file.ipd.md
    .aw/records/plans/superseded/20260829-terseout-01-60fir-noy96-make-coding-agent-reporting-concise-across-opencode-agy-code.ipd.md
    .aw/records/plans/superseded/20260829-workkind-01-56cod-feg87-add-a-uniform-recognized-but-optional-work-kind-field-to-ipd.ipd.md
    .aw/records/plans/superseded/20260829-wtisoland-01-49jab-din22-land-the-six-verified-wtiso-lane-branches-stack-conflict-res.ipd.md
    .aw/records/plans/superseded/20260830-detrun-00-67tes-cux20-deterministic-run-and-verify-with-enforced-cross-item-depend.ipd.md
    .aw/records/plans/superseded/20260830-detrun-01-22qur-peh16-item-dependencies-syntax-parser-pure-graph-evaluator-and-pha.ipd.md
    .aw/records/plans/superseded/20260830-detrun-02-21dix-vur49-per-host-capability-descriptor-probe-harness-and-fail-closed.ipd.md
    .aw/records/plans/superseded/20260830-detrun-03-36gaz-nig45-multi-type-selector-resolution-mixed-type-gate-and-dag-queue.ipd.md
    .aw/records/plans/superseded/20260830-detrun-04-56gaz-neq55-isolated-worktree-fault-containment-quarantine-transaction-a.ipd.md
    .aw/records/plans/superseded/20260830-detrun-05-50sik-cof35-fresh-skeptical-verifier-session-tamper-evident-run-ledger-a.ipd.md
    .aw/records/plans/superseded/20260901-lanecontain-01-43dox-ged32-port-lane-containment-onto-current-main-one-authoritative-si.ipd.md
    .aw/records/plans/superseded/20260906-integearn-01-59zas-cow60-earn-integration-from-a-suite-failure-delta-against-the-froz.ipd.md
    .aw/records/plans/superseded/20260906-integearn-02-21xig-cog77-report-a-stranded-lane-honestly-instead-of-as-a-completed-ru.ipd.md
    .aw/records/plans/superseded/20260906-verifygap-01-80zaz-kah37-wire-the-per-profile-validate-tri-state-into-both-runners-so.ipd.md
    .aw/records/plans/superseded/20260907-testiso-01-77set-pag83-make-the-run-viewer-tests-own-their-data-instead-of-borrowin.ipd.md
    .aw/records/plans/superseded/20260908-setidhard-00-81zud-nop23-make-a-setid-a-hard-cross-type-unique-identity-and-replace-s.ipd.md
    .aw/records/plans/superseded/20260908-setidhard-01-23gef-bas25-resolve-every-pre-existing-cross-type-setid-collision-before.ipd.md
    .aw/records/plans/superseded/20260908-setidhard-03-91quv-jey52-mint-a-fresh-child-setid-on-graduation-and-prevent-a-cross-t.ipd.md
    .aw/records/plans/superseded/20260913-specdispatch-01-69mon-bof86-decide-and-build-how-the-runner-dispatches-a-non-plan-artifa.ipd.md
    .aw/records/plans/superseded/20260917-hostdedup-02-22xur-dow57-unify-the-twelve-small-divergent-symbols-behind-hostlabels.ipd.md
    .aw/records/plans/superseded/20260926-staledocs-02-30kov-nac14-correct-the-stale-runbook-directive-premise-in-the-trailers.ipd.md
    .aw/records/plans/superseded/20260928-fixdeepcleanup-01-93xan-yaj20-reach-the-install-emitted-layout-artifacts-in-deep-cleanup-s.ipd.md
    .aw/records/plans/superseded/20260929-enforceaborts-01-56fej-kop24-stop-the-abort-tri-state-being-described-by-hand-maintained.ipd.md
    .aw/records/plans/superseded/20260929-fixawdirsilent-01-15pex-rud66-make-an-explicit-dir-at-a-non-project-directory-refuse-inste.ipd.md
    .aw/records/plans/superseded/20260930-structpin-04-36fej-sav96-delete-the-live-tree-walkthrough-census-literals-that-turn-t.ipd.md
    .aw/records/plans/superseded/20261001-setgatehand-01-36mix-bin51-refuse-a-staged-hand-edited-illegal-plan-lifecycle-transitio.ipd.md
    .aw/records/plans/superseded/20261002-fixutcparity-01-46boh-quz31-put-the-plan-family-created-record-on-the-utc-history-clock.ipd.md
    .aw/records/plans/superseded/20261002-legacytokretry-01-72mix-xaq71-make-the-turn-retry-allowlist-key-on-what-happened-not-on-wh.ipd.md
    .aw/records/plans/superseded/20261012-failfix-01-99baq-cot32-isolate-production-checks-and-reconcile-backlog-graduation-g.ipd.md
    .aw/records/plans/superseded/20261012-specrotfix-04-12mag-rip14-promote-check-spec-anchor-stale-to-error-and-run-it-as-a-fai.ipd.md
    .aw/records/plans/superseded/20261014-cleancfg-02-34mag-kig60-route-clean-target-system-and-records-to-aw-home-and-leave-z.ipd.md
    .aw/records/plans/superseded/20261017-cleanstalepins-01-31poy-zuv84-replace-the-stale-pinned-files-changed-count-in-test-case-l.ipd.md
    .aw/records/plans/superseded/20261117-dropke-01-28zuw-yar69-proposal-from-53hos-rir27-drop-e-04-c-v-04-c-ke.ipd.md
  (no status) (3)
    .aw/records/prompts/superseded/20260717-opencodectx-01-18tig-gad59-ses-16296edfbffe8prep0wj99onom-compacted.prompt.md
    .aw/records/prompts/superseded/20261015-testprune-01-49yut-giq17-core-test-selection.prompt.md
    .aw/records/prompts/superseded/20261015-testprune-02-53coh-vuy85-prune-and-optimize-tests.prompt.md

not-executed/ (13)
  not-executed (13)
    .aw/records/plans/not-executed/20260712-verify-1041-00-22gav-mon60-verify-1041-split-ok-but-suite-error.ipd.md
    .aw/records/plans/not-executed/20260719-docassess-00-59nux-wax51-assess-documentation.ipd.md
    .aw/records/plans/not-executed/20260820-awhistignore-01-40sof-ciq98-untrack-aw-records-history-jsonl-accidental-local-sidecar-an.ipd.md
    .aw/records/plans/not-executed/20260904-runbypass-01-70qan-yeq71-remove-the-spec-prohibited-bypass-flags-from-both-host-runne.ipd.md
    .aw/records/plans/not-executed/20260926-promptlint-01-99xej-buc92-implement-aw-prompts-check-the-prompt-purity-lint-of-approve.ipd.md
    .aw/records/plans/not-executed/20261001-denypush-04-31key-dip44-gate-the-denypush-set-on-its-maintainer-decision-instead-of.ipd.md
    .aw/records/plans/not-executed/20261001-driftbound-00-89sop-hok11-enforce-the-descriptive-bound-on-a-composed-drift-detail-str.ipd.md
    .aw/records/plans/not-executed/20261001-driftbound-01-61mog-sup93-bound-the-stranded-lane-detail-by-construction-with-a-reusab.ipd.md
    .aw/records/plans/not-executed/20261001-driftbound-02-97jir-wiz78-refuse-an-over-bound-detail-in-the-drift-constructor-itself.ipd.md
    .aw/records/plans/not-executed/20261001-netnsfilter-03-70koy-jic50-confine-a-worker-in-the-egress-boundary-and-prove-it-survive.ipd.md
    .aw/records/plans/not-executed/20261001-netnsfilter-04-93fik-wus90-amend-the-contracts-and-close-the-set-with-an-audited-honest.ipd.md
    .aw/records/plans/not-executed/20261016-propexecplan-01-15kuv-piw69-proposal-from-43qag-vaz74-execute-plan-43qag-vaz74-in-a.ipd.md
    .aw/records/plans/not-executed/20261118-propbacklogx-01-63roj-kad18-proposal-from-11xep-nat18-implement-backlog-item-x.ipd.md

reusable/ (5)
  (no status) (5)
    .aw/records/prompts/reusable/20261016-testhyg-01-88zup-sas38-periodic-test-suite-hygiene.prompt.md
    .aw/records/prompts/reusable/20261017-revsteps-01-33kuq-hot28-technical-artifact-proofreading.prompt.md
    .aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
    .aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
    .aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
```

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E01["E-01: Create .aw/state/95man-vuv22/before/ and save baseline outputs and exit codes"]
    E02["E-02: Populate table F-29 and fenced subsections, run aw sanitize, and commit 95man-vuv22"]
    DOWN["Downstream comparisons in 50zav-nuz48, 62yig-vex62, 59rik-mod47, 60ver-fer14, and 19bip-xat53 E-17"]

    E01 --> E02
    E02 --> DOWN
```

1. Run the read-only baseline commands and save their outputs and exit codes under `.aw/state/95man-vuv22/before/` (E-01).
2. Populate table `F-29` and its `### F-29 rule-id multisets` and `### F-29 board output` fenced blocks, run `aw sanitize --agent`, and commit this plan file (E-02).

## Deferred / out of scope (with reason)

- Every code and test edit of the family: Orders 231 to 237 and `19bip-xat53`.
  - Carrier: 19bip-xat53

## Scope check

- Over-scope: none.
- Under-scope: none known. Size: 2 E-items, 0 work Scope-Paths (this plan file only).

## Required tests / validation

No new test file is written. `E-01` runs the bare core gate `python3 -m pytest` and five read-only `aw` commands (`aw check plans --all --agent`, `aw check research --all --agent`, `aw check prompts --all --agent`, `aw find plans --agent`, and `aw ipd board`), and `E-02` runs bare `aw sanitize --agent`.

## Spec / documentation sync

No spec or documentation change; records the pre-deletion baseline supporting spec `45xew-rij49` section 4.5 and section 7 step 7.

## Open questions

### OQ-01: Why a separate baseline plan?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `.aw/state/` is gitignored and does not travel between isolated lane worktrees, and the family's retargets and deletions run across seven sibling plans (Orders 231 to 237) plus `19bip-xat53`; committing `F-29` in this plan provides a single tracked baseline that every downstream lane can read. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `ls -l .aw/state/95man-vuv22/before/` showing `check-plans.jsonl`, `check-research.jsonl`, `check-prompts.jsonl`, `check-plans.multiset.txt`, `check-research.multiset.txt`, `check-prompts.multiset.txt`, `find-plans.jsonl`, `board.txt`, `pytest-core.txt`, and `exit-codes.txt`, plus `git status --porcelain` printing empty output (confirming no tracked or untracked change outside gitignored `.aw/state/`).
  - Observed evidence:
    ```text
    $ ls -l .aw/state/95man-vuv22/before/
    total 856
    -rw-r--r-- 1 <user> <user> 249467 Nov 23 20:37 board.txt
    -rw-r--r-- 1 <user> <user>   8840 Nov 23 20:37 check-plans.jsonl
    -rw-r--r-- 1 <user> <user>    205 Nov 23 20:37 check-plans.multiset.txt
    -rw-r--r-- 1 <user> <user>   2345 Nov 23 20:37 check-prompts.jsonl
    -rw-r--r-- 1 <user> <user>    108 Nov 23 20:37 check-prompts.multiset.txt
    -rw-r--r-- 1 <user> <user>  69666 Nov 23 20:37 check-research.jsonl
    -rw-r--r-- 1 <user> <user>    204 Nov 23 20:37 check-research.multiset.txt
    -rw-r--r-- 1 <user> <user>    163 Nov 23 20:40 exit-codes.txt
    -rw-r--r-- 1 <user> <user> 502767 Nov 23 20:37 find-plans.jsonl
    -rw-r--r-- 1 <user> <user>   8214 Nov 23 20:40 pytest-core.full.txt
    -rw-r--r-- 1 <user> <user>     57 Nov 23 20:40 pytest-core.txt
    $ cat .aw/state/95man-vuv22/before/exit-codes.txt
    aw check plans --all --agent: 1
    aw check research --all --agent: 1
    aw check prompts --all --agent: 1
    aw find plans --agent: 0
    aw ipd board: 0
    python3 -m pytest: 1
    $ git status --porcelain      # run after E-01, before the E-02 edit
    (empty output)
    ```
    `pytest-core.full.txt` is the full core-gate output kept alongside `pytest-core.txt` (its summary line). The owner/group column is redacted to `<user>`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste table `F-29` as committed (with an exit code per command, `aw find plans --agent` line count, `board.txt` line count and `sha256sum`, and the `python3 -m pytest` summary line), paste the committed `### F-29 rule-id multisets` fenced block in full, paste a byte-identity check confirming the committed `### F-29 board output` fenced block equals `.aw/state/95man-vuv22/before/board.txt` (`cmp -s` exit code `0`, `wc -l`, `sha256sum`, and first and last 3 lines), paste `aw sanitize --agent` showing `"outcome":"clean"` and `"findings":0`, and paste `git show --stat` of the `aw commit 95man-vuv22` commit listing only this plan file.
  - Observed evidence:
    Table `F-29` as committed in `3f22c79a6db8581e040495f86f960ffc5bbebff6`:
    ```text
    | `aw check plans --all --agent` | 1 | `"outcome":"findings"`, 46 diagnostics (multiset below) |
    | `aw check research --all --agent` | 1 | `"outcome":"findings"`, 431 diagnostics (multiset below) |
    | `aw check prompts --all --agent` | 1 | `"outcome":"findings"`, 13 diagnostics (multiset below) |
    | `aw find plans --agent` | 0 | 1986 lines |
    | `aw ipd board` | 0 | `board.txt` 2036 lines, `sha256sum` `a5f3b7d64b377c01cffd352a10b288eb202985600e3faad5c01c5f4963dac5f7` |
    | `python3 -m pytest` (bare core gate) | 1 | `2898 passed, 1 skipped, 11 warnings in 148.92s (0:02:28)` (exit 1 is the core-tier wall-time budget only ...) |
    ```
    Committed `### F-29 rule-id multisets` (identical to the saved files):
    ```text
    $ cat .aw/state/95man-vuv22/before/check-plans.multiset.txt
          1 check.collisions-not-checked
          1 check.ipd-dependency-findings-blocked
         41 check.lifecycle-transition-unvalidated
          1 check.plan-spec-link-missing
          2 check.spec-criteria-uncovered
    $ cat .aw/state/95man-vuv22/before/check-research.multiset.txt
         35 adopted-without-consumer
          1 check.collisions-not-checked
        358 dangling-citation
          1 name-invalid
         30 stale-state-to-promote
          2 status-tier-mismatch
          4 unrecognized-model
    $ cat .aw/state/95man-vuv22/before/check-prompts.multiset.txt
          1 check.collisions-not-checked
          6 check.name-nonconformant
          6 check.prompt-metadata-missing
    ```
    Byte-identity of the committed `### F-29 board output` block (extracted from `git show 3f22c79:<this plan>`):
    ```text
    $ cmp -s /tmp/opencode/95man-vuv22-board-committed.txt .aw/state/95man-vuv22/before/board.txt; echo "cmp exit: $?"
    cmp exit: 0
    $ wc -l ...
      2036 /tmp/opencode/95man-vuv22-board-committed.txt
      2036 .aw/state/95man-vuv22/before/board.txt
    $ sha256sum ...
    a5f3b7d64b377c01cffd352a10b288eb202985600e3faad5c01c5f4963dac5f7  /tmp/opencode/95man-vuv22-board-committed.txt
    a5f3b7d64b377c01cffd352a10b288eb202985600e3faad5c01c5f4963dac5f7  .aw/state/95man-vuv22/before/board.txt
    $ head -3 .aw/state/95man-vuv22/before/board.txt
    Total: 2015 plan/prompt file(s)

    pending/ (109)
    $ tail -3 .aw/state/95man-vuv22/before/board.txt
        .aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
        .aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
        .aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":7133,"findings":0,"evidence":["leak-scan"],"next":null}
    $ git show --stat 3f22c79
    commit 3f22c79a6db8581e040495f86f960ffc5bbebff6
        95man-vuv22: record the pre-deletion baseline F-29 for the index writer deletion family
     ...ine-for-the-index-writer-deletion-family.ipd.md | 2121 +++++++++++++++++++-
     1 file changed, 2115 insertions(+), 6 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`), after every plan in `- Item-Dependencies:` (`90pak-fox29`, `36koq-piq50`, `71xug-hej68`, `33reh-nuq85`, `80xut-tec30`, `64bot-hey12`, `30foh-yen29`) is executed, and before Orders 231 to 237 and `19bip-xat53`. `OQ-01` is resolved and non-blocking. Safety stop: if any prerequisite in `- Item-Dependencies:` is not executed or `aw check prompts --all --agent` lacks the `prompts_index.check_drift` wiring from `64bot-hey12`, stop and report rather than recording a premature baseline. Scope fence: `- Scope-Paths:` declares only this plan file; if an out-of-scope edit is genuinely needed, make it and justify it at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the ACTUAL command outputs and summary lines; never claim a result you did not run. Commits: commit only through `aw commit 95man-vuv22 -- <paths>` scoped to `- Scope-Paths:`; never run `git add -A`, a bare `git add`, or `git commit -a`; never push. Lifecycle: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs `aw ipd finalize`; a hand executor runs `aw ipd finalize 95man-vuv22` itself.
