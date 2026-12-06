---
id: 19bos-ham59
---
<!-- aw-managed: metadata lives in .aw/records/meta/19bos-ham59.jsonl; use `aw show 19bos-ham59`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

This walkthrough records the execution and verification of plan `77fus-woz20` (Set `writestd`, Order 9). Every live plan in `.aw/records/plans/pending/` and `reusable/` at baseline commit `ab7eb19bdcbc42ba95427b0a602558dfb03a2eb8` was evaluated against the technical writing standard (`.aw/system/workflows/technical-writing/technical-writing.md`).

- Total live plans at BASE: 53 (52 plans besides `77fus-woz20`).
- Swept plans: 1 plan (`36pan-qib80`), approved orchestrator in Set `writestd`. One workflow history line was added recording the proofread per spec `26suj-qic41` R-08 with meaning unchanged and frozen region untouched.
- Skipped plans: 51 plans in Set `metastore`. Excluded from this sweep by maintainer instruction on 2026-11-09 ("Run all 3 except metastore"), because those plans are being re-split and re-reviewed; carrier `49hok-bak49`.
- Backlog carrier filed: `13jiw-say50` (`.aw/records/backlog/open/20261109-writestd-01-13jiw-say50-finish-the-writestd-plan-sweep-skipped-plans-prote.backlog.md`).

## Table of Plans Swept

| Plan ID | Status | Frozen | Lines Changed | Diagrams Added/Corrected | Unresolved Count | Path |
| --- | --- | --- | --- | --- | --- | --- |
| `36pan-qib80` | approved | yes | 1 | 0 | 0 | `.aw/records/plans/pending/20261025-writestd-00-36pan-qib80-adopt-the-technical-artifact-writing-standard-spec-26suj-qic41.ipd.md` |

## Skipped Plans

Total skipped plans: 51. All 51 live plans of Set `metastore` were skipped per maintainer exclusion.
Active runner at execution: `run-20261109T154200Z-1081790` (running `writestd` plan `77fus-woz20`).
Reason: Maintainer excluded Set `metastore` on 2026-11-09 ("Run all 3 except metastore"); carrier `49hok-bak49`; plans are being re-split and re-reviewed.

| Plan ID | Set | Status | Reason | Carrier |
| --- | --- | --- | --- | --- |
| `49hok-bak49` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `71xug-hej68` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `69wib-tex39` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `22mik-mep48` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `33reh-nuq85` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `30foh-yen29` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `36koq-piq50` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `99vep-riv91` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `85jeh-ziv46` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `45mih-hop53` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `80xut-tec30` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `15cos-dig12` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `85quk-mut12` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `52job-sag15` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `98kij-fax22` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `18min-pog89` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `43wif-xem91` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `91hud-fer47` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `83nun-kon24` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `43viq-tor41` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `85dax-zoz82` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `81qoy-moz48` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `57yip-viq16` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `73pow-yes18` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `44ham-gex85` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `53jar-sak21` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `43fen-fuf97` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `17gud-saw96` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `68vug-guv22` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `24rin-mum75` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `32tof-cad26` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `65day-wot35` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `83cuk-dib25` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `60yas-fez88` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `84zas-hez80` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `80xet-xak94` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `89vid-yez61` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `64bot-hey12` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `19bip-xat53` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `65fan-nod14` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `69dud-voh88` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `82joc-sax58` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `97mog-quh82` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `73qis-dig68` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `82qaw-hav68` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `71jup-kup65` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `20bit-taj59` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `12roc-cim55` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `24soc-jax42` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `86dif-kix67` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |
| `79heh-fav36` | metastore | to-review | Maintainer exclusion 2026-11-09: re-splitting/re-reviewing | `49hok-bak49` |

## Defects Left Inside Protected Regions

None.

## Unresolved Annotations

None.

## Backlog Carrier Filed

Backlog item `13jiw-say50` was filed to carry the completion of skipped metastore plans:
Path: `.aw/records/backlog/open/20261109-writestd-01-13jiw-say50-finish-the-writestd-plan-sweep-skipped-plans-prote.backlog.md`

