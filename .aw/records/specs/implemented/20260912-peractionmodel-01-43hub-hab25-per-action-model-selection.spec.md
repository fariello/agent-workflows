---
id: 43hub-hab25
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/43hub-hab25.jsonl; use `aw show 43hub-hab25`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Per-action model selection: the unit a model attaches to

## Scope

A model preference attaches to a ROLE (a kind of work), declared in a top-level roles map that extends verify_with rather than superseding it

## 1. Why this record exists

The next action that wants a particular model must find an ANSWER here instead of re-deriving the
analysis. That is the whole deliverable: backlog item `39ruc-xix20` was filed as a "decided-but-unscoped
design question", and a decision that lives only in a closed item is a decision the repository
loses.

It records what plan `20jej-fom75` (`actmodel` Order 01) decided and built, and it records the parts that
were deliberately NOT built, with the reasons, so a later reader can tell a boundary from an
omission.

## 2. The question, and the correction that reframed it

The item asked: the runner resolves ONE model identity for a whole run, so a cheap action such as
the orchestrator probe cannot choose a cheap model. What should a model preference attach to?

THE FRAMING WAS WRONG, and the correction decides everything downstream. The item, and the plan
graduated from it, framed this as COST CONTROL. The maintainer rejected that outright on 2026-09-08:

> It is NOT about just getting a cheap model. It's about getting the best model for the job. Writing
> prose? Sonnet 5. Writing code? Opus 5. Writing code fast? Gemini 3.8 Flash, with Opus 5
> validation. Doing research online? GPT 5.6 Sol High. Checking content? Haiku.

Two consequences follow, and both are load-bearing:

1. THE UNIT IS DECIDED BY FITNESS FOR TASK, not by an extensibility count or a rate of new actions.
   The maintainer's categories ARE roles: they are kinds of work, not step names.
2. "RECORD IT AND BUILD NOTHING YET" STOPPED BEING AVAILABLE. Deferral was affordable only under the
   cost framing, whose bound was that probe verdicts are cached against a content digest so waste
   scales with plan churn. A quality argument has every run as a beneficiary, and caching is
   irrelevant to it.

## 3. The starting point: a per-role preference had ALREADY shipped

The measurement that motivated the item (`grep role agent_workflows/runner_profiles.py` returns
zero) is TRUE and MISLEADING. The shipped mechanism spells the concept `verify_with`, so a term
search could not see it. A vocabulary grep is not a capability measurement.

What `82zeg-mic81` (`runprofile` Order 06, `- Status: executed`) had already shipped, and what this
design therefore had to EXTEND rather than invent:

- A per-role model preference for ONE role, the verifier: `verify_with`, in both
  `ALLOWED_PROFILE_KEYS` and `ALLOWED_DEFAULTS_KEYS`.
- A settled precedence chain for a model preference:
  `explicit --verify-with > profile's own verify_with > defaults.verify_with > ABSENT`, where ABSENT
  means "the verifier uses the executor's own launch".
- A REFERENCE, not an inline model string. The recorded reason is that an inline model "would fork
  the one place a launch identity is defined"; a reference reuses a whole already-validated profile.
- A LOAD-TIME refusal of a dangling reference (`_validate_verify_reference`), because a silent
  fallback would let "the operator believe an independent model verified the work when the same
  model did".
- A schema version bump 1 -> 2 with `SUPPORTED_SCHEMA_VERSIONS` reading both, so ABSENT is the whole
  backward-compatibility story.

What was still genuinely absent when `20jej-fom75` ran: any way for an ARBITRARY kind of work to
declare a preference. `resolve_launch_profile` and `resolve_launch_pair` in
`agent_workflows/runners/oc.py` resolved one launch identity for the whole run for every action
except the verifier.

## 4. The decisions

### 4.1 The unit is a ROLE, from a CLOSED vocabulary

`ROLE_NAMES` is exactly six: `write-prose`, `write-code`, `write-code-fast`, `research-online`,
`check-content`, `verify`.

