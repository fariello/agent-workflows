---
id: 49hok-bak49
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/49hok-bak49.jsonl; use `aw show 49hok-bak49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build the artifact metadata store of spec 45xew-rij49 (orchestrator)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Spec `45xew-rij49` (artifact metadata store, approved 2026-11-02, amended 2026-11-07 for C12 generic prior-format migration, `Blocks-Release: next`) replaces hand-editable bullet metadata and `## Workflow history` sections with tracked per-artifact event logs, a SQLite read cache and one interface, `artifact_meta`, ending with a one-commit attended cutover (spec `45xew-rij49` section 7). Four early children (`90gik-kaf87`, `96jav-hug94`, `90pak-fox29`, `24nef-poc55`) are `executed`; the remaining 208 children are `pending`.

## Scope

Orchestration only: sequence the 212 children below (14 top-level families and their split parts) in dependency order and confirm each reaches `executed`. No code, test or record work of its own.

## Goal

Deliver spec `45xew-rij49` across 212 independently executable children (14 top-level families and their split parts) in the facade-first dependency order of spec `45xew-rij49` section 7, proving generic prior-format migration before cutover (`80xut-tec30`) and ending with the attended pre-cutover dry run (`43vap-cog92`), clone rehearsal (`66zar-wuj71`) and real cutover commit (`45mih-hop53`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 90gik-kaf87 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 90gik-kaf87` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 96jav-hug94 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 96jav-hug94` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 90pak-fox29 REACHED executed
  - Depends on: E-02
  - Expected outcome: `aw find plans 90pak-fox29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 71xug-hej68 REACHED executed
  - Depends on: E-02, E-15, E-16, E-17, E-18, E-19, E-55
  - Expected outcome: `aw find plans 71xug-hej68` shows it under `executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 69wib-tex39 REACHED executed
  - Depends on: E-04, E-20
  - Expected outcome: `aw find plans 69wib-tex39` shows it under `executed/`.
  - Execution state: pending

- [ ] E-06 CONFIRM 24nef-poc55 REACHED executed
  - Depends on: E-02, E-01
  - Expected outcome: `aw find plans 24nef-poc55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-07 CONFIRM 22mik-mep48 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-24, E-25, E-26, E-75
  - Expected outcome: `aw find plans 22mik-mep48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-08 CONFIRM 33reh-nuq85 REACHED executed
  - Depends on: E-14, E-02, E-07, E-27, E-28, E-29, E-30, E-31, E-32, E-79
  - Expected outcome: `aw find plans 33reh-nuq85` shows it under `executed/`.
  - Execution state: pending

- [ ] E-09 CONFIRM 30foh-yen29 REACHED executed
  - Depends on: E-36, E-80, E-08, E-14, E-33, E-35, E-02, E-07, E-34
  - Expected outcome: `aw find plans 30foh-yen29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-10 CONFIRM 36koq-piq50 REACHED executed
  - Depends on: E-50, E-39, E-37, E-14, E-40, E-02, E-38, E-07, E-49, E-94, E-95, E-96, E-97, E-98, E-99, E-100, E-101, E-102, E-103, E-104, E-105, E-106, E-107, E-108, E-109, E-110, E-111, E-112, E-113, E-114, E-115, E-116, E-117, E-118, E-119, E-120, E-121, E-122, E-123, E-124, E-125, E-126, E-127, E-128, E-129, E-130, E-131, E-132, E-133, E-134, E-135, E-136, E-137, E-138, E-139, E-140, E-141
  - Expected outcome: `aw find plans 36koq-piq50` shows it under `executed/`.
  - Execution state: pending

- [ ] E-11 CONFIRM 99vep-riv91 REACHED executed
  - Depends on: E-46, E-03, E-48, E-10, E-04, E-45, E-08, E-14, E-43, E-41, E-42, E-09, E-213, E-214, E-215, E-216
  - Expected outcome: `aw find plans 99vep-riv91` shows it under `executed/`.
  - Execution state: pending

- [ ] E-12 CONFIRM 85jeh-ziv46 REACHED executed
  - Depends on: E-11, E-172, E-173, E-174, E-175
  - Expected outcome: `aw find plans 85jeh-ziv46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-14 CONFIRM 80xut-tec30 REACHED executed
  - Depends on: E-04, E-57, E-58, E-59, E-60
  - Expected outcome: `aw find plans 80xut-tec30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-13 CONFIRM 45mih-hop53 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-176, E-177, E-178, E-179, E-180, E-181, E-182, E-213, E-214, E-215, E-216, E-217, E-218, E-219, E-220, E-221, E-222, E-223, E-224, E-225, E-226, E-227, E-228, E-229, E-230, E-231, E-232, E-233, E-234, E-235, E-236, E-237, E-238, E-239, E-240, E-241, E-242, E-243, E-244, E-245, E-246, E-247, E-248, E-249, E-250, E-251, E-252, E-253, E-254, E-255, E-256, E-257, E-258, E-259, E-260, E-261, E-262, E-263
  - Expected outcome: `aw find plans 45mih-hop53` shows it under `executed/`.
  - Execution state: pending

### Task group 2: split parts (added 2026-11-07)

- [ ] E-15 CONFIRM 15cos-dig12 REACHED executed
  - Depends on: E-02, E-56
  - Expected outcome: `aw find plans 15cos-dig12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-16 CONFIRM 85quk-mut12 REACHED executed
  - Depends on: E-02, E-15
  - Expected outcome: `aw find plans 85quk-mut12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-17 CONFIRM 52job-sag15 REACHED executed
  - Depends on: E-02, E-15
  - Expected outcome: `aw find plans 52job-sag15` shows it under `executed/`.
  - Execution state: pending

- [ ] E-18 CONFIRM 98kij-fax22 REACHED executed
  - Depends on: E-02, E-15, E-17
  - Expected outcome: `aw find plans 98kij-fax22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-19 CONFIRM 18min-pog89 REACHED executed
  - Depends on: E-02, E-15, E-17, E-18
  - Expected outcome: `aw find plans 18min-pog89` shows it under `executed/`.
  - Execution state: pending

- [ ] E-20 CONFIRM 43wif-xem91 REACHED executed
  - Depends on: E-04, E-61
  - Expected outcome: `aw find plans 43wif-xem91` shows it under `executed/`.
  - Execution state: pending

- [ ] E-21 CONFIRM 91hud-fer47 REACHED executed
  - Depends on: E-02, E-06
  - Expected outcome: `aw find plans 91hud-fer47` shows it under `executed/`.
  - Execution state: pending

- [ ] E-22 CONFIRM 83nun-kon24 REACHED executed
  - Depends on: E-02, E-06, E-21, E-62, E-63, E-76
  - Expected outcome: `aw find plans 83nun-kon24` shows it under `executed/`.
  - Execution state: pending

- [ ] E-23 CONFIRM 43viq-tor41 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-64, E-65, E-77
  - Expected outcome: `aw find plans 43viq-tor41` shows it under `executed/`.
  - Execution state: pending

- [ ] E-24 CONFIRM 85dax-zoz82 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-66, E-67, E-68, E-78
  - Expected outcome: `aw find plans 85dax-zoz82` shows it under `executed/`.
  - Execution state: pending

- [ ] E-25 CONFIRM 81qoy-moz48 REACHED executed
  - Depends on: E-02, E-06, E-21, E-69, E-70, E-71
  - Expected outcome: `aw find plans 81qoy-moz48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-26 CONFIRM 57yip-viq16 REACHED executed
  - Depends on: E-02, E-06, E-21, E-72, E-73, E-74
  - Expected outcome: `aw find plans 57yip-viq16` shows it under `executed/`.
  - Execution state: pending

- [ ] E-27 CONFIRM 73pow-yes18 REACHED executed
  - Depends on: E-14, E-02, E-07, E-81
  - Expected outcome: `aw find plans 73pow-yes18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-28 CONFIRM 44ham-gex85 REACHED executed
  - Depends on: E-14, E-02, E-07, E-27, E-29, E-30, E-31, E-32, E-90
  - Expected outcome: `aw find plans 44ham-gex85` shows it under `executed/`.
  - Execution state: pending

- [ ] E-29 CONFIRM 53jar-sak21 REACHED executed
  - Depends on: E-14, E-02, E-07
  - Expected outcome: `aw find plans 53jar-sak21` shows it under `executed/`.
  - Execution state: pending

- [ ] E-30 CONFIRM 43fen-fuf97 REACHED executed
  - Depends on: E-14, E-02, E-07
  - Expected outcome: `aw find plans 43fen-fuf97` shows it under `executed/`.
  - Execution state: pending

- [ ] E-31 CONFIRM 17gud-saw96 REACHED executed
  - Depends on: E-14, E-02, E-07
  - Expected outcome: `aw find plans 17gud-saw96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-32 CONFIRM 68vug-guv22 REACHED executed
  - Depends on: E-14, E-02, E-07, E-29, E-30, E-31, E-82, E-83
  - Expected outcome: `aw find plans 68vug-guv22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-33 CONFIRM 24rin-mum75 REACHED executed
  - Depends on: E-08, E-14, E-02, E-07, E-84, E-85
  - Expected outcome: `aw find plans 24rin-mum75` shows it under `executed/`.
  - Execution state: pending

- [ ] E-34 CONFIRM 32tof-cad26 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-86, E-91
  - Expected outcome: `aw find plans 32tof-cad26` shows it under `executed/`.
  - Execution state: pending

- [ ] E-35 CONFIRM 65day-wot35 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-87, E-92
  - Expected outcome: `aw find plans 65day-wot35` shows it under `executed/`.
  - Execution state: pending

- [ ] E-36 CONFIRM 83cuk-dib25 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-88, E-89, E-93
  - Expected outcome: `aw find plans 83cuk-dib25` shows it under `executed/`.
  - Execution state: pending

- [ ] E-37 CONFIRM 60yas-fez88 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94, E-95, E-98, E-137, E-138, E-141
  - Expected outcome: `aw find plans 60yas-fez88` shows it under `executed/`.
  - Execution state: pending

- [ ] E-38 CONFIRM 84zas-hez80 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07, E-99, E-100, E-101, E-102, E-103, E-104, E-105
  - Expected outcome: `aw find plans 84zas-hez80` shows it under `executed/`.
  - Execution state: pending

- [ ] E-39 CONFIRM 80xet-xak94 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07, E-106, E-107, E-108, E-109, E-110, E-111, E-112, E-113, E-114, E-115
  - Expected outcome: `aw find plans 80xet-xak94` shows it under `executed/`.
  - Execution state: pending

- [ ] E-40 CONFIRM 89vid-yez61 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07, E-116, E-117, E-118, E-119, E-120, E-121, E-122, E-123, E-124, E-125, E-126
  - Expected outcome: `aw find plans 89vid-yez61` shows it under `executed/`.
  - Execution state: pending

- [ ] E-41 CONFIRM 64bot-hey12 REACHED executed
  - Depends on: E-03, E-10, E-151, E-145, E-04, E-147, E-08, E-14, E-149, E-143, E-148, E-144, E-150, E-09, E-142, E-146
  - Expected outcome: `aw find plans 64bot-hey12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-42 CONFIRM 19bip-xat53 REACHED executed
  - Depends on: E-03, E-158, E-152, E-10, E-154, E-04, E-157, E-153, E-08, E-14, E-159, E-41, E-156, E-09, E-155
  - Expected outcome: `aw find plans 19bip-xat53` shows it under `executed/`.
  - Execution state: pending

- [ ] E-43 CONFIRM 65fan-nod14 REACHED executed
  - Depends on: E-03, E-10, E-202, E-193, E-196, E-206, E-199, E-207, E-200, E-204, E-203, E-205, E-04, E-08, E-14, E-194, E-209, E-208, E-211, E-201, E-09, E-195, E-210, E-198, E-212, E-197
  - Expected outcome: `aw find plans 65fan-nod14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-44 CONFIRM 69dud-voh88 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-05, E-183, E-184
  - Expected outcome: `aw find plans 69dud-voh88` shows it under `executed/`.
  - Execution state: pending

- [ ] E-45 CONFIRM 82joc-sax58 REACHED executed
  - Depends on: E-03, E-10, E-160, E-161, E-163, E-04, E-08, E-14, E-162, E-43, E-164, E-165, E-09
  - Expected outcome: `aw find plans 82joc-sax58` shows it under `executed/`.
  - Execution state: pending

- [ ] E-46 CONFIRM 97mog-quh82 REACHED executed
  - Depends on: E-03, E-10, E-160, E-169, E-04, E-08, E-14, E-43, E-171, E-168, E-167, E-09, E-166, E-170
  - Expected outcome: `aw find plans 97mog-quh82` shows it under `executed/`.
  - Execution state: pending

- [ ] E-47 CONFIRM 73qis-dig68 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05, E-185, E-186, E-187
  - Expected outcome: `aw find plans 73qis-dig68` shows it under `executed/`.
  - Execution state: pending

- [ ] E-48 CONFIRM 82qaw-hav68 REACHED executed
  - Depends on: E-03, E-04, E-08, E-14, E-09, E-07, E-05, E-188, E-189, E-190, E-191
  - Expected outcome: `aw find plans 82qaw-hav68` shows it under `executed/`.
  - Execution state: pending

- [ ] E-49 CONFIRM 71jup-kup65 REACHED executed
  - Depends on: E-37, E-14, E-02, E-07, E-96, E-97, E-140
  - Expected outcome: `aw find plans 71jup-kup65` shows it under `executed/`.
  - Execution state: pending

- [ ] E-50 CONFIRM 20bit-taj59 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07, E-127, E-128, E-129, E-130, E-131, E-132, E-133
  - Expected outcome: `aw find plans 20bit-taj59` shows it under `executed/`.
  - Execution state: pending

- [ ] E-51 CONFIRM 12roc-cim55 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 12roc-cim55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-52 CONFIRM 24soc-jax42 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05, E-192
  - Expected outcome: `aw find plans 24soc-jax42` shows it under `executed/`.
  - Execution state: pending

- [ ] E-53 CONFIRM 86dif-kix67 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 86dif-kix67` shows it under `executed/`.
  - Execution state: pending

- [ ] E-54 CONFIRM 79heh-fav36 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 79heh-fav36` shows it under `executed/`.
  - Execution state: pending

### Task group 3: round-3 split parts (added 2026-11-09)

- [ ] E-55 CONFIRM 19bix-maw70 REACHED executed
  - Depends on: E-02, E-15, E-16, E-17, E-18, E-19
  - Expected outcome: `aw find plans 19bix-maw70` shows it under `executed/`.
  - Execution state: pending

- [ ] E-56 CONFIRM 26rom-xas30 REACHED executed
  - Depends on: E-02
  - Expected outcome: `aw find plans 26rom-xas30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-57 CONFIRM 67vug-yag62 REACHED executed
  - Depends on: E-04
  - Expected outcome: `aw find plans 67vug-yag62` shows it under `executed/`.
  - Execution state: pending

- [ ] E-58 CONFIRM 26jom-vux12 REACHED executed
  - Depends on: E-04, E-57
  - Expected outcome: `aw find plans 26jom-vux12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-59 CONFIRM 39juq-niq31 REACHED executed
  - Depends on: E-04, E-57, E-58
  - Expected outcome: `aw find plans 39juq-niq31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-60 CONFIRM 54fem-qug23 REACHED executed
  - Depends on: E-04, E-57, E-59
  - Expected outcome: `aw find plans 54fem-qug23` shows it under `executed/`.
  - Execution state: pending

- [ ] E-61 CONFIRM 67qer-dak83 REACHED executed
  - Depends on: E-04
  - Expected outcome: `aw find plans 67qer-dak83` shows it under `executed/`.
  - Execution state: pending

- [ ] E-62 CONFIRM 11cex-suw20 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 11cex-suw20` shows it under `executed/`.
  - Execution state: pending

- [ ] E-63 CONFIRM 78tuf-gow22 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 78tuf-gow22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-64 CONFIRM 66mej-hay91 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22
  - Expected outcome: `aw find plans 66mej-hay91` shows it under `executed/`.
  - Execution state: pending

- [ ] E-65 CONFIRM 52zis-zud33 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22
  - Expected outcome: `aw find plans 52zis-zud33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-66 CONFIRM 43mik-bep28 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23
  - Expected outcome: `aw find plans 43mik-bep28` shows it under `executed/`.
  - Execution state: pending

- [ ] E-67 CONFIRM 47vex-vut46 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-66
  - Expected outcome: `aw find plans 47vex-vut46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-68 CONFIRM 74nuq-siq95 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-66
  - Expected outcome: `aw find plans 74nuq-siq95` shows it under `executed/`.
  - Execution state: pending

- [ ] E-69 CONFIRM 15rok-rug17 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 15rok-rug17` shows it under `executed/`.
  - Execution state: pending

- [ ] E-70 CONFIRM 30xob-jaj38 REACHED executed
  - Depends on: E-02, E-06, E-21, E-69
  - Expected outcome: `aw find plans 30xob-jaj38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-71 CONFIRM 53hos-rir27 REACHED executed
  - Depends on: E-02, E-06, E-21, E-70
  - Expected outcome: `aw find plans 53hos-rir27` shows it under `executed/`.
  - Execution state: pending

- [ ] E-72 CONFIRM 81qat-qiv71 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 81qat-qiv71` shows it under `executed/`.
  - Execution state: pending

- [ ] E-73 CONFIRM 89nej-rud58 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 89nej-rud58` shows it under `executed/`.
  - Execution state: pending

- [ ] E-74 CONFIRM 66das-ser29 REACHED executed
  - Depends on: E-02, E-06, E-21, E-73
  - Expected outcome: `aw find plans 66das-ser29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-75 CONFIRM 84jom-mef45 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-24, E-25, E-26
  - Expected outcome: `aw find plans 84jom-mef45` shows it under `executed/`.
  - Execution state: pending

- [ ] E-76 CONFIRM 33jud-pub66 REACHED executed
  - Depends on: E-02, E-06, E-21
  - Expected outcome: `aw find plans 33jud-pub66` shows it under `executed/`.
  - Execution state: pending

- [ ] E-77 CONFIRM 13dec-mav54 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-63
  - Expected outcome: `aw find plans 13dec-mav54` shows it under `executed/`.
  - Execution state: pending

- [ ] E-78 CONFIRM 20jez-pep11 REACHED executed
  - Depends on: E-02, E-06, E-21, E-22, E-23, E-66, E-68
  - Expected outcome: `aw find plans 20jez-pep11` shows it under `executed/`.
  - Execution state: pending

- [ ] E-79 CONFIRM 77zot-vet48 REACHED executed
  - Depends on: E-14, E-02, E-07, E-27, E-28, E-29, E-30, E-31, E-32
  - Expected outcome: `aw find plans 77zot-vet48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-80 CONFIRM 49mop-nok44 REACHED executed
  - Depends on: E-36, E-08, E-14, E-33, E-35, E-02, E-07, E-34
  - Expected outcome: `aw find plans 49mop-nok44` shows it under `executed/`.
  - Execution state: pending

- [ ] E-81 CONFIRM 83buh-hej55 REACHED executed
  - Depends on: E-14, E-02, E-07
  - Expected outcome: `aw find plans 83buh-hej55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-82 CONFIRM 46bim-yof35 REACHED executed
  - Depends on: E-14, E-02, E-07, E-29, E-30, E-31
  - Expected outcome: `aw find plans 46bim-yof35` shows it under `executed/`.
  - Execution state: pending

- [ ] E-83 CONFIRM 14vav-xod50 REACHED executed
  - Depends on: E-14, E-02, E-07, E-29, E-30, E-31, E-82
  - Expected outcome: `aw find plans 14vav-xod50` shows it under `executed/`.
  - Execution state: pending

- [ ] E-84 CONFIRM 43joc-dup13 REACHED executed
  - Depends on: E-08, E-14, E-02, E-07
  - Expected outcome: `aw find plans 43joc-dup13` shows it under `executed/`.
  - Execution state: pending

- [ ] E-85 CONFIRM 52vuj-duy94 REACHED executed
  - Depends on: E-08, E-14, E-02, E-07, E-84
  - Expected outcome: `aw find plans 52vuj-duy94` shows it under `executed/`.
  - Execution state: pending

- [ ] E-86 CONFIRM 78woz-rog60 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07
  - Expected outcome: `aw find plans 78woz-rog60` shows it under `executed/`.
  - Execution state: pending

- [ ] E-87 CONFIRM 77rat-mas57 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07
  - Expected outcome: `aw find plans 77rat-mas57` shows it under `executed/`.
  - Execution state: pending

- [ ] E-88 CONFIRM 68xam-maf19 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07
  - Expected outcome: `aw find plans 68xam-maf19` shows it under `executed/`.
  - Execution state: pending

- [ ] E-89 CONFIRM 42xob-nuz23 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-88
  - Expected outcome: `aw find plans 42xob-nuz23` shows it under `executed/`.
  - Execution state: pending

- [ ] E-90 CONFIRM 29yeh-naf93 REACHED executed
  - Depends on: E-14, E-02, E-07, E-27, E-29, E-30, E-31, E-32
  - Expected outcome: `aw find plans 29yeh-naf93` shows it under `executed/`.
  - Execution state: pending

- [ ] E-91 CONFIRM 66nem-yer61 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-86
  - Expected outcome: `aw find plans 66nem-yer61` shows it under `executed/`.
  - Execution state: pending

- [ ] E-92 CONFIRM 46vuy-hot73 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-87
  - Expected outcome: `aw find plans 46vuy-hot73` shows it under `executed/`.
  - Execution state: pending

- [ ] E-93 CONFIRM 37bac-vix63 REACHED executed
  - Depends on: E-08, E-14, E-33, E-02, E-07, E-89
  - Expected outcome: `aw find plans 37bac-vix63` shows it under `executed/`.
  - Execution state: pending

- [ ] E-94 CONFIRM 87jur-xix51 REACHED executed
  - Depends on: E-14, E-02, E-07
  - Expected outcome: `aw find plans 87jur-xix51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-95 CONFIRM 11xep-nat18 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94
  - Expected outcome: `aw find plans 11xep-nat18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-96 CONFIRM 42wej-qug30 REACHED executed
  - Depends on: E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 42wej-qug30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-97 CONFIRM 96joc-von20 REACHED executed
  - Depends on: E-37, E-14, E-02, E-07, E-96
  - Expected outcome: `aw find plans 96joc-von20` shows it under `executed/`.
  - Execution state: pending

- [ ] E-98 CONFIRM 90mud-par96 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94
  - Expected outcome: `aw find plans 90mud-par96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-99 CONFIRM 34sam-fop96 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 34sam-fop96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-100 CONFIRM 39kof-bes18 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 39kof-bes18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-101 CONFIRM 12tow-bit68 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 12tow-bit68` shows it under `executed/`.
  - Execution state: pending

- [ ] E-102 CONFIRM 70cat-sug55 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 70cat-sug55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-103 CONFIRM 94vow-geb22 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 94vow-geb22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-104 CONFIRM 86tev-gas31 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 86tev-gas31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-105 CONFIRM 93puv-cid96 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 93puv-cid96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-106 CONFIRM 12qud-jez31 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 12qud-jez31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-107 CONFIRM 41fot-saw33 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 41fot-saw33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-108 CONFIRM 97gap-vin66 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 97gap-vin66` shows it under `executed/`.
  - Execution state: pending

- [ ] E-109 CONFIRM 39bab-vod14 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 39bab-vod14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-110 CONFIRM 69miw-pas13 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 69miw-pas13` shows it under `executed/`.
  - Execution state: pending

- [ ] E-111 CONFIRM 94nez-saz23 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 94nez-saz23` shows it under `executed/`.
  - Execution state: pending

- [ ] E-112 CONFIRM 27zad-pax81 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 27zad-pax81` shows it under `executed/`.
  - Execution state: pending

- [ ] E-113 CONFIRM 50fif-xay89 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 50fif-xay89` shows it under `executed/`.
  - Execution state: pending

- [ ] E-114 CONFIRM 29hen-cew77 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 29hen-cew77` shows it under `executed/`.
  - Execution state: pending

- [ ] E-115 CONFIRM 17vaw-bep60 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 17vaw-bep60` shows it under `executed/`.
  - Execution state: pending

- [ ] E-116 CONFIRM 42sam-nux14 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 42sam-nux14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-117 CONFIRM 30rud-peh73 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 30rud-peh73` shows it under `executed/`.
  - Execution state: pending

- [ ] E-118 CONFIRM 49pip-dud35 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 49pip-dud35` shows it under `executed/`.
  - Execution state: pending

- [ ] E-119 CONFIRM 61nak-duh31 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 61nak-duh31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-120 CONFIRM 84jiv-yus94 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 84jiv-yus94` shows it under `executed/`.
  - Execution state: pending

- [ ] E-121 CONFIRM 14xir-hiy66 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 14xir-hiy66` shows it under `executed/`.
  - Execution state: pending

- [ ] E-122 CONFIRM 49rok-mit51 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 49rok-mit51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-123 CONFIRM 44kev-meg37 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 44kev-meg37` shows it under `executed/`.
  - Execution state: pending

- [ ] E-124 CONFIRM 26vak-tev16 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 26vak-tev16` shows it under `executed/`.
  - Execution state: pending

- [ ] E-125 CONFIRM 58hix-jeb46 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 58hix-jeb46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-126 CONFIRM 83kac-kuf55 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 83kac-kuf55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-127 CONFIRM 57cok-moh41 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 57cok-moh41` shows it under `executed/`.
  - Execution state: pending

- [ ] E-128 CONFIRM 23qob-saf81 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 23qob-saf81` shows it under `executed/`.
  - Execution state: pending

- [ ] E-129 CONFIRM 31qow-dan34 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 31qow-dan34` shows it under `executed/`.
  - Execution state: pending

- [ ] E-130 CONFIRM 76biw-yuz29 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 76biw-yuz29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-131 CONFIRM 26heg-neq47 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 26heg-neq47` shows it under `executed/`.
  - Execution state: pending

- [ ] E-132 CONFIRM 61nug-woc10 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 61nug-woc10` shows it under `executed/`.
  - Execution state: pending

- [ ] E-133 CONFIRM 22tuy-bor54 REACHED executed
  - Depends on: E-49, E-37, E-14, E-02, E-07
  - Expected outcome: `aw find plans 22tuy-bor54` shows it under `executed/`.
  - Execution state: pending

- [ ] E-134 CONFIRM 82rep-tez77 REACHED executed
  - Depends on: E-50, E-39, E-37, E-14, E-40, E-02, E-38, E-07, E-49
  - Expected outcome: `aw find plans 82rep-tez77` shows it under `executed/`.
  - Execution state: pending

- [ ] E-135 CONFIRM 71pug-bit14 REACHED executed
  - Depends on: E-50, E-39, E-37, E-14, E-40, E-02, E-38, E-07, E-49
  - Expected outcome: `aw find plans 71pug-bit14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-136 CONFIRM 60yan-mik96 REACHED executed
  - Depends on: E-50, E-39, E-37, E-14, E-40, E-02, E-38, E-07, E-49
  - Expected outcome: `aw find plans 60yan-mik96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-137 CONFIRM 65zas-wum87 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94, E-98
  - Expected outcome: `aw find plans 65zas-wum87` shows it under `executed/`.
  - Execution state: pending

- [ ] E-138 CONFIRM 89vug-yos98 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94, E-98, E-137
  - Expected outcome: `aw find plans 89vug-yos98` shows it under `executed/`.
  - Execution state: pending

- [ ] E-139 CONFIRM 42fun-zan21 REACHED executed
  - Depends on: E-50, E-39, E-37, E-14, E-40, E-02, E-38, E-07, E-49, E-94
  - Expected outcome: `aw find plans 42fun-zan21` shows it under `executed/`.
  - Execution state: pending

- [ ] E-140 CONFIRM 93rer-tuc90 REACHED executed
  - Depends on: E-37, E-14, E-02, E-07, E-97
  - Expected outcome: `aw find plans 93rer-tuc90` shows it under `executed/`.
  - Execution state: pending

- [ ] E-141 CONFIRM 34wiy-pef74 REACHED executed
  - Depends on: E-14, E-02, E-07, E-94
  - Expected outcome: `aw find plans 34wiy-pef74` shows it under `executed/`.
  - Execution state: pending

- [ ] E-142 CONFIRM 37koj-qic33 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09
  - Expected outcome: `aw find plans 37koj-qic33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-143 CONFIRM 85bek-qan38 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 85bek-qan38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-144 CONFIRM 59qot-zuh18 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 59qot-zuh18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-145 CONFIRM 69qes-suh15 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-143, E-144, E-150, E-09, E-142
  - Expected outcome: `aw find plans 69qes-suh15` shows it under `executed/`.
  - Execution state: pending

- [ ] E-146 CONFIRM 40bic-mav34 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 40bic-mav34` shows it under `executed/`.
  - Execution state: pending

- [ ] E-147 CONFIRM 72jan-waw55 REACHED executed
  - Depends on: E-03, E-10, E-151, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 72jan-waw55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-148 CONFIRM 86boh-nek94 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 86boh-nek94` shows it under `executed/`.
  - Execution state: pending

- [ ] E-149 CONFIRM 41zox-yub52 REACHED executed
  - Depends on: E-03, E-10, E-151, E-04, E-08, E-14, E-150, E-09, E-142
  - Expected outcome: `aw find plans 41zox-yub52` shows it under `executed/`.
  - Execution state: pending

- [ ] E-150 CONFIRM 38rej-ven98 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 38rej-ven98` shows it under `executed/`.
  - Execution state: pending

- [ ] E-151 CONFIRM 33wof-bop69 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-150, E-09, E-142, E-146
  - Expected outcome: `aw find plans 33wof-bop69` shows it under `executed/`.
  - Execution state: pending

- [ ] E-152 CONFIRM 95man-vuv22 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 95man-vuv22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-153 CONFIRM 29vik-tan23 REACHED executed
  - Depends on: E-03, E-152, E-10, E-04, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 29vik-tan23` shows it under `executed/`.
  - Execution state: pending

- [ ] E-154 CONFIRM 31yit-vuz29 REACHED executed
  - Depends on: E-03, E-152, E-10, E-04, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 31yit-vuz29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-155 CONFIRM 50zav-nuz48 REACHED executed
  - Depends on: E-03, E-152, E-10, E-154, E-04, E-153, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 50zav-nuz48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-156 CONFIRM 62yig-vex62 REACHED executed
  - Depends on: E-03, E-152, E-10, E-154, E-04, E-153, E-08, E-14, E-41, E-09, E-155
  - Expected outcome: `aw find plans 62yig-vex62` shows it under `executed/`.
  - Execution state: pending

- [ ] E-157 CONFIRM 59rik-mod47 REACHED executed
  - Depends on: E-03, E-152, E-10, E-154, E-04, E-153, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 59rik-mod47` shows it under `executed/`.
  - Execution state: pending

- [ ] E-158 CONFIRM 60ver-fer14 REACHED executed
  - Depends on: E-03, E-152, E-10, E-04, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 60ver-fer14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-159 CONFIRM 79juq-xes15 REACHED executed
  - Depends on: E-03, E-152, E-10, E-04, E-08, E-14, E-41, E-09
  - Expected outcome: `aw find plans 79juq-xes15` shows it under `executed/`.
  - Execution state: pending

- [ ] E-160 CONFIRM 84qom-woy65 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 84qom-woy65` shows it under `executed/`.
  - Execution state: pending

- [ ] E-161 CONFIRM 19fab-but11 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 19fab-but11` shows it under `executed/`.
  - Execution state: pending

- [ ] E-162 CONFIRM 13bek-qod24 REACHED executed
  - Depends on: E-03, E-10, E-160, E-161, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 13bek-qod24` shows it under `executed/`.
  - Execution state: pending

- [ ] E-163 CONFIRM 86tev-pen26 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-162, E-43, E-09
  - Expected outcome: `aw find plans 86tev-pen26` shows it under `executed/`.
  - Execution state: pending

- [ ] E-164 CONFIRM 26rex-woz99 REACHED executed
  - Depends on: E-03, E-10, E-160, E-161, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 26rex-woz99` shows it under `executed/`.
  - Execution state: pending

- [ ] E-165 CONFIRM 46fob-kek31 REACHED executed
  - Depends on: E-03, E-10, E-160, E-161, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 46fob-kek31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-166 CONFIRM 44nov-mod74 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 44nov-mod74` shows it under `executed/`.
  - Execution state: pending

- [ ] E-167 CONFIRM 25xad-vij97 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09, E-166
  - Expected outcome: `aw find plans 25xad-vij97` shows it under `executed/`.
  - Execution state: pending

- [ ] E-168 CONFIRM 13cuh-mam42 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 13cuh-mam42` shows it under `executed/`.
  - Execution state: pending

- [ ] E-169 CONFIRM 37zin-yiv18 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-168, E-09
  - Expected outcome: `aw find plans 37zin-yiv18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-170 CONFIRM 52xoq-bah65 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 52xoq-bah65` shows it under `executed/`.
  - Execution state: pending

- [ ] E-171 CONFIRM 19wuv-reh71 REACHED executed
  - Depends on: E-03, E-10, E-160, E-04, E-08, E-14, E-43, E-09
  - Expected outcome: `aw find plans 19wuv-reh71` shows it under `executed/`.
  - Execution state: pending

- [ ] E-172 CONFIRM 91cud-qox70 REACHED executed
  - Depends on: E-11
  - Expected outcome: `aw find plans 91cud-qox70` shows it under `executed/`.
  - Execution state: pending

- [ ] E-173 CONFIRM 95voy-deb78 REACHED executed
  - Depends on: E-11, E-172
  - Expected outcome: `aw find plans 95voy-deb78` shows it under `executed/`.
  - Execution state: pending

- [ ] E-174 CONFIRM 56gov-sed71 REACHED executed
  - Depends on: E-11, E-173
  - Expected outcome: `aw find plans 56gov-sed71` shows it under `executed/`.
  - Execution state: pending

- [ ] E-175 CONFIRM 58weg-ken38 REACHED executed
  - Depends on: E-11, E-174
  - Expected outcome: `aw find plans 58weg-ken38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-176 CONFIRM 43vap-cog92 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54
  - Expected outcome: `aw find plans 43vap-cog92` shows it under `executed/`.
  - Execution state: pending

- [ ] E-177 CONFIRM 97mac-xac31 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54
  - Expected outcome: `aw find plans 97mac-xac31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-178 CONFIRM 37fac-dib97 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-177
  - Expected outcome: `aw find plans 37fac-dib97` shows it under `executed/`.
  - Execution state: pending

- [ ] E-179 CONFIRM 70pav-qiq66 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-178, E-217, E-218, E-219, E-220, E-221, E-222, E-223, E-224, E-225, E-226, E-227, E-228, E-229, E-230, E-231, E-232, E-233, E-234, E-235, E-236, E-237, E-238, E-239, E-240, E-241, E-242, E-243, E-244, E-245, E-246, E-247, E-248, E-249
  - Expected outcome: `aw find plans 70pav-qiq66` shows it under `executed/`.
  - Execution state: pending

- [ ] E-180 CONFIRM 95jip-sef30 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-179
  - Expected outcome: `aw find plans 95jip-sef30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-181 CONFIRM 95zux-yon85 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-176
  - Expected outcome: `aw find plans 95zux-yon85` shows it under `executed/`.
  - Execution state: pending

- [ ] E-182 CONFIRM 66zar-wuj71 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-176, E-180, E-181, E-250, E-251, E-252, E-253, E-254, E-255, E-256, E-257, E-258, E-259, E-260, E-261, E-262, E-263
  - Expected outcome: `aw find plans 66zar-wuj71` shows it under `executed/`.
  - Execution state: pending

- [ ] E-183 CONFIRM 79xav-cud38 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-05
  - Expected outcome: `aw find plans 79xav-cud38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-184 CONFIRM 15tiy-dab45 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-05, E-183
  - Expected outcome: `aw find plans 15tiy-dab45` shows it under `executed/`.
  - Execution state: pending

- [ ] E-185 CONFIRM 31qif-run48 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 31qif-run48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-186 CONFIRM 49jax-fot10 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 49jax-fot10` shows it under `executed/`.
  - Execution state: pending

- [ ] E-187 CONFIRM 68rib-xan61 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 68rib-xan61` shows it under `executed/`.
  - Execution state: pending

- [ ] E-188 CONFIRM 28wum-fon85 REACHED executed
  - Depends on: E-03, E-04, E-08, E-14, E-09, E-07, E-05
  - Expected outcome: `aw find plans 28wum-fon85` shows it under `executed/`.
  - Execution state: pending

- [ ] E-189 CONFIRM 63wuw-yup46 REACHED executed
  - Depends on: E-03, E-04, E-08, E-14, E-09, E-07, E-05
  - Expected outcome: `aw find plans 63wuw-yup46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-190 CONFIRM 76wad-sax64 REACHED executed
  - Depends on: E-03, E-04, E-08, E-14, E-09, E-07, E-05
  - Expected outcome: `aw find plans 76wad-sax64` shows it under `executed/`.
  - Execution state: pending

- [ ] E-191 CONFIRM 50hof-pes59 REACHED executed
  - Depends on: E-03, E-04, E-08, E-14, E-09, E-07, E-05
  - Expected outcome: `aw find plans 50hof-pes59` shows it under `executed/`.
  - Execution state: pending

- [ ] E-192 CONFIRM 10hud-cic12 REACHED executed
  - Depends on: E-03, E-10, E-12, E-04, E-14, E-44, E-05
  - Expected outcome: `aw find plans 10hud-cic12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-193 CONFIRM 87gaf-tes26 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 87gaf-tes26` shows it under `executed/`.
  - Execution state: pending

- [ ] E-194 CONFIRM 12vuj-vek10 REACHED executed
  - Depends on: E-03, E-10, E-193, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 12vuj-vek10` shows it under `executed/`.
  - Execution state: pending

- [ ] E-195 CONFIRM 23pim-nin82 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-194, E-09
  - Expected outcome: `aw find plans 23pim-nin82` shows it under `executed/`.
  - Execution state: pending

- [ ] E-196 CONFIRM 40caq-taq55 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09, E-195
  - Expected outcome: `aw find plans 40caq-taq55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-197 CONFIRM 36tez-qaz18 REACHED executed
  - Depends on: E-03, E-10, E-196, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 36tez-qaz18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-198 CONFIRM 69jeq-cok91 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09, E-197
  - Expected outcome: `aw find plans 69jeq-cok91` shows it under `executed/`.
  - Execution state: pending

- [ ] E-199 CONFIRM 39daf-nis97 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09, E-198
  - Expected outcome: `aw find plans 39daf-nis97` shows it under `executed/`.
  - Execution state: pending

- [ ] E-200 CONFIRM 58dab-wuc96 REACHED executed
  - Depends on: E-03, E-10, E-199, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 58dab-wuc96` shows it under `executed/`.
  - Execution state: pending

- [ ] E-201 CONFIRM 26gar-guj54 REACHED executed
  - Depends on: E-03, E-10, E-200, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 26gar-guj54` shows it under `executed/`.
  - Execution state: pending

- [ ] E-202 CONFIRM 69xaw-mah59 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-201, E-09
  - Expected outcome: `aw find plans 69xaw-mah59` shows it under `executed/`.
  - Execution state: pending

- [ ] E-203 CONFIRM 13sef-zad18 REACHED executed
  - Depends on: E-03, E-10, E-202, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 13sef-zad18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-204 CONFIRM 88buf-paq34 REACHED executed
  - Depends on: E-03, E-10, E-203, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 88buf-paq34` shows it under `executed/`.
  - Execution state: pending

- [ ] E-205 CONFIRM 49muh-rif51 REACHED executed
  - Depends on: E-03, E-10, E-204, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 49muh-rif51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-206 CONFIRM 64mug-qat22 REACHED executed
  - Depends on: E-03, E-10, E-205, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 64mug-qat22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-207 CONFIRM 64mar-tej41 REACHED executed
  - Depends on: E-03, E-10, E-206, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 64mar-tej41` shows it under `executed/`.
  - Execution state: pending

- [ ] E-208 CONFIRM 66jaj-ney82 REACHED executed
  - Depends on: E-03, E-10, E-207, E-04, E-08, E-14, E-09
  - Expected outcome: `aw find plans 66jaj-ney82` shows it under `executed/`.
  - Execution state: pending

- [ ] E-209 CONFIRM 82cac-rif14 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-208, E-09
  - Expected outcome: `aw find plans 82cac-rif14` shows it under `executed/`.
  - Execution state: pending

- [ ] E-210 CONFIRM 51pen-dov24 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-209, E-09
  - Expected outcome: `aw find plans 51pen-dov24` shows it under `executed/`.
  - Execution state: pending

- [ ] E-211 CONFIRM 55rap-hof49 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-09, E-210
  - Expected outcome: `aw find plans 55rap-hof49` shows it under `executed/`.
  - Execution state: pending

- [ ] E-212 CONFIRM 60cix-dum52 REACHED executed
  - Depends on: E-03, E-10, E-04, E-08, E-14, E-211, E-09
  - Expected outcome: `aw find plans 60cix-dum52` shows it under `executed/`.
  - Execution state: pending

- [ ] E-213 CONFIRM 50qih-mem48 REACHED executed
  - Depends on: E-41, E-42, E-43, E-45, E-46
  - Expected outcome: `aw find plans 50qih-mem48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-214 CONFIRM 63tow-wih36 REACHED executed
  - Depends on: E-41, E-42, E-43, E-45, E-46
  - Expected outcome: `aw find plans 63tow-wih36` shows it under `executed/`.
  - Execution state: pending

- [ ] E-215 CONFIRM 30qon-wov33 REACHED executed
  - Depends on: E-41, E-42, E-43, E-45, E-46
  - Expected outcome: `aw find plans 30qon-wov33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-216 CONFIRM 67mit-fis24 REACHED executed
  - Depends on: E-41, E-42, E-43, E-45, E-46
  - Expected outcome: `aw find plans 67mit-fis24` shows it under `executed/`.
  - Execution state: pending

- [ ] E-217 CONFIRM 29dus-fuz20 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-178
  - Expected outcome: `aw find plans 29dus-fuz20` shows it under `executed/`.
  - Execution state: pending

- [ ] E-218 CONFIRM 85zam-nus69 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-217
  - Expected outcome: `aw find plans 85zam-nus69` shows it under `executed/`.
  - Execution state: pending

- [ ] E-219 CONFIRM 52kox-dux51 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-218
  - Expected outcome: `aw find plans 52kox-dux51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-220 CONFIRM 47dom-nuv20 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-226
  - Expected outcome: `aw find plans 47dom-nuv20` shows it under `executed/`.
  - Execution state: pending

- [ ] E-221 CONFIRM 66fan-tew74 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-227
  - Expected outcome: `aw find plans 66fan-tew74` shows it under `executed/`.
  - Execution state: pending

- [ ] E-222 CONFIRM 86ras-sog38 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-228
  - Expected outcome: `aw find plans 86ras-sog38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-223 CONFIRM 48sig-hib54 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-230
  - Expected outcome: `aw find plans 48sig-hib54` shows it under `executed/`.
  - Execution state: pending

- [ ] E-224 CONFIRM 87dix-vin91 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-232
  - Expected outcome: `aw find plans 87dix-vin91` shows it under `executed/`.
  - Execution state: pending

- [ ] E-225 CONFIRM 53rot-fuh82 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-233
  - Expected outcome: `aw find plans 53rot-fuh82` shows it under `executed/`.
  - Execution state: pending

- [ ] E-226 CONFIRM 82gam-yox19 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-219
  - Expected outcome: `aw find plans 82gam-yox19` shows it under `executed/`.
  - Execution state: pending

- [ ] E-227 CONFIRM 53fon-jax57 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-220
  - Expected outcome: `aw find plans 53fon-jax57` shows it under `executed/`.
  - Execution state: pending

- [ ] E-228 CONFIRM 82nox-huv40 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-221
  - Expected outcome: `aw find plans 82nox-huv40` shows it under `executed/`.
  - Execution state: pending

- [ ] E-229 CONFIRM 83pot-zov48 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-222
  - Expected outcome: `aw find plans 83pot-zov48` shows it under `executed/`.
  - Execution state: pending

- [ ] E-230 CONFIRM 55jif-tuz28 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-229
  - Expected outcome: `aw find plans 55jif-tuz28` shows it under `executed/`.
  - Execution state: pending

- [ ] E-231 CONFIRM 89jor-wif76 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-223
  - Expected outcome: `aw find plans 89jor-wif76` shows it under `executed/`.
  - Execution state: pending

- [ ] E-232 CONFIRM 61muy-buy37 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-231
  - Expected outcome: `aw find plans 61muy-buy37` shows it under `executed/`.
  - Execution state: pending

- [ ] E-233 CONFIRM 27teq-zak29 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-224
  - Expected outcome: `aw find plans 27teq-zak29` shows it under `executed/`.
  - Execution state: pending

- [ ] E-234 CONFIRM 70fod-bef11 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-225
  - Expected outcome: `aw find plans 70fod-bef11` shows it under `executed/`.
  - Execution state: pending

- [ ] E-235 CONFIRM 22new-seq98 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-234
  - Expected outcome: `aw find plans 22new-seq98` shows it under `executed/`.
  - Execution state: pending

- [ ] E-236 CONFIRM 96rag-wec18 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-235
  - Expected outcome: `aw find plans 96rag-wec18` shows it under `executed/`.
  - Execution state: pending

- [ ] E-237 CONFIRM 99yem-pej42 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-236
  - Expected outcome: `aw find plans 99yem-pej42` shows it under `executed/`.
  - Execution state: pending

- [ ] E-238 CONFIRM 80vax-jod12 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-237
  - Expected outcome: `aw find plans 80vax-jod12` shows it under `executed/`.
  - Execution state: pending

- [ ] E-239 CONFIRM 55div-hav77 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-238
  - Expected outcome: `aw find plans 55div-hav77` shows it under `executed/`.
  - Execution state: pending

- [ ] E-240 CONFIRM 48coz-jup57 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-239
  - Expected outcome: `aw find plans 48coz-jup57` shows it under `executed/`.
  - Execution state: pending

- [ ] E-241 CONFIRM 63jiq-tiq16 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-240
  - Expected outcome: `aw find plans 63jiq-tiq16` shows it under `executed/`.
  - Execution state: pending

- [ ] E-242 CONFIRM 44xiw-noh13 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-241
  - Expected outcome: `aw find plans 44xiw-noh13` shows it under `executed/`.
  - Execution state: pending

- [ ] E-243 CONFIRM 30dop-wot90 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-242
  - Expected outcome: `aw find plans 30dop-wot90` shows it under `executed/`.
  - Execution state: pending

- [ ] E-244 CONFIRM 46zek-tiz93 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-243
  - Expected outcome: `aw find plans 46zek-tiz93` shows it under `executed/`.
  - Execution state: pending

- [ ] E-245 CONFIRM 53kub-wov61 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-244
  - Expected outcome: `aw find plans 53kub-wov61` shows it under `executed/`.
  - Execution state: pending

- [ ] E-246 CONFIRM 74hep-xuw70 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-245
  - Expected outcome: `aw find plans 74hep-xuw70` shows it under `executed/`.
  - Execution state: pending

- [ ] E-247 CONFIRM 10hod-wij11 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-246
  - Expected outcome: `aw find plans 10hod-wij11` shows it under `executed/`.
  - Execution state: pending

- [ ] E-248 CONFIRM 15xim-gim51 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-247
  - Expected outcome: `aw find plans 15xim-gim51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-249 CONFIRM 61ruf-bax31 REACHED executed
  - Depends on: E-03, E-51, E-12, E-53, E-48, E-04, E-14, E-44, E-52, E-47, E-05, E-54, E-248
  - Expected outcome: `aw find plans 61ruf-bax31` shows it under `executed/`.
  - Execution state: pending

- [ ] E-250 CONFIRM 80wub-vad39 REACHED executed
  - Depends on: E-180
  - Expected outcome: `aw find plans 80wub-vad39` shows it under `executed/`.
  - Execution state: pending

- [ ] E-251 CONFIRM 64jig-han33 REACHED executed
  - Depends on: E-250
  - Expected outcome: `aw find plans 64jig-han33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-252 CONFIRM 66foj-rad46 REACHED executed
  - Depends on: E-251
  - Expected outcome: `aw find plans 66foj-rad46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-253 CONFIRM 58vom-qon62 REACHED executed
  - Depends on: E-252
  - Expected outcome: `aw find plans 58vom-qon62` shows it under `executed/`.
  - Execution state: pending

- [ ] E-254 CONFIRM 14quz-rur79 REACHED executed
  - Depends on: E-253
  - Expected outcome: `aw find plans 14quz-rur79` shows it under `executed/`.
  - Execution state: pending

- [ ] E-255 CONFIRM 96tex-xic75 REACHED executed
  - Depends on: E-254
  - Expected outcome: `aw find plans 96tex-xic75` shows it under `executed/`.
  - Execution state: pending

- [ ] E-256 CONFIRM 65niq-jux66 REACHED executed
  - Depends on: E-255
  - Expected outcome: `aw find plans 65niq-jux66` shows it under `executed/`.
  - Execution state: pending

- [ ] E-257 CONFIRM 60yuk-pav30 REACHED executed
  - Depends on: E-256
  - Expected outcome: `aw find plans 60yuk-pav30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-258 CONFIRM 27pim-huc30 REACHED executed
  - Depends on: E-257
  - Expected outcome: `aw find plans 27pim-huc30` shows it under `executed/`.
  - Execution state: pending

- [ ] E-259 CONFIRM 37qom-kiy51 REACHED executed
  - Depends on: E-258
  - Expected outcome: `aw find plans 37qom-kiy51` shows it under `executed/`.
  - Execution state: pending

- [ ] E-260 CONFIRM 14kam-dun19 REACHED executed
  - Depends on: E-259
  - Expected outcome: `aw find plans 14kam-dun19` shows it under `executed/`.
  - Execution state: pending

- [ ] E-261 CONFIRM 71raz-yar33 REACHED executed
  - Depends on: E-260
  - Expected outcome: `aw find plans 71raz-yar33` shows it under `executed/`.
  - Execution state: pending

- [ ] E-262 CONFIRM 37juv-miw81 REACHED executed
  - Depends on: E-261
  - Expected outcome: `aw find plans 37juv-miw81` shows it under `executed/`.
  - Execution state: pending

- [ ] E-263 CONFIRM 74qoz-pek37 REACHED executed
  - Depends on: E-262
  - Expected outcome: `aw find plans 74qoz-pek37` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `90gik-kaf87` | `20261102-metastore-01-90gik-kaf87-supersede-spec-98nux-gon70-and-re-home-backlog-32yis-qef80-s-release-g.ipd.md` | Supersede spec 98nux-gon70 and re-home backlog 32yis-qef80's release gate to 45xew-rij49. | none |
| 02 | `96jav-hug94` | `20261102-metastore-02-96jav-hug94-build-the-artifact-meta-core-registry-event-schema-append-ke.ipd.md` | Build the artifact_meta core: registry, event schema, append key, SQLite cache, legacy loader. | none |
| 03 | `90pak-fox29` | `20261102-metastore-03-90pak-fox29-serve-aw-show-history-aw-show-format-json-and-aw-index-rebui.ipd.md` | Serve aw show --history, aw show --format json and aw index rebuild through artifact_meta. | `executed:96jav-hug94` |
| 04 | `71xug-hej68` | `20261102-metastore-04-71xug-hej68-build-the-migration-chain-and-the-m0001-dry-run-with-census.ipd.md` | Build the migration chain and the m0001 dry run with census, renames, citations and round trip. | `executed:96jav-hug94`, `executed:15cos-dig12`, `executed:85quk-mut12`, `executed:52job-sag15`, `executed:98kij-fax22`, `executed:18min-pog89`, `executed:19bix-maw70` |
| 05 | `69wib-tex39` | `20261102-metastore-05-69wib-tex39-build-the-short-description-journal-and-the-tool-less-saniti.ipd.md` | Build the short-description journal and the tool-less sanitized generation prompt. | `executed:71xug-hej68`, `executed:43wif-xem91` |
| 06 | `24nef-poc55` | `20261102-metastore-06-24nef-poc55-move-the-status-set-setter-engine-onto-artifact-meta.ipd.md` | Move the status_set setter engine onto artifact_meta. | `executed:96jav-hug94`, `executed:90gik-kaf87` |
| 07 | `22mik-mep48` | `20261102-metastore-07-22mik-mep48-move-the-remaining-metadata-writers-onto-artifact-meta.ipd.md` | Move the remaining metadata writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:85dax-zoz82`, `executed:81qoy-moz48`, `executed:57yip-viq16`, `executed:84jom-mef45` |
| 08 | `33reh-nuq85` | `20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md` | Move selectors, check_engine, attention and ipd_lint reads onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:73pow-yes18`, `executed:44ham-gex85`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:68vug-guv22`, `executed:77zot-vet48` |
| 09 | `30foh-yen29` | `20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md` | Move runner, gate, hook and module reads onto artifact_meta and read_at. | `executed:83cuk-dib25`, `executed:49mop-nok44`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:65day-wot35`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:32tof-cad26` |
| 10 | `36koq-piq50` | `20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md` | Move test data to one shared record builder over artifact_meta. | `executed:20bit-taj59`, `executed:80xet-xak94`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:89vid-yez61`, `executed:96jav-hug94`, `executed:84zas-hez80`, `executed:22mik-mep48`, `executed:71jup-kup65`, `executed:87jur-xix51`, `executed:11xep-nat18`, `executed:42wej-qug30`, `executed:96joc-von20`, `executed:90mud-par96`, `executed:34sam-fop96`, `executed:39kof-bes18`, `executed:12tow-bit68`, `executed:70cat-sug55`, `executed:94vow-geb22`, `executed:86tev-gas31`, `executed:93puv-cid96`, `executed:12qud-jez31`, `executed:41fot-saw33`, `executed:97gap-vin66`, `executed:39bab-vod14`, `executed:69miw-pas13`, `executed:94nez-saz23`, `executed:27zad-pax81`, `executed:50fif-xay89`, `executed:29hen-cew77`, `executed:17vaw-bep60`, `executed:42sam-nux14`, `executed:30rud-peh73`, `executed:49pip-dud35`, `executed:61nak-duh31`, `executed:84jiv-yus94`, `executed:14xir-hiy66`, `executed:49rok-mit51`, `executed:44kev-meg37`, `executed:26vak-tev16`, `executed:58hix-jeb46`, `executed:83kac-kuf55`, `executed:57cok-moh41`, `executed:23qob-saf81`, `executed:31qow-dan34`, `executed:76biw-yuz29`, `executed:26heg-neq47`, `executed:61nug-woc10`, `executed:22tuy-bor54`, `executed:82rep-tez77`, `executed:71pug-bit14`, `executed:60yan-mik96`, `executed:65zas-wum87`, `executed:89vug-yos98`, `executed:42fun-zan21`, `executed:93rer-tuc90`, `executed:34wiy-pef74` |
| 11 | `99vep-riv91` | `20261102-metastore-11-99vep-riv91-delete-index-and-status-code-and-every-legacy-parser-outside.ipd.md` | Delete INDEX and STATUS code and every legacy parser outside artifact_meta. | `executed:97mog-quh82`, `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:67mit-fis24`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:82joc-sax58`, `executed:33reh-nuq85`, `executed:30qon-wov33`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:64bot-hey12`, `executed:19bip-xat53`, `executed:63tow-wih36`, `executed:30foh-yen29`, `executed:50qih-mem48` |
| 12 | `85jeh-ziv46` | `20261102-metastore-12-85jeh-ziv46-rewrite-documents-managed-block-templates-and-quickstarts-fo.ipd.md` | Rewrite documents, managed block, templates and quickstarts for the log format. | `executed:99vep-riv91`, `executed:91cud-qox70`, `executed:95voy-deb78`, `executed:56gov-sed71`, `executed:58weg-ken38` |
| 13 | `45mih-hop53` | `20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md` | Perform the attended metadata cutover commit. | `executed:90pak-fox29`, `executed:67mit-fis24`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:30qon-wov33`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:63tow-wih36`, `executed:73qis-dig68`, `executed:50qih-mem48`, `executed:69wib-tex39`, `executed:79heh-fav36`, `executed:43vap-cog92`, `executed:97mac-xac31`, `executed:37fac-dib97`, `executed:70pav-qiq66`, `executed:95jip-sef30`, `executed:95zux-yon85`, `executed:66zar-wuj71` |
| 14 | `80xut-tec30` | `20261107-metastore-14-80xut-tec30-make-aw-migrate-metadata-migrate-any-repository-from-any-pri.ipd.md` | Make `aw migrate metadata` migrate any repository from any prior format (spec C12, 5.2a, AC-42), and make the phase-A cache read every shape. Runs AFTER 04 and BEFORE 08, 09, 10, 11 and 13, by dependency edge (the number is only the next free Order; added 2026-11-07). | `executed:71xug-hej68`, `executed:67vug-yag62`, `executed:26jom-vux12`, `executed:39juq-niq31`, `executed:54fem-qug23` |
| 15 | `15cos-dig12` | `20261107-metastore-15-15cos-dig12-build-the-migration-chain-metadata-schema-stamp-m0001-prefli.ipd.md` | Build the migration chain, metadata_schema stamp, m0001 preflight, migration journal and sidecar import. | `executed:96jav-hug94`, `executed:26rom-xas30` |
| 16 | `85quk-mut12` | `20261107-metastore-16-85quk-mut12-add-the-aw-migrate-command-group-bare-aw-migrate-and-the-ins.ipd.md` | Add the aw migrate command group, bare aw migrate, and the install pending-migration prompt. | `executed:96jav-hug94`, `executed:15cos-dig12` |
| 17 | `52job-sag15` | `20261107-metastore-17-52job-sag15-build-the-m0001-legacy-name-rename-map-and-citation-rewrite.ipd.md` | Build the m0001 legacy-name rename map and citation rewrite. | `executed:96jav-hug94`, `executed:15cos-dig12` |
| 18 | `98kij-fax22` | `20261107-metastore-18-98kij-fax22-build-the-m0001-log-builder-and-convert-plans-backlog-items.ipd.md` | Build the m0001 log builder and convert plans, backlog items, releases, specs and staged prompts. | `executed:96jav-hug94`, `executed:15cos-dig12`, `executed:52job-sag15` |
| 19 | `18min-pog89` | `20261107-metastore-19-18min-pog89-build-the-m0001-review-events-and-convert-research-records-w.ipd.md` | Build the m0001 review events and convert research records, walkthroughs, the roadmap and review files. | `executed:96jav-hug94`, `executed:15cos-dig12`, `executed:52job-sag15`, `executed:98kij-fax22` |
| 20 | `43wif-xem91` | `20261107-metastore-20-43wif-xem91-build-the-m0001-description-journal-tool-less-model-call-and.ipd.md` | Build the m0001 description journal, tool-less model call and description validation. | `executed:71xug-hej68`, `executed:67qer-dak83` |
| 21 | `91hud-fer47` | `20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md` | Add the phase-B legacy writer and move the runner writer helpers onto it. | `executed:96jav-hug94`, `executed:24nef-poc55` |
| 22 | `83nun-kon24` | `20261107-metastore-22-83nun-kon24-move-the-specs-backlog-and-releases-create-note-and-setter-w.ipd.md` | Move the specs, backlog and releases create, note and setter writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:11cex-suw20`, `executed:78tuf-gow22`, `executed:33jud-pub66` |
| 23 | `43viq-tor41` | `20261107-metastore-23-43viq-tor41-move-the-prompts-scaffold-research-adopt-and-set-records-cre.ipd.md` | Move the prompts, scaffold, research, adopt and set_records create, note and setter writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:66mej-hay91`, `executed:52zis-zud33`, `executed:13dec-mav54` |
| 24 | `85dax-zoz82` | `20261107-metastore-24-85dax-zoz82-write-short-description-at-creation-and-add-the-aw-describe.ipd.md` | Write short_description at creation and add the aw describe setter. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:43mik-bep28`, `executed:47vex-vut46`, `executed:74nuq-siq95`, `executed:20jez-pep11` |
| 25 | `81qoy-moz48` | `20261107-metastore-25-81qoy-moz48-move-the-rename-regroup-and-archive-field-writers-onto-artif.ipd.md` | Move the rename, regroup and archive field writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:15rok-rug17`, `executed:30xob-jaj38`, `executed:53hos-rir27` |
| 26 | `57yip-viq16` | `20261107-metastore-26-57yip-viq16-move-the-attestation-finalize-scope-and-retirement-writers-o.ipd.md` | Move the attestation, finalize scope and retirement writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:81qat-qiv71`, `executed:89nej-rud58`, `executed:66das-ser29` |
| 27 | `73pow-yes18` | `20261107-metastore-27-73pow-yes18-move-selectors-aw-find-aw-ipd-board-and-status-set-reads-ont.ipd.md` | Move selectors, aw find, aw ipd board and status_set reads onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:83buh-hej55` |
| 28 | `44ham-gex85` | `20261107-metastore-28-44ham-gex85-move-the-attention-and-ipd-lint-reads-onto-artifact-meta.ipd.md` | Move the attention and ipd_lint reads onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:73pow-yes18`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:68vug-guv22`, `executed:29yeh-naf93` |
| 29 | `53jar-sak21` | `20261107-metastore-29-53jar-sak21-move-the-check-engine-identity-set-date-and-from-spec-reader.ipd.md` | Move the check_engine identity, Set, date and From-Spec readers onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 30 | `43fen-fuf97` | `20261107-metastore-30-43fen-fuf97-move-the-check-engine-plan-rule-and-review-readers-onto-arti.ipd.md` | Move the check_engine plan-rule and review readers onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 31 | `17gud-saw96` | `20261107-metastore-31-17gud-saw96-move-the-check-engine-release-gate-and-from-backlog-readers.ipd.md` | Move the check_engine release-gate and From-Backlog readers onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 32 | `68vug-guv22` | `20261107-metastore-32-68vug-guv22-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md` | Move the check_engine graduation and handoff readers onto artifact_meta and unify the record skip list. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:46bim-yof35`, `executed:14vav-xod50` |
| 33 | `24rin-mum75` | `20261107-metastore-33-24rin-mum75-move-the-check-engine-hook-and-setter-git-content-readers-on.ipd.md` | Move the check_engine, hook and setter git-content readers onto read_at. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:43joc-dup13`, `executed:52vuj-duy94` |
| 34 | `32tof-cad26` | `20261107-metastore-34-32tof-cad26-pin-the-runner-reads-and-move-the-runner-selection-and-git-c.ipd.md` | Pin the runner reads and move the runner selection and execution reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:78woz-rog60`, `executed:66nem-yer61` |
| 35 | `65day-wot35` | `20261107-metastore-35-65day-wot35-move-the-plans-research-and-prompts-module-reads-onto-artifa.ipd.md` | Move the plans, research and prompts module reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:77rat-mas57`, `executed:46vuy-hot73` |
| 36 | `83cuk-dib25` | `20261107-metastore-36-83cuk-dib25-move-the-review-orchestration-production-check-and-work-modu.ipd.md` | Move the review, orchestration, production-check and work module reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:68xam-maf19`, `executed:42xob-nuz23`, `executed:37bac-vix63` |
| 37 | `60yas-fez88` | `20261107-metastore-37-60yas-fez88-add-the-shared-test-record-builder-and-convert-the-tracked-r.ipd.md` | Add the shared test record builder and convert the tracked record fixtures. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51`, `executed:11xep-nat18`, `executed:90mud-par96`, `executed:65zas-wum87`, `executed:89vug-yos98`, `executed:34wiy-pef74` |
| 38 | `84zas-hez80` | `20261107-metastore-38-84zas-hez80-move-backlog-release-gate-check-engine-production-and-setter.ipd.md` | Move backlog, release-gate, check-engine, production and setter test data onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:34sam-fop96`, `executed:39kof-bes18`, `executed:12tow-bit68`, `executed:70cat-sug55`, `executed:94vow-geb22`, `executed:86tev-gas31`, `executed:93puv-cid96` |
| 39 | `80xet-xak94` | `20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md` | Move spec, plan, lifecycle, orchestration and runner test data onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:12qud-jez31`, `executed:41fot-saw33`, `executed:97gap-vin66`, `executed:39bab-vod14`, `executed:69miw-pas13`, `executed:94nez-saz23`, `executed:27zad-pax81`, `executed:50fif-xay89`, `executed:29hen-cew77`, `executed:17vaw-bep60` |
| 40 | `89vid-yez61` | `20261107-metastore-40-89vid-yez61-move-runner-family-reader-record-surface-review-and-unmatche.ipd.md` | Move runner-family, reader, record-surface, review and unmatched test data onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:42sam-nux14`, `executed:30rud-peh73`, `executed:49pip-dud35`, `executed:61nak-duh31`, `executed:84jiv-yus94`, `executed:14xir-hiy66`, `executed:49rok-mit51`, `executed:44kev-meg37`, `executed:26vak-tev16`, `executed:58hix-jeb46`, `executed:83kac-kuf55` |
| 41 | `64bot-hey12` | `20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md` | Make the typed aw index spellings aliases and stop INDEX regeneration and the stale-index rules. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:33wof-bop69`, `executed:69qes-suh15`, `executed:71xug-hej68`, `executed:72jan-waw55`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:41zox-yub52`, `executed:85bek-qan38`, `executed:86boh-nek94`, `executed:59qot-zuh18`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33`, `executed:40bic-mav34` |
| 42 | `19bip-xat53` | `20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md` | Delete the INDEX writers, the STATUS code and the audit index cache. | `executed:90pak-fox29`, `executed:60ver-fer14`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:31yit-vuz29`, `executed:71xug-hej68`, `executed:59rik-mod47`, `executed:29vik-tan23`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:79juq-xes15`, `executed:64bot-hey12`, `executed:62yig-vex62`, `executed:30foh-yen29`, `executed:50zav-nuz48` |
| 43 | `65fan-nod14` | `20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md` | Fold the value writers into artifact_meta, delete the writer adapters and record text readers, and move the borrowed grammars. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:69xaw-mah59`, `executed:87gaf-tes26`, `executed:40caq-taq55`, `executed:64mug-qat22`, `executed:39daf-nis97`, `executed:64mar-tej41`, `executed:58dab-wuc96`, `executed:88buf-paq34`, `executed:13sef-zad18`, `executed:49muh-rif51`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:12vuj-vek10`, `executed:82cac-rif14`, `executed:66jaj-ney82`, `executed:55rap-hof49`, `executed:26gar-guj54`, `executed:30foh-yen29`, `executed:23pim-nin82`, `executed:51pen-dov24`, `executed:69jeq-cok91`, `executed:60cix-dum52`, `executed:36tez-qaz18` |
| 44 | `69dud-voh88` | `20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md` | Add the format-aware field assertion helper and move the first setter-byte test assertions onto it. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69wib-tex39`, `executed:79xav-cud38`, `executed:15tiy-dab45` |
| 45 | `82joc-sax58` | `20261108-metastore-45-82joc-sax58-delete-the-check-engine-runner-setter-and-release-metadata-p.ipd.md` | Delete the check_engine, runner, setter and release metadata parsers and regular expressions. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:19fab-but11`, `executed:86tev-pen26`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:13bek-qod24`, `executed:65fan-nod14`, `executed:26rex-woz99`, `executed:46fob-kek31`, `executed:30foh-yen29` |
| 46 | `97mog-quh82` | `20261108-metastore-46-97mog-quh82-delete-the-remaining-plans-family-ipd-family-and-module-meta.ipd.md` | Delete the remaining plans-family, ipd-family and module metadata regular expressions. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:37zin-yiv18`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:19wuv-reh71`, `executed:13cuh-mam42`, `executed:25xad-vij97`, `executed:30foh-yen29`, `executed:44nov-mod74`, `executed:52xoq-bah65` |
| 47 | `73qis-dig68` | `20261108-metastore-47-73qis-dig68-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md` | Move the remaining setter-byte test assertions onto the format-aware field assertion helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39`, `executed:31qif-run48`, `executed:49jax-fot10`, `executed:68rib-xan61` |
| 48 | `82qaw-hav68` | `20261108-metastore-48-82qaw-hav68-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md` | Build the dormant log-format gates, readers, event overrides, commands and option aliases for the cutover. | `executed:90pak-fox29`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:22mik-mep48`, `executed:69wib-tex39`, `executed:28wum-fon85`, `executed:63wuw-yup46`, `executed:76wad-sax64`, `executed:50hof-pes59` |
| 49 | `71jup-kup65` | `20261108-metastore-49-71jup-kup65-build-and-prove-the-test-fixture-codemod.ipd.md` | Build and prove the test-fixture codemod. | `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:42wej-qug30`, `executed:96joc-von20`, `executed:93rer-tuc90` |
| 50 | `20bit-taj59` | `20261108-metastore-50-20bit-taj59-move-setter-runner-lane-and-first-half-unmatched-test-data-o.ipd.md` | Move setter, runner-lane and first-half unmatched test data onto the record builder with the fixture codemod. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:57cok-moh41`, `executed:23qob-saf81`, `executed:31qow-dan34`, `executed:76biw-yuz29`, `executed:26heg-neq47`, `executed:61nug-woc10`, `executed:22tuy-bor54` |
| 59 | `12roc-cim55` | `20261108-metastore-59-12roc-cim55-move-setter-byte-assertions-of-batches-s05-to-s07-onto-the-f.ipd.md` | Move setter-byte assertions of batches S05 to S07 onto the format-aware field helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 60 | `24soc-jax42` | `20261108-metastore-60-24soc-jax42-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md` | Move setter-byte assertions of batches S08 to S10 onto the format-aware field helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39`, `executed:10hud-cic12` |
| 61 | `86dif-kix67` | `20261108-metastore-61-86dif-kix67-move-setter-byte-assertions-of-batches-s15-to-s17-onto-the-f.ipd.md` | Move setter-byte assertions of batches S15 to S17 onto the format-aware field helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 62 | `79heh-fav36` | `20261108-metastore-62-79heh-fav36-move-the-test-status-set-setter-byte-assertions-of-batches-s.ipd.md` | Move the test_status_set setter-byte assertions of batches S18 to S20 onto the format-aware field helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 100 | `19bix-maw70` | `20261109-metastore-100-19bix-maw70-build-the-m0001-terminal-commit-marker-index-cleanup-step-an.ipd.md` | Build the m0001 terminal-commit marker, INDEX cleanup step and hook marker acceptance. | `executed:96jav-hug94`, `executed:15cos-dig12`, `executed:85quk-mut12`, `executed:52job-sag15`, `executed:98kij-fax22`, `executed:18min-pog89` |
| 101 | `26rom-xas30` | `20261109-metastore-101-26rom-xas30-build-the-migration-chain-the-metadata-schema-stamp-and-the.ipd.md` | Build the migration chain, the metadata_schema stamp and the read-path schema check. | `executed:96jav-hug94` |
| 102 | `67vug-yag62` | `20261109-metastore-102-67vug-yag62-build-the-five-shape-migration-fixture-corpus-from-a-structu.ipd.md` | Build the five-shape migration fixture corpus from a structural survey. | `executed:71xug-hej68` |
| 103 | `26jom-vux12` | `20261109-metastore-103-26jom-vux12-make-the-artifact-meta-cache-scan-every-record-tree-and-give.ipd.md` | Make the artifact_meta cache scan every record tree and give id-less records a stable identity. | `executed:71xug-hej68`, `executed:67vug-yag62` |
| 104 | `39juq-niq31` | `20261109-metastore-104-39juq-niq31-make-m0001-discover-its-inputs-and-convert-id-less-records.ipd.md` | Make m0001 discover its inputs and convert id-less records. | `executed:71xug-hej68`, `executed:67vug-yag62`, `executed:26jom-vux12` |
| 105 | `54fem-qug23` | `20261109-metastore-105-54fem-qug23-chain-the-layout-migration-as-stage-one-of-aw-migrate-metada.ipd.md` | Chain the layout migration as stage one of aw migrate metadata and handle no-sidecar and companion backends. | `executed:71xug-hej68`, `executed:67vug-yag62`, `executed:39juq-niq31` |
| 106 | `67qer-dak83` | `20261109-metastore-106-67qer-dak83-build-the-m0001-short-description-validation.ipd.md` | Build the m0001 short-description validation. | `executed:71xug-hej68` |
| 120 | `11cex-suw20` | `20261109-metastore-120-11cex-suw20-move-the-specs-create-note-and-migrate-writers-onto-artifact.ipd.md` | Move the specs create, note and migrate writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 121 | `78tuf-gow22` | `20261109-metastore-121-78tuf-gow22-move-the-backlog-create-and-note-writers-onto-artifact-meta.ipd.md` | Move the backlog create and note writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 122 | `66mej-hay91` | `20261109-metastore-122-66mej-hay91-move-the-research-create-and-setter-writers-onto-artifact-me.ipd.md` | Move the research create and setter writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24` |
| 123 | `52zis-zud33` | `20261109-metastore-123-52zis-zud33-move-the-plan-scaffold-plan-sync-and-prompt-create-writers-o.ipd.md` | Move the plan scaffold, plan sync and prompt create writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24` |
| 124 | `43mik-bep28` | `20261109-metastore-124-43mik-bep28-write-short-description-at-creation-for-backlog-specs-and-re.ipd.md` | Write short_description at creation for backlog, specs and releases. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41` |
| 125 | `47vex-vut46` | `20261109-metastore-125-47vex-vut46-write-short-description-at-creation-for-research-and-adopt.ipd.md` | Write short_description at creation for research and adopt. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:43mik-bep28` |
| 126 | `74nuq-siq95` | `20261109-metastore-126-74nuq-siq95-add-summary-to-aw-ipd-scaffold-and-aw-prompts-new.ipd.md` | Add --summary to aw ipd scaffold and aw prompts new. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:43mik-bep28` |
| 127 | `15rok-rug17` | `20261109-metastore-127-15rok-rug17-move-the-artifact-rename-field-writers-onto-artifact-meta.ipd.md` | Move the artifact_rename field writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 128 | `30xob-jaj38` | `20261109-metastore-128-30xob-jaj38-move-the-plans-refs-regroup-field-writers-onto-artifact-meta.ipd.md` | Move the plans_refs regroup field writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:15rok-rug17` |
| 129 | `53hos-rir27` | `20261109-metastore-129-53hos-rir27-move-the-research-refs-move-and-set-assign-field-writers-ont.ipd.md` | Move the research_refs move and set-assign field writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:30xob-jaj38` |
| 130 | `81qat-qiv71` | `20261109-metastore-130-81qat-qiv71-move-the-readiness-re-check-and-coverage-writers-onto-artifa.ipd.md` | Move the readiness re-check and coverage writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 131 | `89nej-rud58` | `20261109-metastore-131-89nej-rud58-apply-the-repository-root-path-rule-to-the-finalize-scope-pa.ipd.md` | Apply the repository-root path rule to the finalize scope paths and amend spec 45xew-rij49. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 132 | `66das-ser29` | `20261109-metastore-132-66das-ser29-write-the-finalize-scope-fields-in-the-executed-append.ipd.md` | Write the finalize scope fields in the executed append. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:89nej-rud58` |
| 133 | `84jom-mef45` | `20261109-metastore-133-84jom-mef45-prove-the-phase-b-writers-keep-different-record-merges-confl.ipd.md` | Prove the phase-B writers keep different-record merges conflict-free. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:85dax-zoz82`, `executed:81qoy-moz48`, `executed:57yip-viq16` |
| 134 | `33jud-pub66` | `20261109-metastore-134-33jud-pub66-move-the-releases-create-and-line-setter-writers-onto-artifa.ipd.md` | Move the releases create and line-setter writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47` |
| 135 | `13dec-mav54` | `20261109-metastore-135-13dec-mav54-move-the-adopt-and-set-records-create-and-setter-writers-ont.ipd.md` | Move the adopt and set_records create and setter writers onto artifact_meta. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:78tuf-gow22` |
| 136 | `20jez-pep11` | `20261109-metastore-136-20jez-pep11-add-the-aw-describe-short-description-setter.ipd.md` | Add the aw describe short-description setter. | `executed:96jav-hug94`, `executed:24nef-poc55`, `executed:91hud-fer47`, `executed:83nun-kon24`, `executed:43viq-tor41`, `executed:43mik-bep28`, `executed:74nuq-siq95` |
| 140 | `77zot-vet48` | `20261109-metastore-140-77zot-vet48-add-aw-check-meta-and-aw-meta-repair-over-artifact-meta.ipd.md` | Add aw check meta and aw meta repair over artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:73pow-yes18`, `executed:44ham-gex85`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:68vug-guv22` |
| 141 | `49mop-nok44` | `20261109-metastore-141-49mop-nok44-add-the-staged-meta-log-append-hook-over-artifact-meta.ipd.md` | Add the staged meta log append hook over artifact_meta. | `executed:83cuk-dib25`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:65day-wot35`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:32tof-cad26` |
| 142 | `83buh-hej55` | `20261109-metastore-142-83buh-hej55-pin-and-move-the-selectors-and-aw-find-reads-onto-artifact-m.ipd.md` | Pin and move the selectors and aw find reads onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 143 | `46bim-yof35` | `20261109-metastore-143-46bim-yof35-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md` | Move the check_engine graduation and handoff readers onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96` |
| 144 | `14vav-xod50` | `20261109-metastore-144-14vav-xod50-add-the-one-record-skip-list-in-layout-and-use-it-in-check-e.ipd.md` | Add the one record skip list in layout and use it in check_engine, selectors and artifact_refs. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:46bim-yof35` |
| 145 | `43joc-dup13` | `20261109-metastore-145-43joc-dup13-save-the-read-at-split-baseline-and-move-the-check-engine-an.ipd.md` | Save the read_at split baseline and move the check_engine and hook git readers onto read_at. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 146 | `52vuj-duy94` | `20261109-metastore-146-52vuj-duy94-move-the-setter-staleness-lifecycle-and-runner-merge-path-gi.ipd.md` | Move the setter, staleness, lifecycle and runner merge-path git readers onto read_at. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:43joc-dup13` |
| 147 | `78woz-rog60` | `20261109-metastore-147-78woz-rog60-pin-the-runner-reads-and-move-the-runner-selection-reads-ont.ipd.md` | Pin the runner reads and move the runner selection reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 148 | `77rat-mas57` | `20261109-metastore-148-77rat-mas57-move-the-plans-module-reads-onto-artifact-meta.ipd.md` | Move the plans module reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 149 | `68xam-maf19` | `20261109-metastore-149-68xam-maf19-move-the-review-findings-audit-and-reviews-module-reads-onto.ipd.md` | Move the review findings, audit and reviews module reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 150 | `42xob-nuz23` | `20261109-metastore-150-42xob-nuz23-move-the-review-sequence-tier-rereview-and-orchestrator-read.ipd.md` | Move the review sequence, tier, rereview and orchestrator readiness reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:68xam-maf19` |
| 151 | `29yeh-naf93` | `20261109-metastore-151-29yeh-naf93-pin-and-move-the-ipd-lint-metadata-reads-onto-artifact-meta.ipd.md` | Pin and move the ipd_lint metadata reads onto artifact_meta. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:73pow-yes18`, `executed:53jar-sak21`, `executed:43fen-fuf97`, `executed:17gud-saw96`, `executed:68vug-guv22` |
| 152 | `66nem-yer61` | `20261109-metastore-152-66nem-yer61-move-the-runner-execution-reads-onto-artifact-meta-and-add-t.ipd.md` | Move the runner execution reads onto artifact_meta and add the own-log finalize scope. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:78woz-rog60` |
| 153 | `46vuy-hot73` | `20261109-metastore-153-46vuy-hot73-move-the-research-and-prompts-module-reads-onto-artifact-met.ipd.md` | Move the research and prompts module reads onto artifact_meta and make the research body test banner-blind. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:77rat-mas57` |
| 154 | `37bac-vix63` | `20261109-metastore-154-37bac-vix63-move-the-production-checks-work-cmd-and-artifact-adopt-reads.ipd.md` | Move the production_checks, work_cmd and artifact_adopt reads onto artifact_meta. | `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:24rin-mum75`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:42xob-nuz23` |
| 170 | `87jur-xix51` | `20261109-metastore-170-87jur-xix51-capture-the-test-baselines-and-build-the-shared-test-record.ipd.md` | Capture the test baselines and build the shared test record builder. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 171 | `11xep-nat18` | `20261109-metastore-171-11xep-nat18-test-the-shared-test-record-builder.ipd.md` | Test the shared test record builder. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51` |
| 172 | `42wej-qug30` | `20261109-metastore-172-42wej-qug30-build-the-fixture-codemod-detector-rewriter-and-equivalence.ipd.md` | Build the fixture codemod detector, rewriter and equivalence proof. | `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 173 | `96joc-von20` | `20261109-metastore-173-96joc-von20-test-the-fixture-codemod-rewrite-invalid-input-dry-run-idemp.ipd.md` | Test the fixture codemod rewrite, invalid-input, dry-run, idempotence and equivalence cases. | `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:42wej-qug30` |
| 174 | `90mud-par96` | `20261109-metastore-174-90mud-par96-move-the-attnview-spec-fixture-consumers-onto-the-record-bui.ipd.md` | Move the attnview spec fixture consumers onto the record builder. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51` |
| 175 | `34sam-fop96` | `20261109-metastore-175-34sam-fop96-move-backlog-release-gate-and-check-test-data-chunk-1-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 1 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 176 | `39kof-bes18` | `20261109-metastore-176-39kof-bes18-move-backlog-release-gate-and-check-test-data-chunk-2-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 2 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 177 | `12tow-bit68` | `20261109-metastore-177-12tow-bit68-move-backlog-release-gate-and-check-test-data-chunk-3-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 3 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 178 | `70cat-sug55` | `20261109-metastore-178-70cat-sug55-move-backlog-release-gate-and-check-test-data-chunk-4-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 4 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 179 | `94vow-geb22` | `20261109-metastore-179-94vow-geb22-move-backlog-release-gate-and-check-test-data-chunk-5-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 5 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 180 | `86tev-gas31` | `20261109-metastore-180-86tev-gas31-move-backlog-release-gate-and-check-test-data-chunk-6-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 6 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 181 | `93puv-cid96` | `20261109-metastore-181-93puv-cid96-move-backlog-release-gate-and-check-test-data-chunk-7-of-7-o.ipd.md` | Move backlog, release-gate and check test data chunk 7 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 182 | `12qud-jez31` | `20261109-metastore-182-12qud-jez31-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-1.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 1 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 183 | `41fot-saw33` | `20261109-metastore-183-41fot-saw33-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-2.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 2 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 184 | `97gap-vin66` | `20261109-metastore-184-97gap-vin66-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-3.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 3 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 185 | `39bab-vod14` | `20261109-metastore-185-39bab-vod14-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-4.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 4 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 186 | `69miw-pas13` | `20261109-metastore-186-69miw-pas13-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-5.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 5 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 187 | `94nez-saz23` | `20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 6 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 188 | `27zad-pax81` | `20261109-metastore-188-27zad-pax81-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-7.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 7 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 189 | `50fif-xay89` | `20261109-metastore-189-50fif-xay89-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-8.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 8 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 190 | `29hen-cew77` | `20261109-metastore-190-29hen-cew77-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-9.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 9 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 191 | `17vaw-bep60` | `20261109-metastore-191-17vaw-bep60-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-1.ipd.md` | Move spec, plan, lifecycle and orchestration test data chunk 10 of 10 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 192 | `42sam-nux14` | `20261109-metastore-192-42sam-nux14-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 1 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 193 | `30rud-peh73` | `20261109-metastore-193-30rud-peh73-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 2 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 194 | `49pip-dud35` | `20261109-metastore-194-49pip-dud35-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 3 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 195 | `61nak-duh31` | `20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 4 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 196 | `84jiv-yus94` | `20261109-metastore-196-84jiv-yus94-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 5 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 197 | `14xir-hiy66` | `20261109-metastore-197-14xir-hiy66-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 6 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 198 | `49rok-mit51` | `20261109-metastore-198-49rok-mit51-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 7 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 199 | `44kev-meg37` | `20261109-metastore-199-44kev-meg37-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 8 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 200 | `26vak-tev16` | `20261109-metastore-200-26vak-tev16-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 9 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 201 | `58hix-jeb46` | `20261109-metastore-201-58hix-jeb46-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 10 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 202 | `83kac-kuf55` | `20261109-metastore-202-83kac-kuf55-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` | Move runner-family, reader, record and review test data chunk 11 of 11 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 203 | `57cok-moh41` | `20261109-metastore-203-57cok-moh41-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 1 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 204 | `23qob-saf81` | `20261109-metastore-204-23qob-saf81-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 2 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 205 | `31qow-dan34` | `20261109-metastore-205-31qow-dan34-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 3 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 206 | `76biw-yuz29` | `20261109-metastore-206-76biw-yuz29-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 4 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 207 | `26heg-neq47` | `20261109-metastore-207-26heg-neq47-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 5 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 208 | `61nug-woc10` | `20261109-metastore-208-61nug-woc10-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 6 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 209 | `22tuy-bor54` | `20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` | Move setter, runner-lane and first-half unmatched test data chunk 7 of 7 onto the record builder. | `executed:71jup-kup65`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48` |
| 210 | `82rep-tez77` | `20261109-metastore-210-82rep-tez77-move-second-half-unmatched-test-data-chunk-1-of-3-onto-the-r.ipd.md` | Move second-half unmatched test data chunk 1 of 3 onto the record builder. | `executed:20bit-taj59`, `executed:80xet-xak94`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:89vid-yez61`, `executed:96jav-hug94`, `executed:84zas-hez80`, `executed:22mik-mep48`, `executed:71jup-kup65` |
| 211 | `71pug-bit14` | `20261109-metastore-211-71pug-bit14-move-second-half-unmatched-test-data-chunk-2-of-3-onto-the-r.ipd.md` | Move second-half unmatched test data chunk 2 of 3 onto the record builder. | `executed:20bit-taj59`, `executed:80xet-xak94`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:89vid-yez61`, `executed:96jav-hug94`, `executed:84zas-hez80`, `executed:22mik-mep48`, `executed:71jup-kup65` |
| 212 | `60yan-mik96` | `20261109-metastore-212-60yan-mik96-move-second-half-unmatched-test-data-chunk-3-of-3-onto-the-r.ipd.md` | Move second-half unmatched test data chunk 3 of 3 onto the record builder. | `executed:20bit-taj59`, `executed:80xet-xak94`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:89vid-yez61`, `executed:96jav-hug94`, `executed:84zas-hez80`, `executed:22mik-mep48`, `executed:71jup-kup65` |
| 213 | `65zas-wum87` | `20261109-metastore-213-65zas-wum87-retire-five-converted-attnview-spec-fixtures.ipd.md` | Retire five converted attnview spec fixtures. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51`, `executed:90mud-par96` |
| 214 | `89vug-yos98` | `20261109-metastore-214-89vug-yos98-retire-four-converted-attnview-spec-fixtures-and-update-the.ipd.md` | Retire four converted attnview spec fixtures and update the attnview fixture README. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51`, `executed:90mud-par96`, `executed:65zas-wum87` |
| 215 | `42fun-zan21` | `20261109-metastore-215-42fun-zan21-delete-orphaned-record-building-helpers-in-test-modules-outs.ipd.md` | Delete orphaned record-building helpers in test modules outside every batch. | `executed:20bit-taj59`, `executed:80xet-xak94`, `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:89vid-yez61`, `executed:96jav-hug94`, `executed:84zas-hez80`, `executed:22mik-mep48`, `executed:71jup-kup65`, `executed:87jur-xix51` |
| 216 | `93rer-tuc90` | `20261109-metastore-216-93rer-tuc90-test-that-the-fixture-codemod-refuses-each-static-reason-cod.ipd.md` | Test that the fixture codemod refuses each static reason code. | `executed:60yas-fez88`, `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:96joc-von20` |
| 217 | `34wiy-pef74` | `20261109-metastore-217-34wiy-pef74-generate-the-conforming-orchestrator-fixture-from-the-shared.ipd.md` | Generate the conforming orchestrator fixture from the shared record builder. | `executed:80xut-tec30`, `executed:96jav-hug94`, `executed:22mik-mep48`, `executed:87jur-xix51` |
| 220 | `37koj-qic33` | `20261109-metastore-220-37koj-qic33-make-the-typed-aw-index-spellings-aliases-of-aw-index-rebuil.ipd.md` | Make the typed aw index spellings aliases of aw index rebuild. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29` |
| 221 | `85bek-qan38` | `20261109-metastore-221-85bek-qan38-stop-the-finalize-transaction-regenerating-the-plans-index.ipd.md` | Stop the finalize transaction regenerating the plans INDEX. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 222 | `59qot-zuh18` | `20261109-metastore-222-59qot-zuh18-stop-status-set-and-the-generic-rename-and-group-regeneratin.ipd.md` | Stop status set and the generic rename and group regenerating INDEX files. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 223 | `69qes-suh15` | `20261109-metastore-223-69qes-suh15-stop-research-commands-plan-renames-and-adopt-regenerating-i.ipd.md` | Stop research commands, plan renames and adopt regenerating INDEX files. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:85bek-qan38`, `executed:59qot-zuh18`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 224 | `40bic-mav34` | `20261109-metastore-224-40bic-mav34-delete-the-stale-index-rules-from-the-registry-and-the-check.ipd.md` | Delete the stale-index emitters of the plans and prompts check_drift. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 225 | `72jan-waw55` | `20261109-metastore-225-72jan-waw55-delete-the-stale-index-remediation-from-doctor.ipd.md` | Delete the stale-index remediation from doctor. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:33wof-bop69`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 226 | `86boh-nek94` | `20261109-metastore-226-86boh-nek94-update-the-index-statements-in-the-user-documents-and-the-ch.ipd.md` | Update the INDEX statements in the user documents and the changelog. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 227 | `41zox-yub52` | `20261109-metastore-227-41zox-yub52-update-the-index-paragraphs-in-the-plans-and-research-readme.ipd.md` | Update the INDEX paragraphs in the plans and research READMEs and template. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:33wof-bop69`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33` |
| 228 | `38rej-ven98` | `20261109-metastore-228-38rej-ven98-record-the-baseline-for-the-index-alias-and-stale-index-fami.ipd.md` | Record the baseline for the INDEX alias and stale-index family. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 229 | `33wof-bop69` | `20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` | Delete the research stale-index emitter and the two stale-index registry entries. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:38rej-ven98`, `executed:30foh-yen29`, `executed:37koj-qic33`, `executed:40bic-mav34` |
| 230 | `95man-vuv22` | `20261109-metastore-230-95man-vuv22-record-the-baseline-for-the-index-writer-deletion-family.ipd.md` | Record the baseline for the INDEX writer deletion family. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 231 | `29vik-tan23` | `20261109-metastore-231-29vik-tan23-retarget-the-index-agent-record-tests-off-the-index-write-pa.ipd.md` | Retarget the index agent-record tests off the INDEX write path. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 232 | `31yit-vuz29` | `20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md` | Retarget five research and registry tests off the INDEX builders. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 233 | `50zav-nuz48` | `20261109-metastore-233-50zav-nuz48-delete-the-plans-index-writers-and-the-plans-archive-refresh.ipd.md` | Delete the plans INDEX writers and the plans archive refresh. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:31yit-vuz29`, `executed:71xug-hej68`, `executed:29vik-tan23`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 234 | `62yig-vex62` | `20261109-metastore-234-62yig-vex62-delete-the-research-index-writers-and-the-research-archive-r.ipd.md` | Delete the research INDEX writers and the research archive refresh. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:31yit-vuz29`, `executed:71xug-hej68`, `executed:29vik-tan23`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29`, `executed:50zav-nuz48` |
| 235 | `59rik-mod47` | `20261109-metastore-235-59rik-mod47-delete-the-prompts-index-writers.ipd.md` | Delete the prompts INDEX writers. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:31yit-vuz29`, `executed:71xug-hej68`, `executed:29vik-tan23`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 236 | `60ver-fer14` | `20261109-metastore-236-60ver-fer14-delete-the-unreachable-status-renderer.ipd.md` | Delete the unreachable STATUS renderer. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 237 | `79juq-xes15` | `20261109-metastore-237-79juq-xes15-delete-the-artifact-audit-in-process-index-cache.ipd.md` | Delete the artifact audit in-process index cache. | `executed:90pak-fox29`, `executed:95man-vuv22`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:64bot-hey12`, `executed:30foh-yen29` |
| 238 | `84qom-woy65` | `20261109-metastore-238-84qom-woy65-record-the-baseline-for-the-remaining-metadata-regex-deletio.ipd.md` | Record the baseline for the remaining metadata regex deletions. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 239 | `19fab-but11` | `20261109-metastore-239-19fab-but11-delete-the-check-engine-blob-and-status-parsers-and-retarget.ipd.md` | Delete the check_engine blob and status parsers and retarget their callers. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 240 | `13bek-qod24` | `20261109-metastore-240-13bek-qod24-delete-the-named-check-engine-metadata-regex-patterns.ipd.md` | Delete the named check_engine metadata regex patterns. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:19fab-but11`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 241 | `86tev-pen26` | `20261109-metastore-241-86tev-pen26-delete-the-inline-check-engine-metadata-regex-literals.ipd.md` | Delete the inline check_engine metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:13bek-qod24`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 242 | `26rex-woz99` | `20261109-metastore-242-26rex-woz99-delete-the-runner-shared-metadata-parsers-and-regex-literals.ipd.md` | Delete the runner_shared metadata parsers and regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:19fab-but11`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 243 | `46fob-kek31` | `20261109-metastore-243-46fob-kek31-delete-the-status-set-and-releases-metadata-regex-literals.ipd.md` | Delete the status_set and releases metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:19fab-but11`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 244 | `44nov-mod74` | `20261109-metastore-244-44nov-mod74-delete-the-plans-index-plans-refs-and-plans-archive-metadata.ipd.md` | Delete the plans_index plans_refs and plans_archive metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 245 | `25xad-vij97` | `20261109-metastore-245-25xad-vij97-delete-the-artifact-family-metadata-regex-literals.ipd.md` | Delete the artifact family metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29`, `executed:44nov-mod74` |
| 246 | `13cuh-mam42` | `20261109-metastore-246-13cuh-mam42-delete-the-ipd-module-metadata-regex-literals.ipd.md` | Delete the ipd module metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 247 | `37zin-yiv18` | `20261109-metastore-247-37zin-yiv18-delete-the-readiness-and-coverage-metadata-regex-literals.ipd.md` | Delete the readiness and coverage metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:13cuh-mam42`, `executed:30foh-yen29` |
| 248 | `52xoq-bah65` | `20261109-metastore-248-52xoq-bah65-delete-the-attention-review-and-research-metadata-regex-lite.ipd.md` | Delete the attention review and research metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 249 | `19wuv-reh71` | `20261109-metastore-249-19wuv-reh71-delete-the-remaining-module-metadata-regex-literals.ipd.md` | Delete the remaining module metadata regex literals. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:84qom-woy65`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:65fan-nod14`, `executed:30foh-yen29` |
| 250 | `91cud-qox70` | `20261109-metastore-250-91cud-qox70-inventory-the-docs-surface-and-start-the-cutover-docs-patch.ipd.md` | Inventory the docs surface and start the cutover docs patch with the managed block. | `executed:99vep-riv91` |
| 251 | `95voy-deb78` | `20261109-metastore-251-95voy-deb78-add-review-workflow-recorder-command-and-template-rewrites-t.ipd.md` | Add review workflow, recorder command and template rewrites to the cutover docs patch. | `executed:99vep-riv91`, `executed:91cud-qox70` |
| 252 | `56gov-sed71` | `20261109-metastore-252-56gov-sed71-add-readme-docs-and-reference-document-rewrites-to-the-cutov.ipd.md` | Add README, docs and reference document rewrites to the cutover docs patch. | `executed:99vep-riv91`, `executed:95voy-deb78` |
| 253 | `58weg-ken38` | `20261109-metastore-253-58weg-ken38-add-kind-rename-and-quickstart-rewrites-to-the-cutover-docs.ipd.md` | Add Kind rename and quickstart rewrites to the cutover docs patch. | `executed:99vep-riv91`, `executed:56gov-sed71` |
| 254 | `43vap-cog92` | `20261109-metastore-254-43vap-cog92-record-the-description-model-and-run-the-attended-pre-cutove.ipd.md` | Record the description model and run the attended pre-cutover migration dry run. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36` |
| 255 | `97mac-xac31` | `20261109-metastore-255-97mac-xac31-start-the-cutover-code-patch-with-the-log-format-loader-and.ipd.md` | Start the cutover code patch with the log-format loader and writer switch. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36` |
| 256 | `37fac-dib97` | `20261109-metastore-256-37fac-dib97-add-the-log-only-writers-and-ledger-retirement-to-the-cutove.ipd.md` | Add the log-only writers and ledger retirement to the cutover code patch. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36`, `executed:97mac-xac31` |
| 257 | `70pav-qiq66` | `20261109-metastore-257-70pav-qiq66-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md` | Add the log-format test builder switch to the cutover code patch. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36`, `executed:37fac-dib97`, `executed:29dus-fuz20`, `executed:85zam-nus69`, `executed:52kox-dux51`, `executed:82gam-yox19`, `executed:47dom-nuv20`, `executed:53fon-jax57`, `executed:66fan-tew74`, `executed:82nox-huv40`, `executed:86ras-sog38`, `executed:83pot-zov48`, `executed:55jif-tuz28`, `executed:48sig-hib54`, `executed:89jor-wif76`, `executed:61muy-buy37`, `executed:87dix-vin91`, `executed:27teq-zak29`, `executed:53rot-fuh82`, `executed:47zan-peh36`, `executed:92ged-kut40`, `executed:74pec-xej28`, `executed:70fod-bef11`, `executed:22new-seq98`, `executed:96rag-wec18`, `executed:99yem-pej42`, `executed:80vax-jod12`, `executed:55div-hav77`, `executed:48coz-jup57`, `executed:63jiq-tiq16`, `executed:44xiw-noh13`, `executed:30dop-wot90`, `executed:46zek-tiz93`, `executed:53kub-wov61`, `executed:74hep-xuw70`, `executed:10hod-wij11`, `executed:15xim-gim51`, `executed:61ruf-bax31` |
| 258 | `95jip-sef30` | `20261109-metastore-258-95jip-sef30-add-the-kind-option-renames-and-text-test-updates-to-the-cut.ipd.md` | Add the Kind option renames and text-test updates to the cutover code patch. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36`, `executed:70pav-qiq66` |
| 259 | `95zux-yon85` | `20261109-metastore-259-95zux-yon85-write-the-post-cutover-acceptance-demonstration-script.ipd.md` | Write the post-cutover acceptance demonstration script. | `executed:90pak-fox29`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:24soc-jax42`, `executed:73qis-dig68`, `executed:69wib-tex39`, `executed:79heh-fav36`, `executed:43vap-cog92` |
| 260 | `66zar-wuj71` | `20261109-metastore-260-66zar-wuj71-rehearse-the-full-metadata-cutover-on-a-clone-with-the-prepa.ipd.md` | Rehearse the full metadata cutover on a clone with the prepared patches. | `executed:80wub-vad39`, `executed:95jip-sef30`, `executed:90pak-fox29`, `executed:95zux-yon85`, `executed:14quz-rur79`, `executed:12puh-nes79`, `executed:12roc-cim55`, `executed:85jeh-ziv46`, `executed:86dif-kix67`, `executed:82qaw-hav68`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:58vom-qon62`, `executed:71jev-pop83`, `executed:69dud-voh88`, `executed:66foj-rad46`, `executed:24soc-jax42`, `executed:43vap-cog92`, `executed:73qis-dig68`, `executed:64jig-han33`, `executed:69wib-tex39`, `executed:79heh-fav36` |
| 261 | `79xav-cud38` | `20261109-metastore-261-79xav-cud38-add-the-format-aware-field-assertion-helper-and-move-batch-s.ipd.md` | Add the format-aware field assertion helper and move batch S04 onto it. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69wib-tex39` |
| 262 | `15tiy-dab45` | `20261109-metastore-262-15tiy-dab45-move-setter-byte-assertions-of-batch-s01-onto-the-format-awa.ipd.md` | Move setter-byte assertions of batch S01 onto the format-aware helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69wib-tex39`, `executed:79xav-cud38` |
| 263 | `31qif-run48` | `20261109-metastore-263-31qif-run48-move-setter-byte-assertions-of-batch-s11-except-question-vis.ipd.md` | Move setter-byte assertions of batch S11 except question visibility onto the helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 264 | `49jax-fot10` | `20261109-metastore-264-49jax-fot10-move-setter-byte-assertions-of-batch-s12-first-eight-modules.ipd.md` | Move setter-byte assertions of batch S12 first eight modules onto the helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 265 | `68rib-xan61` | `20261109-metastore-265-68rib-xan61-move-setter-byte-assertions-of-batch-s13-and-the-s11-and-s12.ipd.md` | Move setter-byte assertions of batch S13 and the S11 and S12 remainders onto the helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 266 | `28wum-fon85` | `20261109-metastore-266-28wum-fon85-build-the-dormant-post-cutover-gates-for-log-format-records.ipd.md` | Build the dormant post-cutover gates for log-format records. | `executed:90pak-fox29`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:22mik-mep48`, `executed:69wib-tex39` |
| 267 | `63wuw-yup46` | `20261109-metastore-267-63wuw-yup46-build-the-dormant-post-cutover-readers-and-event-overrides.ipd.md` | Build the dormant post-cutover readers and event overrides. | `executed:90pak-fox29`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:22mik-mep48`, `executed:69wib-tex39` |
| 268 | `76wad-sax64` | `20261109-metastore-268-76wad-sax64-build-the-dormant-reviews-record-and-walkthrough-new-command.ipd.md` | Build the dormant reviews record and walkthrough new commands. | `executed:90pak-fox29`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:22mik-mep48`, `executed:69wib-tex39` |
| 269 | `50hof-pes59` | `20261109-metastore-269-50hof-pes59-write-dormant-rename-events-for-log-format-rename-group-and.ipd.md` | Write dormant rename events for log-format rename, group and archive. | `executed:90pak-fox29`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:22mik-mep48`, `executed:69wib-tex39` |
| 270 | `10hud-cic12` | `20261109-metastore-270-10hud-cic12-move-setter-byte-assertions-of-batch-s08-onto-the-format-awa.ipd.md` | Move setter-byte assertions of batch S08 onto the format-aware helper. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:85jeh-ziv46`, `executed:71xug-hej68`, `executed:80xut-tec30`, `executed:69dud-voh88`, `executed:69wib-tex39` |
| 280 | `87gaf-tes26` | `20261109-metastore-280-87gaf-tes26-baseline-the-65fan-nod14-family-and-copy-the-releases-value-write.ipd.md` | Baseline the 65fan-nod14 family and copy the releases value writers into artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 281 | `12vuj-vek10` | `20261109-metastore-281-12vuj-vek10-copy-the-backlog-and-research-value-writers-and-retarget-the.ipd.md` | Copy the backlog and research value writers and retarget their production callers. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:87gaf-tes26`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 282 | `23pim-nin82` | `20261109-metastore-282-23pim-nin82-retarget-the-value-writer-tests-part-1-to-artifact-meta.ipd.md` | Retarget the value writer tests part 1 to artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:12vuj-vek10`, `executed:30foh-yen29` |
| 283 | `40caq-taq55` | `20261109-metastore-283-40caq-taq55-retarget-the-value-writer-tests-part-2-to-artifact-meta.ipd.md` | Retarget the value writer tests part 2 to artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:23pim-nin82` |
| 284 | `36tez-qaz18` | `20261109-metastore-284-36tez-qaz18-delete-the-original-value-writers-and-update-their-comment-s.ipd.md` | Delete the original value writers and update their comment sites. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:40caq-taq55`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 285 | `69jeq-cok91` | `20261109-metastore-285-69jeq-cok91-delete-the-plans-refs-and-artifact-rename-metadata-adapters.ipd.md` | Delete the plans_refs and artifact_rename metadata adapters. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:36tez-qaz18` |
| 286 | `39daf-nis97` | `20261109-metastore-286-39daf-nis97-delete-the-prompts-and-runner-shared-metadata-adapters.ipd.md` | Delete the prompts and runner_shared metadata adapters. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:69jeq-cok91` |
| 287 | `58dab-wuc96` | `20261109-metastore-287-58dab-wuc96-move-parse-metadata-block-and-parse-metadata-comment-into-ar.ipd.md` | Move parse_metadata_block and _parse_metadata_comment into artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:39daf-nis97`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 288 | `26gar-guj54` | `20261109-metastore-288-26gar-guj54-move-parse-frontmatter-into-artifact-meta-and-retarget-its-p.ipd.md` | Move parse_frontmatter into artifact_meta and retarget its production readers. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:58dab-wuc96`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 289 | `69xaw-mah59` | `20261109-metastore-289-69xaw-mah59-retarget-the-tests-that-still-call-parse-frontmatter.ipd.md` | Retarget the tests that still call parse_frontmatter. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:26gar-guj54`, `executed:30foh-yen29` |
| 290 | `13sef-zad18` | `20261109-metastore-290-13sef-zad18-delete-parse-frontmatter-and-move-the-history-grammar-into-a.ipd.md` | Delete parse_frontmatter and move the history grammar into artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:69xaw-mah59`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 291 | `88buf-paq34` | `20261109-metastore-291-88buf-paq34-move-the-plan-readiness-backlog-and-setter-history-readers-o.ipd.md` | Move the plan readiness backlog and setter history readers onto artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:13sef-zad18`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 292 | `49muh-rif51` | `20261109-metastore-292-49muh-rif51-move-the-attention-history-readers-and-spec-status-re-and-de.ipd.md` | Move the attention history readers and SPEC_STATUS_RE and delete the borrowed grammars. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:88buf-paq34`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 293 | `64mug-qat22` | `20261109-metastore-293-64mug-qat22-move-metadata-region-into-artifact-meta-and-retarget-the-gat.ipd.md` | Move metadata_region into artifact_meta and retarget the gate and readiness callers. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:49muh-rif51`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 294 | `64mar-tej41` | `20261109-metastore-294-64mar-tej41-delete-the-selectors-record-text-readers-and-rebind-the-runn.ipd.md` | Delete the selectors record text readers and rebind the runner re-exports. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:64mug-qat22`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 295 | `66jaj-ney82` | `20261109-metastore-295-66jaj-ney82-delete-the-prompts-text-readers-and-attention-frontmatter-bl.ipd.md` | Delete the prompts text readers and attention frontmatter block reader. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:64mar-tej41`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29` |
| 296 | `82cac-rif14` | `20261109-metastore-296-82cac-rif14-delete-the-plans-record-text-readers-and-verify-the-subset-1.ipd.md` | Delete the plans record text readers and verify the subset-1 deletions. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:66jaj-ney82`, `executed:30foh-yen29` |
| 297 | `51pen-dov24` | `20261109-metastore-297-51pen-dov24-delete-the-specs-record-text-readers.ipd.md` | Delete the specs record text readers. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:82cac-rif14`, `executed:30foh-yen29` |
| 298 | `55rap-hof49` | `20261109-metastore-298-55rap-hof49-move-the-backlog-parse-item-metadata-callers-onto-artifact-m.ipd.md` | Move the backlog parse_item metadata callers onto artifact_meta. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:30foh-yen29`, `executed:51pen-dov24` |
| 299 | `60cix-dum52` | `20261109-metastore-299-60cix-dum52-remove-the-metadata-part-of-backlog-parse-item-and-verify-th.ipd.md` | Remove the metadata part of backlog parse_item and verify the subset-2 deletions. | `executed:90pak-fox29`, `executed:36koq-piq50`, `executed:71xug-hej68`, `executed:33reh-nuq85`, `executed:80xut-tec30`, `executed:55rap-hof49`, `executed:30foh-yen29` |
| 301 | `50qih-mem48` | `20261124-metastore-301-50qih-mem48-migrate-surviving-workflow-history-section-readers-onto-arti.ipd.md` | Migrate surviving Workflow history section readers onto artifact_meta (35zaz-haz77, 74joy-med21) ahead of 99vep-riv91. | `executed:97mog-quh82`, `executed:82joc-sax58`, `executed:65fan-nod14`, `executed:64bot-hey12`, `executed:19bip-xat53` |
| 302 | `63tow-wih36` | `20261124-metastore-302-63tow-wih36-move-surviving-aw-prompt-and-managed-prompt-comment-helpers.ipd.md` | Move surviving aw-prompt and managed-prompt comment helpers into artifact_meta (41vad-vec58) ahead of 99vep-riv91. | `executed:97mog-quh82`, `executed:82joc-sax58`, `executed:65fan-nod14`, `executed:64bot-hey12`, `executed:19bip-xat53` |
| 303 | `30qon-wov33` | `20261124-metastore-303-30qon-wov33-replace-surviving-specs-and-backlog-front-matter-regexes-via.ipd.md` | Replace surviving specs and backlog front-matter regexes via artifact_meta bullet helper (34win-nuj75, 63yod-six85) ahead of 99vep-riv91. | `executed:97mog-quh82`, `executed:82joc-sax58`, `executed:65fan-nod14`, `executed:64bot-hey12`, `executed:19bip-xat53` |
| 304 | `67mit-fis24` | `20261124-metastore-304-67mit-fis24-replace-scope-paths-bullet-writer-and-widened-front-matter-r.ipd.md` | Replace Scope-Paths bullet writer and widened front-matter readers via artifact_meta (20bak-ket80, 67xud-hiq39) ahead of 99vep-riv91. | `executed:97mog-quh82`, `executed:82joc-sax58`, `executed:65fan-nod14`, `executed:64bot-hey12`, `executed:19bip-xat53` |
| 305 | `29dus-fuz20` | `20261125-metastore-305-29dus-fuz20-make-ipd-lint-and-ipd-scaffold-log-aware-in-the-cutover-code.ipd.md` | Make ipd lint and ipd scaffold log-aware in the cutover code patch (20tij-xaq19). | `executed:97mac-xac31`, `executed:37fac-dib97` |
| 306 | `85zam-nus69` | `20261125-metastore-306-85zam-nus69-switch-the-shared-test-record-builder-and-codemod-to-the-log.ipd.md` | Switch the shared test record builder and codemod to the log format in the cutover code patch. | `executed:29dus-fuz20` |
| 307 | `52kox-dux51` | `20261125-metastore-307-52kox-dux51-retire-or-repoint-the-legacy-loader-and-writer-unit-tests-in.ipd.md` | Retire or repoint the legacy loader and writer unit tests in the cutover code patch. | `executed:85zam-nus69` |
| 308 | `47dom-nuv20` | `20261125-metastore-308-47dom-nuv20-convert-test-batch-a-artifact-meta-through-backlog-in-the-cu.ipd.md` | Convert test batch A (artifact_meta through backlog) in the cutover code patch. | `executed:47zan-peh36` |
| 309 | `66fan-tew74` | `20261125-metastore-309-66fan-tew74-convert-test-batch-b-backlog-handoff-close-through-ipd-depen.ipd.md` | Convert test batch B (backlog_handoff_close through ipd_dependency_statement_gate) in the cutover code patch. | `executed:74pec-xej28` |
| 310 | `86ras-sog38` | `20261125-metastore-310-86ras-sog38-convert-test-batch-c-ipd-lifecycle-cli-through-prompts-set-s.ipd.md` | Convert test batch C (ipd_lifecycle_cli through prompts_set_surface) in the cutover code patch. | `executed:66fan-tew74` |
| 311 | `48sig-hib54` | `20261125-metastore-311-48sig-hib54-convert-test-batch-d-prose-dash-advisory-through-readers-run.ipd.md` | Convert test batch D (prose_dash_advisory through readers_runner) in the cutover code patch. | `executed:86ras-sog38` |
| 312 | `87dix-vin91` | `20261125-metastore-312-87dix-vin91-convert-test-batch-e-readers-selectors-find-through-spec-id6.ipd.md` | Convert test batch E (readers_selectors_find through spec_id6_filenames) in the cutover code patch. | `executed:48sig-hib54` |
| 313 | `53rot-fuh82` | `20261125-metastore-313-53rot-fuh82-convert-test-batch-f-spec-review-gate-kind-through-writers-s.ipd.md` | Convert test batch F (spec_review_gate_kind through writers_scope_fields) in the cutover code patch. | `executed:87dix-vin91` |
| 314 | `82gam-yox19` | `20261125-metastore-314-82gam-yox19-make-backlog-validation-and-readers-log-aware-in-the-cutover.ipd.md` | Make backlog validation and readers log-aware in the cutover code patch (47dom-nuv20 OQ-01). | `executed:52kox-dux51` |
| 315 | `53fon-jax57` | `20261125-metastore-315-53fon-jax57-make-specs-releases-spec-link-search-and-dep-gate-log-aware.ipd.md` | Make specs, releases, spec-link, search, and dep-gate log-aware in the cutover code patch (66fan-tew74 OQ-01). | `executed:82gam-yox19` |
| 316 | `82nox-huv40` | `20261126-metastore-316-82nox-huv40-make-ipd-lifecycle-partition-plans-untooled-range-hooks-and.ipd.md` | Make ipd_lifecycle, partition, plans, untooled-range, hooks, and meta_repair log-aware in the cutover code patch (86ras-sog38 OQ-01). | `executed:53fon-jax57` |
| 317 | `83pot-zov48` | `20261126-metastore-317-83pot-zov48-make-review-mirrors-prompt-metadata-and-check-engine-priorit.ipd.md` | Make review mirrors, prompt metadata, and check_engine priority log-aware in the cutover code patch (48sig-hib54 OQ-01 part 1). | `executed:82nox-huv40` |
| 318 | `55jif-tuz28` | `20261126-metastore-318-55jif-tuz28-make-coverage-record-readiness-runner-and-review-sequence-ev.ipd.md` | Make coverage_record, readiness, runner, and review-sequence evaluators log-aware in the cutover code patch (48sig-hib54 OQ-01 part 2). | `executed:83pot-zov48` |
| 319 | `89jor-wif76` | `20261126-metastore-319-89jor-wif76-make-selectors-status-matching-typed-subject-ownership-and-a.ipd.md` | Make selectors status matching, typed-subject ownership, and artifact_rename to-id6 log-aware in the cutover code patch (87dix-vin91 OQ-01 part 1). | `executed:55jif-tuz28` |
| 320 | `61muy-buy37` | `20261126-metastore-320-61muy-buy37-make-research-cmd-create-research-refs-renames-and-research.ipd.md` | Make research_cmd create, research_refs renames, and research_archive moves log-aware in the cutover code patch (87dix-vin91 OQ-01 part 2). | `executed:89jor-wif76` |
| 321 | `27teq-zak29` | `20261126-metastore-321-27teq-zak29-make-plan-readiness-status-set-artifact-refs-and-artifact-ad.ipd.md` | Make plan_readiness, status_set, artifact_refs, and artifact_adopt log-aware in the cutover code patch (53rot-fuh82 OQ-01). | `executed:61muy-buy37` |
| 322 | `47zan-peh36` | `20261127-metastore-322-47zan-peh36-populate-cli-creator-log-fields-and-align-aw-find-bare-repo.ipd.md` | Populate CLI creator log fields (37veg-zoj89) and align bare-repo context in aw find (85yat-puk16), status_set, and check_engine (94cay-zoq41) in the cutover code patch. | `executed:27teq-zak29` |
| 323 | `92ged-kut40` | `20261127-metastore-323-92ged-kut40-fix-post-cutover-status-set-selectors-and-runner-commit-log.ipd.md` | Fix post-cutover status_set clear/field-only writes (48giq-nab31, 25kaj-yos87), selectors bare-repo fallback (70jaq-dev23), and runner commit meta logs (76mas-fup34) in the cutover code patch. | `executed:47dom-nuv20` |
| 324 | `74pec-xej28` | `20261127-metastore-324-74pec-xej28-fix-post-cutover-check-engine-log-readers-and-dependency-hoo.ipd.md` | Fix post-cutover check_engine identity/date/ipd-lint deps readers (75zew-zex31, 32tin-qin54, 13caz-dor69) and dep-gate hook corrupt-log fail-closed refusal (64cum-kef90) in the cutover code patch. | `executed:92ged-kut40` |
| 325 | `70fod-bef11` | `20261128-metastore-325-70fod-bef11-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md` | Fix cutover code patch defects in artifact_meta (22puz-gub26), runner_shared (15yix-rat90), doctor (55vob-tos68), and placement_switch (39nig-buv76). | `executed:53rot-fuh82` |
| 326 | `22new-seq98` | `20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md` | Convert missed core batch G1 (ipd lint, followability, and dependency check; 49yar-win94) in the cutover code patch. | `executed:70fod-bef11` |
| 327 | `96rag-wec18` | `20261128-metastore-327-96rag-wec18-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md` | Convert missed core batch G2 and 2 slow fixtures (49yar-win94) to reach zero bare core failures in the cutover code patch. | `executed:22new-seq98` |
| 328 | `99yem-pej42` | `20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md` | Triage unmarked make test-all failures by failure class (49yar-win94), record durable research report, and author follow-on batches ahead of 70pav-qiq66. | `executed:96rag-wec18` |
| 329 | `80vax-jod12` | `20261128-metastore-329-80vax-jod12-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md` | Fix verified unmarked-tier log-format defects in status_set/artifact_meta (63did-nij88), runner_shared (58dex-gem28, 57nor-yoh78), and check_engine (61gof-wow91, 49fun-kap86) in the cutover code patch (research 23paf-ner63). | `executed:99yem-pej42` |
| 330 | `55div-hav77` | `20261128-metastore-330-55div-hav77-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md` | Fix cutover CLI check JSON PosixPath crash (98vub-ris91), engine inbox README sync (59pey-fax52), and IPD templates parity (51zuh-qip85) across the cutover patches (research 23paf-ner63). | `executed:80vax-jod12` |
| 331 | `48coz-jup57` | `20261128-metastore-331-48coz-jup57-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md` | Convert unmarked test batch U01 (16 modules, 134 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:55div-hav77` |
| 332 | `63jiq-tiq16` | `20261128-metastore-332-63jiq-tiq16-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md` | Convert unmarked test batch U02 (20 modules, 136 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:48coz-jup57` |
| 333 | `44xiw-noh13` | `20261128-metastore-333-44xiw-noh13-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md` | Convert unmarked test batch U03 (25 modules, 110 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:63jiq-tiq16` |
| 334 | `30dop-wot90` | `20261128-metastore-334-30dop-wot90-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md` | Convert unmarked test batch U04 (23 modules, 145 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:44xiw-noh13` |
| 335 | `46zek-tiz93` | `20261128-metastore-335-46zek-tiz93-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md` | Convert unmarked test batch U05 (25 modules, 146 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:30dop-wot90` |
| 336 | `53kub-wov61` | `20261128-metastore-336-53kub-wov61-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md` | Convert unmarked test batch U06 (19 modules, 140 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:46zek-tiz93` |
| 337 | `74hep-xuw70` | `20261128-metastore-337-74hep-xuw70-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md` | Convert unmarked test batch U07 (25 modules, 127 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:53kub-wov61` |
| 338 | `10hod-wij11` | `20261128-metastore-338-10hod-wij11-convert-unmarked-test-batch-u08-25-modules-receipt-lane-reco.ipd.md` | Convert unmarked test batch U08 (25 modules, 154 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:74hep-xuw70` |
| 339 | `15xim-gim51` | `20261128-metastore-339-15xim-gim51-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md` | Convert unmarked test batch U09 (22 modules, 141 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:10hod-wij11` |
| 340 | `61ruf-bax31` | `20261128-metastore-340-61ruf-bax31-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md` | Convert unmarked test batch U10 (25 modules, 109 class-(b) nodes; 49yar-win94, research 23paf-ner63) in the cutover code patch. | `executed:15xim-gim51` |
| 341 | `80wub-vad39` | `20261130-metastore-341-80wub-vad39-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md` | Allow explicitly included .aw/records/ paths (excluding meta/) in m0001 preflight, --include-paths, and spec 45xew-rij49 5.2 (26nav-kun35). | `executed:95jip-sef30` |
| 342 | `64jig-han33` | `20261130-metastore-342-64jig-han33-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md` | Preserve existing inline Short-Description in m0001_convert and m0001_describe, and allow --describe-limit 0 for cached-only reuse (89nog-bis84). | `executed:80wub-vad39` |
| 343 | `66foj-rad46` | `20261130-metastore-343-66foj-rad46-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md` | Resolve all 21 post-migration aw check meta findings in m0001_convert, artifact_meta, meta_cli, cutover code patch, and 4 source records (56wix-zuh24). | `executed:64jig-han33` |
| 344 | `58vom-qon62` | `20261130-metastore-344-58vom-qon62-clear-post-migration-ac-1-ac-1b-and-ac-9-failures-across-cut.ipd.md` | Resolve post-migration AC-1, AC-1b, and AC-9 failures in cutover code/docs patches, 3 main strings, and metastore-acceptance-demo.sh (24mus-yud73). | `executed:66foj-rad46` |
| 345 | `14quz-rur79` | `20261130-metastore-345-14quz-rur79-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md` | Honor m0001 terminal_commit_marker in ipd-status-untooled-gate, preserve file modes in m0001, and format/lint cutover code patch under ruff 0.4.4 (27det-rop15). | `executed:58vom-qon62` |
| 346 | `96tex-xic75` | `20261201-metastore-346-96tex-xic75-refresh-m0001-terminal-commit-marker-on-non-record-hook-retr.ipd.md` | Refresh m0001 terminal_commit_marker tree_id on commit_isolated retry when mutating hooks rewrite only non-record files (38tiy-nos22). | `executed:14quz-rur79` |
| 347 | `65niq-jux66` | `20261201-metastore-347-65niq-jux66-convert-test-show-history-renamed-citations-to-log-format-in.ipd.md` | Convert tests/test_show_history_renamed_citations.py to log format in metastore-code.cutover.patch under ruff 0.4.4 (78pad-pig30). | `executed:96tex-xic75` |
| 348 | `60yuk-pav30` | `20261201-metastore-348-60yuk-pav30-replace-retired-index-md-allowlist-fixture-in-test-agents-bl.ipd.md` | Replace retired INDEX.md allowlist fixture with CONTRIBUTING.md in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch (25xug-mek66). | `executed:65niq-jux66` |
| 349 | `27pim-huc30` | `20261202-metastore-349-27pim-huc30-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md` | Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting (85bab-hij21). | `executed:60yuk-pav30` |
| 350 | `37qom-kiy51` | `20261202-metastore-350-37qom-kiy51-preserve-legacy-status-bullet-remainder-as-status-note-body.ipd.md` | Preserve trailing text after the status token in legacy Status bullets as a Status-Note body section in m0001_convert and verify it in m0001_verify (16tig-qep76). | `executed:27pim-huc30` |
| 351 | `14kam-dun19` | `20261202-metastore-351-14kam-dun19-propagate-metadataschemaerror-from-check-release-gates-per-a.ipd.md` | Re-raise MetadataSchemaError before except Exception in agent_workflows/check_engine.py::check_release_gates per spec 45xew-rij49 AC-11 (31hak-woc41). | `executed:37qom-kiy51` |
| 352 | `71raz-yar33` | `20261202-metastore-352-71raz-yar33-resolve-5-dangling-test-citations-in-4-approved-specs-and-fi.ipd.md` | Resolve 5 dangling test-file citations in specs 52put-kuc22, 43hub-hab25, 94van-duw76, and 96neb-muh63 and strip only Workflow history in check_spec_test_citations_for_text (69bux-cem96). | `executed:14kam-dun19` |
| 353 | `37juv-miw81` | `20261202-metastore-353-37juv-miw81-convert-5-post-migration-live-corpus-tests-in-cutover-code-p.ipd.md` | Convert 5 live-corpus tests in metastore-code.cutover.patch to read schema-2 metadata logs under ruff 0.4.4 (44guz-joq97). | `executed:71raz-yar33` |
| 354 | `74qoz-pek37` | `20261202-metastore-354-74qoz-pek37-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md` | Adapt tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration in metastore-code.cutover.patch for schema-2 REPO_ROOT under ruff 0.4.4 (18tib-gac13). | `executed:37juv-miw81` |

SPLIT 2026-11-07 and again 2026-11-09 (maintainer step-complexity rule, then research `22weq-nix66` followability guidance: a modest agent must be able to execute each plan). Orders 15 to 299 are parts split out of Orders 04, 05, 07, 08, 09, 10, 11, 12, 13 and 14; each original keeps its id6 as its family's final capstone and depends on every part in its family, so an `executed:<original>` edge still means the whole family is done. Order numbers past 14 are only the next free numbers: the runner orders by the dependency edges in this table (`dependency_depth` first), not by `Order`.

Phase A (Orders 01 to 05, plus Order 14 `80xut-tec30` added 2026-11-07 for spec `45xew-rij49` C12, and their split parts) adds code on today's format and moves no caller; Order 01 (`90gik-kaf87`) is records only. Phase B (Orders 06 to 11 and their split parts) moves every writer and reader onto `artifact_meta` while the on-disk format stays the legacy bullet block, so `main` has one format at every merge (spec `45xew-rij49` C10a). Order 12 (`85jeh-ziv46` and Orders 250 to 253) prepares the post-cutover documentation as a patch file that never reaches the live documents before the cutover. Three plans in the Order 13 cutover family carry `- Attended: required` (`43vap-cog92` at Order 254, `66zar-wuj71` at Order 260, and `45mih-hop53` at Order 13) because they run against or clone from the maintainer's main checkout, which holds `.aw/records/history.jsonl`; an `--unattended` run holds all three `not-run`, so this orchestrator cannot retire until `43vap-cog92`, `66zar-wuj71` and `45mih-hop53` have been run attended.

```mermaid
flowchart TD
  subgraph PhaseA["Phase A: Additive code and C12 migration on legacy format"]
    P01["01 90gik-kaf87: supersede 98nux-gon70 and carry 32yis-qef80 gate"]
    P02["02 96jav-hug94: artifact_meta core, cache and legacy loader"]
    P03["03 90pak-fox29: aw show and aw index rebuild"]
    P04["04 71xug-hej68 family: m0001 migration on copy"]
    P05["05 69wib-tex39 family: tool-less description journal"]
    P14["14 80xut-tec30 family: C12 five-shape generic migration (AC-42)"]
    P02 -->|executed| P03
    P02 -->|executed| P04
    P04 -->|executed| P05
    P04 -->|executed| P14
  end

  subgraph PhaseB["Phase B: Facade-first caller migration on legacy format"]
    P06["06 24nef-poc55: status_set writer"]
    P07["07 22mik-mep48 family: remaining writers"]
    P08["08 33reh-nuq85 family: selectors, check, attention and lint readers"]
    P09["09 30foh-yen29 family: runner, gate, hook and module readers"]
    P10["10 36koq-piq50 family: shared test record builder"]
    P48["48 82qaw-hav68 family: dormant log-format gates, readers and commit seam"]
    P11["11 99vep-riv91 family: delete legacy parsers and INDEX/STATUS code"]
    P01 -->|executed| P06
    P02 -->|executed| P06
    P06 -->|executed| P07
    P07 -->|executed| P08
    P14 -->|executed| P08
    P08 -->|executed| P09
    P07 -->|executed| P10
    P14 -->|executed| P10
    P03 -->|executed| P48
    P05 -->|executed| P48
    P09 -->|executed| P48
    P10 -->|executed| P11
    P48 -->|executed| P11
  end

  subgraph PhaseC["Phase C: Post-cutover patches and attended cutover"]
    P12["12 85jeh-ziv46 family: post-cutover documentation patch"]
    P254["254 43vap-cog92 (Attended: required): model record and pre-cutover dry run"]
    P258["255-259 97mac-xac31..95jip-sef30 and 95zux-yon85: code-switch patch and demo script"]
    P260["260 66zar-wuj71 (Attended: required): full cutover rehearsal on clone"]
    P13["13 45mih-hop53 (Attended: required): real metadata cutover commit"]
    P11 -->|executed| P12
    P12 -->|executed| P254
    P05 -->|executed| P254
    P48 -->|executed| P254
    P12 -->|executed| P258
    P254 -->|executed| P258
    P254 -->|executed| P260
    P258 -->|executed| P260
    P260 -->|executed| P13
  end
```

## Completion criteria (the whole Set is done only when)

- Spec `98nux-gon70` is superseded and backlog `32yis-qef80`'s release gate is carried by `45xew-rij49`. Owner: `90gik-kaf87`.
- `artifact_meta` provides the registry, event schema, `append` key, path rule, cache and legacy loader (AC-4, AC-5, AC-8, AC-17, AC-18, AC-23, AC-24, AC-26, AC-33, AC-39). Owner: `96jav-hug94`.
- `aw show --history`, `aw show --format json` and `aw index rebuild` exist (AC-2 on a fixture). Owner: `90pak-fox29`.
- Migration `m0001` is built and proven on a copy (AC-10, AC-11, AC-14, AC-14a(5), AC-19, AC-20, AC-22(1), AC-27, AC-28, AC-29, AC-30, AC-32, AC-40, AC-41). Owner: `71xug-hej68`.
- `aw migrate metadata` and the phase-A cache handle every prior repository format (C12 shapes (a) to (e), section 5.2a chained layout stage, records-root resolution through `project_context`, id minting and sidecar-free operation) with zero repository-specific constants (AC-42, AC-10 per fixture repository, AC-18 on non-default records roots). Owners: `80xut-tec30`, `67vug-yag62`, `26jom-vux12`, `39juq-niq31`, `54fem-qug23`.
- Short descriptions are generated tool-less and sanitized through the journal (AC-36 cases 3, 4, 5, 7). Owner: `69wib-tex39`.
- Every writer goes through `artifact_meta` (AC-15, AC-14a(1-4), AC-21, and the phase-B forms of AC-3, AC-6 and AC-31). Owners: `24nef-poc55`, `22mik-mep48`.
- Every reader goes through `artifact_meta` or `read_at` (AC-1a, AC-7, AC-9 reader part, AC-12). Owners: `33reh-nuq85`, `30foh-yen29`.
- Test data uses one shared record builder. Owner: `36koq-piq50`.
- No legacy parser or INDEX/STATUS code remains outside `artifact_meta` (AC-1, AC-9). Owner: `99vep-riv91`.
- The post-cutover documentation is ready as an applicable patch (`91cud-qox70`, `95voy-deb78`, `56gov-sed71`, `58weg-ken38`). Owner: `85jeh-ziv46`.
- The attended pre-cutover dry run (`43vap-cog92`), full clone rehearsal (`66zar-wuj71`) and real cutover commit (`45mih-hop53`) have landed and the real-repository criteria are demonstrated (AC-1b, AC-13, AC-16, and the real forms of AC-1, AC-2, AC-3, AC-6, AC-7, AC-9, AC-10, AC-11, AC-22(2), AC-30(2), AC-30(3), AC-31, AC-34, AC-36(6), AC-41). Owners: `43vap-cog92`, `66zar-wuj71`, `45mih-hop53`.

## Cross-IPD validation

- Interface consistency is owned by the phase-B children themselves: `24nef-poc55`, `22mik-mep48`, `33reh-nuq85`, `30foh-yen29` and `36koq-piq50` each call the `artifact_meta` names `96jav-hug94` and `54fem-qug23` define, and each of their `V-*` items runs its moved consumers' existing tests against that interface.
- The migration `45mih-hop53` runs is the one `71xug-hej68` proved on a copy and `80xut-tec30` (`67vug-yag62`, `26jom-vux12`, `39juq-niq31`, `54fem-qug23`) proved generic across all five C12 prior-format shapes (AC-42), using the description journal of `69wib-tex39` and the attended pre-cutover dry run and baseline timings of `43vap-cog92`.
- The dormant log-format gates, readers, commands and extra-path commit seam that `45mih-hop53` activates are built by `82qaw-hav68` (`28wum-fon85`, `63wuw-yup46`, `76wad-sax64`, `50hof-pes59`); the code-switch patch is assembled by `97mac-xac31`, `37fac-dib97`, `70pav-qiq66` and `95jip-sef30`; the documentation patch is assembled and apply-tested by `85jeh-ziv46` (`91cud-qox70`, `95voy-deb78`, `56gov-sed71`, `58weg-ken38`); and `66zar-wuj71` rehearses applying both patches and running `95zux-yon85`'s demonstration script on a clone before `45mih-hop53` touches `main`.
- Post-merge revalidation of each child is the runner's merge-and-revalidate gate, not work of this plan (`49hok-bak49` runs no step of its own; each child in `## Child IPDs` validates its own deliverables).

## Deferred / out of scope (with reason)

- The execution record (`finalize` and `turn` events, per-item cost; spec `34yef-mak44`, AC-35, AC-37) was split out of `45xew-rij49` on 2026-11-01 so it lands after this Set's cutover.
  - Carrier: 20pic-dex34
- The run index (spec `54kat-nex28`, AC-25, AC-38) was split out of `45xew-rij49` on 2026-11-01 so it lands after this Set's cutover.
  - Carrier: 82xeg-xaz38

## Scope check

- Over-scope: none.
- Under-scope: none. Every step of spec `45xew-rij49` section 7 has a child family: step 1 `96jav-hug94`, step 2 `90pak-fox29`, step 3 `71xug-hej68` and `69wib-tex39`, step 3a `80xut-tec30` (`67vug-yag62`, `26jom-vux12`, `39juq-niq31`, `54fem-qug23`), step 4 `24nef-poc55` and `22mik-mep48`, step 5 `33reh-nuq85` and `30foh-yen29`, step 6 `36koq-piq50`, step 7 `99vep-riv91`, step 8 `85jeh-ziv46`, step 9 `45mih-hop53` (with `82qaw-hav68`, `43vap-cog92`, `97mac-xac31`, `37fac-dib97`, `70pav-qiq66`, `95jip-sef30`, `95zux-yon85` and `66zar-wuj71`), and the OQ-4 supersede step `90gik-kaf87`.

## Required tests / validation

This plan runs no tests of its own: each child in `## Child IPDs` (`90gik-kaf87` through `60cix-dum52`) runs its own suites, `80xut-tec30` proves generic five-shape migration (AC-42) before cutover, `66zar-wuj71` rehearses the full cutover and `95zux-yon85` acceptance script on a clone, and `45mih-hop53` performs the whole-repository demonstration at the cutover.

## Open questions

### OQ-01: Should Orders 02 and 04 be split now, as their own open questions propose?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Not now. Both are within the size limits (18 and 16 E-items, 5 task groups), and each records a concrete split point; `/plan-review` of each child decides. A split adds rows to this table before approval, so it cannot leave an unauthored row. Recommendation strength: medium. Confirmed 2026-11-06: the `/plan-review` of `96jav-hug94` (decision D-1) and of `71xug-hej68` (decision D-2) each declined the split (`96jav-hug94` executed intact; `71xug-hej68` was later split alongside Orders 05, 07 to 14 in the 2026-11-07 and 2026-11-09 Set-wide splits).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 90gik-kaf87` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 96jav-hug94` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 90pak-fox29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 71xug-hej68` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 69wib-tex39` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw find plans 24nef-poc55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `aw find plans 22mik-mep48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `aw find plans 33reh-nuq85` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste `aw find plans 30foh-yen29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: paste `aw find plans 36koq-piq50` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: paste `aw find plans 99vep-riv91` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: paste `aw find plans 85jeh-ziv46` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: paste `aw find plans 45mih-hop53` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-14 validates E-14
  - Required evidence: paste `aw find plans 80xut-tec30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-15 validates E-15
  - Required evidence: paste `aw find plans 15cos-dig12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-16 validates E-16
  - Required evidence: paste `aw find plans 85quk-mut12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-17 validates E-17
  - Required evidence: paste `aw find plans 52job-sag15` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-18 validates E-18
  - Required evidence: paste `aw find plans 98kij-fax22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-19 validates E-19
  - Required evidence: paste `aw find plans 18min-pog89` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-20 validates E-20
  - Required evidence: paste `aw find plans 43wif-xem91` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-21 validates E-21
  - Required evidence: paste `aw find plans 91hud-fer47` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-22 validates E-22
  - Required evidence: paste `aw find plans 83nun-kon24` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-23 validates E-23
  - Required evidence: paste `aw find plans 43viq-tor41` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-24 validates E-24
  - Required evidence: paste `aw find plans 85dax-zoz82` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-25 validates E-25
  - Required evidence: paste `aw find plans 81qoy-moz48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-26 validates E-26
  - Required evidence: paste `aw find plans 57yip-viq16` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-27 validates E-27
  - Required evidence: paste `aw find plans 73pow-yes18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-28 validates E-28
  - Required evidence: paste `aw find plans 44ham-gex85` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-29 validates E-29
  - Required evidence: paste `aw find plans 53jar-sak21` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-30 validates E-30
  - Required evidence: paste `aw find plans 43fen-fuf97` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-31 validates E-31
  - Required evidence: paste `aw find plans 17gud-saw96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-32 validates E-32
  - Required evidence: paste `aw find plans 68vug-guv22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-33 validates E-33
  - Required evidence: paste `aw find plans 24rin-mum75` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-34 validates E-34
  - Required evidence: paste `aw find plans 32tof-cad26` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-35 validates E-35
  - Required evidence: paste `aw find plans 65day-wot35` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-36 validates E-36
  - Required evidence: paste `aw find plans 83cuk-dib25` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-37 validates E-37
  - Required evidence: paste `aw find plans 60yas-fez88` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-38 validates E-38
  - Required evidence: paste `aw find plans 84zas-hez80` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-39 validates E-39
  - Required evidence: paste `aw find plans 80xet-xak94` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-40 validates E-40
  - Required evidence: paste `aw find plans 89vid-yez61` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-41 validates E-41
  - Required evidence: paste `aw find plans 64bot-hey12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-42 validates E-42
  - Required evidence: paste `aw find plans 19bip-xat53` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-43 validates E-43
  - Required evidence: paste `aw find plans 65fan-nod14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-44 validates E-44
  - Required evidence: paste `aw find plans 69dud-voh88` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-45 validates E-45
  - Required evidence: paste `aw find plans 82joc-sax58` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-46 validates E-46
  - Required evidence: paste `aw find plans 97mog-quh82` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-47 validates E-47
  - Required evidence: paste `aw find plans 73qis-dig68` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-48 validates E-48
  - Required evidence: paste `aw find plans 82qaw-hav68` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-49 validates E-49
  - Required evidence: paste `aw find plans 71jup-kup65` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-50 validates E-50
  - Required evidence: paste `aw find plans 20bit-taj59` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-51 validates E-51
  - Required evidence: paste `aw find plans 12roc-cim55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-52 validates E-52
  - Required evidence: paste `aw find plans 24soc-jax42` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-53 validates E-53
  - Required evidence: paste `aw find plans 86dif-kix67` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-54 validates E-54
  - Required evidence: paste `aw find plans 79heh-fav36` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-55 validates E-55
  - Required evidence: paste `aw find plans 19bix-maw70` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-56 validates E-56
  - Required evidence: paste `aw find plans 26rom-xas30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-57 validates E-57
  - Required evidence: paste `aw find plans 67vug-yag62` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-58 validates E-58
  - Required evidence: paste `aw find plans 26jom-vux12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-59 validates E-59
  - Required evidence: paste `aw find plans 39juq-niq31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-60 validates E-60
  - Required evidence: paste `aw find plans 54fem-qug23` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-61 validates E-61
  - Required evidence: paste `aw find plans 67qer-dak83` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-62 validates E-62
  - Required evidence: paste `aw find plans 11cex-suw20` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-63 validates E-63
  - Required evidence: paste `aw find plans 78tuf-gow22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-64 validates E-64
  - Required evidence: paste `aw find plans 66mej-hay91` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-65 validates E-65
  - Required evidence: paste `aw find plans 52zis-zud33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-66 validates E-66
  - Required evidence: paste `aw find plans 43mik-bep28` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-67 validates E-67
  - Required evidence: paste `aw find plans 47vex-vut46` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-68 validates E-68
  - Required evidence: paste `aw find plans 74nuq-siq95` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-69 validates E-69
  - Required evidence: paste `aw find plans 15rok-rug17` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-70 validates E-70
  - Required evidence: paste `aw find plans 30xob-jaj38` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-71 validates E-71
  - Required evidence: paste `aw find plans 53hos-rir27` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-72 validates E-72
  - Required evidence: paste `aw find plans 81qat-qiv71` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-73 validates E-73
  - Required evidence: paste `aw find plans 89nej-rud58` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-74 validates E-74
  - Required evidence: paste `aw find plans 66das-ser29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-75 validates E-75
  - Required evidence: paste `aw find plans 84jom-mef45` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-76 validates E-76
  - Required evidence: paste `aw find plans 33jud-pub66` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-77 validates E-77
  - Required evidence: paste `aw find plans 13dec-mav54` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-78 validates E-78
  - Required evidence: paste `aw find plans 20jez-pep11` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-79 validates E-79
  - Required evidence: paste `aw find plans 77zot-vet48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-80 validates E-80
  - Required evidence: paste `aw find plans 49mop-nok44` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-81 validates E-81
  - Required evidence: paste `aw find plans 83buh-hej55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-82 validates E-82
  - Required evidence: paste `aw find plans 46bim-yof35` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-83 validates E-83
  - Required evidence: paste `aw find plans 14vav-xod50` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-84 validates E-84
  - Required evidence: paste `aw find plans 43joc-dup13` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-85 validates E-85
  - Required evidence: paste `aw find plans 52vuj-duy94` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-86 validates E-86
  - Required evidence: paste `aw find plans 78woz-rog60` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-87 validates E-87
  - Required evidence: paste `aw find plans 77rat-mas57` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-88 validates E-88
  - Required evidence: paste `aw find plans 68xam-maf19` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-89 validates E-89
  - Required evidence: paste `aw find plans 42xob-nuz23` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-90 validates E-90
  - Required evidence: paste `aw find plans 29yeh-naf93` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-91 validates E-91
  - Required evidence: paste `aw find plans 66nem-yer61` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-92 validates E-92
  - Required evidence: paste `aw find plans 46vuy-hot73` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-93 validates E-93
  - Required evidence: paste `aw find plans 37bac-vix63` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-94 validates E-94
  - Required evidence: paste `aw find plans 87jur-xix51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-95 validates E-95
  - Required evidence: paste `aw find plans 11xep-nat18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-96 validates E-96
  - Required evidence: paste `aw find plans 42wej-qug30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-97 validates E-97
  - Required evidence: paste `aw find plans 96joc-von20` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-98 validates E-98
  - Required evidence: paste `aw find plans 90mud-par96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-99 validates E-99
  - Required evidence: paste `aw find plans 34sam-fop96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-100 validates E-100
  - Required evidence: paste `aw find plans 39kof-bes18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-101 validates E-101
  - Required evidence: paste `aw find plans 12tow-bit68` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-102 validates E-102
  - Required evidence: paste `aw find plans 70cat-sug55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-103 validates E-103
  - Required evidence: paste `aw find plans 94vow-geb22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-104 validates E-104
  - Required evidence: paste `aw find plans 86tev-gas31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-105 validates E-105
  - Required evidence: paste `aw find plans 93puv-cid96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-106 validates E-106
  - Required evidence: paste `aw find plans 12qud-jez31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-107 validates E-107
  - Required evidence: paste `aw find plans 41fot-saw33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-108 validates E-108
  - Required evidence: paste `aw find plans 97gap-vin66` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-109 validates E-109
  - Required evidence: paste `aw find plans 39bab-vod14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-110 validates E-110
  - Required evidence: paste `aw find plans 69miw-pas13` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-111 validates E-111
  - Required evidence: paste `aw find plans 94nez-saz23` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-112 validates E-112
  - Required evidence: paste `aw find plans 27zad-pax81` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-113 validates E-113
  - Required evidence: paste `aw find plans 50fif-xay89` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-114 validates E-114
  - Required evidence: paste `aw find plans 29hen-cew77` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-115 validates E-115
  - Required evidence: paste `aw find plans 17vaw-bep60` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-116 validates E-116
  - Required evidence: paste `aw find plans 42sam-nux14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-117 validates E-117
  - Required evidence: paste `aw find plans 30rud-peh73` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-118 validates E-118
  - Required evidence: paste `aw find plans 49pip-dud35` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-119 validates E-119
  - Required evidence: paste `aw find plans 61nak-duh31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-120 validates E-120
  - Required evidence: paste `aw find plans 84jiv-yus94` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-121 validates E-121
  - Required evidence: paste `aw find plans 14xir-hiy66` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-122 validates E-122
  - Required evidence: paste `aw find plans 49rok-mit51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-123 validates E-123
  - Required evidence: paste `aw find plans 44kev-meg37` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-124 validates E-124
  - Required evidence: paste `aw find plans 26vak-tev16` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-125 validates E-125
  - Required evidence: paste `aw find plans 58hix-jeb46` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-126 validates E-126
  - Required evidence: paste `aw find plans 83kac-kuf55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-127 validates E-127
  - Required evidence: paste `aw find plans 57cok-moh41` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-128 validates E-128
  - Required evidence: paste `aw find plans 23qob-saf81` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-129 validates E-129
  - Required evidence: paste `aw find plans 31qow-dan34` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-130 validates E-130
  - Required evidence: paste `aw find plans 76biw-yuz29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-131 validates E-131
  - Required evidence: paste `aw find plans 26heg-neq47` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-132 validates E-132
  - Required evidence: paste `aw find plans 61nug-woc10` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-133 validates E-133
  - Required evidence: paste `aw find plans 22tuy-bor54` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-134 validates E-134
  - Required evidence: paste `aw find plans 82rep-tez77` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-135 validates E-135
  - Required evidence: paste `aw find plans 71pug-bit14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-136 validates E-136
  - Required evidence: paste `aw find plans 60yan-mik96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-137 validates E-137
  - Required evidence: paste `aw find plans 65zas-wum87` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-138 validates E-138
  - Required evidence: paste `aw find plans 89vug-yos98` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-139 validates E-139
  - Required evidence: paste `aw find plans 42fun-zan21` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-140 validates E-140
  - Required evidence: paste `aw find plans 93rer-tuc90` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-141 validates E-141
  - Required evidence: paste `aw find plans 34wiy-pef74` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-142 validates E-142
  - Required evidence: paste `aw find plans 37koj-qic33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-143 validates E-143
  - Required evidence: paste `aw find plans 85bek-qan38` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-144 validates E-144
  - Required evidence: paste `aw find plans 59qot-zuh18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-145 validates E-145
  - Required evidence: paste `aw find plans 69qes-suh15` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-146 validates E-146
  - Required evidence: paste `aw find plans 40bic-mav34` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-147 validates E-147
  - Required evidence: paste `aw find plans 72jan-waw55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-148 validates E-148
  - Required evidence: paste `aw find plans 86boh-nek94` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-149 validates E-149
  - Required evidence: paste `aw find plans 41zox-yub52` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-150 validates E-150
  - Required evidence: paste `aw find plans 38rej-ven98` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-151 validates E-151
  - Required evidence: paste `aw find plans 33wof-bop69` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-152 validates E-152
  - Required evidence: paste `aw find plans 95man-vuv22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-153 validates E-153
  - Required evidence: paste `aw find plans 29vik-tan23` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-154 validates E-154
  - Required evidence: paste `aw find plans 31yit-vuz29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-155 validates E-155
  - Required evidence: paste `aw find plans 50zav-nuz48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-156 validates E-156
  - Required evidence: paste `aw find plans 62yig-vex62` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-157 validates E-157
  - Required evidence: paste `aw find plans 59rik-mod47` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-158 validates E-158
  - Required evidence: paste `aw find plans 60ver-fer14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-159 validates E-159
  - Required evidence: paste `aw find plans 79juq-xes15` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-160 validates E-160
  - Required evidence: paste `aw find plans 84qom-woy65` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-161 validates E-161
  - Required evidence: paste `aw find plans 19fab-but11` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-162 validates E-162
  - Required evidence: paste `aw find plans 13bek-qod24` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-163 validates E-163
  - Required evidence: paste `aw find plans 86tev-pen26` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-164 validates E-164
  - Required evidence: paste `aw find plans 26rex-woz99` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-165 validates E-165
  - Required evidence: paste `aw find plans 46fob-kek31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-166 validates E-166
  - Required evidence: paste `aw find plans 44nov-mod74` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-167 validates E-167
  - Required evidence: paste `aw find plans 25xad-vij97` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-168 validates E-168
  - Required evidence: paste `aw find plans 13cuh-mam42` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-169 validates E-169
  - Required evidence: paste `aw find plans 37zin-yiv18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-170 validates E-170
  - Required evidence: paste `aw find plans 52xoq-bah65` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-171 validates E-171
  - Required evidence: paste `aw find plans 19wuv-reh71` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-172 validates E-172
  - Required evidence: paste `aw find plans 91cud-qox70` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-173 validates E-173
  - Required evidence: paste `aw find plans 95voy-deb78` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-174 validates E-174
  - Required evidence: paste `aw find plans 56gov-sed71` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-175 validates E-175
  - Required evidence: paste `aw find plans 58weg-ken38` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-176 validates E-176
  - Required evidence: paste `aw find plans 43vap-cog92` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-177 validates E-177
  - Required evidence: paste `aw find plans 97mac-xac31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-178 validates E-178
  - Required evidence: paste `aw find plans 37fac-dib97` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-179 validates E-179
  - Required evidence: paste `aw find plans 70pav-qiq66` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-180 validates E-180
  - Required evidence: paste `aw find plans 95jip-sef30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-181 validates E-181
  - Required evidence: paste `aw find plans 95zux-yon85` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-182 validates E-182
  - Required evidence: paste `aw find plans 66zar-wuj71` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-183 validates E-183
  - Required evidence: paste `aw find plans 79xav-cud38` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-184 validates E-184
  - Required evidence: paste `aw find plans 15tiy-dab45` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-185 validates E-185
  - Required evidence: paste `aw find plans 31qif-run48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-186 validates E-186
  - Required evidence: paste `aw find plans 49jax-fot10` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-187 validates E-187
  - Required evidence: paste `aw find plans 68rib-xan61` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-188 validates E-188
  - Required evidence: paste `aw find plans 28wum-fon85` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-189 validates E-189
  - Required evidence: paste `aw find plans 63wuw-yup46` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-190 validates E-190
  - Required evidence: paste `aw find plans 76wad-sax64` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-191 validates E-191
  - Required evidence: paste `aw find plans 50hof-pes59` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-192 validates E-192
  - Required evidence: paste `aw find plans 10hud-cic12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-193 validates E-193
  - Required evidence: paste `aw find plans 87gaf-tes26` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-194 validates E-194
  - Required evidence: paste `aw find plans 12vuj-vek10` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-195 validates E-195
  - Required evidence: paste `aw find plans 23pim-nin82` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-196 validates E-196
  - Required evidence: paste `aw find plans 40caq-taq55` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-197 validates E-197
  - Required evidence: paste `aw find plans 36tez-qaz18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-198 validates E-198
  - Required evidence: paste `aw find plans 69jeq-cok91` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-199 validates E-199
  - Required evidence: paste `aw find plans 39daf-nis97` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-200 validates E-200
  - Required evidence: paste `aw find plans 58dab-wuc96` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-201 validates E-201
  - Required evidence: paste `aw find plans 26gar-guj54` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-202 validates E-202
  - Required evidence: paste `aw find plans 69xaw-mah59` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-203 validates E-203
  - Required evidence: paste `aw find plans 13sef-zad18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-204 validates E-204
  - Required evidence: paste `aw find plans 88buf-paq34` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-205 validates E-205
  - Required evidence: paste `aw find plans 49muh-rif51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-206 validates E-206
  - Required evidence: paste `aw find plans 64mug-qat22` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-207 validates E-207
  - Required evidence: paste `aw find plans 64mar-tej41` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-208 validates E-208
  - Required evidence: paste `aw find plans 66jaj-ney82` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-209 validates E-209
  - Required evidence: paste `aw find plans 82cac-rif14` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-210 validates E-210
  - Required evidence: paste `aw find plans 51pen-dov24` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-211 validates E-211
  - Required evidence: paste `aw find plans 55rap-hof49` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-212 validates E-212
  - Required evidence: paste `aw find plans 60cix-dum52` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-213 validates E-213
  - Required evidence: paste `aw find plans 50qih-mem48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-214 validates E-214
  - Required evidence: paste `aw find plans 63tow-wih36` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-215 validates E-215
  - Required evidence: paste `aw find plans 30qon-wov33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-216 validates E-216
  - Required evidence: paste `aw find plans 67mit-fis24` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-217 validates E-217
  - Required evidence: paste `aw find plans 29dus-fuz20` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-218 validates E-218
  - Required evidence: paste `aw find plans 85zam-nus69` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-219 validates E-219
  - Required evidence: paste `aw find plans 52kox-dux51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-220 validates E-220
  - Required evidence: paste `aw find plans 47dom-nuv20` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-221 validates E-221
  - Required evidence: paste `aw find plans 66fan-tew74` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-222 validates E-222
  - Required evidence: paste `aw find plans 86ras-sog38` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-223 validates E-223
  - Required evidence: paste `aw find plans 48sig-hib54` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-224 validates E-224
  - Required evidence: paste `aw find plans 87dix-vin91` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-225 validates E-225
  - Required evidence: paste `aw find plans 53rot-fuh82` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-226 validates E-226
  - Required evidence: paste `aw find plans 82gam-yox19` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-227 validates E-227
  - Required evidence: paste `aw find plans 53fon-jax57` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-228 validates E-228
  - Required evidence: paste `aw find plans 82nox-huv40` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-229 validates E-229
  - Required evidence: paste `aw find plans 83pot-zov48` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-230 validates E-230
  - Required evidence: paste `aw find plans 55jif-tuz28` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-231 validates E-231
  - Required evidence: paste `aw find plans 89jor-wif76` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-232 validates E-232
  - Required evidence: paste `aw find plans 61muy-buy37` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-233 validates E-233
  - Required evidence: paste `aw find plans 27teq-zak29` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-234 validates E-234
  - Required evidence: paste `aw find plans 70fod-bef11` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-235 validates E-235
  - Required evidence: paste `aw find plans 22new-seq98` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-236 validates E-236
  - Required evidence: paste `aw find plans 96rag-wec18` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-237 validates E-237
  - Required evidence: paste `aw find plans 99yem-pej42` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-238 validates E-238
  - Required evidence: paste `aw find plans 80vax-jod12` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-239 validates E-239
  - Required evidence: paste `aw find plans 55div-hav77` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-240 validates E-240
  - Required evidence: paste `aw find plans 48coz-jup57` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-241 validates E-241
  - Required evidence: paste `aw find plans 63jiq-tiq16` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-242 validates E-242
  - Required evidence: paste `aw find plans 44xiw-noh13` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-243 validates E-243
  - Required evidence: paste `aw find plans 30dop-wot90` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-244 validates E-244
  - Required evidence: paste `aw find plans 46zek-tiz93` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-245 validates E-245
  - Required evidence: paste `aw find plans 53kub-wov61` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-246 validates E-246
  - Required evidence: paste `aw find plans 74hep-xuw70` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-247 validates E-247
  - Required evidence: paste `aw find plans 10hod-wij11` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-248 validates E-248
  - Required evidence: paste `aw find plans 15xim-gim51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-249 validates E-249
  - Required evidence: paste `aw find plans 61ruf-bax31` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-250 validates E-250
  - Required evidence: paste `aw find plans 80wub-vad39` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-251 validates E-251
  - Required evidence: paste `aw find plans 64jig-han33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-252 validates E-252
  - Required evidence: paste `aw find plans 66foj-rad46` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-253 validates E-253
  - Required evidence: paste `aw find plans 58vom-qon62` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-254 validates E-254
  - Required evidence: paste `aw find plans 14quz-rur79` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-255 validates E-255
  - Required evidence: paste `aw find plans 96tex-xic75` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-256 validates E-256
  - Required evidence: paste `aw find plans 65niq-jux66` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-257 validates E-257
  - Required evidence: paste `aw find plans 60yuk-pav30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-258 validates E-258
  - Required evidence: paste `aw find plans 27pim-huc30` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-259 validates E-259
  - Required evidence: paste `aw find plans 37qom-kiy51` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-260 validates E-260
  - Required evidence: paste `aw find plans 14kam-dun19` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-261 validates E-261
  - Required evidence: paste `aw find plans 71raz-yar33` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-262 validates E-262
  - Required evidence: paste `aw find plans 37juv-miw81` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-263 validates E-263
  - Required evidence: paste `aw find plans 74qoz-pek37` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: An orchestrator's items are one CONFIRM-executed check per child and carry no work of their own; the item count equals the child count (212 after the 2026-11-09 round-3 split). Splitting the orchestrator would not shrink any unit of work, only scatter the Set's completion checklist.

Execute only after explicit human approval (`Status: approved`) of this plan and of each child. This plan performs no work of its own; each child carries its own scope fence, test evidence and path-scoped `aw commit`. Each `V-*` item MUST paste the actual `aw find plans <id6>` output. Under `aw oc run` / `aw agy run` the runner retires this plan once every child is `executed` on disk (`43vap-cog92`, `66zar-wuj71` and `45mih-hop53` carry `- Attended: required` and are held `not-run` under `--unattended`). When executing by hand, run the children in `- Item-Dependencies:` topological order (never table row order, because rows 04 to 13 depend on split parts at Orders 14 to 299), running `43vap-cog92`, `66zar-wuj71` and `45mih-hop53` attended in the main checkout, then confirm each child, run `aw ipd lint --phase pre-transition` and `aw ipd finalize` on this plan. Commit only through `aw commit 49hok-bak49 -- <paths>`; never push.
