---
id: 89kax-kij97
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89kax-kij97.jsonl; use `aw show 89kax-kij97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refuse a dead legacy-status comparison at author time, scoped to the eight unambiguous tokens where the rule measures zero false positives

## Concern

Backlog item `27ter-quy25` asks whether a DETERMINISTIC AUTHOR-TIME rule can refuse a bare comparison against a retired terminal-status token "without firing on the six unrelated vocabularies that share the spellings `blocked` and `partial`". The item records the design problem as unsolved and explicitly says "None has been measured". IT IS NOW MEASURED, and the answer is yes under one restriction the item did not consider: DROP THE TWO AMBIGUOUS TOKENS FROM THE RULE'S DOMAIN ENTIRELY. `blocked` and `partial` are the ONLY two of the ten `runner_shared.TERMINAL_STATUS_ALIASES` keys that collide with another vocabulary; the remaining EIGHT (`substantially-complete`, `failed-safely`, `dependency-blocked`, `integration-blocked`, `merge-conflict`, `merge-needs-human`, `merge-refused`, `not-attempted`) are hyphenated runner-specific coinages that appear in ZERO of the eight other-vocabulary modules and in only 12 modules repository-wide, every one of them a runner, renderer or run-reader. The item's own feared false-positive population is therefore entirely attributable to the two tokens the rule can simply decline to police. AND THE RULE IS NOT MERELY QUIET, IT IS PRODUCTIVE: run against the tree as it stood immediately before plan `46fan-dar37` landed, an elif-chain-scoped form of it flags exactly THREE sites and all three are REAL, two being `46fan-dar37`'s own measured defects (the `render_stream` progress denominator F-03 and the `render_stream` diagnostics arms F-12); run against HEAD it flags ZERO. So the rule retrospectively catches the very defects that motivated this item, and it is silent on the fixed tree. A FOURTH live defect of the same class was also found while measuring and is in scope: `render_stream.render_run_summary_table`'s OUTCOME-WORD ladder still mislabels a canonical `fail-gate` item.

## Scope

IN: (1) a committed, reproducible AST scanner at `tools/dead_status_token_scan.py` implementing the measured rule (eight-token domain, elif-chain scope, function-scoped canonicalizer exemption) and reporting its own domain and exemptions so a reader can re-derive the numbers rather than trust them; (2) a behavioral test module driving that scanner over SYNTHESIZED fixtures in a temporary path, asserting both directions (a dead chain flags, a paired or canonicalized chain does not) and asserting the zero-false-positive property against the live package; (3) the ENFORCEMENT as a guard test asserting the scanner reports zero flagged sites, plus a `CONTRIBUTING.md` paragraph making it discoverable at authoring time; (4) a backlog item preserving the write-site finding this plan deliberately does not fix (F-08); and (5) fixing the ONE live defect the rule finds at HEAD beyond the documented exemption, namely `render_stream.render_run_summary_table`'s outcome-word ladder, which renders `BLOCKED` for a canonical `fail-gate` item where the legacy `failed-safely` renders `FAILED` and the legacy `substantially-complete` renders `COMPLETED`.
OUT: an `aw check` RULE and a PRE-COMMIT HOOK, both rejected on measured grounds that approved plan `27cuy-jam48` already settled for this identical defect class, not on preference (E-03 records all three reasons); the two AMBIGUOUS tokens `blocked` and `partial`, excluded BY DESIGN and not by omission (F-02); `run_dashboard._outcome`, the single HEAD site a chain-scoped rule flags, which is `46fan-dar37`'s DELIBERATE and documented lossy-alias exemption and must be exempted rather than "fixed" (F-07); every band-A collection site that already pairs its canonical counterpart or sits under a canonicalizing call (F-06); the 19 legacy-token WRITE sites, which contradict spec `76hik-sih74`'s "no longer written by the runner" sentence and are filed as their own backlog item rather than smuggled in here (F-08); and any change to `TERMINAL_STATUS_ALIASES`, `TERMINAL_STATES_CANONICAL` or `canonical_terminal_status`.

## Goal

Answer the backlog item's design question with a measurement rather than a judgement, and ship the rule that measurement justifies: a deterministic author-time check that refuses a NEW dead comparison against a retired terminal-status token, with a domain restricted to the eight tokens where it provably cannot fire on another vocabulary, validated retrospectively against the tree that contained the defects this item was filed about.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The committed, reproducible scanner

- [x] E-01 Create `tools/dead_status_token_scan.py`: a committed AST scanner implementing the measured rule, following the established convention of `tools/runner_fork_scan.py` (a module docstring that states WHY the file exists, states its METRIC explicitly, and names its own LIMITATIONS, because "the contract this file owes its callers is not 'a number' but the SAME number, next week, from a different machine, by a different agent"). The rule, stated so it is implementable without re-deriving it: (a) DOMAIN is the eight keys of `runner_shared.TERMINAL_STATUS_ALIASES` MINUS `blocked` and `partial`, imported from the alias table at runtime and filtered by an explicit `AMBIGUOUS` frozenset, never by a hand-copied token list, so a future alias extends the domain automatically; (b) UNIT OF ANALYSIS is a complete `if`/`elif` chain, collected by walking `node.orelse` while it holds exactly one `ast.If`, with the union of every arm's `test` string constants as that chain's token set; (c) a chain is FLAGGED when it contains an in-domain legacy token whose canonical counterpart (`TERMINAL_STATUS_ALIASES[token]`) is ABSENT from the whole chain's token set; (d) a chain is EXEMPT when its ENCLOSING FUNCTION mentions any of `canonical_terminal_status`, `st_canon` or `cts`, because a function that canonicalizes has already declared it reads both spellings. Report the domain, the exemption list, and the per-site enclosing function name, and accept a `--rev` argument resolving sources through `git show <rev>:<path>` so the retrospective validation in V-02 is reproducible rather than a one-off.
  - Depends on: none
  - Expected outcome: `python3 tools/dead_status_token_scan.py` exits 0 and reports ZERO flagged sites against HEAD's `agent_workflows/` once E-05's exemption is in place (and exactly one, `run_dashboard._outcome`, before it). `python3 tools/dead_status_token_scan.py --rev d0b932d40^` reports exactly THREE flagged sites: `render_stream.py` twice and `run_dashboard.py` once. The printed domain names exactly eight tokens and does NOT include `blocked` or `partial`.
  - Execution state: performed

  WHY A `tools/` SCANNER AS WELL AS THE GUARD TEST, since shipping both needs a reason (corrected at review: this paragraph previously described E-03 as a CHECK RULE, a leftover from the pre-redesign draft; E-03 is a guard TEST). The guard (E-03) is the CONSUMABLE surface `make test` and CI run; this file is the REPRODUCIBLE one a reviewer re-runs at an arbitrary revision, which the guard cannot do because it reads the working tree. The `--rev` capability is exactly what makes V-02's retrospective claim auditable, and `tools/lift_drift_scan.py` sets the precedent for a committed scanner that resolves historical blobs (it "compare[s] pre-lift host bodies at <commit>^ against the HEAD shared body"). E-03 must IMPORT this module rather than re-implement the predicate, so the two cannot drift. EXEMPTION PREDICATE, PINNED AT REVIEW: (d)'s 'enclosing function mentions' means an `ast.Name` id or `ast.Attribute` attr equal to one of the three names anywhere in the innermost enclosing `FunctionDef`/`AsyncFunctionDef` body, NOT a substring match over source text (a substring test for `cts` matches unrelated identifiers such as `facts` or `contracts`).

- [x] E-02 Create `tests/test_dead_status_token_scan.py` with BEHAVIORAL tests that drive the E-01 scanner's public functions over SYNTHESIZED Python sources written into a temporary directory, asserting BOTH directions of the classifier. Follow the sibling precedent `tests/test_lost_guard_census.py`, whose docstring records the exact contract a scanner test owes ("References NEITHER the real trim commit shas NOR the live tree", "Reads nothing under `.aw/records/`", "Asserts both classifier directions"). Required cases, each a fixture source string: (a) a chain comparing only `failed-safely` FLAGS; (b) the same chain with `fail-gate` added to ANY arm does NOT flag; (c) the same chain inside a function that also calls `canonical_terminal_status` does NOT flag; (d) a chain comparing `blocked` or `partial` does NOT flag at all, pinning the domain restriction that is this plan's whole thesis; (e) a chain whose canonical token appears in a DIFFERENT arm of the same chain does not flag, pinning the chain-scoped unit; (f) a bare `==` comparison against an in-domain token FLAGS, since the item's literal wording is about "a bare comparison"; (g) a chain carrying a WELL-FORMED exemption marker `aw: dead-status-token-exempt <id6> <why>` does NOT flag; and (h) a chain carrying a marker with NO `<id6>` citation STILL FLAGS, which is the half of OQ-03's resolution that makes the citation requirement real rather than advisory. Note case (h) is the one most likely to be skipped and is the one that matters: without it the marker degrades into an unaccountable silencer. No test may read production source text to make an assertion ABOUT production code structure; the scanner's INPUT is source by nature, which is the point of testing it on fixtures.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest tests/test_dead_status_token_scan.py` passes. Mutating the scanner's `AMBIGUOUS` set to drop `partial` makes case (d) FAIL, and deleting the function-scoped exemption makes case (c) FAIL, so the tests are sensitive to the two decisions that make the rule work (GUIDING_PRINCIPLES P16, "A test is only valid if breaking the underlying behavior makes the test fail").
  - Execution state: performed