## Baseline Outputs (E-01)

### Record Format Check
- `grep -c metadata_schema .aw/config/project.json`: 0
- Count of live plans lacking `- Status:` or `## Workflow history`: 0

### Baseline Commit (BASE)
`ab7eb19bdcbc42ba95427b0a602558dfb03a2eb8`

### Error Diagnostics from `aw check all --agent --verbose` at BASE
```
check.blocking-item-closed-without-gate	.aw/records/backlog/done/20261107-fixloaderbull-01-57fas-naj46-artifact-meta-legacy-loader-disagrees-with-status.backlog.md
check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
check.name-nonconformant	.aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md
check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md
check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md
check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
```

### `check.ipd-review-may-be-stale` Diagnostics at BASE
None (0 diagnostics).

### `aw ipd lint --agent` Summary at BASE
```
{"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":76,"findings_by_severity":{"error":0,"warning":0,"info":76},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z602"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-49-71jup-kup65-build-and-prove-the-test-fixture-codemod.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md","rule":"IPD-Z603"}],"next":null}
```

### Orchestrator Review-Finalize Lint at BASE
- Orchestrator `36pan-qib80`:
```
{"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["plans-lint"],"next":null}
```
- Orchestrator `49hok-bak49`:
```
{"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md","rule":"IPD-C802"}],"next":null}
```

### `aw runners --once --json` at BASE
```json
[
  {
    "pid": 1081790,
    "run_id": "run-20261109T154200Z-1081790",
    "run_dir": "/mnt/md1/VC/agent-workflows/.aw/records/runs/run-20261109T154200Z-1081790",
    "host": "antigravity",
    "step": "3/10",
    "setid": "writestd",
    "id6": "77fus-woz20",
    "action": "execute",
    "attempt": 1,
    "status": "running",
    "activity": "pytest (1 processes)",
    "cpu_percent": 26.0,
    "system_cpu_percent": 2.2,
    "total_cpus": 12,
    "cumulative_cpu_seconds": 151.6,
    "rss_bytes": 593362944,
    "num_processes": 4,
    "descendant_pids": [
      1081790,
      1266881,
      1269715,
      1269716
    ]
  }
]
```