The first five are the maintainer's own categories, taken verbatim rather than reinterpreted. The
sixth, `verify`, exists because the shipped `verify_with` field had to become an ENTRY in this map
rather than remain a parallel field; mapping the verifier onto `check-content` would have been wrong
twice, since `verify_with` is per-PROFILE ("verify THIS profile's work with X") while
`check-content` is a kind of work, and the existing `--verify-with` chain would then silently have
become a second way to set `check-content`.

CLOSED, NOT OPEN, is a validation decision rather than a taste one. An arbitrary action key cannot
be checked, so a preference for a MISSPELLED action would be a silent no-op: it would sit in the
store looking effective and route nothing, and the operator would discover it from the bill. A
closed enum makes that a load-time refusal, which is the trade the dangling-reference check and
`FORBIDDEN_PROFILE_KEYS` already make everywhere else in the module.

### 4.2 Where it is declared: a TOP-LEVEL `roles` map

```json
{
  "schema_version": 3,
  "roles": {"write-prose": "sonnet", "write-code": "opus", "verify": "opus"},
  "profiles": {"opus": {"runner": "oc", "model": "vendor/strong-1"}}
}
```

TOP LEVEL, not per profile, for two reasons. First, a role is a property of the WORK, not of one
launch identity: "which model writes prose" no more belongs inside the `gem` profile than
`defaults.profiles` does. Second, per-profile placement would let N profiles each declare a role map
with no rule saying which wins, which is the "two switches for one behavior" defect the module's
precedence chains exist to prevent.

There is also a scope reason, recorded because it is the kind of thing that later looks arbitrary:
per-profile placement would have widened `ALLOWED_PROFILE_KEYS`, which is verified in
`tests/test_runner_profiles.py` (and was pinned literally in the retired runner-profiles end-to-end
suite, removed in `19313eed7`) and enumerated in user-facing prose in `docs/runner-profiles.md`;
`20jej-fom75` declared neither that retired end-to-end suite nor `docs/runner-profiles.md` in `Scope-Paths`.
The top-level shape needed neither.

EACH VALUE IS A PROFILE REFERENCE, for `verify_with`'s reason exactly, and a dangling role reference
is REFUSED AT LOAD by `_validate_referential_integrity`.

### 4.3 Precedence: the role map is a NEW BOTTOM TIER of the ONE existing chain

```text
explicit --verify-with > profile's own verify_with > defaults.verify_with > roles["verify"] > ABSENT
```

This is what "EXTEND, do not supersede or layer" means concretely. The role map is consulted ONLY
where the shipped chain had already fallen through to ABSENT, so it can ADD an answer where there
was none and can never CHANGE an answer an existing document already produced. Every configuration
written before this field resolves byte-identically, which is asserted rather than assumed.

Question 2 of the item ("where is the preference declared, with what precedence") is therefore not
answered by analogy. A model preference ALREADY resolved this way, `55mur-nob14` having set the pattern
with the `validate` tri-state and `82zeg-mic81` having applied the same chain to `verify_with`. A third
variant would have been the defect. The provenance value is `role-map`, DISTINCT from `defaults`,
because an operator debugging "why did it run on that model" needs to know which tier spoke.

### 4.4 An unprovidable model: TWO cases, opposite answers

The item recommended a single answer ("warn and fall back, never fail the run"). That contradicts
shipped behavior, and the two cases genuinely differ:

- (A) AN UNRESOLVABLE REFERENCE, naming something that matches no profile. REFUSE AT LOAD TIME. This
  is what `_validate_verify_reference` already does, and the role map does the same, for the reason
  the code states: a silent fallback means the failure is "invisible in the result rather than
  visible in the bill". It is a configuration error, knowable and fixable at load, and refusing it
  costs nothing.
- (B) A RESOLVED PROFILE WHOSE MODEL THE HOST CANNOT PROVIDE AT LAUNCH. WARN AND FALL BACK, do not
  fail the run, and record the fallback in run state so it is LOUD rather than merely printed. Here
  the item's reasoning holds: "Failing closed on a MODEL CHOICE is probably wrong, since the work
  can still be done, just more expensively." It is discovered mid-run, where refusing would waste a
  queue for no safety gain.

