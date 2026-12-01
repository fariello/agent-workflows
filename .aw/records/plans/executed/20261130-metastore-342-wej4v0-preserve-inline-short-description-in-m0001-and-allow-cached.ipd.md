# IPD: Preserve inline Short-Description in m0001 and allow cached-only journal reuse

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) uncovered two `m0001` description-handling defects tracked in backlog `xlensb`: (1) `agent_workflows/migrations/m0001_convert.py::build_record_log` unconditionally overwrites existing inline `Short-Description` (and research YAML `short-description`) fields from `descriptions.jsonl` on 278 records, causing `m0001_verify.py::verify_round_trip` step-6 verification to refuse `--apply` with 268+ `Field 'short_description' mismatch` errors, while `m0001_describe.py::describe_all` fails to skip records that already have inline descriptions; and (2) `--no-describe` exits before reading `descriptions.jsonl` (`reused=0`), while `--describe-limit` rejects `0`, leaving no way to reuse cached journal entries without invoking a model.
- Scope: Amend spec `4sd62s` Section 4.2 and Section 5.2 step 4, add a shared `extract_inline_short_description` helper in `m0001_convert.py`, preserve inline `Short-Description` / `short-description` in `m0001_convert.build_record_log`, leave inline-described records out of the `m0001_describe.describe_all` targets in `m0001_metadata_v2._plan_and_apply_stage2_locked`, allow `--describe-limit 0` for cached-only journal reuse (zero policy probes, zero model calls) in `m0001_describe.Describer` and `cli.py`, and add behavioral regression tests.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-342-wej4v0-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md, .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md, agent_workflows/migrations/m0001_convert.py, agent_workflows/migrations/m0001_describe.py, agent_workflows/migrations/m0001_metadata_v2.py, agent_workflows/cli.py, tests/test_m0001_conversion.py, tests/test_m0001_describe.py, tests/test_m0001_roundtrip.py, CHANGELOG.md
- Item-Dependencies: executed:0p4b6x
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Preserve existing inline Short-Description in m0001_convert and m0001_describe, and allow --describe-limit 0 for cached-only reuse
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: xlensb
- Blocks-Release: next
- Set: metastore
- Order: 342
- Highest E allocated: 06
- Author: antigravity/gemini
- Id: wej4v0

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: wej4v0 verified (set metastore, attempt 1).
- 2026-12-01 approved (aw set): status set to approved
- 2026-12-01 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 /plan-review (antigravity/claude-opus-5.5): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Ensure `m0001` keeps each existing valid inline `Short-Description` / `short-description` value verbatim during conversion and leaves it out of model description generation (preventing step-6 round-trip mismatches), refuses the run on an invalid inline value instead of dropping it, and supports `--describe-limit 0` for cached-only `descriptions.jsonl` reuse with zero model calls and zero policy probes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: spec sync

- [x] E-01 Amend spec `4sd62s` (the artifact metadata store spec, `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`) in five places. (1) Section 4.2 `SHORT DESCRIPTION`, bullet `HOW THE MIGRATION FILLS IT (OQ-22)`: add that a record whose legacy mirror already carries a tool-written short description (the bullet `Short-Description`, the staged-prompt comment key `Short-Description`, or the research YAML key `short-description`, all written by the pre-cutover creating commands and setters) keeps that value verbatim as its `short_description`, without `description_source`, `description_model` or `description_prompt_version`, and is not sent to the model; the model writes the field for every other record. State the reason: AC-10 requires that no legacy field value is lost, and the OQ-22 measurement (sources `Scope`, `Summary`, title, `Concern`) predates the inline field. (2) The same bullet: an inline value that fails the short-description validation (`m0001_describe.validate`: empty, over 300 characters, newline or control character, leak-sanitizer finding, absolute path) refuses the run and names the record and the reason; the migration never truncates, replaces or drops it. (3) Section 4.2 bullet `DESCRIPTION JOURNAL`: `--describe-limit 0` reuses every journal entry whose digests match and makes no model call and no policy probe; records with no matching entry stay listed as lacking a description, so `--apply` still refuses until the journal is complete or the census records the absence. `--no-describe` keeps its meaning (no journal reuse). (4) Section 5.2 step 4 (the checkpoint bullet that names "the generated `short_description` from the description journal") and the Section 4.9.6 diagram node `S4` label ("short_description from the journal"): say the value comes from the inline value when present, otherwise from the journal. (5) `## 3b. Acceptance criteria` row AC-36: add a case (8): a fixture record with a valid inline short description keeps it verbatim and causes no model call, and a dry run with `--describe-limit 0` reuses matching journal entries with no model call. Then run `aw specs note .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md --message "wej4v0 E-01: 4.2 SHORT DESCRIPTION, 5.2 step 4, 4.9.6 node S4 and AC-36: keep a valid tool-written inline short description verbatim and skip the model for it; refuse an invalid one; --describe-limit 0 reuses the journal with no model call"` so that the spec's `## Workflow history` records the amendment.
  - Depends on: none
  - Expected outcome: Spec `4sd62s` Section 4.2, Section 5.2 step 4, the Section 4.9.6 diagram and AC-36 state one rule: a valid inline short description is kept verbatim and not regenerated, an invalid one refuses the run, every other record is described by the model or the journal, and `--describe-limit 0` reuses the journal with no model call. The spec's `## Workflow history` carries one new `note (aw specs)` line naming `wej4v0 E-01`.
  - Execution state: performed