### Digest Table at BASE (`digests-base.tsv`)
```
20261025-writestd-00-36pan-qib80-adopt-the-technical-artifact-writing-standard-spec-26suj-qic41.ipd.md	approved	adf2736faf311b8f	c21e5196b48f7471
20261025-writestd-09-77fus-woz20-sweep-pending-and-reusable-plans-against-the-writing-standar.ipd.md	approved	0ecc01eff807372b	-
20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md	to-review	5fd73b523e6157c0	5ee2b9b89d8cfcf5
20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md	to-review	3c286cc563b212b9	-
20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md	to-review	5cdc8cf276d7c59e	-
20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md	to-review	27e96b98735eac5c	-
20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md	to-review	e5a4a1b28aa204bb	-
20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md	to-review	8afd2f0f85b8da13	-
20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md	to-review	20c2fd0409bf6ff1	-
20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md	to-review	62bf717a0e8ff3c2	-
20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md	to-review	3555840baf72b225	-
20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md	to-review	6425ad93068b8b16	-
20261107-metastore-14-80xut-tec30-make-aw-migrate-metadata-migrate-any-repository-from-any-pri.ipd.md	to-review	282028a5a1f2894e	-
20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md	to-review	9e2657780aa062e0	-
20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md	to-review	2f8139e67a562883	-
20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md	to-review	115c348c1ed439d5	-
20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md	to-review	3ba6a4de1ebcf759	-
20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md	to-review	6e44a5bbfb314798	-
20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md	to-review	6f23cb6b4bf6ab5f	-
20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md	to-review	83fb89a9abbb89fc	-
20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md	to-review	78f49b70e82f92b7	-
20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md	to-review	5e07d2858d640fbe	-
20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md	to-review	bf6fc211aed06f42	-
20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md	to-review	65fde1808424d43c	-
20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md	to-review	1156cfc385cbf9cf	-
20261107-metastore-27-73pow-yes18-move-selectors-aw-find-aw-ipd-board-and-status-set-reads-ont.ipd.md	to-review	a22de402fd88e5bc	-
20261107-metastore-28-44ham-gex85-move-the-attention-and-ipd-lint-reads-onto-artifact-meta.ipd.md	to-review	b2d1cc7b2645a280	-
20261107-metastore-29-53jar-sak21-move-the-check-engine-identity-set-date-and-from-spec-reader.ipd.md	to-review	3f55aadeeedd2973	-
20261107-metastore-30-43fen-fuf97-move-the-check-engine-plan-rule-and-review-readers-onto-arti.ipd.md	to-review	af4363824978ee03	-
20261107-metastore-31-17gud-saw96-move-the-check-engine-release-gate-and-from-backlog-readers.ipd.md	to-review	35f6436952858144	-
20261107-metastore-32-68vug-guv22-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md	to-review	d805343b46e77190	-
20261107-metastore-33-24rin-mum75-move-the-check-engine-hook-and-setter-git-content-readers-on.ipd.md	to-review	1dffd4b2189ec5b4	-
20261107-metastore-34-32tof-cad26-pin-the-runner-reads-and-move-the-runner-selection-and-git-c.ipd.md	to-review	b1714f309f6a040d	-
20261107-metastore-35-65day-wot35-move-the-plans-research-and-prompts-module-reads-onto-artifa.ipd.md	to-review	64ff3912cf7111fc	-
20261107-metastore-36-83cuk-dib25-move-the-review-orchestration-production-check-and-work-modu.ipd.md	to-review	a7d6dffa60e3b80f	-
20261107-metastore-37-60yas-fez88-add-the-shared-test-record-builder-and-convert-the-tracked-r.ipd.md	to-review	940fbdba19e4cd0a	-
20261107-metastore-38-84zas-hez80-move-backlog-release-gate-check-engine-production-and-setter.ipd.md	to-review	fb54e07628698e0f	-
20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md	to-review	cde350146e926b10	-
20261107-metastore-40-89vid-yez61-move-runner-family-reader-record-surface-review-and-unmatche.ipd.md	to-review	5adbb15421d6ff1e	-
20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md	to-review	b39875f184d8b8f7	-
20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md	to-review	06f3b8c35ea9b914	-
20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md	to-review	d0bbeae47030465b	-
20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md	to-review	8eba2b1b71b95b65	-
20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md	to-review	be2cb09f1d0ae9df	-
20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md	to-review	74305ccdccf1eb04	-
20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md	to-review	f043963f7df2cfc5	-
20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md	to-review	e055cf3186a847e2	-
20261108-metastore-49-71jup-kup65-build-and-prove-the-test-fixture-codemod.ipd.md	to-review	2ccacc8411aa8e04	-
20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md	to-review	591926b4b9459760	-
20261108-metastore-59-12roc-cim55-move-setter-byte-assertions-of-batches-s05-to-s07-onto-the-f.ipd.md	to-review	8edea67ec5eeef3c	-
20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md	to-review	5e5a0b60e775bfef	-
20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md	to-review	789607ad55298cad	-
20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md	to-review	ac8ec82c7a3ed9d0	-
```

### Baseline Guard Run Result
```
7-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
TOTAL live=52 checked=52 problems=0
```

## Final Sweep Guard Output (E-03)

Full sweep guard command:
`python3 .aw/state/77fus-woz20/sweep_guard.py ab7eb19bdcbc42ba95427b0a602558dfb03a2eb8 --final --skipped=...`
Exit code: 0

```
7-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
.aw/records/plans/pending/20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md	status=to-review	frozen=no	orch=no	quoted-elsewhere=80	diagrams=0->0	sweep-notes=0	problems=0
TOTAL live=52 checked=52 problems=0
```

## Joined Digest Table (E-04)

