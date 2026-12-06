---
id: 36res-fev61
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/36res-fev61.jsonl; use `aw show 36res-fev61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: State the runner-owns-begin-finalize role at turn start instead of only in the end-of-turn refusal

## Concern

THE PROMPT INVITES THE ONE ACTION THE RUNNER WILL REFUSE, AND THE REFUSAL ARRIVES AN HOUR LATE. `AW-LIFECYCLE-ROLE-001` refuses `aw ipd begin`/`aw ipd finalize` from a managed worker lane, correctly: an in-lane agent running them forks a SECOND receipt and a SECOND lifecycle transaction the driver cannot see, and the in-lane receipt copy then hides the split (rationale comment `agent_workflows/ipd_lifecycle.py:51-71`, selector `worker_role_active` `:74`, refusal `_refuse_worker_role_verb` `:84`). This plan does NOT weaken that rule. It fixes the fact that the rule is stated ONLY in the refusal, at the END of a turn, while the prompt that opens the turn implies the opposite.
MEASURED AT THIS HEAD, not remembered. The OpenCode execute prompt's ONLY mention of finalize presupposes the agent performs it: "If the IPD cannot validly finalize, preserve partial work using the repository-supported nonterminal checkpoint mechanism or an attributable isolated branch/worktree." (`agent_workflows/oc_runipd.py:4881-4884`, inside `build_prompt` `:4785`). Substring-checked across all four prompt builders (`oc_runipd.build_prompt` `:4785`, `oc_runipd.build_verifier_prompt` `:4913`, `agy_runipd.build_prompt` `:2297`, `agy_runipd.build_verifier_prompt` `:2410`) plus the three fragments they concatenate (`lane_containment.isolation_notice` `:352`, `reporting_contract.prompt_block` `:114`, `DEFAULT_RUNBOOK_TEXT` `oc_runipd.py:2598`): `AW-LIFECYCLE-ROLE` ABSENT, `begin/finalize` ABSENT, `do not run` ABSENT, `runner owns`/`runner performs` ABSENT. Nothing in the launched turn's prompt surface says who owns the transition.
TWO ASYMMETRIES THE BACKLOG ITEM DID NOT KNOW, both found by measurement and both changing the work. FIRST, the misleading sentence exists on ONE host only: `agy_runipd.build_prompt` mentions finalize ZERO times (the paragraph is simply absent between its "Maximize safe forward progress" block `agy_runipd.py:2377-2381` and the outcome-JSON block `:2383`). So the REWORD has one site while the STATEMENT has four. SECOND, neither verifier prompt mentions finalize at all; they are SILENT, not misleading, so the item's premise that the verifier prompt "shares the role [of implying finalize]" is wrong in its diagnosis while its remedy still applies.
THE OBSERVED COST, which is why this is a bug and not a wording preference. Plan `79boq-raf31` completed all seven E-items and all seven V-items with pasted evidence, then reported `substantially-complete` with an `incomplete_requirements` entry explaining at length that finalize had refused with `AW-LIFECYCLE-ROLE-001`, that no begin receipt existed, and enumerating scope-reconciliation inputs for a human. Every word was correct and none of it should have been necessary. The refusal is a NON-ERROR path for a managed lane and reads as a hard failure: it is printed to stderr and returns `EXIT_CANNOT_RUN` (2) (`ipd_lifecycle.py:94-100`). RE-MEASURED AT REVIEW over the 142 run directories present in the main checkout (`.aw/records/runs/`, gitignored but NOT absent here): 47 outcome files mention the token, and their items ended `executed` 25, `substantially-complete` 14, `integration-blocked` 4, `merge-conflict` 3, `interrupted` 1, with the driver-run suite passing in 33 and failing in 11. So the handoff DOES recover in 25 of 47, and the 11 suite failures are `20bon-pen51`'s, exactly as the item claimed.
WHO OWNS THE TRANSITION IS A RUN OPTION, NOT A CONSTANT, AND THAT IS WHAT MAKES THE STATEMENT CONDITIONAL (review finding PR-001). `--no-self-finalize` exists and is a frozen run option (`oc_runipd.py:7880-7885`, `agy_runipd.py:4751-4756`, frozen at `oc_runipd.py:3047`), and its own help text says the consequence out loud: "the agent must move the plan itself". Under that flag `driver_begin`/`driver_finalize` are never called (both are inside `if self_finalize and not is_review:`, `oc_runipd.py:6151`, `agy_runipd.py:3291`), so an UNCONDITIONAL "the runner performs begin/finalize; you must not run them" would instruct the agent to skip a transition it is the only party able to perform, leaving the plan in `pending/` with no transition at all. So the statement must be emitted only when the DRIVER actually owns the transition.

## Scope

State the role UP FRONT in all four prompt builders WHENEVER THE DRIVER OWNS THE TRANSITION (derived from the run's own frozen `self_finalize` option, never asserted unconditionally), reword the one misleading sentence, and add the "expected path, no further action" framing to the refusal message, each pinned by a prompt-text test asserting BOTH branches so it cannot silently regress. EXCLUDES weakening or removing the role rule; excludes the suite gate that actually stranded the eleven lanes (`20bon-pen51` owns it); excludes the green-COMPLETED misreport for a stranded run (`98xit-miy78`); excludes `aw attention` blindness to a stranded lane (`28har-haj56`, from backlog `13woc-sub95`); and excludes two of the item's five asks, which MEASUREMENT SHOWS ARE ALREADY SATISFIED (see Findings F-4 and F-5).

## Goal

Tell the agent at the START of its turn what the runner will refuse at the END of it, so a managed lane stops paying a full turn to discover a rule that fits in one sentence, and stops reporting a correct, expected handoff as an incomplete turn.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: pin the absence before fixing it

- [x] E-01 WRITE THE FAILING PROMPT-TEXT TEST FIRST, covering all four builders IN BOTH OWNERSHIP BRANCHES, so the fix is demonstrated rather than asserted and cannot silently regress. Assert that each of `oc_runipd.build_prompt`, `oc_runipd.build_verifier_prompt`, `agy_runipd.build_prompt` and `agy_runipd.build_verifier_prompt`, invoked with a state whose `options.self_finalize` is TRUE (or absent, which defaults true), produces text containing the role statement; and that the SAME four builders invoked with `options.self_finalize` FALSE produce text that does NOT contain it. Eight assertions. The four positive ones must FAIL at HEAD; paste that failure. The four negative ones PASS at HEAD vacuously (nothing is emitted yet) and are the ones that keep E-02/E-03 honest afterwards, so state that asymmetry in the test's own docstring rather than letting a reader mistake a vacuous pass for coverage.
  ASSERT ON RENDERED OUTPUT, NOT ON SOURCE TEXT. A test that greps the .py file would pass while the sentence sat in a branch no invocation reaches. Build the prompt by CALLING each function with a minimal state/item and assert on the returned string. `tests/test_reporting_contract.py::DriverPromptTests` (`:496-522`) is the closest existing shape and already parameterizes over BOTH driver modules with `_item()`/`_state()`/`_exec_prompt()`/`_verifier_prompt()` helpers; reuse that shape rather than inventing a third fixture idiom. Note its `_state()` supplies no `options` key at all, which is exactly the defaults-to-true case, so a copy of it exercises the positive branch by default.
  ASSERT A STABLE ANCHOR, NOT A WHOLE SENTENCE. Pin on the token `AW-LIFECYCLE-ROLE-001` plus a short invariant phrase, so a later prose improvement does not break the test for no reason. Choosing a whole-sentence match is the failure mode that makes prompt tests hated and then deleted.
  PUT THEM IN `tests/test_worker_role_refusal.py`, beside the refusal's existing behavior tests, so a reader sees the advertisement and the enforcement pinned in one place. NAME THE CLASS FROM WHAT EXISTS: that module's classes are `WorkerRolePredicateTests`, `WorkerRoleCliRefusalTests` and `ChildEnvWorkerRoleTests`; there is NO `RefusalTests` (an earlier draft of this plan cited one). Add a new class rather than editing those three, whose assertions E-05 must leave green.
  MIND THE ENVIRONMENTAL RED IN A LANE. That module's `test_driver_own_process_is_not_worker_role` asserts `os.environ["AW_EXECUTION_ROLE"] != "worker"`, so it FAILS BY CONSTRUCTION inside a managed worker lane (reproduced at review: `AW_EXECUTION_ROLE=worker python3 -m pytest tests/test_worker_role_refusal.py -o addopts=""` gives `1 failed, 6 passed`, that test alone). Your new assertions must not depend on ambient `os.environ`: pass the ownership signal through the `state` dict you construct, so they pass in a lane and outside one alike.
  - Depends on: none
  - Expected outcome: eight assertions (four builders x two ownership branches), the four positive ones failing at HEAD with pasted output, asserting on RENDERED prompt text, pinned to a short stable anchor, taking the ownership signal from the constructed `state` rather than `os.environ`, in a NEW class in `tests/test_worker_role_refusal.py`.
  - Execution state: performed

### Task group 2: advertise the rule where the agent will act on it

- [x] E-02 ADD THE ROLE STATEMENT TO BOTH EXECUTE PROMPTS, in `oc_runipd.build_prompt` and `agy_runipd.build_prompt` (both re-located by NAME; the review measured them at `oc_runipd.py:4785` and `agy_runipd.py:2343`, and the plan's earlier `:2297` was already stale by 46 lines). It must say three things and no more: the RUNNER performs `aw ipd begin` and `aw ipd finalize` for this run; the agent must NOT run them; the agent's terminal obligation is to write the outcome file the prompt already names and stop.
  EMIT IT ONLY WHEN THE DRIVER ACTUALLY OWNS THE TRANSITION. Read the run's own frozen option, `state.get("options", {}).get("self_finalize", True)`, which is the SAME read both drivers already perform before calling `driver_begin` (`oc_runipd.py:6100`, `agy_runipd.py:3249`). When it is FALSE, emit NOTHING: `--no-self-finalize` means the agent IS the party that must transition the plan (its own help text says "the agent must move the plan itself", `oc_runipd.py:7884`), and telling that agent not to run the verbs would leave the plan in `pending/` with no transition performed by anyone. Defaulting the read to TRUE preserves the shipped default, where the driver does own it.
  DO NOT KEY IT ON `lane_root` OR ON THE WORKER ENV VAR INSTEAD. Two plausible-looking alternatives are both wrong. `lane_root is not None` answers "am I isolated", and isolation is what sets `AW_EXECUTION_ROLE=worker` (`oc_runipd.py:5553`), but a NON-isolated turn under `--no-isolate-worktree` still gets a driver finalize, so keying on the lane would withhold the statement from a turn the driver does own. And `os.environ` is the DRIVER's environment at prompt-build time, never the child's, so reading it here would answer about the wrong process.
  PLACE IT WHERE THE AGENT WILL READ IT BEFORE WORKING, not in a trailing block. The natural seam is immediately before the outcome-JSON instructions (`oc_runipd.py:4886`, agy `:2429`), because that is where the prompt already tells the agent what "finishing" means, and the role statement is precisely a correction to that meaning. Do NOT append it after `reporting_contract.prompt_block()`: `tests/test_reporting_contract.py::ParityTests::test_all_prose_surfaces_are_byte_equal_to_the_source` (`:613`) slices from the contract heading to END OF STRING and byte-compares it against `reporting_contract.contract_text()`, so anything placed after that block fails that test. Verified at review: the contract really is the prompt's tail today (slice from `REPORTING_SECTION_TITLE` equals the canonical text exactly).
  NAME THE TOKEN `AW-LIFECYCLE-ROLE-001`. An agent that hits the refusal despite the statement must be able to connect the two strings; an unnamed rule teaches nothing.
  KEEP BOTH HOSTS' WORDING IDENTICAL, VIA A SHARED CONSTANT, NOT TWO F-STRING LITERALS. `build_prompt` is already a class-(c) DIVERGED symbol slated for reconciliation by the `rununify` Set (`25fuk-xir76`'s child table); adding a THIRD divergence would make that reconciliation harder, and two hand-kept copies of an AUTHORITY rule is precisely the drift `lane_containment` and `reporting_contract` exist to prevent. HOME IT IN `ipd_lifecycle`, beside `LIFECYCLE_ROLE_ERROR` (`:68-71`) whose token it must quote, as a small pure helper taking the ownership boolean and returning the block or `""`. That import direction is already proven safe: both drivers already do `from agent_workflows import ipd_lifecycle` (`oc_runipd.py:5549`, `agy_runipd.py:2773`) and `ipd_lifecycle` imports neither driver at module level, so no cycle is created (re-verified at review by importing both modules). Do NOT re-home the builders themselves: that is `runnerlayer`'s work (`49rup-kix26`, `14hew-qoz99`, `14kiy-fip96`).
  KEEP IT PURE ASCII. `tests/test_reporting_contract.py::DriverPromptTests::test_prompts_are_pure_ascii` (`:572`) fails on any codepoint above 127 in either prompt, so no typographic dashes or quotes.
  - Depends on: E-01
  - Expected outcome: both execute prompts state runner-owns-begin/finalize when and only when `options.self_finalize` is true, name the token, name the outcome file as the terminal obligation, render from ONE shared constant so the two hosts cannot drift, sit before the outcome-JSON block (not after the reporting contract), and are pure ASCII.
  - Execution state: performed

- [x] E-03 ADD THE SAME STATEMENT TO BOTH VERIFIER PROMPTS, `oc_runipd.build_verifier_prompt` and `agy_runipd.build_verifier_prompt` (re-located by NAME; measured at review `oc_runipd.py:4913` and `agy_runipd.py:2456`, the plan's earlier agy `:2410` being stale by 46 lines), rendered from the SAME shared constant E-02 introduced and gated on the SAME ownership read, and note in the change WHY it belongs there even though neither mentions finalize today.
  THE ITEM'S DIAGNOSIS IS WRONG HERE AND THE REMEDY IS STILL RIGHT. The verifier prompts are SILENT on finalize, not misleading (substring-verified at review: zero `finalize` occurrences in either). But silence is not safety: a verifier turn is launched with the SAME `work_dir` as the execute turn (`oc_runipd.py:6610`), so it carries the same `AW_EXECUTION_ROLE=worker` marking and is subject to the same refusal, and an agent that decides on its own to "helpfully finalize" after verifying hits it identically. State the rule.
  THE VERIFIER RUNS ONLY UNDER `--validate`, WHICH DEFAULTS FALSE, so this half of the fix is dormant in the shipped default configuration (`oc_runipd.py:7871-7878`, gate at `:6571-6577`). That is not a reason to skip it, and it IS a reason not to claim this E-item fixes an observed cost: no measured turn hit the refusal from a verifier. Record it as prevention, not as a bug fix.
  MIND THE NARROWER SIGNATURE. `build_verifier_prompt` takes `(item, state, run_dir, plan_path)` with no `lane_root` and no `recovery`, so the ownership read must come from `state` (which it already receives) and not from a parameter you would otherwise have to add. Passing the whole `state` is why E-02's helper should take the resolved boolean rather than the state dict: both call sites then read the option the same way.
  DO NOT COPY THE MISLEADING SENTENCE INTO THEM. E-04 is deleting that sentence's implication from the one place it exists; reproducing it in two more prompts while fixing it in one would be a net loss.
  - Depends on: E-02
  - Expected outcome: both verifier prompts carry the identical role statement from the same shared constant under the same ownership gate, with the change recording that the verifier was silent rather than misleading, that it runs only under `--validate` (default off), and why the statement still belongs.
  - Execution state: performed

### Task group 3: stop the two remaining mis-signals

- [x] E-04 REWORD THE ONE MISLEADING SENTENCE, at `oc_runipd.py:4881-4884` only (re-locate by the string `cannot validly finalize`, not by line number). It must describe the CONDITION ("the work is not validly complete") rather than the ACTION the agent is forbidden to take ("the IPD cannot validly finalize"). The preserve-partial-work instruction that follows is CORRECT and must survive intact; only the clause that presupposes the agent finalizes changes.
  THERE IS EXACTLY ONE SITE. Verified by substring across the package at review: `cannot validly finalize` appears only at `oc_runipd.py:4881` (the sole other hit is the stale `.pyc`). Do NOT add the sentence to `agy_runipd.build_prompt` in order to "make the hosts match": that would create the defect on a second host in the name of symmetry. The hosts must match on the STATEMENT (E-02), not on the misleading sentence.
  DO NOT DELETE THE SENTENCE OUTRIGHT, AND SAY WHY IN THE CHANGE. It is the ONLY instruction in either execute prompt covering the strand case, and it stays correct under `--no-self-finalize` (where the agent really may need to preserve partial work rather than transition). Deleting it would remove the sole preserve-partial-work directive in service of a wording fix. Reword the presupposing clause; keep the directive.
  THE "REPOSITORY-SUPPORTED NONTERMINAL CHECKPOINT MECHANISM" IT NAMES DOES NOT EXIST AS A VERB. `aw ipd` exposes `lint scaffold sync execute-set board set dependencies begin finalize` and nothing checkpoint-shaped (checked at review). Do not invent one and do not silently drop the phrase: replace it with the concrete route the prompt can honestly name (the isolated lane branch the turn is already on, plus the outcome file's `partial_work_location` field the prompt already requires). If you judge the phrase should stay, record that judgement in the change; either way do not leave an agent hunting for a verb the CLI does not have.
  - Depends on: E-03
  - Expected outcome: the OpenCode prompt's finalize sentence describes the condition, not the forbidden action; the preserve-partial-work directive survives and names a route that actually exists; `agy_runipd` still contains no such sentence.
  - Execution state: performed

- [x] E-05 MAKE THE REFUSAL SAY "EXPECTED, NOT BROKEN", in `_refuse_worker_role_verb` (`ipd_lifecycle.py:84`), whose message is at `:94-100`. Add that this is the NORMAL path for a managed lane and that NO FURTHER ACTION is required from the agent beyond its outcome file. Keep every word that is already there: the token, "The runner performs begin/finalize for this lane", "report your result instead", "let the driver transition the plan".
  DO NOT PROMISE THAT THE DRIVER WILL TRANSITION THE PLAN. This is the one wording trap in the E-item and it is the same conditionality E-02 handles, arriving at a different seam. The refusal runs in the AGENT's process, which cannot see the run's options, and the driver's finalize is gated on more than ownership: `integration_is_earned` must return true, which under the default `--validate=false` means the DRIVER-RUN SUITE must pass (`oc_runipd.py:3740`, gate at `:6707`). Measured over the 47 token-bearing outcomes, the suite failed in 11, and 22 of the 47 items never reached `executed`. So "no further action is required" is safe (the agent genuinely has nothing further it may do) while "the driver will now transition the plan" would be a promise broken in roughly a fifth of real cases, and an agent that believed it would report success it did not earn. Word it as OBLIGATION DISCHARGED, never as OUTCOME GUARANTEED.
  DO NOT CHANGE THE CHANNEL OR THE EXIT CODE. It writes to stderr and returns `EXIT_CANNOT_RUN` (2). Both are load-bearing: stderr keeps a caller parsing stdout unaffected (stated in the docstring at `:85-91`), and a nonzero code is what makes a scripted `aw ipd finalize` in a lane fail rather than appear to succeed. A "this is fine" message on exit 0 would be a genuine regression, since the verb really did not do what was asked. This is a WORDING fix; the exit-code question is settled in OQ-02 (resolved: keep 2).
  DO NOT REMOVE THE SCOPE-RECONCILIATION DEMAND, because it is NOT THERE. The item's ask (4) is a no-op at this HEAD (see F-4, re-verified at review by invoking the function and substring-checking its stderr: neither `--scope-reason` nor `--scope-ack` appears). If the executor finds it present after all, that is a finding to report, not a silent scope expansion.
  PRESERVE ZERO SIDE EFFECTS, which is already guaranteed by the guard's placement as the first statement of `run_begin` (`ipd_lifecycle.py:2946`) and `run_finalize` (`:3126`) and already pinned by `tests/test_worker_role_refusal.py` (exit code, token, no receipt written, plan not moved) and `tests/test_turn_bounds.py::TestExecutionRoleSelector`. Nothing to build; those tests must stay green.
  - Depends on: E-04
  - Expected outcome: the refusal states the expected-path framing and that the agent's obligation is discharged (never that the driver will succeed), with the token, remedy, stderr channel and exit code 2 all unchanged, and the existing zero-side-effect tests green.
  - Execution state: performed

## Project conventions discovered (Step 0)

- OWNERSHIP OF THE TRANSITION IS A RUN OPTION. `self_finalize` is frozen into `state["options"]` at queue build (`oc_runipd.py:3047`, `agy_runipd.py:2054`), read back with the default-true idiom `state.get("options", {}).get("self_finalize", True)` (`oc_runipd.py:6100`, `agy_runipd.py:3249`), and both `driver_begin` and `driver_finalize` sit INSIDE `if self_finalize and not is_review:` (`oc_runipd.py:6151`, `agy_runipd.py:3291`). Any prompt statement about who transitions the plan must read that option, not assume it.
- A DRIVER FINALIZE IS NOT GUARANTEED EVEN WHEN OWNED. It additionally requires `integration_is_earned` (`oc_runipd.py:3740`), which under the default `--validate=false` means the driver-run suite must pass, and `--validate` defaults FALSE (`:7871-7878`). So "the driver owns it" and "the driver will do it" are different claims.
- THE PROMPT'S TAIL IS BYTE-PINNED. `tests/test_reporting_contract.py::ParityTests::test_all_prose_surfaces_are_byte_equal_to_the_source` (`:613`) slices each prompt from the reporting-contract heading to end of string and byte-compares. Nothing may be appended after `reporting_contract.prompt_block()`.
- BOTH PROMPTS ARE ASSERTED PURE ASCII (`tests/test_reporting_contract.py:572`), so new prompt text must avoid every non-ASCII codepoint.
- `ipd_lifecycle` IS A SAFE HOME FOR SHARED PROMPT TEXT. Both drivers already import it lazily (`oc_runipd.py:5549`, `agy_runipd.py:2773`) and it imports no driver at module level, so a helper beside `LIFECYCLE_ROLE_ERROR` creates no cycle (verified by importing both modules at review).
- THE VERIFIER TURN INHERITS THE LANE. It is launched with the same `work_dir` (`oc_runipd.py:6610`), hence the same worker marking, but only under `--validate` (gate at `:6571-6577`), which defaults off.
- `tests/test_reporting_contract.py::DriverPromptTests` (`:496`) IS THE EXISTING TWO-HOST PROMPT-TEST SHAPE. It parameterizes over both driver modules and builds prompts by calling the builders; reuse it rather than inventing a third fixture idiom.
- A WORKER LANE REDS ONE TEST BY CONSTRUCTION. `tests/test_worker_role_refusal.py::ChildEnvWorkerRoleTests::test_driver_own_process_is_not_worker_role` asserts the ambient env is not `worker`, so it fails inside a managed lane (reproduced: `1 failed, 6 passed`). Do not "fix" it and do not let new assertions depend on ambient env.
- THE ROLE RULE IS CORRECT AND ITS RATIONALE IS WRITTEN DOWN. The split-brain hazard (a forked in-lane receipt and transaction) is documented in the comment block at `ipd_lifecycle.py:51-71`, which also states the honest limit: it is an ENV SELECTOR, not a hardened boundary, and hard enforcement is an OS-sandbox question tracked elsewhere (`87xez-fut48` Phase 6 `66moy-pap31`). Do not re-litigate either.
- THE REFUSAL IS ALREADY WELL BUILT IN TWO RESPECTS: it fires before any selector resolution, gate, receipt write or plan mutation (docstring `:85-91`, call sites `:2946`, `:3126`), and its message already names the remedy.
- FOUR PROMPT BUILDERS, TWO HOSTS. `oc_runipd.build_prompt` `:4785`, `oc_runipd.build_verifier_prompt` `:4913`, `agy_runipd.build_prompt` `:2297`, `agy_runipd.build_verifier_prompt` `:2410`. A statement added to one host only is half a fix.
- THE PROMPT CONCATENATES THREE FRAGMENTS and none of them carries the rule: `lane_containment.isolation_notice` (`:352`, whose block says only "The driver integrates your lane back into the main checkout after this turn", `:399`), `reporting_contract.prompt_block` (`:114`), and `DEFAULT_RUNBOOK_TEXT` (`oc_runipd.py:2598`, twin `agy_runipd.py:1739`), which the prompt tells the agent to read (`oc_runipd.py:4860`). Any of the three would be a defensible home; the builders are chosen here because the statement must be unconditional.
- `build_prompt` IS A KNOWN DIVERGED SYMBOL. `25fuk-xir76` (`rununify` orchestrator) classifies it class (c) DIVERGED and defers its reconciliation, so this edit lands in a function someone will later unify. Keep the two hosts' new text IDENTICAL to make that easier.
- THE ZERO-SIDE-EFFECT PROPERTY IS ALREADY TESTED, in `tests/test_worker_role_refusal.py` and `tests/test_turn_bounds.py`. This plan must keep them green, not re-prove them.
- A PROMPT TEST MUST ASSERT ON RENDERED OUTPUT. Grepping the source would pass while the text sat unreachable.
- Shared checkout, concurrent edits, suite runs BARE. Both driver files are being edited by live runs; re-locate every symbol by NAME.

## Findings

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-1 | HIGH | the prompt invites the forbidden action | The only finalize mention in either execute prompt presupposes the agent finalizes: "If the IPD cannot validly finalize, preserve partial work ...". | `agent_workflows/oc_runipd.py:4881-4884` |
| F-2 | HIGH | and never states who owns the transition | Substring-checked across all four builders plus `isolation_notice`, `prompt_block` and `DEFAULT_RUNBOOK_TEXT`: `AW-LIFECYCLE-ROLE` absent, `begin/finalize` absent, `do not run` absent, `runner owns`/`runner performs` absent. | `oc_runipd.py:4785`, `:4913`, `agy_runipd.py:2297`, `:2410`, `lane_containment.py:352`, `reporting_contract.py:114`, `oc_runipd.py:2598` |
| F-3 | MEDIUM | the misleading sentence is on ONE host, the gap is on FOUR | `cannot validly finalize` occurs only at `oc_runipd.py:4881`; `agy_runipd.build_prompt` mentions finalize zero times. So REWORD has one site, STATE has four. The item implies both prompts carry it. | substring across `agent_workflows/`; `agy_runipd.py:2377-2383` |
| F-4 | MEDIUM | **the item's ask (4) is a no-op: nothing to remove** | Captured `_refuse_worker_role_verb("finalize")`'s stderr: it contains neither `--scope-reason` nor `--scope-ack`. Those are built in `_reconcile_scope` and surfaced only by `finalize()`'s findings branch, which the role guard returns before reaching. | `ipd_lifecycle.py:94-100`, `:1716`, `:1768`, `:1770`, `:2493-2508`, guard `:3126` |
| F-5 | MEDIUM | the item's ask (3) is half satisfied | The message already says "The runner performs begin/finalize for this lane" and "let the driver transition the plan". Only the non-error framing is missing. | `ipd_lifecycle.py:96-99` |
| F-6 | MEDIUM | the verifier prompts are SILENT, not misleading | Neither verifier builder mentions finalize at all. The item's diagnosis ("shares the role") is wrong; the remedy still applies, since a verifier runs in the same worker lane under the same selector. | `oc_runipd.py:4913-4979`, `agy_runipd.py:2410-2476` |
| F-7 | MEDIUM | this plan REVERSES a recorded decision | Superseded `43dox-ged32` (`lanecontain-01`) F-12 recorded this exact mixed signal and declined to fix it by wording, holding it "is now handled by ENFORCEMENT ... rather than by prompt wording". The counter is the measured cost of enforcement without advertisement. | `43dox-ged32` F-12 |
| F-8 | MEDIUM | no plan covers any part | Searched all five dispositions for `AW-LIFECYCLE-ROLE`, `worker_role`, `rolegate`, `_refuse_worker`, `begin/finalize`, `build_prompt`, `build_verifier_prompt`. Only pending hit is `65sib-toz42:382`, a note that its lane runs as `worker`. `20bon-pen51` (suite gate), `98xit-miy78` (run summary), `70pim-wob95` (lifecycle policy spec) are all disjoint. | plan-tree search |
| F-9 | LOW | the misattribution the item pre-empted holds | The finalize gate did NOT strand the eleven lanes: all twelve stranded items show suite-passing false and no finalize attempt. That cause is `20bon-pen51`'s. This plan must not claim to fix stranding. | item's own measurement, retained |
| F-10 | LOW | zero-side-effect is already pinned | `tests/test_worker_role_refusal.py` asserts exit code, token, no receipt, plan not moved; `tests/test_turn_bounds.py` asserts the same shape. The item's test (f) needs keeping, not building. | both test modules |
| F-11 | LOW | the 46-turn measurement is unverifiable from a lane, but WAS re-measured from the main checkout | `.aw/records/runs/` is gitignored and absent in a worktree, so an executing LANE cannot re-measure it. Re-measured at review from the main checkout (142 run dirs): 47 outcome files mention the token; final item statuses `executed` 25, `substantially-complete` 14, `integration-blocked` 4, `merge-conflict` 3, `interrupted` 1; driver suite passing True 33 / False 11. The item's 46/25 was accurate. | `.aw/.gitignore` `records/runs/`; review-time scan of `.aw/records/runs/*/state.json` |
| F-12 | BLOCKER | **an unconditional statement would be FALSE under a shipped flag** | `--no-self-finalize` exists on both hosts and its help says "the agent must move the plan itself"; both `driver_begin` and `driver_finalize` sit inside `if self_finalize and not is_review:`. Telling that agent the runner owns the verbs would leave the plan untransitioned by anyone. The statement MUST be gated on the frozen option. | `oc_runipd.py:7880-7885`, `:6151`, `:6100`, `:3047`; `agy_runipd.py:4751-4756`, `:3291`, `:3249` |
| F-13 | HIGH | ownership does not imply the transition will happen | Even when owned, finalize additionally requires `integration_is_earned`, which under the default `--validate=false` needs a passing driver-run suite; measured, that suite failed in 11 of 47 token-bearing turns and 22 of 47 items never reached `executed`. So the refusal must not promise the driver will transition the plan. | `oc_runipd.py:3740`, `:6707`, `:7871-7878`; review scan |
| F-14 | MEDIUM | appending after the reporting contract would fail a byte-equality test | `ParityTests::test_all_prose_surfaces_are_byte_equal_to_the_source` slices from the contract heading to END OF STRING and byte-compares against `reporting_contract.contract_text()`; verified the contract really is the prompt tail today. The seam must be BEFORE the outcome-JSON block. | `tests/test_reporting_contract.py:613`, `:633` |
| F-15 | MEDIUM | two of the plan's four cited line numbers were already stale | Measured at review: `agy_runipd.build_prompt` is at `:2343` (plan said `:2297`) and `build_verifier_prompt` at `:2456` (plan said `:2410`), both off by 46. The plan's own execution contract already says to re-locate by name; the citations are updated so a reader is not misled while doing so. | `agy_runipd.py:2343`, `:2456` |
| F-16 | MEDIUM | the plan named a test class that does not exist | E-01 said to put the new assertions beside "that module's `RefusalTests`". `tests/test_worker_role_refusal.py` has `WorkerRolePredicateTests`, `WorkerRoleCliRefusalTests` and `ChildEnvWorkerRoleTests`, and no `RefusalTests`. | `tests/test_worker_role_refusal.py:79`, `:94`, `:172` |
| F-17 | MEDIUM | the sentence E-04 rewords names a mechanism the CLI does not have | It directs the agent to "the repository-supported nonterminal checkpoint mechanism". `aw ipd` exposes `lint scaffold sync execute-set board set dependencies begin finalize`; there is no checkpoint verb. Rewording without addressing this leaves the directive unactionable. | `aw ipd --help`; `oc_runipd.py:4881-4882` |
| F-18 | LOW | the target test module reds by construction inside a lane | `test_driver_own_process_is_not_worker_role` asserts the ambient env is not `worker`; reproduced `1 failed, 6 passed` under `AW_EXECUTION_ROLE=worker`. New assertions must take the ownership signal from the constructed `state`, not the environment. | `tests/test_worker_role_refusal.py:225`; reproduced at review |
| F-19 | LOW | the E-03 half is dormant in the shipped default | The verifier turn runs only under `--validate`, which defaults FALSE, so no measured turn hit the refusal from a verifier. Correct to build as prevention; wrong to claim as an observed-cost fix. | `oc_runipd.py:7871-7878`, `:6571-6577` |

## Proposed changes (ordered, validatable)

1. Write the four-builder, two-branch prompt-text test and show the four positive assertions failing at HEAD (E-01).
2. State runner-owns-begin/finalize in both execute prompts, from ONE shared constant, gated on the frozen `self_finalize` option, naming the token (E-02).
3. State the same in both verifier prompts, recording why silence was not safety and that this half is dormant under the default `--validate=false` (E-03).
4. Reword the single misleading sentence to describe the condition, keeping the preserve-partial-work directive and naming a route that exists (E-04).
5. Add the expected-path framing to the refusal as obligation-discharged (never outcome-guaranteed), keeping token, remedy, channel and exit code (E-05).

## Deferred / out of scope (with reason)

- REMOVING OR WEAKENING THE ROLE RULE. The split-brain hazard is real and documented (`ipd_lifecycle.py:51-71`), and the honest limit (env selector, not a hardened boundary) is already written down. Hard enforcement is an OS-sandbox question owned elsewhere (`66moy-pap31`).
- THE ITEM'S ASK (4), REMOVING THE SCOPE-RECONCILIATION DEMAND FROM THE REFUSAL. Dropped as a NO-OP on evidence, not deferred: the refusal emits neither flag (F-4). Building an E-item for it would be fictional work. If the executor finds otherwise, report it.
- THE ITEM'S ASK (5), TELLING THE AGENT WHEN THE RUNNER WILL **NOT** FINALIZE. Genuinely wanted and genuinely harder: at prompt-build time the runner does not yet know whether its own suite gate will refuse, so an honest conditional statement needs a signal that does not exist at that seam. Recorded as OQ-01 with the concrete blocker rather than half-built. The adjacent half (a run whose work never landed reporting itself honestly) is `98xit-miy78`'s.
- THE SUITE GATE THAT ACTUALLY STRANDED THE ELEVEN LANES. `20bon-pen51` (`integearn-03`) owns it. This plan changes no gate.
- THE GREEN-COMPLETED MISREPORT FOR A STRANDED RUN. `98xit-miy78` (`integearn-04`) owns it; its scope is `render_stream.py`.
- `aw attention` BLINDNESS TO A STRANDED LANE. `28har-haj56` (`lanestrand-01`, from backlog `13woc-sub95`) owns it.
- RE-HOMING OR UNIFYING THE PROMPT BUILDERS. `runnerlayer` (`49rup-kix26`, `14hew-qoz99`, `14kiy-fip96`) and `rununify` (`25fuk-xir76`) own that. This plan edits them in place and keeps the two hosts' new text identical precisely to make that later work easier.
- CHANGING THE REFUSAL'S EXIT CODE OR CHANNEL. Both are load-bearing (see E-05). OQ-02 is RESOLVED at review in favour of keeping `EXIT_CANNOT_RUN` (2).
- TELLING THE AGENT THE DRIVER WILL SUCCEED. Deliberately excluded on measurement, not taste: a driver finalize additionally requires a passing suite under the default configuration and 22 of 47 measured token-bearing items never reached `executed` (F-13). The prompt states OWNERSHIP; it promises no OUTCOME. Making the run's actual result visible is `98xit-miy78`'s and `28har-haj56`'s work.
- ADDING A CHECKPOINT VERB. E-04 must stop citing a nonexistent one (F-17), but building `aw ipd checkpoint` is a new capability with its own lifecycle-policy implications and belongs with `70pim-wob95`, not here.
- WRITING THE LIFECYCLE-AUTOMATION POLICY SPEC. `70pim-wob95` (`lcpolicy-01`) is producing exactly that spec and its E-01 inventories `driver_begin` and `aw ipd finalize`. This plan changes prose the spec will govern, so it must not contradict it; if `70pim-wob95` lands first, reuse its vocabulary.

## Scope check

- Over-scope: none. Four prompt strings, one shared constant, one sentence reworded, one message extended, one test module.
- Scope-Paths justification: `agent_workflows/oc_runipd.py` holds `build_prompt` (`:4785`), its misleading sentence (`:4881-4884`), `build_verifier_prompt` (`:4913`), the `self_finalize` freeze and read (`:3047`, `:6100`) the ownership gate depends on, and `DEFAULT_RUNBOOK_TEXT` (`:2598`) checked for the rule's absence; `agent_workflows/agy_runipd.py` holds the two peer builders (`:2343`, `:2456`) that must carry the identical statement plus its own option read (`:3249`); `agent_workflows/ipd_lifecycle.py` holds `_refuse_worker_role_verb` (`:84`) and its message (`:94-100`) that E-05 reframes, the two guard call sites (`:2946`, `:3126`) whose placement E-05 must not disturb, and `LIFECYCLE_ROLE_ERROR` (`:68-71`) beside which E-02 homes the shared prompt constant; `tests/test_worker_role_refusal.py` holds the existing zero-side-effect assertions and is where E-01's eight prompt-text assertions belong so advertisement and enforcement are pinned together.
- ADDITIVE WIDENING DECLARED AT EXECUTION (2026-09-22, lane 36res-fev61), with the reason per path, because the architecture moved between authoring and execution. `rununify` Order 04 (`10mey-yew84`) DE-DUPLICATED all four prompt builders into `agent_workflows/runner_shared.py`; `oc_runipd.build_prompt`/`build_verifier_prompt` and their `agy_runipd` twins are now one-line host bindings. So the text E-02/E-03/E-04 must change physically lives in a file the plan could not have named. Three literal files added, NOTHING removed:
  - `agent_workflows/runner_shared.py`: now holds `build_prompt` (`:15783`) and `build_verifier_prompt` (`:15453`), i.e. the four prompt surfaces this plan edits, plus the single site of the sentence E-04 rewords (`:15912`). This is where `oc_runipd.py`/`agy_runipd.py` were declared FOR, and those two remain declared and are legitimately unmodified (the host bindings needed no change, which is itself evidence the de-duplication holds).
  - `tests/test_defect_report.py`: `PromptSizeBudgetTests.BASELINE` is a SNAPSHOT of the execute prompt's length without the defect report, so it must be re-based by any legitimate prompt growth (+438 here). Its own comment says exactly that. The property under test (the report costs <= 1500) is untouched and still measures 1137.
  - `tests/test_rununify_host_descriptor.py`: `test_the_safety_instructions_reach_BOTH_hosts_agents` pinned the LITERAL phrase E-04 was mandated to reword ("nonterminal checkpoint mechanism..."), so the reword could not land without updating the pin. Its assertions now pin the replacement route, keeping the property (both hosts told to preserve partial work attributably).
  VERIFIED AN ACCEPTABLE ADDITIVE WIDENING rather than asserted, via `ipd_lifecycle.frozen_region_comparison` against this execution's live begin receipt (base `d1d6b6eb`): `added: ('agent_workflows/runner_shared.py', 'tests/test_defect_report.py', 'tests/test_rununify_host_descriptor.py')`, `removed: ()`, `non_scope_identical: True`, `eligible: True`, `widening_is_acceptable: True`. All three entries are literal files, so the fence is not widened to a directory or glob.
- Under-scope, stated rather than left as `none`: this plan does not touch any gate, does not change the refusal's exit code or channel, does not promise the driver will SUCCEED (F-13), does not add the conditional "the runner will not finalize" signal (OQ-01), does not add a checkpoint verb (F-17), does not re-home or unify the builders, does not edit `lane_containment.isolation_notice` or `DEFAULT_RUNBOOK_TEXT`, and writes no spec. The builders are chosen over `isolation_notice` for a MEASURED reason rather than a stylistic one: it returns `""` when `lane_root is None`, so a non-isolated turn under `--no-isolate-worktree` (which the driver still finalizes) would receive nothing, and the verifier prompt never includes that block at all (verified: `## Work here` is absent from the verifier prompt).

## Required tests / validation

- THE EIGHT-ASSERTION PROMPT TEST (E-01) shown FAILING at HEAD and PASSING after, both outputs pasted. A prompt test only ever run against the fixed code proves nothing about the absence it exists to prevent. State which four assertions failed at HEAD and which four passed vacuously, so a reader is not told that eight red-to-green transitions occurred when four did.
- THE NEGATIVE BRANCH PROVEN NON-VACUOUS AFTER THE FIX. This is the assertion that guards the BLOCKER (F-12) and a vacuous version of it is worthless. Paste, from the FIXED code, a prompt built with `options.self_finalize` FALSE showing the statement ABSENT, beside one built with it TRUE showing the statement PRESENT, for the same builder. Both from the same run.
- ASSERTIONS ON RENDERED OUTPUT, proven by showing the test CALLS each builder rather than reading its source. Paste the test body.
- HOST SYMMETRY PROOF: paste the shared constant and both hosts' references to it, and show the rendered statement is byte-identical between `oc_runipd` and `agy_runipd` in both the execute and the verifier prompt (four renderings, one string).
- THE THREE PROMPT-INVARIANT TESTS GREEN, named individually because each one is a way this change could break a shipped contract: `tests/test_reporting_contract.py::ParityTests::test_all_prose_surfaces_are_byte_equal_to_the_source` (proves nothing was appended after the reporting contract), `::DriverPromptTests::test_prompts_are_pure_ascii`, and `::DriverPromptTests::test_execution_prompts_retain_required_json_keys_and_rules`. Paste the module's summary line.
- `tests/test_lane_prompt_purity.py` GREEN, because the new text is emitted into the isolated prompt that module scans, and its `test_no_reworded_exception_survives_either` rejects any line combining an outside-the-lane referent with permission vocabulary (`allowed`, `permitted`, `you may write`, `exception`). Paste the summary line; if the new wording trips it, REWORD the statement rather than the test.
- NEGATIVE PROOF FOR E-04: `cannot validly finalize` no longer appears anywhere, AND `agy_runipd.build_prompt` still contains no finalize sentence (so the fix did not spread the defect). Paste both substring checks. Also paste the reworded directive and state which concrete preservation route it now names (F-17).
- THE REFUSAL MESSAGE BEFORE AND AFTER, captured by invoking `_refuse_worker_role_verb("finalize")` and pasting stderr both times, with the exit code shown UNPIPED (`cmd >/dev/null 2>&1; echo $?`) as 2 both times. CONFIRM IN WORDS that the new text asserts no OUTCOME: quote the added sentence and state that it does not say the driver will transition the plan (F-13).
- THE EXISTING ZERO-SIDE-EFFECT TESTS GREEN: `tests/test_worker_role_refusal.py` and `tests/test_turn_bounds.py` re-run with their own summary lines pasted. If this lane runs with `AW_EXECUTION_ROLE=worker`, `test_driver_own_process_is_not_worker_role` reds ENVIRONMENTALLY (measured at review: `1 failed, 6 passed`, that test alone); name it, say so, and do not modify it.
- `python3 -m pytest` BARE, before and after, both summary lines pasted and the failure-set DELTA stated explicitly. MEASURED AT REVIEW on main at HEAD `2a32d765`: `1 failed, 5919 passed, 3 skipped, 2 xfailed`, the single failure being `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose`, which trips over 189 UNTRACKED `opencode-recovery/*.md` transcripts belonging to ANOTHER PARTY in this shared checkout. Do NOT delete, move, stage or commit those files to make it green. State what YOU observe rather than quoting this number. Criterion: AFTER minus BEFORE is EMPTY, never an absolute count. Inside a lane worktree further failures are environmental (several tests read live repo state, and a lane runs with `AW_EXECUTION_ROLE=worker`, per `65sib-toz42:382`) - judge on the delta and say so.
- `aw ipd lint --phase pre-transition` conforming, pasted.
- `aw sanitize --agent` clean.

## Spec / documentation sync

NO SPEC CHANGE IS EXPECTED, and no `.spec.md` path is declared in `Scope-Paths`. The role rule already exists and is already documented in code (`ipd_lifecycle.py:51-71`); this plan advertises it, and advertising an existing rule changes no contract.

ONE COORDINATION OBLIGATION. `70pim-wob95` (`lcpolicy-01`) is authoring the lifecycle-automation policy spec and its E-01 inventories `driver_begin` and `aw ipd finalize`, i.e. it will write down WHO may perform these verbs. If it lands first, E-02's statement must use its vocabulary rather than inventing a second phrasing for the same rule. If this plan lands first, the spec should quote the prompt statement. Either order is fine; contradicting it is not.

THE PROMPT TEXT ITSELF IS AGENT-FACING, not end-user prose, so the no-dashes rule does not bind it. The refusal message (E-05) is closer to operator-facing and should stay plain either way.

## Open questions

### OQ-01: Should the prompt or the refusal tell the agent when the runner will NOT finalize?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: DELIBERATELY OPEN, WITH THE BLOCKER NAMED, because it is the item's ask (5) and the honest answer is that the information does not exist at the seam where it would have to be stated. At `build_prompt` time the runner cannot know whether its own validation/suite gate will later refuse, so a prompt sentence promising "the runner will finalize" would be a claim it cannot keep, and that is strictly worse than silence: an agent told its work will land, whose work then strands, reports success it did not earn. The REFUSAL is a better seam (by then more is known), but the refusal fires in the AGENT's process while the decision belongs to the DRIVER's, so passing the fact across requires a channel that does not exist today. The adjacent half is already owned: `98xit-miy78` makes a run whose work never landed say so in red, and `28har-haj56` makes a stranded lane visible in `aw attention`. So the operator-facing gap is being closed from the other end, which is why this stays a question rather than becoming an E-item. What a maintainer must decide: whether the AGENT needs to know at all, given that the two surfaces above tell the HUMAN.
  NARROWED AT REVIEW, AND THE NARROWING MATTERS. One half of this question turned out to be answerable now and is no longer open: WHO OWNS the transition IS knowable at prompt-build time, because `self_finalize` is a FROZEN run option the builders can read (`oc_runipd.py:3047`, read at `:6100`), and E-02 now reads it. What remains open is only whether the driver will SUCCEED, which depends on `integration_is_earned` and thus on a suite run that has not happened yet (`oc_runipd.py:3740`, gate at `:6707`). Measured: the suite failed in 11 of 47 token-bearing turns and 22 of 47 items never reached `executed`, so the unknowable half is not hypothetical. The scale of the residual question is therefore smaller than when it was written: not "who owns this" but "will the owner manage it".

### OQ-02: Does an expected-path refusal deserve a distinct exit code?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AT REVIEW IN FAVOUR OF KEEPING `EXIT_CANNOT_RUN` (2), from repository evidence rather than preference, so no maintainer round trip is needed. The tension is real: the message will now say "expected path, no further action required" while returning 2, and an agent reading exit codes still sees a failure. Three facts settle it. FIRST, the code is a SHARED constant read by other call sites, so a bespoke value for this one refusal would either need a new constant (a public behavior change to a CLI contract, out of scope for a wording plan) or would overload an existing one. SECOND, the refusal is truthful at 2: the verb really did not perform the transition, and a scripted `aw ipd finalize` inside a lane MUST NOT appear to succeed; `EXIT_CANNOT_RUN` is exactly "I cannot run this", which is what happened. THIRD, the tests that pin zero-side-effects assert this code specifically (`tests/test_worker_role_refusal.py` asserts `LC.EXIT_CANNOT_RUN`, `tests/test_turn_bounds.py` asserts `returncode != 0`), so changing it would require editing a guard whose whole purpose is to stop this behavior drifting. THE REMAINING DISCOMFORT IS REAL AND IS OWNED ELSEWHERE: making a run's reporting classify this refusal as expected rather than failed belongs to whoever owns the run summary (`98xit-miy78`), not to the exit code. Reversible either way (`yes`): nothing is published by this decision.

### OQ-03: Is a prompt-text test the right guard, or does it invite brittleness?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED IN FAVOUR OF THE TEST, with the brittleness bounded by construction. The risk is real and well known: a test pinning a whole sentence breaks on every prose improvement, gets marked annoying, and is deleted, leaving the regression unguarded. The mitigation is in E-01 and is not optional: assert a SHORT STABLE ANCHOR (the token `AW-LIFECYCLE-ROLE-001` plus one invariant phrase) on RENDERED output, never a full sentence and never the source file. That shape survives rewording while still failing if the statement disappears, which is exactly the property wanted. The alternative, trusting review to notice a deleted sentence in a 120-line f-string, is what allowed the gap to exist for the whole life of the feature.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the new test body and its ACTUAL FAILING output at HEAD, before any prompt edit, showing the FOUR POSITIVE builder assertions failing. State explicitly that the four NEGATIVE assertions pass vacuously at HEAD and are the ones that become load-bearing after E-02/E-03, so nobody reads eight passes as eight proofs. Confirm by quoting the test that it CALLS each builder and asserts on the returned string rather than reading the source file, and that the ownership signal comes from the constructed `state` and not `os.environ`. Quote the chosen anchor and state in one sentence why it is short and stable rather than a whole sentence. Name the class you added and confirm the three pre-existing classes were not edited.
  - Observed evidence: CLASS ADDED: `RoleStatementInPromptsTests` in `tests/test_worker_role_refusal.py`. The three pre-existing classes (`WorkerRolePredicateTests`, `WorkerRoleCliRefusalTests`, `ChildEnvWorkerRoleTests`) were NOT edited: `git diff tests/test_worker_role_refusal.py` is a single contiguous insertion above `class WorkerRolePredicateTests`, and all seven of their tests remain green (see V-05).
    ANCHOR: `ANCHOR_TOKEN = "AW-LIFECYCLE-ROLE-001"` plus `ANCHOR_PHRASE = "runner performs \`aw ipd begin\`"`. Short and stable because it pins the RULE'S IDENTIFIER and the one clause that cannot change without changing the rule itself, so a later prose improvement to the surrounding sentence does not break the test while deleting the statement still does.
    IT CALLS EACH BUILDER AND ASSERTS ON THE RETURNED STRING, not on source text. The helper is `_exec_prompt`/`_verifier_prompt` invoking `mod.build_prompt(...)` / `mod.build_verifier_prompt(...)` and the assertions read that return value:

        def _exec_prompt(self, mod, *, self_finalize: bool | None) -> str:
            return mod.build_prompt(
                self._item(),
                self._state(self_finalize=self_finalize),
                Path("/tmp/run-dir"),
                Path("/tmp/repo/plan.ipd.md"),
                False,
            )

    THE OWNERSHIP SIGNAL COMES FROM THE CONSTRUCTED `state`, NEVER `os.environ` (the word `environ` does not appear in the new class):

        def _state(self, *, self_finalize: bool | None) -> dict:
            state: dict = {"run_id": "run-20260101T000000Z-1", "repo": "."}
            if self_finalize is not None:
                state["options"] = {"self_finalize": self_finalize}
            return state

    ACTUAL FAILING OUTPUT AT HEAD, before any production edit (`python3 -m pytest tests/test_worker_role_refusal.py::RoleStatementInPromptsTests -o addopts="" -p no:randomly`):

        collected 4 items
        tests/test_worker_role_refusal.py F.FF                                   [100%]
        E                   AssertionError: 'AW-LIFECYCLE-ROLE-001' not found in '# OpenCode IPD Driver Turn ... : agent_workflows.oc_runipd.build_prompt does not name the rule the runner will refuse
        tests/test_worker_role_refusal.py:157: AssertionError
        E       AttributeError: module 'agent_workflows.ipd_lifecycle' has no attribute 'runner_owns_lifecycle_notice'
        FAILED tests/test_worker_role_refusal.py::RoleStatementInPromptsTests::test_all_four_builders_state_the_role_when_the_driver_owns_the_transition
        FAILED tests/test_worker_role_refusal.py::RoleStatementInPromptsTests::test_the_statement_is_ONE_constant_so_the_hosts_cannot_drift
        FAILED tests/test_worker_role_refusal.py::RoleStatementInPromptsTests::test_the_statement_names_the_agents_terminal_obligation
        ========================= 3 failed, 1 passed in 0.35s ==========================

    AND THE PER-BUILDER ABSENCE AT HEAD, measured directly so the failure is not read as one builder's problem (production code untouched at the time of this capture):

        agent_workflows.oc_runipd.build_prompt           self_finalize=None  token=False phrase=False
        agent_workflows.oc_runipd.build_prompt           self_finalize=True  token=False phrase=False
        agent_workflows.oc_runipd.build_prompt           self_finalize=False token=False phrase=False
        agent_workflows.oc_runipd.build_verifier_prompt  self_finalize=None  token=False phrase=False
        agent_workflows.oc_runipd.build_verifier_prompt  self_finalize=True  token=False phrase=False
        agent_workflows.oc_runipd.build_verifier_prompt  self_finalize=False token=False phrase=False
        agent_workflows.agy_runipd.build_prompt           self_finalize=None  token=False phrase=False
        agent_workflows.agy_runipd.build_prompt           self_finalize=True  token=False phrase=False
        agent_workflows.agy_runipd.build_prompt           self_finalize=False token=False phrase=False
        agent_workflows.agy_runipd.build_verifier_prompt  self_finalize=None  token=False phrase=False
        agent_workflows.agy_runipd.build_verifier_prompt  self_finalize=True  token=False phrase=False
        agent_workflows.agy_runipd.build_verifier_prompt  self_finalize=False token=False phrase=False

    THE ASYMMETRY, STATED EXPLICITLY SO NOBODY READS EIGHT PASSES AS EIGHT PROOFS: the FOUR POSITIVE assertions (statement present for each of the four builders when the driver owns the transition) FAILED at HEAD, as the run above shows. The FOUR NEGATIVE assertions (statement absent under `options.self_finalize: False`) PASSED VACUOUSLY at HEAD, because nothing was emitted in either branch; that is why `test_no_reworded...`-style vacuity is called out in the test's own docstring, and why V-02 additionally proves the negative branch NON-VACUOUS from the fixed code. Only four red-to-green transitions occurred, not eight. AFTER the fix the whole module is green: `11 passed in 3.27s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the shared constant and BOTH hosts' references to it, and show the rendered statement is byte-identical between `oc_runipd.build_prompt` and `agy_runipd.build_prompt`. Confirm the statement names `AW-LIFECYCLE-ROLE-001`, says the runner performs begin/finalize, says the agent must not run them, and names the outcome file as the terminal obligation. Paste the rendered prompt region showing WHERE it sits relative to the outcome-JSON block, and confirm nothing was appended after `reporting_contract.prompt_block()`. THEN THE OWNERSHIP GATE, which is the finding this V-item exists to close: paste, from the FIXED code, the same builder rendered TWICE, once with `options.self_finalize` FALSE (statement ABSENT) and once with it absent-or-true (statement PRESENT), so the negative branch is proven non-vacuous. Quote the line of code that reads the option and confirm it defaults to TRUE. Paste the summary lines of `tests/test_reporting_contract.py` and `tests/test_lane_prompt_purity.py` green.
  - Observed evidence: ONE ARCHITECTURAL CORRECTION FIRST, because it changes WHERE the work landed and a reviewer must not hunt for it at the cited lines. Since this plan was authored, `rununify` Order 04 (`10mey-yew84`) DE-DUPLICATED all four builders into `runner_shared`: `oc_runipd.build_prompt` (`:5254`) and `agy_runipd.build_prompt` (`:2383`) are now one-line host bindings over `runner_shared.build_prompt` (`:15783`), and the same holds for the two verifier builders over `runner_shared.build_verifier_prompt` (`:15453`). So the statement is emitted from ONE composer rather than two, which SATISFIES the plan's host-symmetry requirement by construction rather than by two hand-kept copies. The four builders are still asserted individually (V-01), because a host binding could still diverge.
    THE SHARED CONSTANT, `agent_workflows/ipd_lifecycle.py:74` `runner_owns_lifecycle_notice`, homed beside `LIFECYCLE_ROLE_ERROR` (`:68-71`) whose token it quotes, returning `""` when the driver does not own the transition:

        def runner_owns_lifecycle_notice(driver_owns_transition: bool) -> str:
            ...
            if not driver_owns_transition:
                return ""
            return (
                "## Who performs the lifecycle transition\n"
                "\n"
                "The runner performs `aw ipd begin` and `aw ipd finalize` for this run. Do NOT run them\n"
                "yourself: a worker-role process is refused with `AW-LIFECYCLE-ROLE-001`, because a second\n"
                "receipt and a second lifecycle transaction the driver cannot see would fork the plan's\n"
                "authority. Your terminal obligation is to write the outcome file named above and stop.\n"
            )

    THE OWNERSHIP READ, `agent_workflows/runner_shared.py:15863-15865`, the SAME expression the dispatcher uses before calling `driver_begin` (`:17189`), DEFAULTING TO TRUE so the shipped default is preserved:

        role_notice = ipd_lifecycle.runner_owns_lifecycle_notice(
            bool(state.get("options", {}).get("self_finalize", True))
        )

    THE FOUR CONTENT REQUIREMENTS, checked against the rendered statement: it names `AW-LIFECYCLE-ROLE-001`; it says "The runner performs `aw ipd begin` and `aw ipd finalize` for this run"; it says "Do NOT run them yourself"; and it names the agent's terminal obligation as "write the outcome file named above and stop". Pinned by `test_the_statement_names_the_agents_terminal_obligation`.
    HOST SYMMETRY, measured over all four builders in both branches. `distinct rendered statements across all four builders: 1`:

        agent_workflows.oc_runipd.build_prompt           sf=None  statement_present=True
        agent_workflows.oc_runipd.build_prompt           sf=True  statement_present=True
        agent_workflows.oc_runipd.build_prompt           sf=False statement_present=False
        agent_workflows.oc_runipd.build_verifier_prompt  sf=None  statement_present=True
        agent_workflows.oc_runipd.build_verifier_prompt  sf=True  statement_present=True
        agent_workflows.oc_runipd.build_verifier_prompt  sf=False statement_present=False
        agent_workflows.agy_runipd.build_prompt           sf=None  statement_present=True
        agent_workflows.agy_runipd.build_prompt           sf=True  statement_present=True
        agent_workflows.agy_runipd.build_prompt           sf=False statement_present=False
        agent_workflows.agy_runipd.build_verifier_prompt  sf=None  statement_present=True
        agent_workflows.agy_runipd.build_verifier_prompt  sf=True  statement_present=True
        agent_workflows.agy_runipd.build_verifier_prompt  sf=False statement_present=False

    THE NEGATIVE BRANCH IS NON-VACUOUS FROM THE FIXED CODE, which is the BLOCKER (F-12) this V-item exists to close. The `sf=False` rows above are ABSENT and the `sf=None`/`sf=True` rows are PRESENT, from the SAME run of the SAME builders, and `runner_owns_lifecycle_notice(False)` returns `''` while `runner_owns_lifecycle_notice(True)` returns the block. So the statement really is withheld under `--no-self-finalize`, where the agent is the only party able to transition its plan.
    PLACEMENT, rendered: immediately BEFORE the outcome-JSON instructions and AFTER the foreground-execution paragraph.

        command genuinely cannot finish in this turn, treat that as a deferred question and record the
        preserved state, rather than exiting with the work outstanding.

        ## Who performs the lifecycle transition

        The runner performs `aw ipd begin` and `aw ipd finalize` for this run. Do NOT run them
        yourself: a worker-role process is refused with `AW-LIFECYCLE-ROLE-001`, because a second
        receipt and a second lifecycle transaction the driver cannot see would fork the plan's
        authority. Your terminal obligation is to write the outcome file named above and stop.

        Before exiting, write valid JSON to /tmp/r/outcomes/01-abc123.json with at least:

    NOTHING WAS APPENDED AFTER `reporting_contract.prompt_block()`: slicing the prompt from `REPORTING_SECTION_TITLE` to end of string still byte-equals `reporting_contract.contract_text()` (`tail byte-equal to canonical contract: True`), and the statement's index (3691) is less than the contract heading's (5961).
    THE TWO PROMPT-INVARIANT MODULES GREEN: `python3 -m pytest tests/test_reporting_contract.py tests/test_lane_prompt_purity.py -o addopts=""` -> `64 passed in 16.25s` (this covers `ParityTests::test_all_prose_surfaces_are_byte_equal_to_the_source`, `DriverPromptTests::test_prompts_are_pure_ascii`, `::test_execution_prompts_retain_required_json_keys_and_rules`, and `test_lane_prompt_purity.py::test_no_reworded_exception_survives_either`, which the new wording does not trip).
    TWO SHIPPED PINS LEGITIMATELY MOVED AND ARE RE-BASED, NOT WEAKENED, each disclosed here because a reviewer must judge them: (1) `tests/test_defect_report.py::PromptSizeBudgetTests.BASELINE`, which is DEFINED as "the execute prompt's length WITHOUT the defect report" and therefore must move whenever the surrounding prompt legitimately changes, went 6089 -> 6527 (oc) and 6092 -> 6530 (agy), exactly the +438 this change adds (394 statement + 44 E-04 rewording); the QUANTITY UNDER TEST is unchanged, the report still costing EXACTLY 1137 characters on both hosts against an untouched 1500 ceiling. (2) `tests/test_rununify_host_descriptor.py::ThePromptsTests::test_the_safety_instructions_reach_BOTH_hosts_agents` pinned the literal phrase E-04 reworded; its assertions now pin the REPLACEMENT route (`preserve partial work on the branch this turn is already`, `attributable isolated branch/worktree`, `` `partial_work_location` ``) so the PROPERTY it exists to enforce (both hosts told to preserve partial work attributably) is still asserted.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the added statement from BOTH verifier builders and show it is the SAME shared constant E-02 introduced (not a second copy). Paste the substring check proving neither verifier prompt gained a "cannot validly finalize" style sentence. Show the ownership gate applies here too, by rendering one verifier prompt in each branch. State in one sentence the recorded reason the statement belongs in a prompt that never mentioned finalize, and state that the verifier runs only under `--validate` (default false) so this is prevention rather than an observed-cost fix.
  - Observed evidence: SAME CONSTANT, NOT A SECOND COPY, and this is now a structural property rather than a diff to eyeball: both verifier builders are one-line bindings over the ONE `runner_shared.build_verifier_prompt` (`:15453`), which calls the SAME `ipd_lifecycle.runner_owns_lifecycle_notice` under the SAME ownership read (`runner_shared.py:15531-15533`). `tests/test_standalone_verify.py::test_both_hosts_delegate_to_the_single_shared_composer` already pins that both hosts reach that one composer, and V-02's measurement shows `distinct rendered statements across all four builders: 1`.
    RENDERED IN THE VERIFIER PROMPT, after requirement 5's outcome JSON and before "Begin independent verification now.":

        5. **Write Verification Outcome**:
           Before exiting, write valid JSON to `/tmp/r/outcomes/01-abc123-verification.json`:
           { ... "corrections_made": [] }

        ## Who performs the lifecycle transition

        The runner performs `aw ipd begin` and `aw ipd finalize` for this run. Do NOT run them
        yourself: a worker-role process is refused with `AW-LIFECYCLE-ROLE-001`, because a second
        receipt and a second lifecycle transaction the driver cannot see would fork the plan's
        authority. Your terminal obligation is to write the outcome file named above and stop.

        Begin independent verification now.

    THE "NAMED ABOVE" REFERENCE IS ACCURATE HERE, checked rather than assumed: the verification outcome path is named at prompt index 173 and the statement sits at index 2972, so "the outcome file named above" points at something the agent has already read.
    THE OWNERSHIP GATE APPLIES HERE TOO, both branches from V-02's table: `build_verifier_prompt` with `sf=False` -> statement ABSENT, with `sf=None`/`sf=True` -> statement PRESENT, on both hosts.
    NO "cannot validly finalize" STYLE SENTENCE WAS COPIED IN: the string is absent package-wide (see V-04) and neither verifier prompt contains it; the verifier gained ONLY the shared statement.
    ONE MORE GATE THAN THE PLAN ASKED FOR, disclosed because it is a judgement I made: the statement is deliberately NOT emitted into the AUDIT rendering (`_build_audit_prompt`, reached via `audit=True`). An audit's subject plan is already TERMINAL (`plan_audit_target` refuses anything not in `executed/`), so there is no pending transition for anyone to own and the statement would describe a decision already made. The early return is placed before the notice is computed and the reason is recorded in the code comment there.
    WHY IT BELONGS IN A PROMPT THAT NEVER MENTIONED FINALIZE, in one sentence: the verifier turn is launched with the SAME work directory as the execute turn, so it carries the same `AW_EXECUTION_ROLE=worker` marking and an agent that decides on its own to "helpfully finalize" after verifying hits the identical refusal, meaning the prompt was SILENT rather than safe.
    AND THIS HALF IS PREVENTION, NOT AN OBSERVED-COST FIX: the verifier runs only under `--validate`, which defaults FALSE, so no measured turn reached the refusal from a verifier. The code comment records exactly that, so a later reader does not credit this E-item with the measured `79boq-raf31` cost.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the reworded sentence with its file:line, showing it describes the CONDITION and no longer presupposes the agent finalizes, and showing the preserve-partial-work directive that follows SURVIVES (it must not be deleted). State which concrete preservation route it now names and confirm that route exists, since the prior wording cited a "nonterminal checkpoint mechanism" that `aw ipd` does not expose; if you chose to keep the phrase, say why. Paste TWO negative checks: `cannot validly finalize` absent package-wide, and `agy_runipd.build_prompt` still containing no finalize sentence.
  - Observed evidence: THE SITE MOVED, for the same de-duplication reason V-02 records: the sentence is no longer in `oc_runipd.py` at all but in the ONE shared composer, `agent_workflows/runner_shared.py:15912-15915`. It remains exactly ONE site, and re-locating by the string (as the E-item instructs) is what found it.
    BEFORE (at HEAD):

        If the IPD cannot validly finalize, preserve partial work using the repository-supported
        nonterminal checkpoint mechanism or an attributable isolated branch/worktree. Leave every
        checkout you did not own safe for subsequent turns. Never claim executed unless the real
        terminal state and acceptance criteria support it.

    AFTER (`runner_shared.py:15912`, as RENDERED into the prompt):

        If the work is not validly complete, preserve partial work on the branch this turn is already
        on (an attributable isolated branch/worktree) and name that location in your outcome file's
        `partial_work_location`. Leave every checkout you did not own safe for subsequent turns. Never
        claim executed unless the real terminal state and acceptance criteria support it.

    IT DESCRIBES THE CONDITION, NOT THE FORBIDDEN ACTION: the opening clause is now "If the work is not validly complete", which is a fact about the WORK, and it no longer presupposes that the agent is the party attempting a finalize.
    THE PRESERVE-PARTIAL-WORK DIRECTIVE SURVIVES INTACT AND WAS NOT DELETED: "preserve partial work ...", "Leave every checkout you did not own safe for subsequent turns" and "Never claim executed unless the real terminal state and acceptance criteria support it" are all still present, verbatim.
    THE ROUTE IT NOW NAMES, and it exists: the isolated branch/worktree the turn is ALREADY on (created by the runner's own `isolate_worktree` default, and the branch this very turn is running on is `aw/lane/36res-fev61`), plus the outcome file's `partial_work_location` field, which the same prompt already requires in its JSON schema. I did NOT keep the "repository-supported nonterminal checkpoint mechanism" phrase: `aw ipd --help` exposes `lint scaffold sync execute-set board set dependencies begin finalize` and nothing checkpoint-shaped, so the old phrase sent an agent hunting for a verb the CLI does not have (F-17).
    NEGATIVE CHECK 1, `cannot validly finalize` absent package-wide: `grep -rn "cannot validly finalize" agent_workflows/ --include=*.py` -> no output. (Remaining hits in the repo are inside PLAN and BACKLOG records quoting the retired sentence, which is correct: they are history.) Rendered check: `agent_workflows.oc_runipd: 'cannot validly finalize' in prompt = False`, `agent_workflows.agy_runipd: 'cannot validly finalize' in prompt = False`.
    NEGATIVE CHECK 2, the defect did not spread to the other host: `"validly finalize" in open("agent_workflows/agy_runipd.py").read()` -> `False`. `agy_runipd` carries no finalize sentence of its own; both hosts now receive the reworded one from the single shared composer, which is host symmetry on the STATEMENT rather than on the defect.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the refusal's stderr BEFORE and AFTER, captured by invoking `_refuse_worker_role_verb("finalize")`, showing the new expected-path framing and showing the token, the "runner performs begin/finalize" clause, the "report your result instead" clause and the driver-transition clause all retained. QUOTE THE ADDED SENTENCE AND CONFIRM IN WORDS that it asserts the agent's obligation is discharged and does NOT promise the driver will succeed in transitioning the plan (measured: 22 of 47 token-bearing items never reached `executed`). Paste the UNPIPED exit code (`cmd >/dev/null 2>&1; echo $?`) as 2 both times. Paste the summary lines of `tests/test_worker_role_refusal.py` and `tests/test_turn_bounds.py` showing the zero-side-effect assertions green; if this lane runs as `worker`, name `test_driver_own_process_is_not_worker_role` as the environmental red, say so explicitly, confirm you did not modify it, and paste a run from a non-worker environment. THEN paste the BARE `python3 -m pytest` summaries before and after and state the failure-set delta explicitly, naming any residual failure as environmental and confirming no `opencode-recovery/*` file was touched.
  - Observed evidence: BEFORE (the HEAD copy of `ipd_lifecycle.py`, loaded from `git show HEAD:` so the comparison is against real HEAD and not a memory), stderr from `_refuse_worker_role_verb("finalize")`:

        AW-LIFECYCLE-ROLE-001: the runner owns begin/finalize for managed lanes; a worker-role process must not run them (refused: aw ipd finalize). The runner performs begin/finalize for this lane; report your result instead (write the outcome file the prompt names) and let the driver transition the plan.
        RETURN: 2 EXIT_CANNOT_RUN= 2

    AFTER (`agent_workflows/ipd_lifecycle.py:84`):

        AW-LIFECYCLE-ROLE-001: the runner owns begin/finalize for managed lanes; a worker-role process must not run them (refused: aw ipd finalize). The runner performs begin/finalize for this lane; report your result instead (write the outcome file the prompt names) and let the driver transition the plan. THIS IS THE EXPECTED PATH FOR A MANAGED LANE, not a failure of your work: once your outcome file is written your obligation is discharged and NO FURTHER ACTION is required from you here.
        RETURN: 2 EXIT_CANNOT_RUN= 2

    EVERY PRIOR CLAUSE RETAINED, checked by substring rather than by eye: `token retained: True`, `runner-performs clause retained: True`, `report-instead clause retained: True`, `driver-transition clause retained: True`.
    THE ADDED SENTENCE, quoted: "THIS IS THE EXPECTED PATH FOR A MANAGED LANE, not a failure of your work: once your outcome file is written your obligation is discharged and NO FURTHER ACTION is required from you here." IN WORDS, IT ASSERTS OBLIGATION DISCHARGED AND NOT OUTCOME GUARANTEED: it says what is true of the AGENT (its obligation ends at the outcome file, and there is nothing further it may legitimately do), and it makes NO claim about what the driver will achieve. It does not say the driver will transition the plan, will finalize, or will succeed; checked mechanically, `promises the driver WILL succeed: False` for the phrases "the driver will transition", "will now transition", "will finalize". That restraint is deliberate and measured: a driver finalize additionally needs the integration gate earned, which under the default `--validate=false` needs a passing driver-run suite, and 22 of 47 token-bearing items never reached `executed`, so a promise here would be broken in roughly a fifth of real cases.
    UNPIPED EXIT CODE, 2 BOTH TIMES (`cmd >/dev/null 2>&1; echo $?`): BEFORE -> `2`; AFTER -> `2`. Channel unchanged (stderr) and `EXIT_CANNOT_RUN` unchanged, per OQ-02's resolution.
    F-4 RE-CONFIRMED AT EXECUTION rather than assumed from the plan: the refusal emits neither flag (`--scope-reason present: False`, `--scope-ack present: False`), so ask (4) really was a no-op and nothing was removed.
    THE ZERO-SIDE-EFFECT TESTS GREEN. `python3 -m pytest tests/test_worker_role_refusal.py -o addopts=""` -> `11 passed in 3.27s` (7 pre-existing + 4 new). `python3 -m pytest tests/test_turn_bounds.py -o addopts=""` -> `1 failed, 75 passed in 8.19s`.
    THE ENVIRONMENTAL RED IS **NOT** THE ONE THE PLAN PREDICTED, and the correction matters. The plan expected `ChildEnvWorkerRoleTests::test_driver_own_process_is_not_worker_role` to red inside a worker lane; it does NOT, because `conftest.py:78` now pops `AW_EXECUTION_ROLE` at import time precisely so the test session is a COORDINATOR (backlog `10vut-tuj64`). The actual red is `tests/test_turn_bounds.py::TestArmedForEveryUnattendedTurn::test_the_permission_policy_by_contrast_IS_isolation_scoped`, which asserts a non-isolated turn's child carries no `OPENCODE_CONFIG_CONTENT`; this lane's own environment exports that variable, so the child inherits it. PROVED ENVIRONMENTAL by removing only that variable: `env -u OPENCODE_CONFIG_CONTENT python3 -m pytest tests/test_turn_bounds.py -o addopts=""` -> `76 passed in 8.04s`. I did not modify that test, and I did not modify `test_driver_own_process_is_not_worker_role` either.
    BARE `python3 -m pytest`, BEFORE (at HEAD `d1d6b6eb`, this lane, before any edit):

        FAILED tests/test_turn_bounds.py::TestArmedForEveryUnattendedTurn::test_the_permission_policy_by_contrast_IS_isolation_scoped
        1 failed, 8157 passed, 3 skipped, 2 xfailed, 3 warnings in 119.88s (0:01:59)

    BARE `python3 -m pytest`, AFTER:

        FAILED tests/test_turn_bounds.py::TestArmedForEveryUnattendedTurn::test_the_permission_policy_by_contrast_IS_isolation_scoped
        1 failed, 8161 passed, 3 skipped, 2 xfailed, 3 warnings in 109.69s (0:01:49)

    FAILURE-SET DELTA: **EMPTY**. The same single test fails before and after, it is the environmental one named above, and the passing count rose by 4 (the four new assertions). Judged on the delta as the plan requires, not on an absolute count.
    NO `opencode-recovery/*` FILE WAS TOUCHED, staged, moved or deleted (none appears in `git status --short` output I produced or in the staged set I committed). `aw sanitize --agent` -> `{"outcome":"clean","exit":0,"findings":0}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

THIS PLAN CARRIES NO BLOCKING QUESTION. OQ-02 (the exit code) is RESOLVED at review from repository evidence. OQ-01 (a signal for when the runner will NOT finalize) remains open, non-blocking, and NARROWER than when written: its who-owns-it half is now answerable and is built by E-02, leaving only the will-it-succeed half, which depends on a suite run that has not happened at prompt-build time. The plan delivers its value with either answer. OQ-03 is resolved.

IT CARRIES `Blocks-Release: next`, inherited from backlog `81xuy-wey73` under the all-bugs-block-release rule. The justification is not prose quality: the prompt currently invites the one action the runner will refuse, and the cost is measured in whole agent turns (`79boq-raf31` spent its terminal output reasoning about a rule that fits in one sentence).

IT DELIBERATELY REVERSES A RECORDED DECISION. `43dox-ged32` F-12 saw this mixed signal and chose enforcement over wording. A reviewer should weigh F-7 explicitly: the position here is that enforcement and advertisement are not alternatives, and that enforcing an unadvertised rule bills a full turn to teach it.

EXECUTION CONTRACT. Commit only files this plan changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A`, never `git add .`, never push. Write the FAILING TEST FIRST and paste its failure. Re-locate every symbol by NAME: both driver files are being edited by live runs, and two of this plan's own agy citations were ALREADY 46 lines stale when reviewed one day after authoring (F-15), so every line number here is a starting point, not an address. The plan is a DECLARATION of intended scope, not a stop order: if an out-of-scope edit proves necessary, make it and justify it at finalize with `--scope-reason`. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook, since `pre-commit` can leave another agent's paths in the index. THE CHECKOUT IS SHARED AND HOLDS 189 UNTRACKED `opencode-recovery/*.md` FILES THAT ARE NOT YOURS: they red one suite test (`test_only_expected_files_contain_the_full_contract_prose`) and you must NOT delete, move, stage or commit them to get green. Do NOT edit any other plan, and do NOT weaken the role rule.

POST-GATE LIFECYCLE MOVE. Do not claim done or move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms and every `V-*` above carries concrete pasted evidence, including the failing-then-passing prompt test, the NON-VACUOUS negative-branch proof (statement absent under `--no-self-finalize`, present without it, same run), the host-symmetry proof, and the before/after refusal capture with its unpiped exit code. You are running in a managed lane: do NOT run `aw ipd begin` or `aw ipd finalize` yourself. That is the very rule this plan advertises, and running it would fork the receipt the driver owns; write your outcome file and stop.