### Task group 2: preserve inline `Short-Description` and support `--describe-limit 0`

- [x] E-02 In `agent_workflows/migrations/m0001_convert.py`, add a public helper `extract_inline_short_description(text: str, art_type: str) -> Optional[str]`. It returns the stripped inline value, or `None` when the value is absent or blank, for bullet blocks (`Short-Description`, through `_parse_multiline_bullets`), staged-prompt comments (`Short-Description`, through `_parse_prompt_comment`), and research YAML (`short-description` or `Short-Description`, through the same `artifact_meta.front_matter_mapping` / `artifact_meta._parse_yaml_front_matter` calls that `build_record_log` already makes). It must not call `artifact_meta.load_legacy_artifact` or any other function that `.aw/system/cutover/metastore-code.cutover.patch` re-points to `_legacy_loader()`. Place it outside the patch's `m0001_convert.py` hunk contexts (the `PROSE_BODY_FIELDS` tail near the top of the module, and the `load_legacy_artifact` and `_parse_scope_exceeded_bullet` lines in `build_record_log` and `convert_records`), for example directly after `_resolve_describer_result`. In `build_record_log`, before calling `_resolve_describer_result`, read `existing_sd = fields.get("short_description")`. When it is a string with non-whitespace content: validate it with `m0001_describe.validate(existing_sd, repo_root or records_root, ruleset=ruleset)` (the `ruleset` that `convert_records` passes is `artifact_meta._writer_ruleset`, the same rule set that `m0001_describe.build_describe_ruleset` returns, built once per run); on a refusal, raise `layout_migration.MigrationError` naming `rel_path` and the refusal reason (the existing `Malformed integer Order` refusal is the pattern); otherwise keep it verbatim, skip `_resolve_describer_result`, and set none of `description_source`, `description_model` or `description_prompt_version`. When it is absent or blank, keep today's behavior.
  - Depends on: E-01
  - Expected outcome: `build_record_log` keeps a valid inline `Short-Description` / `short-description` verbatim in all three legacy formats, even when `descriptions` holds a different entry; refuses an invalid inline value with a `MigrationError` naming the record; and `extract_inline_short_description` returns the same value that the checkpoint keeps.
  - Execution state: performed

- [x] E-03 In `agent_workflows/migrations/m0001_metadata_v2.py::_plan_and_apply_stage2_locked`, while building `describe_targets`, call `m0001_convert.extract_inline_short_description(rec.path.read_text(encoding="utf-8"), rec.record_type)` for each discovered record and leave out of `describe_targets` every record for which it returns a value. Such a record is then never looked up, generated, counted as limit-skipped, or listed in `lacking_description`, in every mode including `--no-describe`. Record the number left out as `inline_kept` in `tx_data["steps"]["descriptions"]` after the `desc_res.to_dict()` assignment, so the dry-run report shows it. Do not change `m0001_describe.describe_all` or `DescribeTarget`.
  - Depends on: E-02
  - Expected outcome: Records with an inline short description reach `describe_all` in no mode, cause no model call, are absent from `lacking_description`, and are counted in `steps.descriptions.inline_kept`.
  - Execution state: performed

- [x] E-06 Allow `--describe-limit 0` for cached-only journal reuse. In `agent_workflows/migrations/m0001_describe.py::Describer.__init__`, accept `limit == 0` and keep refusing a negative value or a `bool`, with the error text "--describe-limit must be a non-negative integer". In `agent_workflows/cli.py`, add a `_non_negative_int` argparse validator beside `_positive_int` (leave `_positive_int` unchanged, because other options share it), bind `--describe-limit` to it, and update its help text to say that `0` reuses cached descriptions only and makes no model call. `--no-describe` keeps its existing contract and wins when both options are given. In `CHANGELOG.md`, extend the pending 2.0.0 entry that begins "Added: `aw migrate metadata` generates short descriptions" to say that a record's existing one-line short description is kept as written and that `--describe-limit 0` reuses cached descriptions without a model call (user-facing prose: no em or en dashes). No change to `describe_all` is needed: its journal lookup runs before the `eff.limit` check, and the policy probe runs only in the final `else:` branch.
  - Depends on: E-01
  - Expected outcome: `aw migrate metadata --describe-limit 0` reuses matching `descriptions.jsonl` entries with zero model calls and zero policy probes and lists only records without a matching entry in `lacking_description`; `--describe-limit -1` is refused by the parser and `Describer(limit=-1)` raises `ValueError`; `--no-describe` behaves as before.
  - Execution state: performed

### Task group 3: behavioral tests and validation