Every row present in base and final tables matches on `frozen_region_digest` and orchestrator coverage fingerprint:
```
plan	status	frozen_base	frozen_final	frozen_match	orch_base	orch_final	orch_match
20261025-writestd-00-36pan-qib80-adopt-the-technical-artifact-writing-standard-spec-26suj-qic41.ipd.md	approved	adf2736faf311b8f	adf2736faf311b8f	match	c21e5196b48f7471	c21e5196b48f7471	match
20261025-writestd-09-77fus-woz20-sweep-pending-and-reusable-plans-against-the-writing-standar.ipd.md	approved	0ecc01eff807372b	0ecc01eff807372b	match	-	-	match
20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md	to-review	5fd73b523e6157c0	5fd73b523e6157c0	match	5ee2b9b89d8cfcf5	5ee2b9b89d8cfcf5	match
20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md	to-review	3c286cc563b212b9	3c286cc563b212b9	match	-	-	match
20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md	to-review	5cdc8cf276d7c59e	5cdc8cf276d7c59e	match	-	-	match
20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md	to-review	27e96b98735eac5c	27e96b98735eac5c	match	-	-	match
20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md	to-review	e5a4a1b28aa204bb	e5a4a1b28aa204bb	match	-	-	match
20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md	to-review	8afd2f0f85b8da13	8afd2f0f85b8da13	match	-	-	match
20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md	to-review	20c2fd0409bf6ff1	20c2fd0409bf6ff1	match	-	-	match
20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md	to-review	62bf717a0e8ff3c2	62bf717a0e8ff3c2	match	-	-	match
20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md	to-review	3555840baf72b225	3555840baf72b225	match	-	-	match
20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md	to-review	6425ad93068b8b16	6425ad93068b8b16	match	-	-	match
20261107-metastore-14-80xut-tec30-make-aw-migrate-metadata-migrate-any-repository-from-any-pri.ipd.md	to-review	282028a5a1f2894e	282028a5a1f2894e	match	-	-	match
20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md	to-review	9e2657780aa062e0	9e2657780aa062e0	match	-	-	match
20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md	to-review	2f8139e67a562883	2f8139e67a562883	match	-	-	match
20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md	to-review	115c348c1ed439d5	115c348c1ed439d5	match	-	-	match
20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md	to-review	3ba6a4de1ebcf759	3ba6a4de1ebcf759	match	-	-	match
20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md	to-review	6e44a5bbfb314798	6e44a5bbfb314798	match	-	-	match
20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md	to-review	6f23cb6b4bf6ab5f	6f23cb6b4bf6ab5f	match	-	-	match
20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md	to-review	83fb89a9abbb89fc	83fb89a9abbb89fc	match	-	-	match
20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md	to-review	78f49b70e82f92b7	78f49b70e82f92b7	match	-	-	match
20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md	to-review	5e07d2858d640fbe	5e07d2858d640fbe	match	-	-	match
20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md	to-review	bf6fc211aed06f42	bf6fc211aed06f42	match	-	-	match
20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md	to-review	65fde1808424d43c	65fde1808424d43c	match	-	-	match
20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md	to-review	1156cfc385cbf9cf	1156cfc385cbf9cf	match	-	-	match
20261107-metastore-27-73pow-yes18-move-selectors-aw-find-aw-ipd-board-and-status-set-reads-ont.ipd.md	to-review	a22de402fd88e5bc	a22de402fd88e5bc	match	-	-	match
20261107-metastore-28-44ham-gex85-move-the-attention-and-ipd-lint-reads-onto-artifact-meta.ipd.md	to-review	b2d1cc7b2645a280	b2d1cc7b2645a280	match	-	-	match
20261107-metastore-29-53jar-sak21-move-the-check-engine-identity-set-date-and-from-spec-reader.ipd.md	to-review	3f55aadeeedd2973	3f55aadeeedd2973	match	-	-	match
20261107-metastore-30-43fen-fuf97-move-the-check-engine-plan-rule-and-review-readers-onto-arti.ipd.md	to-review	af4363824978ee03	af4363824978ee03	match	-	-	match
20261107-metastore-31-17gud-saw96-move-the-check-engine-release-gate-and-from-backlog-readers.ipd.md	to-review	35f6436952858144	35f6436952858144	match	-	-	match
20261107-metastore-32-68vug-guv22-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md	to-review	d805343b46e77190	d805343b46e77190	match	-	-	match
20261107-metastore-33-24rin-mum75-move-the-check-engine-hook-and-setter-git-content-readers-on.ipd.md	to-review	1dffd4b2189ec5b4	1dffd4b2189ec5b4	match	-	-	match
20261107-metastore-34-32tof-cad26-pin-the-runner-reads-and-move-the-runner-selection-and-git-c.ipd.md	to-review	b1714f309f6a040d	b1714f309f6a040d	match	-	-	match
20261107-metastore-35-65day-wot35-move-the-plans-research-and-prompts-module-reads-onto-artifa.ipd.md	to-review	64ff3912cf7111fc	64ff3912cf7111fc	match	-	-	match
20261107-metastore-36-83cuk-dib25-move-the-review-orchestration-production-check-and-work-modu.ipd.md	to-review	a7d6dffa60e3b80f	a7d6dffa60e3b80f	match	-	-	match
20261107-metastore-37-60yas-fez88-add-the-shared-test-record-builder-and-convert-the-tracked-r.ipd.md	to-review	940fbdba19e4cd0a	940fbdba19e4cd0a	match	-	-	match
20261107-metastore-38-84zas-hez80-move-backlog-release-gate-check-engine-production-and-setter.ipd.md	to-review	fb54e07628698e0f	fb54e07628698e0f	match	-	-	match
20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md	to-review	cde350146e926b10	cde350146e926b10	match	-	-	match
20261107-metastore-40-89vid-yez61-move-runner-family-reader-record-surface-review-and-unmatche.ipd.md	to-review	5adbb15421d6ff1e	5adbb15421d6ff1e	match	-	-	match
20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md	to-review	b39875f184d8b8f7	b39875f184d8b8f7	match	-	-	match
20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md	to-review	06f3b8c35ea9b914	06f3b8c35ea9b914	match	-	-	match
20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md	to-review	d0bbeae47030465b	d0bbeae47030465b	match	-	-	match
20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md	to-review	8eba2b1b71b95b65	8eba2b1b71b95b65	match	-	-	match
20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md	to-review	be2cb09f1d0ae9df	be2cb09f1d0ae9df	match	-	-	match
20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md	to-review	74305ccdccf1eb04	74305ccdccf1eb04	match	-	-	match
20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md	to-review	f043963f7df2cfc5	f043963f7df2cfc5	match	-	-	match
20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md	to-review	e055cf3186a847e2	e055cf3186a847e2	match	-	-	match
20261108-metastore-49-71jup-kup65-build-and-prove-the-test-fixture-codemod.ipd.md	to-review	2ccacc8411aa8e04	2ccacc8411aa8e04	match	-	-	match
20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md	to-review	591926b4b9459760	591926b4b9459760	match	-	-	match
20261108-metastore-59-12roc-cim55-move-setter-byte-assertions-of-batches-s05-to-s07-onto-the-f.ipd.md	to-review	8edea67ec5eeef3c	8edea67ec5eeef3c	match	-	-	match
20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md	to-review	5e5a0b60e775bfef	5e5a0b60e775bfef	match	-	-	match
20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md	to-review	789607ad55298cad	789607ad55298cad	match	-	-	match
20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md	to-review	ac8ec82c7a3ed9d0	ac8ec82c7a3ed9d0	match	-	-	match
```

## Final Lint and Check Comparisons (E-05)

### `aw ipd lint --agent` Comparison
- Baseline: outcome=clean, findings=76 (info=76, error=0, warning=0)
- Final: outcome=clean, findings=76 (info=76, error=0, warning=0)
- Disposition: unchanged.

### Orchestrator `review-finalize` Comparison
- `36pan-qib80` base: findings=0; final: findings=0
- `49hok-bak49` base: findings=2 (IPD-C802); final: findings=2 (IPD-C802)
- No `IPD-S408` diagnostic exists.

### `check.ipd-review-may-be-stale` Comparison
- Baseline: 0
- Final: 0
- No new stale advisory introduced.

### `IPD-C802` in Swept Plan
- Swept plan `36pan-qib80`: 0 `IPD-C802` advisories.