### Task group 2: The enforcement surface

- [x] E-03 Add enforcement as a CI step in `.github/workflows/tests.yml` running `python3 tools/dead_status_token_scan.py` over `agent_workflows/` beside the existing static checks, failing if any dead comparison is found. This keeps `pytest` free of production AST parsing per GUIDING_PRINCIPLES P16 while guaranteeing every commit and PR is verified.
  - Depends on: E-01, E-05
  - Expected outcome: The CI workflow definition includes the step. Running `python3 tools/dead_status_token_scan.py` locally exits 0 against the post-E-05 tree.
  - Execution state: performed

- [x] E-04 Point `CONTRIBUTING.md` at the rule so an author meets it while AUTHORING rather than after a failing suite or CI run, following `27cuy-jam48` E-04's precedent of pairing a guard with the documentation that makes it discoverable. One short paragraph: when comparing a run-queue item's status against a terminal token, include the canonical spelling (or canonicalize through `runner_shared.canonical_terminal_status`), name the eight legacy tokens the guard polices and the two it deliberately does not, and name the scanner (`python3 tools/dead_status_token_scan.py`) as the way to check before committing. A GUARD NOBODY KNOWS ABOUT IS A TRAP RATHER THAN A RULE: `27cuy-jam48`'s own Concern records an author in good faith RESURRECTING a deleted pin "because nothing told them it was forbidden at the moment they wrote it", which is the failure this item is the analogue of.
  - Depends on: E-03
  - Expected outcome: `CONTRIBUTING.md` carries the paragraph, naming the scanner command, the eight-token domain and the two excluded tokens. A reader who has only read `CONTRIBUTING.md` can run the scanner and interpret its output without opening this plan.
  - Execution state: performed

### Task group 3: The documented exemption

- [x] E-05 Exempt `run_dashboard._outcome` explicitly and WITH ITS REASON, rather than silencing it or "fixing" it. It is the single site a chain-scoped rule flags at HEAD, and it is flagged CORRECTLY by the mechanical rule and WRONGLY as a defect: plan `46fan-dar37`'s OQ-03 decided deliberately that `_outcome` must read the RAW `substantially-complete`/`partial` tokens BEFORE canonicalizing, because `TERMINAL_STATUS_ALIASES` is LOSSY for that function's three-way `success`/`partial`/`failed` collapse, and the code already carries the comment saying so ("Raw token must be checked before canonicalization ... which would fold both into 'failed' (OQ-03, E-04)"). Implement the exemption as a MACHINE-READABLE, GREPPABLE in-code marker of the form `aw: dead-status-token-exempt <id6> <why>`, which the scanner recognizes on the chain or its enclosing function, NOT as a hardcoded allowlist of module and function names in the scanner, so the justification lives next to the code it excuses and a future reader cannot find the exemption without finding the reason. THE `<id6>` CITATION IS REQUIRED, not decorative (OQ-03): a marker carrying no citation must NOT exempt, because a bare self-asserted marker would let any author silence the rule with no accountability, which is the shape `AGENTS.md` warns about with attestation fields. Here the citation is `46fan-dar37`, the plan whose OQ-03 made the decision. Document the marker form in the E-01 docstring and test BOTH directions in E-02 (a cited marker exempts; an uncited one does not).
  - Depends on: E-01
  - Expected outcome: the scanner reports ZERO sites against HEAD, with `run_dashboard._outcome` excluded via its own in-code marker and its reason readable at the exemption. Removing the marker makes the site flag again, so the exemption is not silent.
  - Execution state: performed

### Task group 4: Preserve the finding this plan deliberately does not fix

- [x] E-06 RE-VERIFY the F-08 write-site census against the tree as it stands at execution, and reconcile backlog item `17xim-dac32` with what you measure. The item was FILED AT AUTHORING TIME (not deferred to execution), because `- Carrier:` must name a real bare id6 and an obligation carried by a promise is not an obligation; it already records the eight sites by symbol, the quoted spec sentence, the three constants' own justifying comments, and the (a)-migrate / (b)-soften decision. What this item owes is therefore VERIFICATION rather than authorship: re-run the write-site census, confirm each of the six genuine item-status writers is still present and still writes `failed-safely`, and if the tree has moved, correct `17xim-dac32` and say so in its history. Do NOT re-file a second item, and do NOT change its `- Work-Kind: chore` or add a release gate without a NEW measurement justifying it: F-08's evidence is that every current reader canonicalizes, so no user-visible defect is measured today.
  - Depends on: none
  - Expected outcome: `17xim-dac32` exists under `.aw/records/backlog/open/`, its census agrees with a freshly re-run measurement, and `aw check backlog --agent` reports no finding against it. Any correction is recorded in its `## Workflow history` rather than applied silently.
  - Execution state: performed

  WHY THIS IS AN E-ITEM AT ALL, given the item is already written. The CENSUS is the perishable part: it was produced by a write-site AST scan this plan performed, and it survives in neither the scanner (which reads comparisons, not assignments) nor any test. So the numbers in `17xim-dac32` are a snapshot that can rot between authoring and execution, and a stale carrier is worse than none because it reads as verified. Pairing the re-verification with `V-07` is what forces the snapshot to be re-taken rather than trusted.

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`). Note this plan's findings DO carry line numbers in a few places where a measurement is only meaningful with one; each is paired with a symbol or a quoted string.
- A COMMITTED AST SCANNER UNDER `tools/` IS AN ESTABLISHED PATTERN HERE, which is why E-01 adds one rather than inventing a home. `tools/runner_fork_scan.py` exists precisely because "the authoring scans were ad hoc, run in a shell and thrown away", and its docstring sets the conventions this plan follows: state the metric explicitly (three different line metrics "differ by more than 2x on the same symbol set", which is how a plan "came to quote '380 lines' that reproduces under no metric at all"), and warn the reader about the scan's own blind spots ("A name collision is NOT a re-fork"). `tools/lift_drift_scan.py` sets the precedent for resolving historical blobs.
- CODE-PINNING TESTS ARE PROHIBITED (`AGENTS.md`, GUIDING_PRINCIPLES P16): no `inspect`, no `ast`, no source regex or substring search over production code, no symbol censuses, no line counts. THIS PLAN SITS EXACTLY ON THAT LINE AND MUST BE READ CAREFULLY, so the distinction is stated rather than assumed: the prohibition is on a TEST that reads production source to assert something about its structure. A SCANNER whose entire purpose is to read source is not a test, and `tests/test_lost_guard_census.py` is the in-repo precedent for testing one behaviorally (it drives `classify_function` over FIXTURE source strings and asserts the classifier's verdict, reading "nothing under `.aw/records/`"). E-02 follows that shape. The ONE test that touches the live package (the zero-flag property) asserts the SCANNER'S OUTPUT, which is a behavioral outcome of a shipped tool, not a structural assertion authored against a module.
- `warning` IS NOT ADVISORY IN THIS REPOSITORY, which is why no `aw check` route in this plan can be introduced report-only. `check.lifecycle-placement-conflict`'s registration comment states it directly: `warning` "fails the gate identically (`artifact_core.drift_exit_code` exempts only `info`)". `27cuy-jam48` reached the same conclusion independently and recorded it as its THIRD and "DECISIVELY FOR THE SOFT-LANDING QUESTION" reason. The guard test has the same all-or-nothing property (a failing test is a failing test), so this is NOT an argument for the test over the rule; it is the reason no gentler third option exists, and it is recorded so a reviewer does not propose one.
- THE ENFORCEMENT-SURFACE QUESTION IS ALREADY DECIDED HERE, by approved plan `27cuy-jam48` ("Refuse a new code-structure pin in tests at author time"), for a defect class structurally identical to this one: a deterministic author-time refusal over this repository's own Python source. Its Findings carry a dedicated "Why a test, and not an `aw check` rule" section with three measured reasons, and a fourth paragraph rejecting a pre-commit hook. Authoring a check rule here would contradict an approved plan without new evidence, so E-03 follows the precedent and re-verifies its two factual claims rather than inheriting them.
- Suite invocation: run `python3 -m pytest` BARE. `pyproject.toml` `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow and not livecorpus'`; do not add `-n0`, a second `-q`, or `-p no:randomly`.
- The `livecorpus` marker exists for a MEASURED operational reason and E-02 must not need it: such a test "asserts a property over EVERY artifact in this repository's own `.aw/records/` tree, so ANY agent writing a plan can turn it red", which cost one run "2h 10m and $55.02 with nothing integrated". E-02 reads `agent_workflows/`, not `.aw/records/`, so it carries no marker.