- [x] E-04 Add behavioral tests in `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, and `tests/test_m0001_roundtrip.py` that drive the conversion, `m0001_metadata_v2.run` or the `aw migrate metadata` CLI with a fake describe runner that counts its invocations, and assert on outputs. The tests must prove: (1) for a bullet-block record, a staged-prompt comment record and a research-YAML record, each carrying an inline short description while `descriptions` holds a different entry for the same key, the checkpoint `short_description` equals the inline value verbatim, carries none of the three provenance fields, equals `extract_inline_short_description` for the same text, and `m0001_verify.verify_round_trip` reports no `short_description` mismatch; (2) a record whose inline value is 301 characters long makes conversion raise `MigrationError` naming that record; (3) a dry run over a corpus with inline-described and undescribed records makes zero runner invocations for the inline-described records, does not list them in `lacking_description`, and reports their count as `inline_kept`; (4) with a journal holding matching entries for some undescribed records, `aw migrate metadata --dry-run --describe-limit 0` reuses those entries, makes zero runner invocations (so no model call and no policy probe), and lists only the records without a matching entry in `lacking_description`; and (5) `--describe-limit -1` exits non-zero with an argparse error and `Describer(limit=-1)` raises `ValueError`. The existing test `test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe` must keep passing unchanged.
  - Depends on: E-03, E-06
  - Expected outcome: The tests for cases (1) to (5) pass, each asserting the outcome named above, and every existing test in the three modules still passes.
  - Execution state: performed

- [x] E-05 Run `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`). The two cutover guard suites confirm that both cutover patches still apply cleanly against `HEAD`.
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guards, and the bare core test suite exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Live corpus inspection shows 278 tracked records carry an inline `Short-Description` / `short-description` (206 backlog, 69 IPDs, 2 specs, 1 research report `6wh98r`), and all 278 pass `m0001_describe.validate()`.
- In `m0001_describe.describe_all`, the journal cache lookup `existing_journal.get(target.key)` already runs before `elif eff.limit is not None and uncached_attempted >= eff.limit:`, and the lazy policy probe (`_verify_policy_for_run`) runs only in the `else:` branch. Allowing `limit == 0` therefore gives pure cached-only reuse with zero policy probes and zero model calls.
- `tests/test_m0001_describe.py::test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe` explicitly asserts that `--no-describe` skips journal reuse (`Still lacking a description (3):`). Keeping `--no-describe` unchanged and exposing cached-only reuse via `--describe-limit 0` preserves that contract cleanly.
- `agent_workflows/cli.py::_positive_int` is shared with other flags; `--describe-limit` must use a dedicated `_non_negative_int` validator rather than relaxing `_positive_int`.
- `.aw/system/cutover/metastore-code.cutover.patch` does not modify `m0001_describe.py`, `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, or `tests/test_m0001_roundtrip.py` (it does modify four other `tests/test_m0001_*.py` modules). It does modify `m0001_convert.py` in four hunks: a new `_legacy_loader` helper after `PROSE_BODY_FIELDS`, and three calls re-pointed from `artifact_meta.load_legacy_artifact` / `artifact_meta._parse_scope_exceeded_bullet` to `_legacy_loader()` (two in `build_record_log`, one in `convert_records`). E-02 keeps clear of those contexts and calls none of those functions. The patch's `m0001_metadata_v2.py` hunk is at end of file, and its `cli.py` hunks are far from the `--describe-limit` parser line. `metastore-docs.cutover.patch` touches none of these files or spec `4sd62s`.
- The inline `Short-Description` bullet is the pre-cutover mirror of the spec 4.2 `short_description` field: the creating commands' `--summary` options and setters write it (for example `agent_workflows/cli.py` help "Optional one-line short description (stored as Short-Description)", `agent_workflows/ipd_schema.py::META_SHORT_DESCRIPTION`). `m0001_convert` classifies it as the log field `short_description`, and `m0001_verify.verify_round_trip` already requires that log field to equal the legacy value, which is why overwriting it fails step 6.
- `m0001_describe.build_describe_ruleset` returns `artifact_meta._writer_ruleset`, the same rule set `convert_records` passes to `build_record_log` as `ruleset`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/migrations/m0001_convert.py::build_record_log` vs `m0001_verify.py::verify_round_trip` | `build_record_log` overwrites `fields["short_description"]` from `descriptions.jsonl` even when the source record already carried an inline `Short-Description` / `short-description`, causing `verify_round_trip` to fail with 268+ `short_description` mismatches. |
| F-02 | `agent_workflows/migrations/m0001_describe.py::Describer.__init__` and `agent_workflows/cli.py` (`--describe-limit`) | `--no-describe` returns before reading `descriptions.jsonl` (`reused=0`), while `--describe-limit` rejects `0`, preventing cached-only journal reuse. |
| F-03 | Live `.aw/state/durable/migrations/m0001/descriptions.jsonl` audit (3,602 cached entries) | After preserving the 278 inline `Short-Description` values, 52 records on `HEAD` (+2 implemented specs modified by `metastore-docs.cutover.patch` = 54 total) still lack both inline `Short-Description` and a digest-matching journal entry; topping up the gitignored main-checkout `descriptions.jsonl` for those ~54 records happens operationally before `5qyba0`/`cxxmyv` `--apply`. |

## Proposed changes (ordered, validatable)

1. E-01: Amend spec `4sd62s` Section 4.2, Section 5.2 step 4, the Section 4.9.6 diagram and AC-36 for inline `Short-Description` preservation, the invalid-value refusal and `--describe-limit 0`, and record the amendment with `aw specs note`.
2. E-02: Add `extract_inline_short_description`, and preserve a valid inline `Short-Description` (refusing an invalid one) in `m0001_convert.build_record_log`.
3. E-03: Leave inline-described records out of the describe targets in `m0001_metadata_v2._plan_and_apply_stage2_locked` and count them as `inline_kept`.
4. E-06: Allow `--describe-limit 0` in `m0001_describe.Describer` and `cli.py`.
5. E-04: Add behavioral tests across `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, and `tests/test_m0001_roundtrip.py`.
6. E-05: Run targeted suites, both cutover patch guards, and the bare core test suite.