Case (A) was IMPLEMENTED by `20jej-fom75` in `agent_workflows/runner_profiles.py`. Case (B) is
now IMPLEMENTED on OpenCode in `agent_workflows/runners/oc.py` (`run_opencode`,
`classify_model_unavailable`, `_resolve_model_fallback`, and `_record_model_fallback`, landed by
plan `63jod-top59` / `rolefinish` Order 02) with behavioral test coverage in
`tests/test_model_unavailable_fallback.py`: on a launch-time model-unavailable refusal before
substantive tool or step work completes, OpenCode preserves the initial failed log as
`<stem>-model-unavailable<suffix>`, warns on stderr, records a `model-unavailable-fallback` entry
in `events.jsonl` and `state.json`, retries once on the executor launch (for verifier turns with a
distinct executor model) or host default (omitting `--model` and `--variant`) without mutating
frozen `state["options"]`, and completes without failing the run when the fallback succeeds.

The sandbox precedent (`select_execution_profile` RAISES rather than degrading) is worth stating but
is the WEAKER analogy: it fails closed because degradation removes a SECURITY boundary, whereas
`verify_with` shows this module already fails closed on a MODEL question for an INTEGRITY reason,
which is the nearer case.

### 4.5 Cache validity across a preference change: KEEP IT AND RECORD THE ANSWERING MODEL

Options, with their costs:

- Invalidate on model change. Safe, expensive, and it defeats the caching that made the probe free.
- KEEP AND RECORD which model answered. Cheap, and it lets a reader distrust a weak verdict.
- Keep only when the new model is "stronger". Needs a model RANKING the repository does not have;
  embedding a fast-moving external judgement in durable config would age badly. Recommended AGAINST.