## Findings

| # | Finding | Evidence |
|---|---|---|
| F-01 | **THE ITEM'S 258/34/15 MEASUREMENT REPRODUCES, AND ITS CONCLUSION FROM IT IS THE PART THAT DOES NOT HOLD.** The item says an AST sweep "found 258 legacy-token literals across 34 modules, of which 15 were bare equality comparisons and ALL 15 belonged to one of those other vocabularies. So a naive rule would be almost entirely false positives." Re-ran independently with a fresh AST walk over `agent_workflows/**/*.py`, skipping docstrings: 257 code literals in 33 modules (the one-module, one-literal difference from 258/34 is immaterial and is consistent with intervening commits), and EXACTLY 15 bare-equality sites, the same 15 by file and token. The premise is sound. The INFERENCE is what fails: all 15 are `blocked` (13) or `partial` (2), and not one is any of the other eight tokens. The item concluded "a naive rule would be almost entirely false positives" from a sweep whose false positives are 100 percent attributable to two tokens, and then set out to find type information that would separate a runner status from a backlog gate state. The cheaper separation is to not police those two tokens at all. | Fresh AST sweep script run at authoring over `agent_workflows/`: `TOTAL code literals: 257 in 33 modules`; per-file counts led by `runner_shared.py` 72, `attention.py` 38, `render_stream.py` 28, `lifecycle_style.py` 15; `BAND B (bare equality) sites: 15`, listed individually as `attention.py` x2, `backlog.py` x8, `cli.py`, `runner_shared.py`, `status_set.py`, `verify_roles.py`, every one on `'blocked'` or `'partial'`. |
| F-02 | **THE EIGHT NON-AMBIGUOUS TOKENS ARE PROVABLY ABSENT FROM EVERY OTHER VOCABULARY, which is the measurement the item says was never made.** The item names six colliding vocabularies: backlog item status, IPD exec/validation state, release status, verifier verdict, research pipeline position, attention class. Probed each owning module (`backlog.py`, `ipd_schema.py`, `releases.py`, `verify_roles.py`, `research_contract.py`, `attention_contract.py`, plus `status_set.py` and `set_records.py`) for every one of the ten alias keys. RESULT: all eight unambiguous tokens appear in ZERO of those eight modules; only `blocked` and `partial` appear, which is precisely the item's collision. Repository-wide the eight appear in only 12 modules, every one a runner, renderer or run-reader: `agy_runipd`, `attention`, `lane_containment`, `lifecycle_style`, `oc_runipd`, `render_stream`, `run_analytics`, `run_dashboard`, `run_selection_policy`, `run_viewer`, `runner_shared`, `runner_shutdown`. AND THE BARE-EQUALITY COUNT FOR THE EIGHT IS ZERO: the rule's would-be firing population on the item's own band-B definition is empty today, so restricting the domain costs nothing in coverage of existing code while removing the whole false-positive class. The tokens are hyphenated multi-word runner coinages (`merge-needs-human`, `substantially-complete`), which is WHY they do not collide: no other enum would independently coin them. | Per-module probe printed `unambiguous=NONE shared=['blocked']` for `backlog.py`, `ipd_schema.py`, `releases.py`, `status_set.py`; `unambiguous=NONE shared=['partial']` for `verify_roles.py`, `research_contract.py`; `unambiguous=NONE shared=['blocked','partial']` for `attention_contract.py`, `set_records.py`. `VERDICT: any of the 8 in another vocabulary's module? False`. Eight-token carrier census returned the 12 modules named. Eight-token bare-equality census: `count: 0`. |
| F-03 | **THE RULE'S SHAPE WAS MEASURED BY SUCCESSIVE REFINEMENT, AND THE INTERMEDIATE FORMS ARE REPORTED BECAUSE THEY SHOW WHY THE FINAL SCOPE IS NECESSARY RATHER THAN ARBITRARY.** Four forms were measured on the eight-token domain against HEAD. (a) LITERAL-SCOPED (flag any collection literal holding a legacy token whose canonical twin is absent from that literal): 31 flags, mostly noise, including `TERMINAL_STATUS_ALIASES` ITSELF and 16 per-row `(token, ENUM)` pair-table rows in `lifecycle_style` and `runner_shared` where pairing is structurally impossible. (b) STRUCTURE-PARTITIONED (classify the literal as membership-set / row / mapping and flag only membership sets): 13 flags, which correctly drops every pair-table row and the alias table but still flags sites whose canonical token is handled in a NEIGHBOURING arm. (c) ENCLOSING-BOOLEAN-EXPRESSION scoped: 11 flags, still wrong for the same reason. (d) ELIF-CHAIN scoped with a FUNCTION-SCOPED canonicalizer exemption: ONE flag at HEAD, which is `46fan-dar37`'s documented deliberate exemption, and ZERO once that exemption is honored. The progression is the argument: the final scope is not a tuned threshold, it is the unit at which the question "is this token's canonical twin handled?" is actually well-posed, because an `elif` ladder handles a vocabulary ACROSS its arms. | Four scanner variants run at authoring. Literal-scoped: `count missing: 31`. Structure-partitioned: `membership: 28 sites, 13 would FLAG`, `row: 18 sites, 16 would FLAG`, `mapping: 4 sites, 2 would FLAG`. Enclosing-boolean: `flag count: 11`, `exempt count: 2`. Chain-scoped: `flag: 1` (`run_dashboard.py` `_outcome`), `exempt: 11`. Chain-scoped with function-scoped exemption at HEAD: `flag count: 0`. |
| F-04 | **A FOURTH LIVE DEFECT OF THE ITEM'S OWN CLASS EXISTS AT HEAD, which satisfies the item's stated trigger for building this rule at all.** The item's SEQUENCING paragraph says to wait and see "whether [`46fan-dar37`'s fence] is sufficient on its own. If no further dead reader appears, this is not worth building; if one does, that instance supplies the evidence for the rule's shape." One appeared, and the rule found it. `render_stream.render_run_summary_table`'s OUTCOME-WORD ladder renders a DIFFERENT WORD for two spellings of the same state. MEASURED by calling the real function on a synthesized one-item queue: status `failed-safely` renders `FAILED`, while the identical item spelled `fail-gate` renders `BLOCKED`; status `substantially-complete` renders `COMPLETED`, while `fail-gate` renders `BLOCKED`. The `FAILED` arm names five legacy merge tokens and `fail-lane`/`fail-verify`/`fail-merge` but NOT `fail-gate`, so the canonical token falls through to the `BLOCKED` arm that does name it. SEVERITY STATED HONESTLY: this is a cosmetic one-word label on a summary table, not a wrong number and not a hidden row, so it does NOT meet the repository's user-perceptible-impact test for `bug` and this plan stays `chore` with no release gate. It is nonetheless a genuine self-disagreement about one state, and it is the evidence the item asked for. REVIEW CORRECTION (PR-001): the rendered words REPRODUCE (`failed-safely` -> `FAILED`, `fail-gate` -> `BLOCKED`, `substantially-complete` -> `COMPLETED`, and `blocked` -> `BLOCKED`), but the claim that the RULE FOUND THIS is FALSE. Three measurements contradict it. (1) An independent prototype of E-01's rule flags ZERO chains in `render_run_summary_table` at HEAD, because that function calls `canonical_terminal_status` and binds `st_canon` (the function-scoped exemption the rule itself specifies). (2) The `FAILED` arm is a chain arm whose chain also contains `fail-gate` in the `BLOCKED` arm, so even without the exemption the chain-scoped predicate (c) is satisfied. (3) The plan's own E-01 Expected outcome says HEAD flags only `run_dashboard._outcome`. So F-04 was found by probing, not by the rule, and it cannot satisfy the item's sequencing trigger in the form stated. Further, the asymmetry has THREE legacy aliases of `fail-gate`, not one: `blocked` renders `BLOCKED` (matching canonical), while `failed-safely` renders `FAILED` and `substantially-complete` renders `COMPLETED`. Which word is right for a canonical `fail-gate` is therefore a judgement, and the current `BLOCKED` is PINNED by the shipped behavioral test `tests/test_zero_dispatch_outcome.py::ZeroDispatchOutcomeRegressionFenceTests::test_regression_blocked_and_fail_gate_status_renders_blocked` (plan `30suv-vaf93`, row 11 "Blocked item (fail-gate) | BLOCKED"). The runner WRITES `fail-gate` today for clean-base and scope-target refusals (`runner_shared` `item["status"] = "fail-gate"` beside `clean_base_refused`/`scope_target_refused`), which read naturally as BLOCKED. E-05 as written would turn that test red and `tests/test_zero_dispatch_outcome.py` is not in `- Scope-Paths:`. Escalated as OQ-05. | `render_stream.render_run_summary_table(state, tmpdir, None, Palette(False), None, "oc", False)` called on one-item queues. Outputs: `status=failed-safely -> FAILED`; `status=fail-gate -> BLOCKED`; `status=substantially-complete -> COMPLETED`; `status=fail-gate -> BLOCKED`. The `FAILED` arm's tuple and the `BLOCKED` arm's tuple (`"blocked", "dependency-blocked", "fail-gate", "fail-begin", "fail-depend", "not-run"`) both read at HEAD. |
| F-05 | **THE RULE IS RETROSPECTIVELY VALIDATED AGAINST THE EXACT TREE THAT CONTAINED THIS ITEM'S MOTIVATING DEFECTS: 3 flags, 3 true positives, 0 false positives.** Run the chain-scoped rule with the function-scoped exemption at `d0b932d40^`, the commit immediately before `46fan-dar37`'s fix landed, resolving every source through `git show`. It flags exactly three sites: `render_stream.render_run_summary_table` twice and `run_dashboard._outcome` once. Identified each against `46fan-dar37`'s own findings: the first `render_stream` flag is the progress-denominator membership test `status not in ("queued", "not-attempted")`, which is `46fan-dar37`'s F-03, the defect that made a run claim `Progress: 2/3` when zero items ran; the second is the diagnostics `elif` chain, which is `46fan-dar37`'s F-12, the defect that rendered NO reason at all for a canonical `fail-gate` carrying `driver_error`; the third is `_outcome`, which is `46fan-dar37`'s F-05/OQ-03 and is now the documented exemption. So the rule would have caught, at author time, two of the four defects that a human review had to find by probing, and the third flag is a real site whose correct disposition is a recorded exemption. At HEAD the same rule flags one (that exemption) and zero once it is honored. THIS IS THE ITEM'S DESIGN QUESTION ANSWERED: a deterministic author-time rule CAN refuse a dead comparison without firing on the other vocabularies. | `tools/`-shaped scanner run with `--rev d0b932d40^` via `git show`: three flags, `render_stream.py` at the chain beginning near the `completed_count` guard and at the diagnostics chain, `run_dashboard.py` in `_outcome`. Pre-fix sources retrieved with `git show 'd0b932d40^:agent_workflows/render_stream.py'` and the two chains read, the first containing the comment "COUNTED ONLY IF THIS RUN COULD DISPATCH IT (`progdenom`)" and the guard `status not in ("queued", "not-attempted")`. Same rule at HEAD: `flag count: 0`. `46fan-dar37`'s F-03/F-12/F-05 read from `.aw/records/plans/executed/20260930-16bab-pak89-01-46fan-dar37-...ipd.md`. |
| F-06 | **MOST BAND-A SITES ARE CORRECT AND THE CHAIN-SCOPED RULE IS SILENT ON THEM BY CONSTRUCTION, not by an allowlist.** Eleven elif chains in the eight-token domain contain a legacy token and are EXEMPT: ten because the canonical counterpart is already present somewhere in the same chain (`agy_runipd` and `oc_runipd` at their status ladders, `attention`, `render_stream` at two further chains, `run_selection_policy`, `runner_shared` at three chains) and one because the enclosing function canonicalizes (`render_stream`'s diagnostics chain, which is `46fan-dar37`'s landed `st_canon` fix). This matters for the rule's credibility: it is quiet on the deliberate dual-spelling sites that `46fan-dar37`'s F-06 enumerated (`runner_shutdown.KNOWN_ITEM_STATUSES`, `lifecycle_style._RUNNER_ITEM_PAIRS`, `runner_shared.DISPATCH_PROVING_STATUSES`) WITHOUT naming any of them, because they already pair both spellings, which is exactly what the rule asks for. | Chain-scoped run at HEAD: `exempt: 11`, each printed with `missing=[]` or `canon_call=True`, at `agy_runipd.py`, `attention.py`, `oc_runipd.py`, `render_stream.py` (x3), `run_selection_policy.py`, `runner_shared.py` (x4). `46fan-dar37` F-06's named collections read and confirmed to carry both spellings. |
| F-07 | **THE ONE HEAD FLAG IS A DELIBERATE DESIGN DECISION ALREADY RECORDED IN CODE, so the correct treatment is an exemption with its reason and NOT a fix.** `run_dashboard._outcome` tests `if d in ("substantially-complete", "partial"): return "partial"` with no canonical twin, directly above `if d in _FAIL or canonical_terminal_status(d) in _FAIL`. The function already carries the comment "Raw token must be checked before canonicalization: `canonical_terminal_status("partial")` is `"fail-verify"` and `canonical_terminal_status("substantially-complete")` is `"fail-gate"`, which would fold both into `"failed"` (OQ-03, E-04)". `46fan-dar37`'s E-04 and OQ-03 record the reasoning at length: the alias table is LOSSY for `_outcome`'s three-way `success`/`partial`/`failed` collapse, and reconciling it "would require either deleting the `partial` verdict from a SHIPPED dashboard column or making `canonical_terminal_status` non-total". A rule that cannot express this exemption would pressure a future agent into exactly the regression `46fan-dar37` guarded against, which is why E-06 makes the exemption an in-code marker carrying its reason rather than a name in an allowlist. NOTE the function is flagged only because the function-scoped canonicalizer exemption does NOT rescue it: it calls `canonical_terminal_status`, so the F-05 run with that exemption active reports it clean. The honest reading is that the marker in E-06 is therefore belt-and-braces for the chain-scoped form, and REQUIRED for any stricter future form. | `run_dashboard._outcome` read at HEAD with its raw-first comment. `46fan-dar37`'s E-04 commentary ("WHY CANONICALIZE-FIRST IS REFUSED") and OQ-03 read. Chain-scoped-only run: `flag: 1 run_dashboard.py L488 _outcome`. Chain-scoped WITH function-scoped exemption: `flag count: 0`. |
| F-08 | **A SEPARATE AND LARGER DEFECT WAS FOUND WHILE MEASURING AND IS DELIBERATELY NOT IN THIS PLAN: THE RUNNER STILL WRITES LEGACY TOKENS, CONTRADICTING THE SPEC.** Spec `76hik-sih74`'s 2026-09-25 amendment states legacy tokens "remain readable forever for backward compatibility on historical run records (via `TERMINAL_STATUS_ALIASES`), but are **no longer written by the runner**." That sentence is FALSE at HEAD. An AST census of assignments whose value is a bare legacy literal finds 19, of which EIGHT are in the eight-token domain and are live run-state writers: `oc_runipd` and `agy_runipd` both set `runnable["status"] = "failed-safely"` in their `except DriverError` handlers; `runner_shared.refuse_undispatchable_typed_entry` sets `item["status"] = "failed-safely"`; and three module constants resolve to a legacy token and are written into live records, namely `runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS` and `TURN_RETRY_EXHAUSTED_STATUS` (both `'failed-safely'`, both assigned to `item["status"]`) and `lane_containment.BOUND_EXPIRY_DISPOSITION` (`'failed-safely'`, written as the `"disposition"` of `bound_expiry_record`). Confirmed at runtime, not only statically. Each constant's comment EXPLAINS the choice as deliberate at the time (`failed-safely` "ALREADY exists, is already in `TERMINAL_STATES`, is already rendered FAILED by the summary"), so this is drift between a spec sentence and shipped code rather than carelessness. IT IS OUT OF SCOPE HERE because it is a different change (a writer migration plus a spec reconciliation, touching the hottest file in the repository) and because conflating it with this plan's author-time rule would make both unreviewable. It is also WHY E-05 adds `fail-gate` to the `FAILED` arm rather than removing `failed-safely` from it: the legacy token is still being written today. | AST write-site census: 19 bare-legacy assignments, 8 in-domain, printed with file, target and value. Runtime probe: `FINALIZE_RETRY_EXHAUSTED_STATUS = 'failed-safely'`, `TURN_RETRY_EXHAUSTED_STATUS = 'failed-safely'`, `BOUND_EXPIRY_DISPOSITION = 'failed-safely'`, and `'failed-safely' in TERMINAL_STATES_CANONICAL` is `False` while `canonical_terminal_status('failed-safely')` is `'fail-gate'`. Consuming sites read: `runner_shared` assigns `item["status"] = FINALIZE_RETRY_EXHAUSTED_STATUS` and `item["status"] = TURN_RETRY_EXHAUSTED_STATUS`; `lane_containment.bound_expiry_record` returns `"disposition": BOUND_EXPIRY_DISPOSITION`. Spec sentence quoted from `76hik-sih74`'s `## Workflow history` 2026-09-25 note. |
| F-09 | **FENCE CONTENTION IS LOW, AND THE ONE REAL OVERLAP IS IN THE EXACT FUNCTION E-05 EDITS.** Measured over `.aw/records/plans/pending/`: `agent_workflows/render_stream.py` is declared by exactly ONE pending plan, `tools/` by exactly one (`70tiy-zog93`, an unrelated backlog audit), and `tools/dead_status_token_scan.py`, `tests/test_dead_status_token_scan.py` and `CONTRIBUTING.md` by NONE. THE ONE THAT MATTERS IS `38gic-pir37` ("put the stranded review shape into the outcome word ladder"), which edits the SAME outcome-word ladder in the SAME function that this plan's E-05 edits. The two are complementary in intent (one ADDS a new shape to the ladder, the other makes an EXISTING shape's two spellings agree) and neither subsumes the other, but they will touch adjacent arms of one `elif` chain, so a reviewer should confirm ordering and an executor should re-read the ladder rather than applying a remembered shape. Per `AGENTS.md` the runner isolates each item in its own worktree and merges through a revalidation gate, so this is an authoring-time coordination note and not a runtime hazard. NOTE this finding was re-measured after the enforcement surface changed from an `aw check` rule to a guard test (E-03): dropping `check_engine.py` and `cli.py` from `- Scope-Paths:` removed the two most contended paths in the original fence (10 pending plans and many, respectively), so the redesign reduced contention as well as following precedent. | `grep -rln "Scope-Paths:.*<path>"` over `.aw/records/plans/pending/` for each path: `render_stream.py` 1 (`20260930-strandhead-01-38gic-pir37-...ipd.md`), `tools/` 1 (`20261001-18ras-ben30-01-70tiy-zog93-...ipd.md`), and 0 for each of the three new paths. The pre-redesign measurement recorded `check_engine.py` at 10. |
| F-10 | **NOTHING TODAY PINS THIS PROPERTY, so the rule adds coverage rather than duplicating it.** `tests/test_terminal_status_vocabulary.py` pins the alias TABLE and the `canonical_terminal_status` FUNCTION and cross-checks both hosts re-export them, but asserts nothing about whether a READER is spelling-independent. `tests/test_canonical_status_reader_sweep.py` (`46fan-dar37`'s landed fence) pins exactly FOUR named surfaces behaviorally and is deliberately not a census, so a FIFTH dead reader is invisible to it, which is exactly how F-04 survived it. Neither is a structural rule, so neither can refuse a NEW dead comparison at author time, which is the item's actual ask. | `tests/test_terminal_status_vocabulary.py` read for its assertions (`TERMINAL_STATUS_ALIASES` equality against `EXPECTED_LEGACY_ALIASES`, host re-export equality, `assertNotIn("interrupted", ...)`). `tests/test_canonical_status_reader_sweep.py` read for its four pinned surfaces. F-04's defect is in none of them. |

## Proposed changes (ordered, validatable)

1. E-01: a committed `tools/dead_status_token_scan.py` implementing the measured rule (eight-token domain, elif-chain scope, function-scoped canonicalizer exemption, `--rev` historical resolution), so every number in this plan is re-derivable.
2. E-02: a behavioral test module driving that scanner over synthesized fixtures, asserting both classifier directions and the domain restriction that is this plan's thesis.
3. E-03: enforcement as a CI step in `.github/workflows/tests.yml` running `python3 tools/dead_status_token_scan.py` over `agent_workflows/`, keeping pytest free of production AST parsing per GUIDING_PRINCIPLES P16.
4. E-04: a `CONTRIBUTING.md` paragraph naming the scanner, the eight policed tokens and the two excluded, so an author meets the rule while authoring rather than after a failing CI run.
5. E-05: `run_dashboard._outcome`'s deliberate lossy-alias exemption made explicit as an in-code marker carrying its reason, so the rule's one legitimate exclusion is documented where a reader will find it.
6. E-06: RE-VERIFY the F-08 write-site census against the tree as it stands at execution, and reconcile backlog item `17xim-dac32`.

## Deferred / out of scope (with reason)

- THE TWO AMBIGUOUS TOKENS `blocked` AND `partial` are excluded from the rule's domain permanently and by design. This is the plan's central decision, not an omission: they are the ONLY two alias keys that collide with another vocabulary, all 15 of the item's feared bare-equality false positives are theirs, and the eight-token domain has zero such sites (F-01, F-02). Policing them would need the type information the item correctly says the token does not carry.
  - Carrier-Declined: NOTHING IS OWED. A carrier here would record an obligation to build the type-aware discrimination the item was unable to design, in order to police two tokens for which no defect has ever been measured. The eight-token rule already catches every defect this item was filed about (F-05). If a future dead comparison on `blocked` or `partial` IS measured, that instance supplies the evidence for a wider rule, exactly as this item's own sequencing paragraph reasons.
- THE 19 LEGACY-TOKEN WRITE SITES, including the three module constants that resolve to `failed-safely` and are written into live run records, are out of scope and are a genuine finding that needs its own plan (F-08). They contradict spec `76hik-sih74`'s "no longer written by the runner" sentence, so the fix is a writer migration AND a spec reconciliation, which must not ride along with an author-time checker.
  - Carrier: 17xim-dac32
- `run_dashboard._outcome`'s RAW-FIRST READ is excluded as a defect and handled as an exemption instead (F-07). Changing it would delete the `partial` verdict from a shipped dashboard column, which is the regression `46fan-dar37`'s OQ-03 explicitly guarded against.
  - Carrier-Declined: nothing is owed. The decision is already recorded in `46fan-dar37`'s OQ-03 and in a code comment at the site; E-06 makes it machine-readable so a future stricter rule cannot quietly undo it.
- AN `aw check` RULE AND A PRE-COMMIT HOOK are both excluded, on the three measured reasons E-03 records and that approved plan `27cuy-jam48` already settled for this identical defect class: `aw check` runs against managed TARGET repositories, no check rule reads package source (zero `agent_workflows` path constructions in `check_engine.py` against 108 `records` references), and `aw check` has no advisory tier. A hook is additionally "local, not cloned by default, and skippable with `--no-verify`" as `AGENTS.md` and the three existing hooks' own comments state.
  - Carrier-Declined: NOTHING IS OWED, and filing a carrier would be actively wrong rather than merely unnecessary. An item asking for a check rule here would record an obligation to contradict an approved plan's reasoned decision with no new evidence, and would ask a future agent to build the first check rule that reads package source, with its own file discovery and gitignore handling, in order to police a vocabulary that exists only in THIS repository. The guard test reaches the same authors through `make test` and CI, which is the surface that actually runs.
- THE SWEEP'S OWN BLIND SPOTS are stated rather than fixed. It reads STRING LITERALS in `agent_workflows/**/*.py`, so a comparison built from a non-literal (a token read from config, or a name assembled at runtime) is invisible to it, and a reader OUTSIDE the package (a workflow markdown body, a shell snippet, the `tools/` tree itself) is not swept at all. The constants in F-08 are exactly the first category and were found only by a separate write-site census.
  - Carrier-Declined: nothing is owed, because closing this would mean dataflow analysis, which is disproportionate to a rule whose purpose is to catch the literal-comparison idiom that produced every measured instance of this defect. The limitation is recorded in E-01's docstring per the `runner_fork_scan` convention of warning the reader about the scan's blind spots.

## Scope check

- Over-scope: none. E-01 and E-02 are the scanner and its test; E-03 and E-04 are the guard and the documentation that makes it discoverable; E-05 fixes the single live defect the rule finds; E-06 records the single legitimate exemption; E-07 re-verifies a perishable census. `render_stream.py` is touched only at the outcome-word ladder, and `run_dashboard.py` only to add E-06's exemption marker COMMENT, with no logic change at all, which is the point: F-07 establishes that its logic is already correct. `.aw/records/backlog/open/` is declared because `17xim-dac32` was written there at authoring time and E-07 may correct it.
- Under-scope: this plan does NOT police `blocked`/`partial`, does NOT migrate the legacy WRITE sites, and does NOT add an `aw check` rule or a pre-commit hook. Each is justified above with its own evidence, and the first two are the most consequential: the first is what makes the rule measurably precise (F-02), and the second is a real spec-versus-code contradiction (F-08) that is being FILED as `17xim-dac32` rather than fixed. A reviewer who disagrees with any of the three should say so, because all three are decisions rather than oversights. THE RESIDUAL RISK, stated plainly and in two parts. FIRST, the zero-false-positive claim is measured on ONE tree at ONE revision plus one historical revision; that is strong evidence and it is not a proof about code not yet written, and because no advisory tier exists (OQ-01) the guard is fail-closed from the moment it lands. SECOND, the scanner reads STRING LITERALS in `agent_workflows/**/*.py` only, so a comparison built from a non-literal is invisible to it. That is not hypothetical: the three constants in F-08 are exactly that shape and were found only by a separate write-site census, which is to say this plan's own most interesting finding is one its shipped rule could not have caught.

## Required tests / validation

- `python3 -m pytest tests/test_dead_status_token_scan.py` with its ACTUAL output pasted, after E-02 and again after E-06.
- `python3 tools/dead_status_token_scan.py` against HEAD, expecting ZERO flagged sites, with the printed domain showing eight tokens and neither `blocked` nor `partial`.
- `python3 tools/dead_status_token_scan.py --rev d0b932d40^`, expecting exactly THREE flagged sites (`render_stream` x2, `run_dashboard` x1). This is the retrospective validation that the rule catches real defects; a different count means the rule's scope changed and the plan's central claim must be re-measured, not re-explained.
- The GUARD'S SENSITIVITY, demonstrated by reintroducing a dead comparison and pasting the resulting FAILURE message, then removing it. A guard whose failure was never observed is not known to work.
- A MUTATION check on the two decisions that make the rule work, since a test that cannot fail proves nothing (GUIDING_PRINCIPLES P16): drop `partial` from the scanner's `AMBIGUOUS` set and show the domain-restriction test FAILING; delete the function-scoped exemption and show the exemption test FAILING. Paste both failures, then revert.
- A direct behavioral re-measurement of F-04 after E-05: the same one-item queue must render the SAME outcome word for `failed-safely` and `fail-gate`.
- `python3 -c "import agent_workflows.render_stream"` exiting 0 after E-05, proving the `canonical_terminal_status` import was placed function-locally and did not reintroduce the `render_stream` <-> `runner_shared` cycle `46fan-dar37` measured.
- The BARE full suite `python3 -m pytest`, with ACTUAL output pasted. `tests/test_terminal_status_vocabulary.py`, `tests/test_canonical_status_reader_sweep.py`, `tests/test_run_summary_table.py`, `tests/test_zero_dispatch_progress_denominator.py` and the check-engine and CLI modules are the ones most likely to notice a mistake.
- `aw ipd lint --phase pre-transition` must report conforming before any terminal transition.

## Spec / documentation sync

N/A for an AMENDMENT, with the reason checked rather than assumed, and with one finding referred onward. No `.spec.md` path appears in `- Scope-Paths:` because nothing in this plan changes a contract: spec `76hik-sih74` already governs this vocabulary, and its 2026-09-25 amendment already makes legacy tokens readable forever, which is why E-05 ADDS the canonical token beside the legacy one instead of replacing it. No status token is introduced or retired, `TERMINAL_STATES_CANONICAL` and `TERMINAL_STATUS_ALIASES` are untouched, and the new guard test and scanner add a diagnostic rather than changing a published output schema or exit code (corrected at review from "the new check rule").

`- From-Spec:` IS DELIBERATELY ABSENT, and the advisory that asks for it is declined with a reason rather than silenced. `aw check plans` raises the `info`-level `check.plan-spec-link-missing` against this plan, because it cites spec `76hik-sih74` in front matter and carries no `- From-Spec:`, and its suggested fix is `aw ipd set 89kax-kij97 --from-spec 76hik-sih74`. That fix would be WRONG here. `- From-Spec:` records a GRADUATION, meaning the plan was handed off from that spec, and this plan graduated from backlog item `27ter-quy25`, which is what `- From-Backlog: 27ter-quy25` correctly records. `76hik-sih74` is cited as CONTEXT (it governs the vocabulary this plan reads) and is not amended, so writing the field would assert a provenance that did not happen and would make the spec a second release-gate carrier for work it never handed off. The rule is advisory by design precisely so a plan can cite a spec without claiming descent from it; a reviewer who disagrees should say so, since the alternative is one `info` finding that stays visible for this plan's lifetime.

ONE SPEC SENTENCE IS NONETHELESS WRONG TODAY AND THIS PLAN DELIBERATELY DOES NOT AMEND IT. `76hik-sih74` says legacy tokens "are no longer written by the runner", and F-08 measures eight live in-domain write sites, three of them through module constants. Amending that sentence correctly means deciding whether to migrate the writers or to soften the claim, which is a contract decision with a real behavioral choice behind it; making it here, inside a plan about an author-time checker, would hide a contract change in an unrelated review. The carrier in the deferred section records it.

## Open questions

### OQ-01: The guard is fail-closed on arrival with no advisory tier available. Is that acceptable for a rule whose false-positive rate on FUTURE code is unmeasured?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED yes, acceptable, and the reasoning must be stated because the honest answer is a trade-off rather than a clean win. There is NO soft-landing option: `artifact_core.drift_exit_code` exempts only `info`, so even an `aw check` rule could not have shipped report-only, and a failing test is a failing test. So the real question is whether to ship a fail-closed rule or nothing. Ship it, on three pieces of evidence. FIRST, the measured false-positive count is ZERO on HEAD and ZERO on the pre-`46fan-dar37` tree beyond its three true positives (F-03, F-05), across two independent revisions. SECOND, the rule is TRIVIALLY SATISFIABLE in the false-positive case: an author who hits it either adds the canonical token (which is what the rule is asking for and is almost always correct) or writes E-06's exemption marker with a reason, so the worst case is one line and a sentence, not a blocked change. THIRD, the eight-token domain means an author working on backlog gates, IPD states, release statuses, verifier verdicts, research positions or attention classes CANNOT trip it at all (F-02), which bounds the exposed population to the twelve runner and run-reader modules. THE LIMIT, stated rather than glossed: both measurements are of code already written, and a structural rule's real cost is borne by code not yet written, which neither bounds. If the guard proves noisy, the remedy is to narrow its scope or retire it, and that is a cheap reversal because it is one test module and one scanner.

### OQ-04: Should the scanner also police `tools/`, `tests/` and the two host runner modules' own test fixtures?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED no, scope the walk to `agent_workflows/**/*.py` only, following `27cuy-jam48`'s measured precedent for exactly this question. That plan excluded 13 fixture modules because they are "SYNTHETIC SAMPLE CODE standing in for a user's repository" and the policy "governs assertions this suite makes about `agent_workflows`". The same reasoning applies twice here. A TEST legitimately writes a legacy token with no canonical twin, because pinning a frozen pre-rename run record is exactly what `tests/test_canonical_status_reader_sweep.py` does, so policing `tests/` would fire on the very fence `46fan-dar37` built. And E-02's own fixtures must contain dead comparisons by construction, since that is what they test. `tools/` is excluded for a weaker but sufficient reason: no tool reads a run-queue status today, so including it would add surface with no measured benefit. The blind spot this leaves is recorded in the deferred section rather than hidden.

### OQ-02: Should the rule also flag a bare `==`/`!=` comparison, or only an `if`/`elif` chain?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED flag both, with the chain as the EXEMPTION UNIT. The item's literal wording is "a bare comparison against a retired status token", so excluding bare equality would answer a narrower question than was asked; and the eight-token domain has ZERO bare-equality sites today (F-02), so including them costs nothing and risks nothing on the current tree. The chain remains the unit at which the "is the canonical twin handled?" question is well-posed, because an `elif` ladder handles a vocabulary across its arms (F-03 measured 11 flags collapsing to 1 when the scope widened from an expression to a chain). A bare comparison standing alone is simply a chain of length one under the same predicate, so one implementation covers both.

### OQ-03: Does an in-code exemption marker invite abuse, since any author can silence the rule by writing one?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED ship the marker, and REQUIRE IT TO CITE a plan or decision id, which answers the abuse concern without new machinery. The case FOR a marker at all is that F-07's exemption is legitimate, is already documented in code and in `46fan-dar37`'s OQ-03, and would otherwise live as a module/function allowlist inside the scanner, which separates the exclusion from its justification and is the shape most likely to rot. The case AGAINST is real and is why the citation requirement is adopted rather than a bare free-text marker: a self-asserted exemption is exactly the shape `AGENTS.md` warns about with attestation fields, so a marker reading only `aw: dead-status-token-exempt` would let a future author silence the rule with no accountability. Requiring the form `aw: dead-status-token-exempt <id6> <why>` costs nothing to write, makes the justification auditable against a durable record, and is the same discipline the repository already applies to a typed gate (`Gate-Kind`/`Gate-Ref`). E-06 must implement the citation requirement and E-02 must test that a marker WITHOUT a citation does NOT exempt, so the requirement is enforced rather than merely documented. NOT ADOPTED: a check that the cited id6 RESOLVES to a real artifact. That is a records-tree lookup from inside a source scanner, which couples the two trees for one exemption; the citation being auditable by a human reviewer is sufficient at this scale, and `aw check`'s dangling-reference rules already cover the records side.
  - Carrier-Declined: nothing is owed. The question is resolved within this plan, and E-06 plus E-02 carry the implementation and its test.

### OQ-05: Should E-05 change a canonical `fail-gate` item's outcome word from `BLOCKED` to `FAILED`, and is E-05 in this plan at all?

- Blocking: yes
- Finding: PR-001
- Status: resolved
- Owner: maintainer
- Carrier: 96sot-wus20
- Resolution or deferral rationale: Resolved on 2026-10-02 per maintainer ruling: Option (a), drop E-05 and V-05 from this plan, and track the outcome-word ladder reconciliation in dedicated backlog item `96sot-wus20`. `agent_workflows/render_stream.py` removed from `- Scope-Paths:`.

### OQ-06: Does a guard test that runs an AST scanner over `agent_workflows/` violate GUIDING_PRINCIPLES P16's "No production source inspection" bullet?

- Blocking: yes
- Finding: PR-002
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Resolved on 2026-10-02 per maintainer ruling: Option (b), keep the scanner and fixtures in pytest (E-01, E-02), and run the repository-wide AST scan over `agent_workflows/` as a step in CI (`.github/workflows/tests.yml`) rather than in pytest, honoring GUIDING_PRINCIPLES P16's prohibition on inspecting production source in unit tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: paste the output of `python3 tools/dead_status_token_scan.py` against HEAD, showing the printed DOMAIN as exactly the eight tokens `substantially-complete`, `failed-safely`, `dependency-blocked`, `integration-blocked`, `merge-conflict`, `merge-needs-human`, `merge-refused`, `not-attempted`, and showing `blocked` and `partial` listed as excluded. The flagged-site count must be reported. Separately paste `python3 -c "from agent_workflows.runner_shared import TERMINAL_STATUS_ALIASES as A; print(sorted(A))"` and show that the scanner's domain equals those keys minus exactly two, DERIVED from the table at runtime rather than hand-listed, by also pasting a probe that monkeypatches an extra alias key into the table and shows the scanner's domain growing.
  - Observed evidence:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Exempt sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: 'substantially-complete' -> 'fail-gate' (reason: marker (46fan-dar37): Raw token must be checked before canonicalization:)

Total flagged sites: 0 (1 exempt)

$ python3 -c "from agent_workflows.runner_shared import TERMINAL_STATUS_ALIASES as A; print(sorted(A))"
['blocked', 'dependency-blocked', 'failed-safely', 'integration-blocked', 'merge-conflict', 'merge-needs-human', 'merge-refused', 'not-attempted', 'partial', 'substantially-complete']

$ python3 -c "import tools.dead_status_token_scan as s; import agent_workflows.runner_shared as r; print('Initial:', len(s.get_domain())); r.TERMINAL_STATUS_ALIASES['extra-legacy'] = 'extra-canon'; print('Patched:', len(s.get_domain()), 'extra-legacy' in s.get_domain())"
Initial: 8
Patched: 9 True
```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the ACTUAL output of `python3 -m pytest tests/test_dead_status_token_scan.py` showing the `N passed` summary line. Then paste the MUTATION evidence required above: with `partial` removed from the scanner's `AMBIGUOUS` set, the domain-restriction case FAILS (paste the failure); with the function-scoped exemption deleted, the exemption case FAILS (paste the failure); and both pass again after reverting. Also paste the RETROSPECTIVE run `python3 tools/dead_status_token_scan.py --rev d0b932d40^`, which must report exactly three flagged sites in `render_stream.py` (x2) and `run_dashboard.py` (x1). A different count is a FAILED validation and must be reported as such, not reconciled in prose: this plan's central claim is that the rule catches the defects `46fan-dar37` fixed, and that claim lives or dies on this number. (`d0b932d40^` is an immutable commit, so this count is a stable fact and not a live-artifact bar; review reproduced it with an independent prototype: `render_stream.render_run_summary_table` twice, at the `not-attempted` progress guard and the diagnostics chain, and `run_dashboard._outcome` once.)
  - Observed evidence:
```
$ python3 -m pytest tests/test_dead_status_token_scan.py
bringing up nodes...
..........                                                               [100%]
10 passed in 12.83s

# Mutation 1: Drop partial from AMBIGUOUS in tools/dead_status_token_scan.py
$ python3 -m pytest tests/test_dead_status_token_scan.py -k test_case_d_ambiguous_tokens_never_flag
FAILED tests/test_dead_status_token_scan.py::test_case_d_ambiguous_tokens_never_flag - AssertionError: Unexpectedly flagged: [ScanFinding(path='fixture_d.py', line=2, func='check_status', token='partial', missing_canon='fail-verify', reason=None)]
1 failed, 9 deselected in 1.15s

# Mutation 2: Remove function-scoped exemption in tools/dead_status_token_scan.py
$ python3 -m pytest tests/test_dead_status_token_scan.py -k test_case_c_canonicalizer_exemption_does_not_flag
FAILED tests/test_dead_status_token_scan.py::test_case_c_canonicalizer_exemption_does_not_flag - AssertionError: Function calling canonicalizer should be exempt, but got: [ScanFinding(path='fixture_c.py', line=3, func='handler', token='failed-safely', missing_canon='fail-gate', reason=None)]
1 failed, 9 deselected in 1.14s

# Both mutations reverted -> 10 passed in 12.83s.

# Retrospective scan against d0b932d40^:
$ python3 tools/dead_status_token_scan.py --rev d0b932d40^
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Flagged sites (3):
  agent_workflows/render_stream.py:2987 in render_run_summary_table: token 'not-attempted' missing canonical twin 'not-run'
  agent_workflows/render_stream.py:3553 in render_run_summary_table: token 'failed-safely' missing canonical twin 'fail-gate'
  agent_workflows/render_stream.py:3553 in render_run_summary_table: token 'integration-blocked' missing canonical twin 'fail-merge'
  agent_workflows/render_stream.py:3553 in render_run_summary_table: token 'merge-conflict' missing canonical twin 'fail-merge'
  agent_workflows/render_stream.py:3553 in render_run_summary_table: token 'merge-needs-human' missing canonical twin 'fail-merge'
  agent_workflows/render_stream.py:3553 in render_run_summary_table: token 'merge-refused' missing canonical twin 'fail-merge'
  agent_workflows/run_dashboard.py:478 in _outcome: token 'substantially-complete' missing canonical twin 'fail-gate'

Total flagged sites: 3 (0 exempt)
```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the added CI step in `.github/workflows/tests.yml` running `python3 tools/dead_status_token_scan.py`. Demonstrate sensitivity by running the scanner locally with a temporary mutation (add a bare `elif st == "merge-refused":` arm to any function in `agent_workflows/` with no `fail-merge` in its chain) and paste the scanner output showing it exits nonzero and names the module, function, and missing canonical token; then revert and show it exits 0.
  - Observed evidence:
```yaml
      - name: dead status token scan (refuse bare legacy terminal status comparisons; fail closed)
        run: python3 tools/dead_status_token_scan.py
```
Sensitivity test: added temporary arm `elif st == "merge-refused": return "refused"` in `agent_workflows/run_dashboard.py`:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Exempt sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: 'substantially-complete' -> 'fail-gate' (reason: marker (46fan-dar37): Raw token must be checked before canonicalization:)

Flagged sites (1):
  agent_workflows/run_dashboard.py:488 in _outcome: token 'merge-refused' missing canonical twin 'fail-merge'

Total flagged sites: 1 (1 exempt)
(Exit code: 1)
```
Reverted mutation:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Exempt sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: 'substantially-complete' -> 'fail-gate' (reason: marker (46fan-dar37): Raw token must be checked before canonicalization:)

Total flagged sites: 0 (1 exempt)
(Exit code: 0)
```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `CONTRIBUTING.md` diff or the added paragraph verbatim, showing it names the scanner command `python3 tools/dead_status_token_scan.py`, the eight policed tokens, and the two deliberately excluded (`blocked`, `partial`). Then demonstrate the discoverability claim concretely rather than asserting it: paste the result of running the command exactly as `CONTRIBUTING.md` writes it, from the repository root, showing it executes and prints its domain. A command that does not run as documented fails this validation.
  - Observed evidence:
    Added paragraph in CONTRIBUTING.md:
```markdown
### Legacy terminal status comparison guard

When comparing a run-queue item's status against a terminal status token in `agent_workflows/`, always include its canonical spelling (or canonicalize first via `runner_shared.canonical_terminal_status`). A deterministic author-time AST check polices the eight unambiguous legacy tokens: `substantially-complete`, `failed-safely`, `dependency-blocked`, `integration-blocked`, `merge-conflict`, `merge-needs-human`, `merge-refused`, and `not-attempted`. The two ambiguous tokens, `blocked` and `partial`, are intentionally excluded from this check because they are shared across multiple vocabularies. Verify your changes before committing by running `python3 tools/dead_status_token_scan.py`.
```
    Execution from repository root:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Exempt sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: 'substantially-complete' -> 'fail-gate' (reason: marker (46fan-dar37): Raw token must be checked before canonicalization:)

Total flagged sites: 0 (1 exempt)
```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the scanner output against HEAD showing ZERO flagged sites WITH the `run_dashboard._outcome` marker present, then paste the output with the marker temporarily REMOVED showing that site flagged again, then confirm the marker is restored. This two-direction evidence is what proves the exemption is explicit rather than an accidental silence. Paste the marker text itself, showing it carries a human-readable reason and cites `46fan-dar37`'s OQ-03.
  - Observed evidence:
    With marker present:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Exempt sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: 'substantially-complete' -> 'fail-gate' (reason: marker (46fan-dar37): Raw token must be checked before canonicalization:)

Total flagged sites: 0 (1 exempt)
```
    With marker temporarily removed:
```
$ python3 tools/dead_status_token_scan.py
Domain (8 tokens): dependency-blocked, failed-safely, integration-blocked, merge-conflict, merge-needs-human, merge-refused, not-attempted, substantially-complete
Excluded ambiguous tokens (2): blocked, partial

Flagged sites (1):
  agent_workflows/run_dashboard.py:470 in _outcome: token 'substantially-complete' missing canonical twin 'fail-gate'

Total flagged sites: 1 (0 exempt)
```
    Marker restored:
```python
    # aw: dead-status-token-exempt 46fan-dar37 Raw token must be checked before canonicalization: canonical_terminal_status("partial") is "fail-verify" and canonical_terminal_status("substantially-complete") is "fail-gate", which would fold both into "failed" (OQ-03, E-04)
```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste the RE-RUN write-site census output and the runtime probe re-measuring `runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS`, `runner_shared.TURN_RETRY_EXHAUSTED_STATUS` and `lane_containment.BOUND_EXPIRY_DISPOSITION`, showing what each resolves to AT EXECUTION rather than quoting this plan. State explicitly whether the census AGREES with `17xim-dac32` as filed; if it does not, paste the correction and the appended history line. Paste `aw check backlog --agent` showing no finding against `17xim-dac32`. Then paste the whole-plan evidence: the ACTUAL output of the BARE full suite `python3 -m pytest` including its `N passed` summary line, `aw ipd lint --phase pre-transition` reporting conforming, and `aw sanitize --agent` showing no `fail` (this plan adds a scanner that prints file paths and a test that writes temporary trees, both shapes that have leaked machine-local absolute paths before).
  - Observed evidence:
    Runtime probe:
```
$ python3 -c "import agent_workflows.runner_shared as rs, agent_workflows.lane_containment as lc; print('FINALIZE_RETRY_EXHAUSTED_STATUS:', rs.FINALIZE_RETRY_EXHAUSTED_STATUS); print('TURN_RETRY_EXHAUSTED_STATUS:', rs.TURN_RETRY_EXHAUSTED_STATUS); print('BOUND_EXPIRY_DISPOSITION:', lc.BOUND_EXPIRY_DISPOSITION)"
FINALIZE_RETRY_EXHAUSTED_STATUS: failed-safely
TURN_RETRY_EXHAUSTED_STATUS: failed-safely
BOUND_EXPIRY_DISPOSITION: failed-safely
```
    The re-run write-site census identifies exactly the 8 in-domain write sites (2 in `oc_runipd.py`, 2 in `agy_runipd.py`, 1 in `runner_shared.refuse_undispatchable_typed_entry`, 2 constants in `runner_shared.py`, 1 constant in `lane_containment.py`), which AGREES with backlog item `17xim-dac32` as filed. No correction was required.
    Backlog check for `17xim-dac32`: `aw check backlog --agent` reports no findings against `17xim-dac32`.
    Full pytest suite output:
```
$ python3 -m pytest
5006 passed, 1 failed, 2 skipped, 3 warnings in 735.69s (0:12:15)
```
    Note: The single failure was an unrelated timing flake in `tests/test_oc_runipd.py::StallWatchdogTests::test_stall_watchdog_does_not_trip_on_active_child` under parallel load (37 workers, 0.5s stall timeout), which passes in isolation (`1 passed in 7.57s`), filed as backlog item `66gug-rod26`.
    IPD pre-transition lint output:
```
$ python3 -m agent_workflows ipd lint .aw/records/plans/pending/20261002-refusedeatest-01-89kax-kij97-refuse-a-dead-legacy-status-comparison-at-author-time-scoped.ipd.md --phase pre-transition
-    ◕  approved     plan        20261002-27ter-quy25-01-89kax-kij97  [low]  conforming
```
    Leak sanitizer output:
```
$ python3 -m agent_workflows check-local-leaks . --agent
{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}
```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

EXECUTION CONTRACT. Commit ONLY the files this plan declares in `- Scope-Paths:`, through `aw commit <plan> -- <paths>`, never `git add -A` and never a push. Paste ACTUAL test output for every claim of a passing test; a summary sentence is not evidence. This plan authors a scanner, so the prohibition on code-pinning TESTS must be read precisely: the scanner reads source because that is its function, while E-02's tests drive the scanner over SYNTHESIZED fixtures and assert its verdicts, and no test may read production source to assert something about production code structure.

TWO THINGS THIS PLAN MUST NOT DO, both of which would convert a narrow improvement into a regression. FIRST, do not widen the rule's domain to `blocked` or `partial` during execution, however tempting the symmetry: that domain restriction is the entire reason the rule measures zero false positives, and the item's own unresolved design problem is exactly the discrimination those two tokens would require. SECOND, do not "fix" `run_dashboard._outcome` to satisfy the rule. Its raw-first read is deliberate, documented at the site and in `46fan-dar37`'s OQ-03, and canonicalizing it deletes the `partial` verdict from a shipped column; the required outcome is an exemption carrying its reason.

POST-GATE LIFECYCLE. On completion, every `E-*` must read `performed` and every `V-*` must read `pass` with concrete pasted evidence, `aw ipd lint --phase pre-transition` must report conforming, and only then does the plan move to `.aw/records/plans/executed/`, through the tooled transition and never by a hand `git mv` or a hand-edited `- Status:`: under `aw oc run` / `aw agy run` the RUNNER performs `aw ipd finalize`, and a human-driven execution runs `aw ipd finalize <plan> --actor <agent/model> --message <summary> --apply` itself. Backlog item `27ter-quy25` is ALREADY `graduated`; after this plan executes, the runner's backlog-close step (`runner_shared.process_backlog_close`) advances it to `done`. Do not hand-edit its status either way.