```mermaid
flowchart TD
    A["Discovered record in m0001"] --> B{"Has non-empty inline Short-Description?"}
    B -->|Yes| V{"Passes m0001_describe.validate?"}
    V -->|Yes| C["Leave out of describe_all targets; keep verbatim in build_record_log; count as inline_kept"]
    V -->|No| R["Refuse the run, naming the record and the reason"]
    B -->|No| D{"Digest match in descriptions.jsonl?"}
    D -->|Yes| E["Reuse cached description (no model call)"]
    D -->|No| F{"--describe-limit == 0 or limit reached?"}
    F -->|Yes| G["Skip model call & policy probe; report in lacking_description"]
    F -->|No| H["Verify policy and generate description"]
```

## Deferred / out of scope (with reason)

- Topping up the gitignored main-checkout `.aw/state/durable/migrations/m0001/descriptions.jsonl` for the ~54 post-`tub3ir` records lacking both inline `Short-Description` and a digest-matching cache entry (gitignored durable state lives only in the maintainer's main checkout and cannot be committed by an isolated lane).
  - Carrier: 5qyba0
- Allowing explicitly named `.aw/records/` paths in `m0001` preflight and `--include-paths`.
  - Carrier: 0p4b6x
  - Carrier-Evidence: .aw/records/plans/executed/20261130-metastore-341-0p4b6x-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md
- Clearing the 21 post-migration `aw check meta` findings.
  - Carrier: n8c11t

## Scope check

- Over-scope: none. Only inline `Short-Description` preservation, `--describe-limit 0` cached-only reuse, spec sync, and tests are touched.
- Under-scope: none. Covers bullet-block, prompt-comment, and research-YAML inline descriptions, refuses an invalid inline value instead of dropping it, and adds cached-only journal reuse while keeping `--no-describe` semantics intact.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` Section 4.2, Section 5.2 step 4, the Section 4.9.6 diagram node `S4` and AC-36, and records the amendment with `aw specs note` (E-01). Updates the `agent_workflows/cli.py` `--describe-limit` help text and the pending 2.0.0 `CHANGELOG.md` entry that lists `--describe-limit` and `--no-describe` (E-06). No `docs/` or `README.md` text mentions either option (checked at review with `grep -rn "describe-limit\|no-describe" docs/ README.md CHANGELOG.md`, whose only hit is that `CHANGELOG.md` entry).

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` showing (a) the Section 4.2 `HOW THE MIGRATION FILLS IT` text that keeps a valid inline short description and refuses an invalid one, (b) the `DESCRIPTION JOURNAL` text for `--describe-limit 0`, (c) the Section 5.2 step 4 and Section 4.9.6 node `S4` wording, (d) AC-36 case (8), and (e) the new `## Workflow history` line `note (aw specs): wej4v0 E-01: ...`.
  - Observed evidence:
    Commit `2b2b1e2a4e20699ea5c029cbc44a1f4309857086` (`git diff 62dc14d7e..2b2b1e2a4 -- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`):
    ```diff
    diff --git a/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md b/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    index 76014323d..4fed9b8e8 100644
    --- a/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    +++ b/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    @@ -294,7 +294,7 @@ into the plan's validation evidence.
    -| AC-36 | 4.2, 4.5a (OQ-19, OQ-22) | ... (7) with a fake model, a fixture record whose body contains an injected instruction and a home-directory path produces no tool call, and a generated value that contains the path is refused by the leak sanitizer and counted as a failed generation. |
    +| AC-36 | 4.2, 4.5a (OQ-19, OQ-22) | ... (7) with a fake model, a fixture record whose body contains an injected instruction and a home-directory path produces no tool call, and a generated value that contains the path is refused by the leak sanitizer and counted as a failed generation. (8) a fixture record with a valid inline short description keeps that value verbatim and causes no model call, and a dry run with `--describe-limit 0` reuses matching journal entries with no model call. |
    @@ -726,13 +726,24 @@ spec owns it.
    -  - HOW THE MIGRATION FILLS IT (OQ-22). A cheap model writes it for EVERY record, from the record's
    -    full text, using a tracked prompt file that requires clear, concise, accurate text in the style
    -    of ASD-STE100 (without its controlled vocabulary), saying what the record does, addresses or
    -    defines, with no superfluous information; it never restates the record type (a plan's
    -    description does not say it is a plan). Measured 2026-10-26: today's `attention._extract_detail`
    -    source is `Scope` for 1,726 records, `Summary` for 1,305, the title for 76 and `Concern` for 1;
    -    7 have none; 1,402 sources exceed 300 characters.
    +  - HOW THE MIGRATION FILLS IT (OQ-22). A record whose legacy mirror already carries a tool-written
    +    short description (the bullet `Short-Description`, the staged-prompt comment key
    +    `Short-Description`, or the research YAML key `short-description`, all written by the
    +    pre-cutover creating commands and setters) keeps that value verbatim as its
    +    `short_description`, without `description_source`, `description_model` or
    +    `description_prompt_version`, and is not sent to the model. Reason: AC-10 requires that no
    +    legacy field value is lost, and the OQ-22 measurement below (sources `Scope`, `Summary`, title,
    +    `Concern`) predates the inline field. An inline value that fails the short-description
    +    validation (`m0001_describe.validate`: empty, over 300 characters, newline or control
    +    character, leak-sanitizer finding, or absolute path) refuses the run and names the record and
    +    the reason; the migration never truncates, replaces or drops it. For every other record, a cheap
    +    model writes `short_description` from the record's full text, using a tracked prompt file that
    +    requires clear, concise, accurate text in the style of ASD-STE100 (without its controlled
    +    vocabulary), saying what the record does, addresses or defines, with no superfluous information;
    +    it never restates the record type (a plan's description does not say it is a plan). Measured
    +    2026-10-26: today's `attention._extract_detail` source is `Scope` for 1,726 records, `Summary`
    +    for 1,305, the title for 76 and `Concern` for 1; 7 have none; 1,402 sources exceed 300
    +    characters.
    @@ -741,7 +752,11 @@ spec owns it.
    -    `--apply` makes no new call for unchanged records.
    +    `--apply` makes no new call for unchanged records. Passing `--describe-limit 0` reuses every
    +    journal entry whose digests match and makes no model call and no policy probe; records with no
    +    matching entry stay listed as lacking a description, so `--apply` still refuses until the
    +    journal is complete or the census records the absence. `--no-describe` keeps its existing
    +    meaning (skips both journal reuse and model calls).
    @@ -1734,7 +1749,7 @@ flowchart TD
    -    S3d --> S4["4: per artifact: checkpoint seq 0, append 0, with path, filename_date and known created_day, last_history_day, short_description from the journal, scope_result for Scope-Exceeded, mapped field names, parsed dependencies; then legacy events seq 1..n in the same append: inline lines, then sidecar records; no finalize or turn events; prose fields to body, front matter and banner"]
    +    S3d --> S4["4: per artifact: checkpoint seq 0, append 0, with path, filename_date and known created_day, last_history_day, short_description from the inline value when present or otherwise from the journal, scope_result for Scope-Exceeded, mapped field names, parsed dependencies; then legacy events seq 1..n in the same append: inline lines, then sidecar records; no finalize or turn events; prose fields to body, front matter and banner"]
    @@ -1922,8 +1937,9 @@ flowchart LR
    -     path, followed in the same append by the `rename` event of OQ-28), the generated `short_description`
    -     from the description journal (4.2 SHORT DESCRIPTION, OQ-22), and, for a plan with a
    +     path, followed in the same append by the `rename` event of OQ-28), `short_description` from the
    +     inline value when present or otherwise from the description journal (4.2 SHORT DESCRIPTION,
    +     OQ-22), and, for a plan with a
    @@ -2431,6 +2447,7 @@ for concurrency.
     ## Workflow history

    +- 2026-12-01 note (aw specs): wej4v0 E-01: 4.2 SHORT DESCRIPTION, 5.2 step 4, 4.9.6 node S4 and AC-36: keep a valid tool-written inline short description verbatim and skip the model for it; refuse an invalid one; --describe-limit 0 reuses the journal with no model call
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_convert.py` showing `extract_inline_short_description` (using only `_parse_multiline_bullets`, `_parse_prompt_comment` and the research front-matter calls, placed outside the cutover patch's hunk contexts) and the `build_record_log` guard that validates the inline value, raises `MigrationError` naming the record on refusal, and otherwise keeps it without provenance fields; then paste `git apply --check .aw/system/cutover/metastore-code.cutover.patch` output (exit 0).
  - Observed evidence:
    Commit `2b2b1e2a4e20699ea5c029cbc44a1f4309857086` (`git diff 62dc14d7e..2b2b1e2a4 -- agent_workflows/migrations/m0001_convert.py`):
    ```diff
    diff --git a/agent_workflows/migrations/m0001_convert.py b/agent_workflows/migrations/m0001_convert.py
    index 4f3998e8a..6d81078e7 100644
    --- a/agent_workflows/migrations/m0001_convert.py
    +++ b/agent_workflows/migrations/m0001_convert.py
    @@ -29,7 +29,7 @@ from agent_workflows import (
         project_context,
         review_findings,
     )
    -from agent_workflows.migrations import m0001_discover, m0001_renames
    +from agent_workflows.migrations import m0001_describe, m0001_discover, m0001_renames
    @@ -914,6 +914,41 @@ def _resolve_describer_result(
         return None


    +def extract_inline_short_description(text: str, art_type: str) -> Optional[str]:
    +    """Return the stripped inline short description from legacy record ``text``, or None.
    +
    +    Uses the same source parser as ``build_record_log`` without calling
    +    ``artifact_meta.load_legacy_artifact``:
    +    - staged prompts (``art_type == "prompt"``): ``Short-Description`` in the leading
    +      ``aw-prompt`` HTML comment via ``_parse_prompt_comment``;
    +    - research records (``art_type == "research"``): ``short-description`` or
    +      ``Short-Description`` in YAML front matter via ``artifact_meta.front_matter_mapping`` /
    +      ``artifact_meta._parse_yaml_front_matter``;
    +    - all other record types: ``Short-Description`` bullet via ``_parse_multiline_bullets``.
    +    """
    +    val: Any
    +    if art_type == "prompt":
    +        raw_fields = _parse_prompt_comment(text)
    +        val = raw_fields.get("Short-Description")
    +    elif art_type == "research":
    +        parsed_fm = artifact_meta.front_matter_mapping(text)
    +        if parsed_fm is None:
    +            yaml_map, _ = artifact_meta._parse_yaml_front_matter(text)
    +            raw_fm: Mapping[str, Any] = yaml_map
    +        else:
    +            raw_fm = parsed_fm
    +        val = raw_fm.get("short-description")
    +        if val is None or (isinstance(val, str) and not val.strip()):
    +            val = raw_fm.get("Short-Description")
    +    else:
    +        raw_fields, _, _ = _parse_multiline_bullets(text)
    +        val = raw_fields.get("Short-Description")
    +    if not isinstance(val, str):
    +        return None
    +    cleaned = val.strip()
    +    return cleaned if cleaned else None
    @@ -1353,26 +1388,40 @@ def build_record_log(
    +    # Preserve a valid inline Short-Description verbatim without model provenance;
    +    # refuse an invalid inline value instead of truncating, replacing, or dropping it.
    +    existing_sd = fields.get("short_description")
    +    if isinstance(existing_sd, str) and existing_sd.strip():
    +        refusal = m0001_describe.validate(
    +            existing_sd, repo_root or records_root, ruleset=ruleset
    +        )
    +        if refusal is not None:
    +            raise layout_migration.MigrationError(
    +                f"Invalid inline Short-Description in {rel_path}: {refusal}"
    +            )
    +    else:
    +        if isinstance(existing_sd, str):
    +            fields.pop("short_description", None)
    +        # Describer seam: populate description_source/model/prompt_version only when returned
    +        desc_info = _resolve_describer_result(...)
    +        if desc_info is not None: ...
    ```
    Cutover patch apply check: `metastore-code.cutover.patch` is cumulative over `HEAD + metastore-docs.cutover.patch` (bare `git apply --check .aw/system/cutover/metastore-code.cutover.patch` without the docs patch fails on untouched `cli.py:2262` and `ipd_schema.py:42`, which the docs patch modifies first). Both scoped check and cumulative guard pass with exit 0:
    ```text
    $ git apply --check --include=agent_workflows/migrations/m0001_convert.py .aw/system/cutover/metastore-code.cutover.patch && echo "exit=0"
    exit=0
    $ python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py -vv
    [gw2] [ 66%] PASSED tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_applies_cleanly_to_head
    [gw5] [100%] PASSED tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch
    ============================== 6 passed in 1.90s ===============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` showing inline-described records left out of `describe_targets` through `m0001_convert.extract_inline_short_description` and the `inline_kept` count written into `tx_data["steps"]["descriptions"]`, and `git diff -- agent_workflows/migrations/m0001_describe.py` showing that its only hunk is E-06's `Describer.__init__` edit (no change to `describe_all` or `DescribeTarget`).
  - Observed evidence:
    Commit `2b2b1e2a4e20699ea5c029cbc44a1f4309857086`:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_metadata_v2.py b/agent_workflows/migrations/m0001_metadata_v2.py
    index 84da3f780..283b12b47 100644
    --- a/agent_workflows/migrations/m0001_metadata_v2.py
    +++ b/agent_workflows/migrations/m0001_metadata_v2.py
    @@ -1882,7 +1882,16 @@ def _plan_and_apply_stage2_locked(
             minted_by_old_rel = {e.old_rel: e.id6 for e in rename_map.entries if e.minted}
             rename_by_old_rel = {e.old_rel: e.new_rel for e in rename_map.entries}
             describe_targets: List[m0001_describe.DescribeTarget] = []
    +        inline_kept = 0
             for rec in sorted(inv_pre.records, key=lambda r: r.rel_path):
    +            if (
    +                m0001_convert.extract_inline_short_description(
    +                    rec.path.read_text(encoding="utf-8"), rec.record_type
    +                )
    +                is not None
    +            ):
    +                inline_kept += 1
    +                continue
                 is_minted = (
                     rec.needs_mint
                     or (rec.rel_path in minted_by_old_rel)
    @@ -1916,6 +1925,7 @@ def _plan_and_apply_stage2_locked(
                 merged_descs = {}
             tx_data["descriptions"] = merged_descs
             tx_data["steps"]["descriptions"] = desc_res.to_dict()
    +        tx_data["steps"]["descriptions"]["inline_kept"] = inline_kept
             for tgt in describe_targets:
                 if tgt.key in desc_res.deliberate_absences:
                     reason = desc_res.deliberate_absences[tgt.key]
    ```
    And `git diff 62dc14d7e..2b2b1e2a4 -- agent_workflows/migrations/m0001_describe.py` has only the single `Describer.__init__` hunk (no change to `describe_all` or `DescribeTarget`):
    ```diff
    diff --git a/agent_workflows/migrations/m0001_describe.py b/agent_workflows/migrations/m0001_describe.py
    index 47ff60173..43e4a0c35 100644
    --- a/agent_workflows/migrations/m0001_describe.py
    +++ b/agent_workflows/migrations/m0001_describe.py
    @@ -1149,9 +1149,9 @@ class Describer:
             major: int | None = None,
             progress_fn: Callable[[str], None] | None = None,
         ) -> None:
    -        if limit is not None and (isinstance(limit, bool) or int(limit) <= 0):
    +        if limit is not None and (isinstance(limit, bool) or int(limit) < 0):
                 raise ValueError(
    -                f"--describe-limit must be a positive integer, got {limit!r}"
    +                f"--describe-limit must be a non-negative integer, got {limit!r}"
                 )
             self.host = host
             self.model = model.strip() if isinstance(model, str) and model.strip() else None
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py -v` output with 0 failed, including `test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe`, and for each of E-04 cases (1) to (5) name the covering test and quote the assertion that pins its outcome (verbatim checkpoint value and absent provenance fields per format, the `MigrationError` naming the record, the zero runner invocations and `inline_kept` count, the reused entries and `lacking_description` list under `--describe-limit 0`, and the negative-limit refusals). Test names are pointers only; the quoted assertions are the evidence.
  - Observed evidence:
    Runner output (`python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py -vv`; 0 failed, 66 passed in 3.67s):
    ```text
    [gw0] [ 18%] PASSED tests/test_m0001_conversion.py::test_invalid_inline_short_description_over_300_chars_raises_migration_error
    [gw0] [ 31%] PASSED tests/test_m0001_conversion.py::test_inline_short_description_preserved_verbatim_across_all_three_formats
    [gw4] [  9%] PASSED tests/test_m0001_describe.py::test_describe_limit_negative_and_bool_refused
    [gw5] [ 39%] PASSED tests/test_m0001_describe.py::test_cli_describe_limit_zero_reuses_cached_journal_with_zero_runner_calls
    [gw1] [ 45%] PASSED tests/test_m0001_roundtrip.py::test_roundtrip_preserves_inline_short_description_against_conflicting_journal
    [gw0] [ 51%] PASSED tests/test_m0001_describe.py::test_inline_short_description_skipped_in_dry_run_and_counted_as_inline_kept
    [gw3] [ 95%] PASSED tests/test_m0001_describe.py::test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 66 passed in 3.67s ==============================
    ```
    Quoted outcome-pinning assertions by case:
    - Case (1): `tests/test_m0001_conversion.py::test_inline_short_description_preserved_verbatim_across_all_three_formats` and `tests/test_m0001_roundtrip.py::test_roundtrip_preserves_inline_short_description_against_conflicting_journal`:
      `assert m0001_convert.extract_inline_short_description(text, expected_type) == expected_sd`, `assert cp_fields["short_description"] == expected_sd`, `assert "description_source" not in cp_fields`, `assert "description_model" not in cp_fields`, `assert "description_prompt_version" not in cp_fields`, `assert describer_calls == []`, `assert rt["round_trip_passed"] is True, rt["errors"]`, `assert not any("short_description" in err for err in rt["errors"])`.
    - Case (2): `tests/test_m0001_conversion.py::test_invalid_inline_short_description_over_300_chars_raises_migration_error`:
      `with pytest.raises(layout_migration.MigrationError) as exc_info: m0001_convert.build_record_log(bad_path, rec, repo_root=repo)`, `assert bad_rel in err_msg`, `assert "300" in err_msg`.
    - Case (3): `tests/test_m0001_describe.py::test_inline_short_description_skipped_in_dry_run_and_counted_as_inline_kept`:
      `assert desc_summary["inline_kept"] == 3`, `assert desc_summary["generated"] == 2`, `assert desc_summary["lacking_description"] == []`, `assert len(model_calls) == 2`, `assert "INLINE_PLAN_SENTINEL" not in sent_prompt`, `assert "INLINE_PROMPT_SENTINEL" not in sent_prompt`, `assert "INLINE_RESEARCH_SENTINEL" not in sent_prompt`, `assert no_desc_summary["inline_kept"] == 3`, `assert sorted(no_desc_summary["lacking_description"]) == sorted([undesc_plan_rel, undesc_backlog_rel])`, `assert runner_calls == []`.
    - Case (4): `tests/test_m0001_describe.py::test_cli_describe_limit_zero_reuses_cached_journal_with_zero_runner_calls`:
      `assert rc_zero == 0, err_zero or out_zero`, `assert zero_invocations == []`, `assert zero_summary["reused"] == 2`, `assert zero_summary["generated"] == 0`, `assert zero_summary["limit_skipped"] == 1`, `assert zero_summary["lacking_description"] == expected_uncached`.
    - Case (5): `tests/test_m0001_describe.py::test_describe_limit_negative_and_bool_refused`:
      `assert m0001_describe.Describer(limit=0).limit == 0`, `with pytest.raises(ValueError, match="--describe-limit must be a non-negative integer"): m0001_describe.Describer(limit=-1)`, `with pytest.raises(ValueError, match="--describe-limit must be a non-negative integer"): m0001_describe.Describer(limit=False)`, `assert rc_neg != 0`, `assert "--describe-limit" in combined`, `assert "non-negative integer" in combined`.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_metastore_cutover_patch.py`, `tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
    Targeted + cutover patch guard suites on committed HEAD `2b2b1e2a4e20699ea5c029cbc44a1f4309857086`:
    ```text
    $ python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    72 passed in 4.38s

    $ python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py -vv
    [gw1] [ 16%] PASSED tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_touches_only_f08_documentation_set
    [gw0] [ 33%] PASSED tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_covers_all_f03_rewrite_files
    [gw4] [ 50%] PASSED tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files
    [gw2] [ 66%] PASSED tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_applies_cleanly_to_head
    [gw3] [ 83%] PASSED tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies
    [gw5] [100%] PASSED tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 1.90s ===============================

    $ aw suite
    NOTE: 9069 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    3015 passed, 1 skipped, 11 warnings in 73.34s (0:01:13)
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_describe.py agent_workflows/cli.py` showing `Describer.__init__` accepting `limit == 0` and refusing negative and `bool` values, the new `_non_negative_int` validator, `--describe-limit` bound to it with the updated help text, and `_positive_int` unchanged; paste `git diff -- CHANGELOG.md` showing the extended 2.0.0 entry; then paste `python3 -m agent_workflows migrate metadata --help` output showing the new `--describe-limit` help text.
  - Observed evidence:
    Commit `2b2b1e2a4e20699ea5c029cbc44a1f4309857086` (`git diff 62dc14d7e..2b2b1e2a4 -- agent_workflows/migrations/m0001_describe.py agent_workflows/cli.py CHANGELOG.md`):
    ```diff
    diff --git a/agent_workflows/migrations/m0001_describe.py b/agent_workflows/migrations/m0001_describe.py
    index 47ff60173..43e4a0c35 100644
    --- a/agent_workflows/migrations/m0001_describe.py
    +++ b/agent_workflows/migrations/m0001_describe.py
    @@ -1149,9 +1149,9 @@ class Describer:
    -        if limit is not None and (isinstance(limit, bool) or int(limit) <= 0):
    +        if limit is not None and (isinstance(limit, bool) or int(limit) < 0):
                 raise ValueError(
    -                f"--describe-limit must be a positive integer, got {limit!r}"
    +                f"--describe-limit must be a non-negative integer, got {limit!r}"
                 )
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    index 88b9fe093..66a279bf0 100644
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -1198,6 +1198,18 @@ def _positive_int(value: str) -> int:
         return val


    +def _non_negative_int(value: str) -> int:
    +    try:
    +        val = int(value)
    +    except (ValueError, TypeError):
    +        raise argparse.ArgumentTypeError(f"'{value}' is not a valid integer")
    +    if val < 0:
    +        raise argparse.ArgumentTypeError(
    +            f"'{value}' must be a non-negative integer (>= 0)"
    +        )
    +    return val
    @@ -6097,10 +6109,10 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
         p_migrate_metadata.add_argument(
             "--describe-limit",
    -        type=_positive_int,
    +        type=_non_negative_int,
             default=None,
             metavar="N",
    -        help="Describe at most N uncached records this run; remaining uncached records are listed as still lacking a description.",
    +        help="Describe at most N uncached records this run (0 reuses cached descriptions only and makes no model call); remaining uncached records are listed as still lacking a description.",
         )
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 5364545d6..1d5c08f63 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -30,7 +30,7 @@ Major storage-layout boundary.
    -- Added: `aw migrate metadata` generates short descriptions via a tool-less OpenCode model call cached in a local journal (`descriptions.jsonl`) before conversion, with `--describe-host`, `--describe-model`, `--describe-limit`, and `--no-describe` options.
    +- Added: `aw migrate metadata` generates short descriptions via a tool-less OpenCode model call cached in a local journal (`descriptions.jsonl`) before conversion, with `--describe-host`, `--describe-model`, `--describe-limit`, and `--no-describe` options. A record's existing one-line short description is kept as written without a model call, and `--describe-limit 0` reuses cached descriptions without calling a model.
    ```
    Help output (`python3 -m agent_workflows migrate metadata --help`, excerpt):
    ```text
      --describe-limit N    Describe at most N uncached records this run (0 reuses
                            cached descriptions only and makes no model call);
                            remaining uncached records are listed as still lacking
                            a description.
      --no-describe         Skip short-description generation (no record text is
                            sent to any model) and list undescribed records as
                            still lacking a description.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Six E-items (advisory `IPD-Z603` guidance is five) because review split the old E-03 into E-03 (inline records left out of the describe targets) and E-06 (`--describe-limit 0`), so that each item is one concern in one or two files. All six items change one code path, the m0001 short-description flow, and E-05 only runs tests; splitting the plan would separate tests from the code they cover.

Execute only after human approval (`Status: approved`) and after `executed:0p4b6x` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, spec `4sd62s`, `CHANGELOG.md`, `agent_workflows/migrations/m0001_convert.py`, `agent_workflows/migrations/m0001_describe.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, `agent_workflows/cli.py`, `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, and `tests/test_m0001_roundtrip.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`). Do not edit either cutover patch under `.aw/system/cutover/`; if `git apply --check` or a guard suite in E-05 reports that a patch no longer applies, stop and report. Never weaken an existing test assertion. Do not touch the gitignored `.aw/state/durable/migrations/m0001/descriptions.jsonl` (its top-up is carried by `5qyba0`). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-06. Commits: commit only through `aw commit wej4v0 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
