---
id: 95fox-tew89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/95fox-tew89.jsonl; use `aw show 95fox-tew89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: host-neutral run-as dispatch and default runner routing

## Concern

The desired concise surface is aw run as gem, but aw run already owns a substantial fixed run-ledger command family. Treating profile names as dynamic top-level or run subcommands would collide with status/report/current commands and future syntax; treating unknown run tokens as selectors would make future command additions silently reinterpret existing invocations. A generic route also needs a defined default runner and must delegate without changing host-runner semantics.

## Scope

Add fixed, collision-safe aw run as PROFILE SELECTOR and aw run ipd SELECTOR subcommands. Resolve a named profile or configured default runner/profile through the shared domain, dispatch only to registered host adapters, forward selectors/direct structured overrides exactly once, retain all existing aw run ledger commands, and fail closed with actionable configuration help.

## Goal

Provide the short host-neutral command the user selected:

    aw run as gem SELECTOR

Also provide an unqualified default route without overloading unknown tokens:

    aw run ipd SELECTOR

Existing commands such as aw run status, show, evidence, start, and verify-ledger must remain byte-for-byte routed to their current ledger implementation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an E-* item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: fixed grammar and dispatch registry

- [x] E-01 Register fixed aw run as and aw run ipd parser entries under the existing run family.
  - Depends on: none
  - Expected outcome: profile names exist only as data after the literal as token, while current/future command namespaces remain protected.
  - Execution state: performed

- [x] E-02 Create run_dispatch.py with a small explicit runner registry and adapter functions. For v1, oc delegates to oc_runipd.main using its accepted canonical start/as/direct-field grammar; no shell subprocess or reconstructed prompt is introduced. Named dispatch derives runner from the profile and verifies registration; default dispatch requires a valid default_runner and per-runner/default resolution. Unknown/unimplemented runners fail with exact setup commands and never fall back to OpenCode.
  - Depends on: E-01
  - Expected outcome: generic syntax is a thin deterministic router, not a second runner, parser fork, or optimistic host detector.
  - Execution state: performed

### Task group 2: parity and namespace protection

- [x] E-03 Define and test exact parity pairs: aw run as gem X and aw oc run as gem X reach oc_runipd.main with equivalent normalized arguments; aw run ipd X and aw oc run X are equivalent when oc and gem are configured defaults; explicit --model/--variant/--agent overrides survive generic dispatch exactly once. Preserve exit codes, stdout/stderr ownership, interruption handling, and machine-output flags by returning the host runner's result directly.
  - Depends on: E-01, E-02
  - Expected outcome: generic routing adds no behavioral layer beyond runner/profile selection.
  - Execution state: performed

- [x] E-04 Add adversarial parser/dispatch tests with profiles named status, report, run, show, evidence, and future-command; prove real aw run status/report/show/evidence/start/verify-ledger still select their original handlers while aw run as status selects the profile. Prove aw status, aw gem, aw gemrun, aw run gem, aw run-gem, aw run:gem, and aw rungem are not created/interpreted as aliases; a selector equal to gem under aw run ipd remains a selector; missing profile/default/runner and malformed config fail before host invocation.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: a regression test fails if an implementation buys terseness by consuming command namespace, guessing from unknown tokens, or changing ledger routing.
  - Execution state: performed

## Project conventions discovered (Step 0)

- agent_workflows/cli.py already registers aw run as the run-ledger family with many fixed subcommands. Dynamic subparsers are incompatible with the user's no-collision requirement.
- aw oc run delegates argparse.REMAINDER to oc_runipd.main. The generic adapter should delegate to that same authoritative parser rather than duplicate its selector/session/implicit-start logic.
- The top-level CLI consistently returns delegated exit codes and centralizes KeyboardInterrupt/EOF handling.
- The Order-01 schema records default_runner separately from per-runner defaults; this supports default generic routing without guessing.
- rununify explicitly defers a unified top-level aw run facade and forbids behavior change. This new behavior is a separate Set and must be inventoried/preserved by rununify later.

## Findings

| Candidate | Collision behavior | Decision |
|---|---|---|
| aw gem | Profile occupies top-level command namespace. | Prohibited. |
| aw gemrun / aw rungem | Every profile manufactures a command and completion surface. | Prohibited. |
| aw run gem | gem conflicts with current/future run subcommands and selectors. | Prohibited. |
| aw run-gem / aw run:gem | Dynamic command token with unusual completion/help behavior. | Prohibited. |
| aw run as gem | Only as is fixed syntax; gem is data in a bounded position. | Canonical. |
| aw run ipd | Fixed explicit default-runner operation; selectors remain bounded. | Canonical default form. |
| Sequencing against an approved plan | FOUND AT REVIEW (PR-001, BLOCKER): APPROVED `74koy-sar61` is RETIRING the `aw run` noun this plan builds on (its E-05 leaves a nonzero-exit deprecation stub), and no plan in this Set mentions it. They are complementary, not contradictory: `74koy-sar61` frees the name "for a future driver verb", which is this Set. Escalated as blocking OQ-01 on the orchestrator `17yar-jow69`; recommended order is `74koy-sar61` FIRST, then this Set. Do NOT execute this plan until that order is settled. NOTE SPECIFICALLY: this plan's E-01 registers `as`/`ipd` "under the existing run family", and that family is exactly what `74koy-sar61` empties. The plan correctly defends against a DIFFERENT collision (a profile name shadowing a ledger subcommand, solved with a fixed grammar); fixed-versus-dynamic does not address the noun being retired. | Settle orchestrator OQ-01 before executing. |

## Proposed changes (ordered, validatable)

1. Add only the two fixed parser entries.
2. Delegate through a registered host adapter.
3. Prove host-specific/generic parity and override preservation.
4. Lock down command namespace with adversarial names and rejected spellings.

## Deferred / out of scope (with reason)

- Bare aw run SELECTOR is excluded because unknown-token fallback would collide with current/future fixed run commands.
- Additional runner adapters are deferred until their typed flags and durable-state behavior exist.
- Dynamic command generation, shell aliases, completion aliases, and alternate with/using/w spellings are excluded. as is the sole canonical spelling.
- Unifying host runner implementations remains rununify work; this router calls the current authority.

## Scope check

- Over-scope: no profile storage/wizard changes, OpenCode runner internals, setup integration, Agy changes, or documentation beyond command help.
- Under-scope: explicit profile route, default route, registered dispatch, direct overrides, parity, errors, and namespace non-collision are included.

## Required tests / validation

- python3 -m pytest -p no:randomly tests/test_run_dispatch.py tests/test_cli.py -q
- Parser/help snapshots for the full existing aw run family plus as/ipd.
- Mock delegation parity with exact argv and exit code.
- Negative invocation matrix for every rejected dynamic spelling and missing configuration state.
- Existing run-ledger command tests to prove no routing regression.

## Spec / documentation sync

- Update aw run help/epilog with canonical as and ipd examples while retaining every ledger example.
- Broader runner-profile documentation is Order 05.

## Open questions

### OQ-01: Must APPROVED `runnamecollapse-01` (`74koy-sar61`) land BEFORE this plan?

- Blocking: yes
- Status: resolved
- Owner: none
- Finding: PR-001
- Resolution or deferral rationale: MAINTAINER DECIDED 2026-08-31: ORDER IS `74koy-sar61` FIRST, THEN THIS SET. The rename vacates the `aw run` noun (leaving its deprecation stub), and this Set then claims the vacated name for real dispatch. This is the order both plans were designed for and the only one in which nothing breaks. CONSEQUENCE, stated plainly: this Set now DEPENDS on `74koy-sar61` reaching `executed`, and `74koy-sar61` itself carries an unresolved blocking question (how `aw runs` distinguishes a subcommand from a viewer target), so that question gates this Set too. Do NOT execute any member of this Set until `74koy-sar61` has landed. ORIGINAL FINDING AS RAISED: RAISED AT REVIEW as a BLOCKER, not agent-resolvable. This plan builds on the `aw run` noun that APPROVED `74koy-sar61` is RETIRING behind a nonzero-exit deprecation stub, and no plan in this Set mentions `74koy-sar61`. The two are COMPLEMENTARY (`74koy-sar61` frees the name "for a future driver verb", which is this Set), so the fix is ORDER, not redesign: recommended `74koy-sar61` FIRST, then this Set. Reversed, `aw run as <profile>` would begin exiting nonzero. A human must answer because it is a cross-Set execution-order decision AND `74koy-sar61` carries its own unresolved blocking OQ-03. THE SET-LEVEL QUESTION IS OQ-01 ON THE ORCHESTRATOR `17yar-jow69`; this copy exists because the review-finding escalation gate requires the plan carrying the open finding to name it, and answering the orchestrator's OQ-01 answers this one too. Do not answer them differently.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a V-* item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: Paste parser/help tests proving only fixed as and ipd were added; named/default selectors and structured overrides parse; existing run subcommands retain their handlers; and no dynamic profile command/subcommand is registered. Include the parser result for aw run as status X versus aw run status X.
  - Observed evidence: `python3 -m pytest -p no:randomly tests/test_run_dispatch.py -k "FixedGrammarRegistration or ProfileParsedAsData"` -> `7 passed, 41 deselected in 0.81s` (exit 0). `python3 -m pytest -p no:randomly tests/test_cli.py -k RunDispatchHelpSurface` -> `5 passed, 52 deselected in 0.26s` (exit 0).
    ONLY the two fixed entries exist: `test_run_family_is_exactly_the_writers_plus_the_two_fixed_routes` asserts the `aw run` choice set equals `{start,record,cancel,finalize,as,ipd}`, measured live as `{start,record,cancel,finalize,as,ipd}` in `aw run --help`. Neither route declares a flag of its own (`test_the_two_routes_declare_no_flags_of_their_own`: `flags == []`, exactly one `REMAINDER` each).
    THE `as status` VS `status` PARSER RESULT the item asks for, measured from `cli._build_parser()`:
    ```
    run as status SEL -> command=run  run_command=as     dispatch_args=['status', 'SEL']
    runs status SEL   -> command=runs runs_command=status target=SEL
    run ipd gem       -> command=run  run_command=ipd    dispatch_args=['gem']
    run start T       -> command=run  run_command=start  target=T
    ```
    So `status` after `as` is DATA (the profile name) while `status` in a command position is still the leaf. NOTE the noun: `74koy-sar61` (executed after this plan was authored) moved `status` onto the READING noun `aw runs`; `aw run status` is now correctly REJECTED, and that rejection is asserted too (see V-04). Recorded as DECISION 19-95fox-tew89-D4.
    NO dynamic command was created: `test_no_profile_name_became_a_command_or_subcommand` proves `gem`, `sonnet`, `gemrun`, `rungem`, `run-gem`, `run:gem` are absent from BOTH the top-level and the `run` choice maps, with a store on disk that defines `gem` and `sonnet`.
    Both leaves carry contract declarations (`run as`, `run ipd`, class `mutation`), and `find_undeclared_leaves` no longer reports them; the 5 it still reports (`oc profile *`) are PRE-EXISTING from Order 02 and were failing at baseline before this plan.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste adapter-registry tests showing named runner derivation, default_runner resolution, OpenCode delegation to oc_runipd.main with no subprocess/shell/prompt duplication, direct returned exit codes, and explicit failures for missing/unknown/unimplemented runners with no host invocation.
  - Observed evidence: `python3 -m pytest -p no:randomly tests/test_run_dispatch.py -k "AdapterRegistry or FailClosed"` -> `18 passed, 30 deselected in 0.54s` (exit 0).
    RUNNER DERIVATION: `resolve_named_runner('gem') == 'oc'` (from the PROFILE, never from `default_runner`); `resolve_default_runner() == 'oc'` (via `runner_profiles.resolve(generic=True)`, so the precedence chain is not forked). `registered_runners() == ['oc']`, and every adapter key is also in `runner_profiles.RUNNER_REGISTRY`.
    DELEGATION WITH NO DUPLICATION: `test_the_opencode_adapter_delegates_to_oc_runipd_main` asserts `oc_runipd.main` is called ONCE with the exact argv and that its return value (7) is returned unchanged. `test_the_adapter_uses_no_subprocess_or_shell` proves it STRUCTURALLY by walking the module AST: no `subprocess`/`os`/`shlex`/`pty` import, no `system`/`Popen`/`run`/`spawn`/`execv`/`fork` reference, no `shell=` keyword. (Written as an AST walk after a substring scan was measured to fail on the docstring, which mentions "subprocess" while promising not to use one.)
    EXIT CODES RETURNED DIRECTLY: `test_the_host_exit_code_is_returned_unchanged` for 0, 1, 2, 3, 130 on both routes.
    EVERY REFUSAL HAPPENS BEFORE HOST INVOCATION (each asserts `host_calls == 0` and exit 2): unknown profile (message names `aw oc profile add nope`), absent `default_runner` (message contains `does not guess`), absent store, malformed JSON store, unsupported `schema_version`, a profile whose runner has no adapter (`no dispatch adapter`), bare `as`, and `as --model ...`. `test_a_registered_but_unimplemented_runner_is_a_distinct_refusal` proves "known runner, no adapter" is NOT reported as "not a runner", because the two have different fixes. There is no fallback to OpenCode on any of these paths.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste exact mock-call parity for aw run as gem X versus aw oc run as gem X and aw run ipd X versus defaulted aw oc run X. Show model/variant/agent overrides appear exactly once and stdout/stderr/exit ownership remains delegated.
  - Observed evidence: `python3 -m pytest -p no:randomly tests/test_run_dispatch.py -k HostParity` -> `11 passed, 37 deselected in 1.11s` (exit 0).
    EXACT FORWARDED ARGV, captured by patching `oc_runipd.main` and driving the real `cli.main` (synthetic models only):
    ```
    run as gem SEL                                                    -> rc=0 argv=['as', 'gem', 'SEL']
    oc run as gem SEL                                                 -> rc=0 argv=['as', 'gem', 'SEL']
    run ipd SEL                                                       -> rc=0 argv=['SEL']
    oc run SEL                                                        -> rc=0 argv=['SEL']
    run as gem SEL --model synthetic/x --variant low --agent build     -> rc=0 argv=['as','gem','SEL','--model','synthetic/x','--variant','low','--agent','build']
    oc run as gem SEL --model synthetic/x --variant low --agent build  -> rc=0 argv=['as','gem','SEL','--model','synthetic/x','--variant','low','--agent','build']
    run ipd --prepare-only SEL                                        -> rc=0 argv=['--prepare-only', 'SEL']
    oc run --prepare-only SEL                                         -> rc=0 argv=['--prepare-only', 'SEL']
    ```
    Each generic form is BYTE-IDENTICAL to its host-specific twin. Parity also holds for the long spelling (`opencode runipd as gem SEL`).
    OVERRIDES EXACTLY ONCE: asserted per flag and for all three together, counting occurrences in the forwarded argv (`argv.count(flag) == 1` and `argv.count(value) == 1`). The router never re-resolves launch fields, so the host applies each exactly once.
    OWNERSHIP DELEGATED: the default route forwards NO `as` clause (`test_default_route_forwards_no_as_clause`), so the host applies its own default profile; `aw run as gem --help` forwards `['as','gem','--help']` identically to the host spelling, so the DRIVER prints its own help; the `--` literal-selector escape reaches the host intact (`['--','as']`); and exit codes are returned unchanged (V-02).
    BOTH ENTRY PATHS AGREE: `test_both_entry_paths_produce_identical_argv` runs the pre-`parse_args` interception and the parsed-namespace branch and asserts identical rc and argv, so the two registrations cannot drift.
    END-TO-END, NOT ONLY MOCKED: with a temp `XDG_CONFIG_HOME` store, `aw run as gem 95fox-tew89 --prepare-only` exited 0 and the driver printed `Launch: model=synthetic/test-model (profile); variant=high (profile); profile=gem (requested)`, proving the clause reached the real resolver.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the adversarial command matrix for profiles status/report/run/show/evidence/future-command, existing run-ledger handlers, selector gem under run ipd, malformed/missing config, and every prohibited dynamic spelling. Include full existing run-family test output proving no routing regression.
  - Observed evidence: `python3 -m pytest -p no:randomly tests/test_run_dispatch.py -k "LedgerRoutingUnchanged or ProhibitedSpelling or SelectorAmbiguity"` -> `12 passed, 36 deselected in 2.98s` (exit 0).
    COMMAND-LIKE PROFILES: with a store defining `status`, `report`, `run`, `show`, `evidence`, `future-command`, each is reachable after `as` and forwards as DATA (`test_every_command_like_profile_name_is_reachable_after_as`: `aw run as <name> SEL` -> `['as','<name>','SEL']` for all six).
    THE ADVERSARIAL MATRIX, measured live (`host_calls` is the number of times the host runner was invoked):
    ```
    PROHIBITED SPELLINGS (must fail, host never invoked):
      aw gem                     rc=2 host_calls=0     aw run gem            rc=2 host_calls=0
      aw gemrun                  rc=2 host_calls=0     aw run gem SEL        rc=2 host_calls=0
      aw rungem                  rc=2 host_calls=0     aw run with gem SEL   rc=2 host_calls=0
      aw run-gem                 rc=2 host_calls=0     aw run using gem SEL  rc=2 host_calls=0
      aw run:gem                 rc=2 host_calls=0     aw run w gem SEL      rc=2 host_calls=0
      aw run future-command      rc=2 host_calls=0
    REAL LEDGER LEAVES (must NOT reach host):
      aw run start T   rc=2 h=0    aw run record T   rc=2 h=0    aw run cancel T rc=2 h=0
      aw run finalize T rc=2 h=0   aw runs show T    rc=2 h=0    aw runs status T rc=2 h=0
      aw runs evidence T rc=2 h=0  aw runs verify-ledger T rc=2 h=0
    MOVED VIEWERS STILL REJECTED UNDER aw run (74koy-sar61's contract preserved):
      aw run show rc=2 h=0   aw run status rc=2 h=0   aw run evidence rc=2 h=0
      aw run verify-ledger rc=2 h=0
    aw status (a profile named `status` must NOT capture it):  rc=0 host_calls=0
    ```
    (The exit 2 on the real ledger leaves is the fixture's missing target/flag, not a routing error: `test_writer_leaves_still_select_the_ledger_dispatcher` proves WHERE each lands by patching `run_cli.run_cli` and asserting it is entered with the right `run_command`, which is a stronger claim than an exit code.)
    SELECTOR AMBIGUITY: `aw run ipd gem` forwards `['gem']` with no `as` injected, identical to `aw oc run gem`, so a profile-like token without `as` stays a selector. A profile can never be NAMED `as` (`RESERVED_PROFILE_NAMES`), and a second `as` clause is refused by the driver (exit 2) rather than silently accepted.
    MISSING/MALFORMED CONFIG: covered in V-02 (unknown profile, absent default, absent store, malformed JSON, bad schema version - all exit 2 with zero host invocations).
    NO ROUTING REGRESSION IN THE EXISTING RUN FAMILY: `python3 -m pytest -p no:randomly tests/test_run_dispatch.py tests/test_run_noun_split.py` -> `64 passed in 7.02s` (exit 0). `tests/test_run_noun_split.py` is the characterization suite that pins the exit CLASS of all twelve ledger leaves plus the bare viewer; it passes unchanged apart from the ONE generalized assertion recorded as DECISION 19-95fox-tew89-D2.
    WHOLE SUITE: bare `python3 -m pytest` -> `31 failed, 5336 passed, 3 skipped, 2 xfailed in 110.52s`. All 31 failures are PRE-EXISTING: a baseline run at HEAD 33cbcdc2 with this plan's changes removed failed 35, and `comm -13 baseline final` is EMPTY, i.e. this plan introduces ZERO new failures (4 baseline failures are live-repo/order-sensitive and did not recur). `aw sanitize --agent` -> `"outcome":"clean","findings":0`; `git diff --check` clean.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:

1. Human approval is required; there are no unresolved questions.
2. Orders 01 through 03 must be executed. If oc_runipd's as grammar is absent, STOP rather than duplicate it.
3. Touch only Scope-Paths. Preserve every existing aw run subcommand and its current dispatch/exit behavior.
4. The literal as namespace is the only named-profile route. Do not add convenience aliases or unknown-token inference.
5. Run every named focused and existing run-family test and paste ACTUAL output with exit codes; unrun is not pass.
6. Commit only this plan's files, path-scoped; inspect git diff --cached --name-only; never use git add -A, bare git add, git commit -a, --no-verify, or push.
7. After every E/V item passes, run aw ipd lint --phase pre-transition, then aw ipd finalize PLAN --actor AGENT/MODEL --message SUMMARY --apply. Lifecycle transition is not an E-item.
