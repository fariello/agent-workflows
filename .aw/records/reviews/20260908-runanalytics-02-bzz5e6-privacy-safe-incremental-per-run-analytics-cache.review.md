---
subject: bzz5e6
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/bzz5e6.jsonl; use aw show bzz5e6; agents read .aw/AGENT_QUICKSTART.md -->
# Review: privacy-safe incremental per-run analytics cache (child bzz5e6, Set runanalytics)

## Readiness

go-pending-approval

## Round 1

Reviewed at HEAD `f6a71427`. Structural preflight `aw ipd lint --phase author` conformed BEFORE semantic
review (exit 0, `outcome: clean`), and `--phase review-finalize` conformed after the revisions. Note the
linter EARNED its keep mid-review: the E-item split tripped `IPD-I304` (stale `Highest E allocated`) and
three `IPD-I303` bijection errors, all repaired, which is exactly the class of drift a hand-check misses.

WHAT THE PLAN GETS RIGHT, and it is the substance. The privacy analysis is genuinely good: it separates
"raw" as UNSUMMARIZED METRIC FACTS from "raw" as SOURCE RECORDS, which is the distinction most such plans
elide, and it insists the same projected facts feed every downstream consumer rather than letting report,
query, export and submission each grow a weaker sanitizer. The closing refusal to call the cache
"anonymous or safe for public release" is the right honesty and rare. The freshness reasoning is correct
where it matters most: directory mtime cannot establish freshness because a resumed run reuses its
directory, which is the actual failure mode. And the required-cases list is genuinely falsifiable.

THE PRINCIPAL FINDING IS SIZING, AND THE COUNT-BASED LINT CANNOT SEE IT. E-02 as authored named SIX
independent deliverables in one item (freshness decisions, stable-source reuse, incomplete-run rechecks,
locking, atomic replacement, corruption recovery) spanning at least four unrelated test surfaces, and
E-03 bundled a consumer-facing observability contract with five test families. `aw ipd lint` reported
conforming and the density advisory `IPD-Z602` was silent on all three items, which I verified by calling
`ipd_schema.e_item_density_advisory` on each rather than inferring it from the clean lint. The decisive
evidence that this is a template rather than a judgement: EVERY ONE of the Set's ten children carries
exactly three E-items. A privacy boundary and a locking protocol do not happen to be the same size as a
CLI and a documentation pass. Split into six items against the plan's own stated right-sizing rule.

THE CONVENTIONS SECTION POINTED AT THE WRONG LOCK API, which is the finding most likely to have produced
broken code. The plan said to use `filelock`'s "established locking approach". True about the dependency,
wrong about the approach: `platform_lock` is the package's single lock authority, exists so no other
module depends on a lock backend directly, and is enforced by a guard test that fails on a top-level
`import fcntl` anywhere in the affected modules. Its docstring records three properties a direct
`filelock` caller would get wrong, and one of them is severe: `filelock` MUST NOT be used to PROBE a
holder, because its POSIX backend opens with `O_CREAT | O_TRUNC`, so a FAILED acquire destroys the record
of the live holder that just refused. A cache probing for contention with `filelock` would corrupt the
very diagnostic it was reading. Also non-re-entrancy is deliberate, and a second `acquire()` on the same
`filelock` object SUCCEEDS via a per-object counter, which is a silent mutual-exclusion failure.

A SHIPPED DETECTOR ALREADY COVERS MOST OF THE FORBIDDEN SET AND THE PLAN NEVER MENTIONED IT.
`leak_sanitizer` (re-exported as `local_leaks`, driven by `aw sanitize --agent`) detects home paths,
handles, hostnames, remotes and secret-shaped strings. Measured: `scan_text` over a string containing a
real home path and username returned `home-path` and `handle`, both at `fail`. This matters twice. It is
the correct INDEPENDENT read-side oracle, so V-04 now requires the detector be run over the produced
cache AND a control run proving the same detector flags those canaries in raw form, because "clean" and
"not looking" are otherwise indistinguishable. And it means a second sanitizer here would fork a module
whose own docstring says it exists to keep ONE code path.

ONE DIRECTIONAL HAZARD WORTH MORE THAN ITS SEVERITY. The Findings section enumerates a thorough forbidden
set, and a thorough denylist is an invitation to implement a denylist, which passes every test written
from that same list and fails on the first field nobody imagined. The plan's own E-01 said "allowlist", so
the intent was right; the risk was that the most detailed prose in the document pointed the other way.
The forbidden list is now explicitly labelled a TEST CORPUS, and the gate says plainly that filtering
known-bad keys instead of passing known-good ones is a stop condition.