KEEP AND RECORD is chosen, anchored to the maintainer's 2026-09-07 ruling on the analogous case
(`53heq-pic48` OQ-01: use the run's resolved model and record which model answered "so a future reader
can distrust a verdict produced by a weak model").

HISTORICAL NOTE AND CURRENT STATUS: When `20jej-fom75` was authored on 2026-09-12, `53heq-pic48`
and `69qiw-huk95` were unexecuted and no verdict store existed yet. Both `53heq-pic48` and
`69qiw-huk95` have since reached `executed` under `.aw/records/plans/executed/`, and the coverage
verdict store now exists in `agent_workflows/coverage_record.py` (`read`, `is_current`, `write`),
which stores the coverage verdict and content-only `probe_cache_digest` alongside the answering
model (`actor.model`) in the plan metadata log. `agent_workflows/runner_shared.py`
(`probe_orchestrator`) consults `coverage_record.is_current` before calling a model and serves a
current verdict with `cached=True` and `calls=0` while preserving the original answering model
attribution. Behavioral tests in `tests/test_coverage_record.py` (added by plan `96yih-ruc33`)
verify this retention across a model preference change.

### 4.6 Schema version progression (`SCHEMA_VERSION = 3`)

When `20jej-fom75` landed on 2026-09-12, `SCHEMA_VERSION` deliberately stayed at 2 because no
writer emitted `roles` and no consumer read it yet, avoiding a premature version bump while
committing that the bump had to accompany role consumption.

That bump is now LANDED and verified:

- `agent_workflows/runner_profiles.py` sets `SCHEMA_VERSION = 3` and
  `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (originally bumped by `38xan-quv61` for
  top-level `states`). Existing version 1 and version 2 stores continue to load unchanged without
  silent migration.
- `runner_profiles.set_role` (exposed via `aw profile set-role` by `77daj-nez85` / `rolefinish`
  Order 01) writes `schema_version = 3` whenever a role binding is written, so an older `aw`
  refuses the store with an upgrade message instead of reporting `roles` as an unknown field.
  Clearing a role via `aw profile clear-role` (`set_role(cfg, role, None)`) preserves
  `cfg.schema_version`, matching `clear_state_profile`.
- `docs/runner-profiles.md` documents `roles`, `roles["verify"]`, `aw profile set-role` /
  `clear-role` / `list`, schema version 3 role writes, and OpenCode R-6b fallback (`96yih-ruc33`).
- Schema version 3 is pinned in `tests/test_runner_profiles.py` and
  `tests/test_runner_profiles_verbs.py` (the legacy runner-profiles end-to-end suite was retired
  in `19313eed7`).

## 5. Disposition of `verify_with`: EXTENDED

Recorded explicitly, because a shipped schema key's future must be findable from the decision that
affects it:

- `verify_with` is NOT removed, NOT renamed, and NOT deprecated. It remains valid at both levels,
  still mutable through `set_verify_with_default`, and still resolves exactly as it did.
- `verify` is an ENTRY in the role map, and the map is a TIER of the same chain, so there is one
  chain rather than two switches.
- Retiring the key, if ever wanted, is separate compatibility work with its own migration.
- `82zeg-mic81`'s PLAN file is in `executed/` and was not touched. What this record disposes of is its
  FIELD, by extension; the plan itself shipped and its fate is not a live question.

## 6. What is deliberately NOT built (boundaries, not omissions)

- FIVE ROLES STILL HAVE NO CONSUMER (`roles["verify"]` IS CONSUMED). `roles["verify"]` already
  routes the verifier launch (`provenance: role-map`) via `runner_profiles.resolve()` in
  `agent_workflows/runners/oc.py` (`resolve_launch_pair`, for verifier and audit turns) and in
  `agent_workflows/runners/agy.py` (`_audit_launch_options`, for Antigravity audit turns, falling
  back cleanly to the `agy` default profile when `roles["verify"]` names a profile owned by
  another runner). The remaining five roles (`write-prose`, `write-code`, `write-code-fast`,
  `research-online`, `check-content`) remain validated schema entries with no consumer yet:
  declaring them routes no model until a follow-on plan wires them. A reader must not mistake a
  populated binding for one of those five roles for active routing.
- THE PRODUCING-PLUS-VALIDATING PAIR (`20jej-fom75` OQ-05, tracked here as `OQ-01`, OPEN, owner:
  maintainer). The maintainer's fifth example ("Writing code fast? Gemini 3.8 Flash, with Opus 5
  validation") wants a role to name TWO models. The ruling was "role to model mapping now, pairing
  recorded as the next step". It is not a trivial extension: it crosses `validate` (WHETHER a
  verifier turn runs) and `verify_with` (WHICH profile runs it), which the module says must not be
  conflated; it must say whether it inherits the ONE-HOP rule (DECISION 06-82zeg-mic81-D1, under
  which a verifier profile's own `verify_with` is INERT); and "with Opus 5 validation" may mean
  the existing verifier turn with a different model or a new intra-action pairing, which are
  different builds. An object role value is REFUSED BY NAME with a message citing OQ-05, so the
  pair cannot become quietly expressible without a decision.
- CROSS-HOST ROUTING BOUNDARY. All three registered runners now read `runner_profiles`: OpenCode
  (`agent_workflows/runners/oc.py`), Antigravity (`agent_workflows/runners/agy.py`, which reads
  `model` and `validate` on runs and consumes `verify_with` / `roles["verify"]` on audit turns via
  `_audit_launch_options`), and Kiro (`agent_workflows/runners/kiro.py`, which resolves profiles
  via `runner_profiles.resolve()`). However, execution-turn `verify_with` routing and R-6b
  launch-time model-unavailable fallback remain OpenCode-specific (`agent_workflows/runners/oc.py`),
  and verifying under a different runner than the executor is still not supported.
- A MODEL RANKING OR STRENGTH ORDER (Section 4.5).
- THE PROBE'S CACHE STORAGE, owned by `agent_workflows/coverage_record.py` (delivered by executed
  plan `69qiw-huk95`), separate from `agent_workflows/runner_profiles.py`.
- THE `validate` TRI-STATE, owned by `55mur-nob14`. Note the distinction the module insists on:
  `validate` decides WHETHER a verifier turn runs, `verify_with` decides WHICH profile runs it.

## 7. Requirements

- R-1 A model preference attaches to a ROLE, a kind of work, from a CLOSED vocabulary. An unknown
  role name is refused at load with a message listing the vocabulary.
- R-2 The vocabulary is the maintainer's five kinds of work plus `verify`. Widening it is a decision,
  recorded here and pinned by a test.
- R-3 A role's value is a PROFILE REFERENCE, never an inline model, and never an object. A dangling
  reference is refused at load time.
- R-4 `roles["verify"]` is the BOTTOM TIER of the existing `verify_with` chain, below
  `defaults.verify_with` and above ABSENT. No existing configuration's resolution may change.
- R-5 `verify_with` remains valid, resolvable and mutable. This design EXTENDS it.
- R-6 An unresolvable reference is REFUSED at load (case A). An unprovidable-at-launch model WARNS,
  falls back, and records the fallback in run state without failing the run when the fallback
  succeeds (case B; implemented for OpenCode in `agent_workflows/runners/oc.py`).
- R-7 A cached artifact produced under model A stays valid when the preference changes, with the
  ANSWERING MODEL recorded alongside it.
- R-8 Making `roles` writable and consumable requires `SCHEMA_VERSION` 3,
  `SUPPORTED_SCHEMA_VERSIONS` reading 1, 2, and 3, user documentation in `docs/runner-profiles.md`,
  and schema-version pin tests in `tests/test_runner_profiles.py` and
  `tests/test_runner_profiles_verbs.py` (Section 4.6; the legacy end-to-end suite was retired in
  `19313eed7`).
- R-9 A role naming a producing plus a validating model stays INEXPRESSIBLE until `OQ-01`
  (`20jej-fom75` OQ-05) is decided, enforced by a typed refusal that cites the open question.

## 8. Open questions

### OQ-01: Should a role be able to name a PRODUCING plus a VALIDATING model?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: RAISED HERE AT REVIEW because this spec's own R-9 makes a
  requirement conditional on an open question that lived only in plan `20jej-fom75` (as its OQ-05), so a reader
  of the spec alone could not see what R-9 waits on or who owns it. The question is the maintainer's fifth
  example, "Writing code fast? Gemini 3.8 Flash, with Opus 5 validation", which wants one role to name two
  models. The 2026-09-08 ruling was "role to model mapping now, pairing recorded as the next step", so the
  DEFERRAL is already decided; what is open is the DESIGN, and it is genuinely the maintainer's because it
  is a public configuration shape. NOT BLOCKING because R-9 ships a typed refusal, so the pair cannot
  become quietly expressible while the question waits; a decision is needed only when someone wants the
  capability. WHAT WOULD CLOSE IT: a ruling on three points Section 6 already names, namely whether pairing
  crosses `validate` (WHETHER a verifier turn runs) and `verify_with` (WHICH profile runs it) in a way the
  module permits, whether it inherits the ONE-HOP rule under which a verifier profile's own `verify_with`
  is inert, and whether "with Opus 5 validation" means the existing verifier turn with a different model or
  a new intra-action pairing, which are different builds.

## 9. Acceptance criteria

ADDED AT REVIEW, because the spec had none: it carried nine requirements and no criterion, so nothing
stated what evidence would satisfy or refuse a claim of completion. Each criterion names the requirements
it covers, and the coverage map at the end makes an uncovered MUST visible.

- **A-1** (R-1, R-2) A role name outside the closed vocabulary is REFUSED at load with a message listing
  the vocabulary, and a test pins the vocabulary's exact membership so widening it fails the suite rather
  than passing silently. Evidence: the refusal message, plus the vocabulary assertion.
- **A-2** (R-3) A role value that is an inline model string, a non-string, or an OBJECT is refused; the
  object case is refused BY NAME with a message citing the open question that owns pairing. Evidence: all
  three refusals, and the object refusal's message text.
- **A-3** (R-3, R-6 case A) A role naming no existing profile is refused AT LOAD, and no mutator can leave
  a dangling role behind (including removing a profile a role references). Evidence: the load refusal plus
  the mutator cases.
- **A-4** (R-4) `roles["verify"]` resolves ONLY where the shipped chain fell through to ABSENT, and never
  overrides `--verify-with`, a profile's own `verify_with`, or `defaults.verify_with`. Evidence: the
  resolution at each tier with the role map present, showing the role map speaks last.
- **A-5** (R-4) EVERY configuration written before this field resolves BYTE-IDENTICALLY. Evidence: a
  pre-existing document's resolution and its serialized bytes before and after, equal. This is the
  criterion that proves "extend, do not supersede", and it must be asserted rather than assumed.
- **A-6** (R-4) The provenance of a role-map answer is reported as `role-map`, distinct from `defaults`, so
  an operator debugging which tier spoke can tell them apart. Evidence: the provenance value on a
  role-resolved launch.
- **A-7** (R-5) `verify_with` remains valid at both levels, resolvable, and mutable through its existing
  setter. Evidence: a round trip through the setter with the role map also present.
- **A-8** (R-6 case B) An unprovidable-at-launch model WARNS on stderr, falls back once (to the
  executor launch for a verifier turn with a distinct executor model, or to the host default
  omitting `--model` and `--variant`), RECORDS a `model-unavailable-fallback` entry in
  `events.jsonl` and `state.json` without mutating frozen `state["options"]`, preserves the failed
  initial log, and does NOT fail the run when the fallback succeeds. Implemented for OpenCode in
  `agent_workflows/runners/oc.py` (`run_opencode`, `classify_model_unavailable`,
  `_resolve_model_fallback`, `_record_model_fallback`) and verified in
  `tests/test_model_unavailable_fallback.py`.
- **A-9** (R-7) A cached artifact produced under model A stays valid when the preference changes,
  with the ANSWERING MODEL recorded beside it. Implemented by `agent_workflows/coverage_record.py`
  (content-only `probe_cache_digest` and answering model in the metadata log) and
  `agent_workflows/runner_shared.py` (`probe_orchestrator`), and verified across a model preference
  change in `tests/test_coverage_record.py`.
- **A-10** (R-8) `SCHEMA_VERSION` is 3 with `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))`
  (bumped by `38xan-quv61`, and written on role bindings by `runner_profiles.set_role` /
  `aw profile set-role` in `77daj-nez85`), `docs/runner-profiles.md` documents `roles` and the CLI
  and fallback contract (`96yih-ruc33`), and schema version 3 is pinned in
  `tests/test_runner_profiles.py` and `tests/test_runner_profiles_verbs.py` (the legacy end-to-end
  suite was retired in `19313eed7`).
- **A-11** (R-9) A producing-plus-validating pair stays INEXPRESSIBLE until the open question is decided,
  enforced by a typed refusal citing it. Evidence: the refusal and the citation (this is A-2's object case,
  asserted here for the requirement it defends rather than the shape it rejects).
- **A-12** (Section 6 boundary) `roles["verify"]` already routes the verifier launch (`provenance:
  role-map`) in `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and on Antigravity audit
  turns in `agent_workflows/runners/agy.py` (`_audit_launch_options`); the remaining five
  unconsumed roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`,
  `check-content`) remain validated schema entries that route NO model until a consumer exists.
  Evidence: resolving a launch with those five roles declared leaves the launch identity unchanged.

COVERAGE: R-1 A-1; R-2 A-1; R-3 A-2/A-3; R-4 A-4/A-5/A-6; R-5 A-7; R-6 A-3 (case A) and A-8 (case B);
R-7 A-9; R-8 A-10; R-9 A-11. Every requirement is covered, and all twelve criteria (A-1 through A-12)
are backed by verified implementation, behavioral tests, and user documentation.

## 10. Implementation status

All requirements R-1 through R-9 and acceptance criteria A-1 through A-12 are implemented and
tested across the following landed plans (spec status remains `approved`; promotion to
`implemented` is reserved for maintainer attestation):

- **Core schema, vocabulary, precedence, and R-9 refusal (`20jej-fom75` / `actmodel` Order 01)**:
  Implemented R-1 through R-5, R-6 case A, and R-9 in `agent_workflows/runner_profiles.py` with
  tests in `tests/test_runner_profiles.py` (`ROLE_NAMES` pinned at the six named roles,
  `PROVENANCE_ROLE_MAP = "role-map"`, `roles` top-level key without widening
  `ALLOWED_PROFILE_KEYS`, referential integrity, byte-identical legacy resolution, and typed object
  refusal citing `20jej-fom75` OQ-05).
- **Schema version 3 and `roles["verify"]` consumers (`38xan-quv61`, `agent_workflows/runners/oc.py`,
  `agent_workflows/runners/agy.py`)**: `SCHEMA_VERSION` is 3 with
  `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))`. `roles["verify"]` is consumed via
  `runner_profiles.resolve()` by `agent_workflows/runners/oc.py` (`resolve_launch_pair`) on
  verifier and audit turns and by `agent_workflows/runners/agy.py` (`_audit_launch_options`) on
  audit turns; `agent_workflows/runners/kiro.py` also resolves launch profiles through
  `runner_profiles.resolve()`. The five non-`verify` roles remain validated schema entries awaiting
  consumers.
- **Coverage verdict store (`69qiw-huk95`, `53heq-pic48`) and R-7 retention tests (`96yih-ruc33`)**:
  `agent_workflows/coverage_record.py` stores the verdict and content-only `probe_cache_digest`
  alongside the answering model in the metadata log, `agent_workflows/runner_shared.py`
  (`probe_orchestrator`) serves current verdicts without re-querying a model, and
  `tests/test_coverage_record.py` verifies retention and model A attribution across model
  preference changes (R-7 / A-9).
- **Role CLI commands and schema v3 role writes (`77daj-nez85` / `rolefinish` Order 01)**:
  Exposed `runner_profiles.set_role` via host-neutral `aw profile set-role <role> <profile>` and
  `aw profile clear-role <role>` in `agent_workflows/cli.py`, displayed role bindings in
  `aw profile list` (human `role bindings:` footer and `--json` `data.roles`), bumped
  `schema_version` to 3 on non-`None` role writes while preserving `cfg.schema_version` on clear,
  and added behavioral tests in `tests/test_runner_profiles_verbs.py` (R-8 / A-10).
- **OpenCode R-6b launch-time model-unavailable fallback (`63jod-top59` / `rolefinish` Order 02)**:
  Implemented launch-time model-unavailable detection, preserved `<stem>-model-unavailable<suffix>`
  log, stderr warning, durable `model-unavailable-fallback` records in `events.jsonl` and
  `state.json`, and bounded single retry without mutating frozen `state["options"]` in
  `agent_workflows/runners/oc.py` with behavioral tests in
  `tests/test_model_unavailable_fallback.py` (R-6 case B / A-8).
- **User documentation and spec amendment (`96yih-ruc33` / `rolefinish` Order 03)**:
  Documented `roles`, `roles["verify"]` tier 4 precedence, `aw profile set-role` / `clear-role` /
  `list`, `remove_profile` refusal for role-referenced profiles, schema version 3 writes, and
  OpenCode R-6b fallback in `docs/runner-profiles.md`, and amended this specification to replace
  the stale 2026-09-13 claims (including legacy module names `oc_runipd.py` and `agy_runipd.py`,
  which were replaced by `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`).
  `OQ-01` remains `open` (`Blocking: no`, owner: `maintainer`).

HISTORICAL BASELINE (2026-09-13 spec-review round 1 at HEAD `9697856e`): originally verified R-1
through R-5, R-6 case A, and R-9 when `SCHEMA_VERSION` was 2 and no consumer read `roles` yet;
superseded in implementation details by the 2026-12-07 entries above.

ONE NAMING HAZARD RECORDED AT REVIEW, because it will confuse the next reader and is not a defect in
either place: `agent_workflows/host_adapters.py` ALSO defines a closed set of things it calls roles
(`ROLE_ROUTER`, `ROLE_ISOLATED_EXECUTOR`, `ROLE_NONINTERACTIVE_RUNTIME`, `ROLE_PERMISSION_GATE`) with a
`resolve_role_target` resolver. Those are HOST CAPABILITIES (what a host can do), unrelated to this spec's
KINDS OF WORK (what a model is good at). The two vocabularies are disjoint and must not be unified or
cross-validated; a plan that wires a consumer should say which it means at every call site.