"NO OPEN QUESTIONS" WAS NOT TRUE, and both gaps were resolvable from repository evidence rather than by
asking, so they are recorded as decisions. Where the hash salt lives was required by the plan's own
Findings and specified nowhere; resolved to the gitignored analytics subtree, with `.aw/config/local.json`
rejected because a salt is not a user-visible setting and with the disposability of the cache making a
salt that outlives its data the wrong default. And what happens on lock contention was unaddressed;
resolved to a recorded SKIP rather than a wait, because `platform_lock` documents that exactly one caller
may block and an analytics cache is the weakest imaginable candidate to become the second, since a skip
costs a rebuild while a hang costs the operator their run.

TWO SET-WIDE AUTHORING PATTERNS, recorded because they will recur in the eight unreviewed siblings. The
gate carried NO execution contract at all (no scope fence, no path-scoped commit / never-push, no
paste-actual-output rule, no lifecycle move), and Order 01's review found the identical omission. And four
escaped backtick pairs rendered as literal backslashes, where Order 01's review found six. Both are
mechanical and both are fixed here, but whoever reviews Orders 03 through 10 should expect them.

ONE TENSION I CHECKED RATHER THAN LEAVE FOR EXECUTION: approved spec `kw5y2s` enumerates a
`state/runtime/cache/` class, while this Set sites the analytics cache under the runs root. That is
defensible (the analytics tree describes the run corpus and inherits its disposability) and it is Order
01's decision, not this child's, so no amendment is forced; the plan now says so and says to STOP rather
than relocate or edit the spec if execution concludes otherwise.

AND THE PLAN'S OWN THESIS WAS DEMONSTRATED ON THIS REVIEW, ACCIDENTALLY. Pasting the measured `scan_text`
result into the plan WITH ITS LITERAL INPUTS made `aw sanitize --agent` FAIL on the plan file itself, with
`home-path` and `handle`. I reworded it and re-ran to clean. That is worth more than the embarrassment: E-06
seeds exactly such canaries into fixtures, so a committed test corpus of real-shaped secrets is a leak that
ships. The detection engine's own convention is the model ("Sensitive literals are assembled from fragments
in the engine module, never here"), and E-06 and F-10 now carry that requirement plus the instruction to run
the sanitizer over the TEST tree, not only the cache.

WHY APPROVE WITH REVISIONS RATHER THAN OPEN QUESTIONS. Nothing here required a human decision: the sizing
fix follows the plan's own rule, the lock and sanitizer corrections are settled repository facts, and both
unmade decisions were answerable from existing evidence and are recorded as such. No BLOCKER or unfixed
HIGH remains.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-031 | HIGH | UNDER-SCOPE | G. right-sizing and conceptual density | `grep -c '^- \[ \] E-'` over all ten `runanalytics` children -> `3` each; `ipd_schema.e_item_density_advisory` on each of the three items -> `None`, `None`, `None`; `aw ipd lint --phase author` -> conforming BOTH before and after the split | **THE E-ITEMS WERE MECHANICALLY SIZED, NOT SIZED TO ONE CONCERN.** E-02 named SIX independent deliverables (freshness, stable-source reuse, incomplete-run recheck, locking, atomic replacement, corruption recovery) across at least four unrelated test surfaces; E-03 bundled a consumer-facing observability contract with five test families. Every one of the Set's ten children carries exactly three items, which is an authoring template, not a per-child judgement. The count-based lint is structurally unable to see this, and its density advisory was silent, so a passing lint cleared nothing here | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | Split into SIX items under three task groups: E-01 envelope + strict loader, E-04 the single privacy projector, E-02 freshness decision, E-05 publication safety (lock + atomic + corruption isolation), E-03 the machine-readable decision contract, E-06 the adversarial privacy/failure suite. `Highest E allocated` bumped 03 -> 06 and V-01..V-06 written to bijection (the linter caught both, `IPD-I304` and three `IPD-I303`). A right-sizing note records the measurement; new F-1; cohesion rationale restated to say it justifies one PLAN, not one ITEM |
| PR-032 | HIGH | IN-SCOPE | A. correctness; C. architecture | `pyproject.toml:50`; `platform_lock.py:1-58` (docstring: single authority, `O_CREAT \| O_TRUNC` probe hazard, deliberate non-re-entrancy, one permitted blocking caller); `tests/test_runner_stop_triggers.py:2120-2137` (guard test) | **THE LOCKING CONVENTION POINTED AT THE WRONG API.** "Use `filelock`'s established locking approach" is true about the dependency and wrong about the approach: `platform_lock` is the one lock authority, precisely so no other module binds a backend directly, and a guard test fails on a top-level `import fcntl`. Three properties a direct caller would get wrong: `filelock` must NOT probe a holder (its POSIX backend opens `O_CREAT \| O_TRUNC`, so a FAILED acquire destroys the live holder's record, corrupting the diagnostic being read); a second `acquire()` on the same object SUCCEEDS via a per-object counter, a silent mutual-exclusion failure; and only ONE caller in the package may block, so a blocking analytics cache would hang a driver | C:Low; U:Low; S:Medium; F:Medium; Overall:Low | FIXED | The conventions bullet rewritten to mandate `platform_lock.acquire`/`LockBusy`/`probe_free` with all three measured properties stated; E-05 requires it and forbids raw `filelock`/`fcntl`; V-05 requires a grep proving neither was added; the scope fence names it. A second bullet points at `artifact_core.atomic_write` so the atomic-replace pattern is reused rather than hand-rolled a thirteenth time. New F-3 and F-8 |
| PR-033 | HIGH | UNDER-SCOPE | B. privacy; E. testing | `leak_sanitizer.scan_text` over a string with a real home path and username -> `home-path` and `handle`, both `fail`; `local_leaks.py:1-16` ("ONE code path") | **THE SHIPPED LEAK DETECTOR COVERS MOST OF THE FORBIDDEN SET AND WAS NEVER MENTIONED**, so the privacy claim rested entirely on hand-written canary substring assertions. Those drift from the detector and cannot catch a class nobody seeded. The engine is the correct INDEPENDENT read-side oracle for a write-side allowlist, and its absence also risked a second sanitizer being written beside a module that is deliberately a thin re-export of one engine | C:Low; U:Low; S:Medium; F:Medium; Overall:Low | FIXED | A conventions bullet names the engine, its measured detections and its role as the read-side check; E-04 forbids a second sanitizer; E-06 requires the detector be run over the produced cache; **V-04 requires a CONTROL RUN** proving the same detector flags the same canaries in raw form, since a clean scan without a control cannot be distinguished from a detector that was not looking. Validation section adds that the detector must be pointed AT the gitignored cache explicitly. New F-4 |
| PR-034 | MEDIUM | IN-SCOPE | B. privacy; F. KISS | plan Findings section as authored versus its own E-01 wording | **THE MOST DETAILED PROSE IN THE PLAN POINTED AT A DENYLIST.** E-01 correctly said "allowlist", but the Findings section enumerated a thorough forbidden set with no statement that it is a test corpus, which invites an executor to implement exactly that list. A denylist passes every test written from itself and fails on the first field nobody imagined, which is how a privacy boundary leaks | C:Low; U:Low; S:Medium; F:Medium; Overall:Low | FIXED | The forbidden list is now explicitly labelled a TEST CORPUS, not the implementation strategy; E-04 requires the allowlist direction with the reason in the module docstring; the gate adds an explicit stop condition ("if you find yourself filtering known-bad keys rather than passing known-good ones, stop") |
| PR-035 | MEDIUM | UNDER-SCOPE | G. executability; honest documentation | plan claimed "No open questions"; Findings required a salt with no location; E-02-as-authored named "locking" with no contention behavior; `platform_lock` docstring on the single blocking caller; `.aw/.gitignore` `records/runs/` | **"NO OPEN QUESTIONS" HID TWO UNMADE DECISIONS**, both of which an executor would have had to invent at implementation time: where the hash salt lives (a storage choice with a leak dimension) and what happens when the cache lock is BUSY (a choice between a recorded skip and becoming the package's second blocking caller) | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | Both recorded as OQ-01 and OQ-02, `Blocking: no`, RESOLVED from repository evidence with the reasoning stated (see D-2 and D-3). E-04 must document the salt contract, E-05 must implement the skip, V-05 must paste it. New F-9 |
| PR-036 | MEDIUM | IN-SCOPE | Evidence accuracy; G. executability | front matter of Orders 07 (`6eq3oq`, offline SPA and report bundle) and 08 (`mm5p3v`, `aw runs analyze` and query); Order 01 E-01's four reserved subpaths | **THE DEFERRED SECTION DEFERRED TO ITEMS THAT DO NOT MATCH.** It said "cache retention CLI and snapshots are Orders 07 and 08"; measured, 07 is the SPA and 08 is the query CLI, neither is a retention CLI, and `analytics/snapshots/` is a namespace RESERVED by Order 01. Deferring to a non-existent item defers to nobody | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | All three Deferred bullets corrected with the real ids and responsibilities, noting Order 08 is the surface that RENDERS E-03's decisions (making that shape a contract) and Order 09 owns export-time sanitization; if retention is genuinely unowned, the plan now says to raise it rather than assert it. New F-2 |
| PR-037 | MEDIUM | UNDER-SCOPE | G. executability | plan gate as authored (two sentences); Order 01's review record naming the identical omission | **THE GATE CARRIED NO EXECUTION CONTRACT**: no scope fence, no path-scoped-commit / never-push rule, no paste-actual-output honesty rule, no lifecycle-move instruction, and no statement of the dependency posture. The same gap was found and fixed in this Set's Order 01, so it is a Set-wide authoring pattern the eight unreviewed siblings will likely share | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Full contract added: approval requirement plus the `executed:xbwq8n` dependency and the three plans depending on this one; a scope fence naming the six specific prohibitions (no composed path, no raw `filelock`/`fcntl`, no second sanitizer, no weakening of `FORBIDDEN_WORKER_PATH_HINTS`, no Order-05 parsing, no Order-08 CLI) with the finalize `--scope-reason`/`--scope-ack` mechanics; path-scoped commit and never-push; the hard honesty rule; re-locate-by-symbol; and the two most-important-item notes. New F-6 |
| PR-038 | LOW | IN-SCOPE | C. architecture | Order 01 `xbwq8n` review record (literal at SIX live sites; relocatable records root); Order 01 E-01 expected outcome | THE GOAL WROTE THE CACHE PATH AS PROSE WITHOUT NAMING THE RESOLVER, so an executor could compose `<repo>/.aw/records/runs/analytics/...` by hand. That is the exact literal whose duplication Order 01 exists to remove, and it would place the cache wrong for any non-`repository` `records_backend` | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | Goal now requires resolution through Order 01's `state_root` plus the `analytics/cache/` constant and `path_is_within_analytics`, with the six-site measurement cited; a conventions bullet records that Order 01 owns the path and that `worktree_lease.FORBIDDEN_WORKER_PATH_HINTS` already makes analytics worker-forbidden (so the cache is never written from a lane). New F-5 |
| PR-039 | LOW | IN-SCOPE | E. testing; evidence accuracy | bare `python3 -m pytest` at `f6a71427` -> `2 failed, 5655 passed, 3 skipped, 2 xfailed`; the two node ids | The plan required a bare suite run but recorded NO baseline, so an executor meeting two pre-existing failures could not tell them from its own. Both are pinned to the live mutable plan corpus (`test_orchestrator_retirement::RealRepositorySets`, and `test_plan_readiness::ApprovalGateRealCorpusTests::test_no_pending_plan_is_refused_on_a_verdict_today`, the latter red because a sibling plan legitimately carries a negative review verdict) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Measured baseline recorded with both node ids named and attributed as pre-existing, plus the compare-node-ids-not-totals rule and the empty-delta criterion; V-06 requires the executor re-measure rather than trust the recorded numbers |
| PR-040 | LOW | IN-SCOPE | Presentation | `grep -n '\\\`'` -> lines 23, 44, 46, 78 before the fix; Order 01's review recorded six of the same | FOUR ESCAPED BACKTICK PAIRS RENDERED LITERALLY, showing backslashes instead of code spans in the Goal, two conventions bullets and the validation section. Same defect and same shared authoring pipeline as Order 01 | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | All four unescaped; the only remaining occurrence is inside F-7, which quotes the defect deliberately. New F-7 |
| PR-042 | MEDIUM | UNDER-SCOPE | B. privacy; E. testing | `aw sanitize --agent` -> 2 findings (`home-path`, `handle`) at this plan file after my own edit, then clean after rewording; `local_leaks.py:16` ("Sensitive literals are assembled from fragments in the engine module, never here") | **A CANARY IS ITSELF A LEAK, DEMONSTRATED ACCIDENTALLY ON THIS REVIEW.** Writing the measured detector result into the plan with its literal inputs made the sanitizer FAIL on the plan file. E-06 seeds exactly such canaries into fixtures, so the same hazard applies to the test corpus: a committed set of real-shaped secrets is a leak that ships, and the plan said nothing about how the seeds are stored or that the test tree must also be scanned | C:Low; U:Low; S:Medium; F:Low; Overall:Low | FIXED | My own leak reworded and re-verified clean. E-06 now forbids committing canaries as literals, requires generating them at test time or assembling them from fragments as the detection engine does with its own patterns, and requires the sanitizer be run over the TEST tree as well as the cache. New F-10 |
| PR-041 | LOW | IN-SCOPE | Spec sync | `kw5y2s` Section 3.2 (`state/runtime/cache/`, "Fast indexing and search cache"), `- Status: approved`; Order 01's review establishing `kw5y2s` fixes `runs` only as a traversal exclusion | AN APPROVED SPEC ENUMERATES A `state/runtime/cache/` CLASS while this Set sites its cache under the runs root, and the plan's spec-sync section did not mention it. The siting is defensible and is Order 01's decision, but an executor discovering the overlap mid-implementation might relocate the cache or edit the spec | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Spec-sync section now states the tension, why the runs-root siting is right (the analytics tree describes the run corpus and inherits its gitignored disposability, whereas `state/runtime/` is workspace control state), that no amendment is forced, that `kw5y2s` is IMMUTABLE here because it is approved and no spec file is declared in `Scope-Paths`, and that a genuine conflict is a STOP-and-raise rather than a unilateral relocation |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Split the three E-items, or accept them since the lint passes? | SPLIT into six, and record that the count-based lint cannot clear conceptual density | Accept the authored three, rejected because E-02 named six deliverables across four test surfaces and the controlling workflow states explicitly that a passing count-based size lint does NOT clear right-sizing. Split into separate child PLANS, rejected because the cohesion argument is real: every persisted fact must cross ONE boundary, so the projector and the cache validity belong in one plan even though they are not one item | measured all ten children at exactly 3 E-items; `e_item_density_advisory` returned `None` for each; plan-review's own right-sizing diagnostics (multiple deliverables, multiple independent test-surfaces, executable as separate passes) all answer YES for E-02 | yes |
| D-2 | Where does the hash salt live? | The gitignored analytics subtree, beside the cache, per-box, never committed, correlation scope of one box and one cache generation | `.aw/config/local.json`, rejected because it is a user-facing configuration surface the setup wizard manages and a cryptographic salt is not a setting a human should edit. A durable salt outliving the cache, rejected because that is precisely what enables cross-submission correlation without consent, and the cache is disposable by this plan's own convention so a rebuilt cache SHOULD get fresh identifiers. Leaving it unspecified, rejected because an executor would then choose somewhere possibly shareable | `.aw/.gitignore` carries `records/runs/`, so anything beneath it is untracked by construction; the plan's own disposability convention; Findings' requirement that identifiers not correlate across submissions absent explicit opt-in, with Order 09 owning that opt-in | yes |
| D-3 | On lock contention, skip or wait? | SKIP with a recorded machine-readable reason | Wait (`blocking=True`), rejected on the lock module's own documented rule that `project_registry.save_registry` is the ONLY permitted blocking caller and that "an accidental block would HANG a driver rather than fail it"; an analytics cache is recomputable, so a skip costs one rebuild while a hang costs the run. Skip SILENTLY, rejected because that is indistinguishable from a hit; E-03's `skip` decision with a reason is what makes the choice safe | `platform_lock.py` docstring, "BLOCKING IS OPT-IN AND HAS EXACTLY ONE CALLER"; E-03's existing hit/miss/rebuild/skip requirement | yes |
| D-4 | Is the shipped leak sanitizer the right verification oracle, or is a hand-written canary list enough? | Use the shipped detector AS THE INDEPENDENT CHECK, and require a CONTROL run alongside it | Hand-written substring assertions only, rejected because they drift from the detector and cannot catch an unseeded class. Replace the allowlist projector with the detector, rejected because a detector is a denylist by nature and cannot be the write-side guarantee. Require the detector with no control, rejected because a clean report is then indistinguishable from a detector that was not looking, which is the same shape of false assurance as an always-empty delta | measured `scan_text` returning `home-path` and `handle` at `fail` on raw canaries; `local_leaks.py` docstring stating the single-engine intent | yes |
| D-5 | The approved spec names `state/runtime/cache/`. Relocate the cache, amend the spec, or record the tension? | RECORD the tension, keep the runs-root siting, and forbid both a unilateral relocation and any spec edit | Relocate to `state/runtime/cache/`, rejected because the analytics tree describes the local run corpus and inherits its disposability, and because the namespace is Order 01's decision on which nine plans depend. Amend `kw5y2s`, rejected because it is `approved` (a plan-time edit would invalidate the human attestation) and this plan declares no spec file in `Scope-Paths`. Say nothing, rejected because an executor meeting the overlap would have to decide alone | `kw5y2s` Section 3.2 and `- Status: approved`; Order 01's review establishing that `kw5y2s` fixes `runs` only as a traversal exclusion and says nothing about an `analytics/` child | yes |
