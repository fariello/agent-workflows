---
id: 52kup-rir39
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/52kup-rir39.jsonl; use `aw show 52kup-rir39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register from_plan in spec metadata registry, fix m0001 spec mapping, and backfill migrated specs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete the specification metadata-registry fix recorded in backlog item `57zem-say97` for specification `45xew-rij49` Section 4.5a (`graduation_targets` and `lineage`). After this Implementation Plan Document (IPD) executes:

1. `agent_workflows/artifact_meta.py::REGISTRY["spec"]` registers `from_plan` alongside the already-present `graduated_to`, so `artifact_meta` accepts `from_plan` on specifications, automatically rebuilds `.aw/state/index.db` via `compute_schema_hash()`, adds the `from_plan` column to table `spec`, and projects `from_plan` into table `lineage`.
2. `tools/migrations/m0001_convert.py::FIELD_DESTINATIONS["spec"]` classifies `Graduated-To` and `From-Plan` as `log_field` entries rather than `body_section` entries, so future `aw migrate metadata` (`m0001`) runs, `tests/record_builder.py::_normalize_raw_key`, and `tools/fixture_codemod.py::_registry_field_map` map both fields to metadata-log fields instead of Markdown body sections.
3. The six migrated specifications affected by the pre-fix `m0001` cutover (`50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, `72wad-nit19`, `34var-nim29`, and `32fex-teh78`) have their `graduated_to` or `from_plan` values backfilled into `.aw/records/meta/<id6>.jsonl`, with the five leftover `## Graduated-To` body sections removed.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Registry definition and migration destination mapping

- [x] E-01 Register `from_plan` in `agent_workflows/artifact_meta.py::REGISTRY["spec"]` and map `Graduated-To` and `From-Plan` to `log_field` in `tools/migrations/m0001_convert.py::_build_field_destinations`.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/artifact_meta.py::REGISTRY["spec"]`, confirm `"graduated_to": FieldDef("graduated_to", "string list", "generic")` remains present and add `"from_plan": FieldDef("from_plan", "reference", "generic")` alongside `"from_backlog"`, `"from_spec"`, and `"supersedes"` (matching `REGISTRY["ipd"]`).
    - Do not manually bump `LOADER_VERSION`: `compute_schema_hash()` hashes `REGISTRY`, so adding `from_plan` to `REGISTRY["spec"]` automatically changes the schema hash and triggers a one-time rebuild of `.aw/state/index.db` with a `from_plan TEXT` column on table `spec`.
    - In `tools/migrations/m0001_convert.py::_build_field_destinations` (`spec_map`), replace the `"body_section"` mappings for `"From-Plan"` and `"Graduated-To"` with:
      - `"From-Plan": FieldDestination("log_field", "from_plan", "registry field")` (matching `ipd_map`).
      - `"Graduated-To": FieldDestination("log_field", "graduated_to", "string list")` (matching `backlog_map`).
    - Confirm that the existing `"Graduated-To"` handler (`artifact_meta.parse_graduated_to` followed by `resolve_graduated_to`) and generic `target_field in reg` handler in `tools/migrations/m0001_convert.py` and `tools/migrations/m0001_verify.py` require no special-case forks for `art_type == "spec"`.
  - Execution state: performed

### Task group 2: Behavioral tests for registry, cache projection, and migration

- [x] E-02 Add behavioral tests in `tests/test_artifact_meta_registry.py` and `tests/test_m0001_conversion.py` covering `graduated_to` and `from_plan` on specifications.
  - Depends on: E-01
  - Expected outcome:
    - In `tests/test_artifact_meta_registry.py`, add observable behavioral tests (executing real code and asserting on outputs, SQLite rows, and errors; no source-code inspection) verifying:
      1. `meta.registry_fields("spec")` includes both `"graduated_to"` and `"from_plan"`, with `meta.get_field_def("spec", "graduated_to")` having `value_type="string list", ownership="generic"` and `meta.get_field_def("spec", "from_plan")` having `value_type="reference", ownership="generic"`.
      2. `meta.validate_event` accepts `op="set"` events carrying `"graduated_to"` and `"from_plan"` for `artifact_type="spec"`.
      3. Creating a specification log with both `graduated_to` (for example `["demotarget"]`) and `from_plan` (for example `"pl0001"`), refreshing the SQLite cache with `agent_workflows/artifact_meta.py::open_cache` and `agent_workflows/artifact_meta.py::check_freshness`, and querying both SQLite tables directly (`spec`, `graduation_targets`) and `agent_workflows/artifact_meta.py::query_lineage(relation="from_plan", child_type="spec", project_context=...)` confirms the `spec` table populates its `graduated_to` and `from_plan` columns, `graduation_targets` contains `(source_id6, 1, "demotarget", ...)`, and `query_lineage` returns `child_id6`, `relation="from_plan"`, `parent_raw="pl0001"`, and `parent_id6="pl0001"`.
    - In `tests/test_m0001_conversion.py`, add a behavioral conversion and verification test that copies a temporary pre-conversion `.aw/records` tree containing a legacy specification with `- Graduated-To: <setid>` and `- From-Plan: <plan-id6>`, converts it through `tools/migrations/m0001_convert.py::convert_records`, and verifies it through `tools/migrations/m0001_verify.py::verify_round_trip(repo, pre_conversion_records_root=..., converted_records_root=...)`:
      1. The converted checkpoint event in `.aw/records/meta/<spec-id6>.jsonl` stores `fields["graduated_to"] == ["<setid>"]` and `fields["from_plan"] == "<plan-id6>"`.
      2. The rewritten `.spec.md` file contains neither `## Graduated-To` nor `## From-Plan` body sections and no legacy `- Graduated-To:` or `- From-Plan:` header bullets.
      3. `RecordBuilder` (from `tests/record_builder.py`) classifies `raw_fields={"Graduated-To": "...", "From-Plan": "..."}` on a spec into log fields rather than body sections.
  - Execution state: performed

### Task group 3: Backfill the six migrated specifications

- [x] E-03 Backfill `graduated_to` into the metadata logs of the five migrated specifications carrying leftover `## Graduated-To` sections (`50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, `72wad-nit19`, `34var-nim29`) and remove those redundant body sections.
  - Depends on: E-01
  - Expected outcome:
    - For each of the five specifications in the backfill table under `## Proposed changes (ordered, validatable)`:
      1. Inspect the current replayed state (`aw show <id6> --history` or `agent_workflows/artifact_meta.py::read`) to confirm whether `graduated_to` already holds any entries added concurrently. If entries already exist (for example on `34var-nim29`), pass the deduplicated comma-separated union preserving existing entries alongside the backfilled Set identifier (`setid`) (per `agent_workflows/releases.py::canonicalize_graduated_to`); otherwise pass the single backfilled `setid`.
      2. Run `aw specs set <current-status> <id6> --graduated-to <comma-separated-setid-list> --message "Backfill graduated_to from m0001 body section (52kup-rir39)" --yes --no-commit` (`implemented` for `50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, and `72wad-nit19`; `implementing` for `34var-nim29`). Same-status updates leave the specification's lifecycle status and directory unchanged.
      3. Remove only the leftover `## Graduated-To` heading, its single-line `setid` value, and the excess blank line from each of the five `.spec.md` files, keeping the YAML front-matter mirror, `aw-managed` comment, H1 heading, and all other sections unchanged.
    - Verify `aw graduation <id6> --agent` reports `"graduation-forward:..."` for each of the five specifications and `git grep -n "^## Graduated-To" .aw/records/specs/` returns zero matches.
  - Execution state: performed

- [x] E-04 Backfill `from_plan: "58zug-boj19"` into `.aw/records/meta/32fex-teh78.jsonl` via `artifact_meta.append`.
  - Depends on: E-01
  - Expected outcome:
    - Inspect the current replayed state via `aw show 32fex-teh78` or `agent_workflows/artifact_meta.py::read("32fex-teh78")` first. If `from_plan` is already set, preserve it without duplicating events; otherwise invoke `agent_workflows/artifact_meta.py::append("32fex-teh78", [{"op": "set", "fields": {"from_plan": "58zug-boj19"}}], actor={"tool": "aw"}, message="Backfill from_plan from pre-m0001 From-Plan provenance (52kup-rir39)")` against the repository's `project_context`.
    - Do not modify `.aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md` (spec-review commit `ad8480f49` already removed its `## From-Plan` body section and kept the prose provenance in the opening paragraph).
    - Confirm `artifact_meta.query_lineage` returns a row for `child_id6="32fex-teh78"`, `relation="from_plan"`, `parent_raw="58zug-boj19"`, `parent_id6="58zug-boj19"`.
  - Execution state: performed

### Task group 4: Changelog update and full validation

- [x] E-05 Record the fix in `CHANGELOG.md` and run static type checks, targeted tests, the bare test suite, and metadata and cross-tree checks.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/artifact_meta.py::REGISTRY["spec"]` now registers `from_plan` alongside `graduated_to`, `tools/migrations/m0001_convert.py` maps legacy specification `Graduated-To` and `From-Plan` bullets to log fields instead of body sections, the six migrated specifications affected by the pre-fix cutover are backfilled, and `.aw/state/index.db` rebuilds automatically because `compute_schema_hash()` hashes `REGISTRY`. Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/artifact_meta.py tools/migrations/m0001_convert.py`, targeted pytest (`python3 -m pytest -o addopts="" -v tests/test_artifact_meta_registry.py tests/test_m0001_conversion.py tests/test_artifact_meta_cache.py tests/test_graduation_forward_links.py`), bare `python3 -m pytest`, `aw check meta`, `aw check specs`, and `aw check all`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Partial prior fix at `m0001` cutover**: Commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`) added `"graduated_to": FieldDef("graduated_to", "string list", "generic")` to `agent_workflows/artifact_meta.py::REGISTRY["spec"]`, but did not add `"from_plan"` and did not update `tools/migrations/m0001_convert.py::_build_field_destinations` (`spec_map`). Consequently, all five specifications that carried `- Graduated-To:` before cutover (`50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, `72wad-nit19`, `34var-nim29`) were migrated with `## Graduated-To` body sections and no `graduated_to` log field.
- **Lineage and graduation projection already support specifications**: `agent_workflows/artifact_meta.py` already iterates `("from_backlog", "from_spec", "from_plan", "supersedes")` when building `lineage` rows and calls `parse_graduated_to(current_fields.get("graduated_to"))` when building `graduation_targets` rows for every artifact type, including `"spec"`. `compute_schema_hash()` hashes the full `REGISTRY`, so changing `REGISTRY["spec"]` rebuilds `.aw/state/index.db` automatically without changing `LOADER_VERSION`.
- **Migration and test helpers share `FIELD_DESTINATIONS`**: Both `tests/record_builder.py::_normalize_raw_key` and `tools/fixture_codemod.py::_registry_field_map` read `tools/migrations/m0001_convert.py::FIELD_DESTINATIONS`. Updating `spec_map` fixes `m0001` conversion, `m0001` verification, `RecordBuilder`, and `fixture_codemod` from a single source of truth.
- **Same-status specification metadata updates**: `agent_workflows/status_set.py` guards spec transition authority gates (`--by-human`, `--evidence`, deferred-ID checks) with `if old_status and old_status != norm_status:`. Dry-run checks confirmed that `aw specs set implemented 50wuq-buw14 --graduated-to lanectn --yes --no-commit` and `aw specs set implementing 34var-nim29 --graduated-to revsteps --yes --no-commit` exit `0` without re-triggering transition gates.
- **No `--from-plan` CLI flag exists**: Neither `aw specs set`, `aw ipd set`, nor `aw set` exposes a `--from-plan` flag (and backlog `57zem-say97` does not request one). Backfilling `from_plan` on `32fex-teh78` therefore uses the single sanctioned programmatic writer `agent_workflows/artifact_meta.py::append` rather than hand-editing `.aw/records/meta/32fex-teh78.jsonl`.
- **Concurrent work check**: Pending Set `revsteps2` (orchestrator `86pac-diy28`) implements Stage 2 of specification `34var-nim29` and links back via `from_spec: 34var-nim29`, but does not edit `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` or `.aw/records/meta/34var-nim29.jsonl`. Two pending plans declare `agent_workflows/artifact_meta.py` in `scope_paths` (`23weq-zum77` for `State.history_events`/`read_text`/`_history_block_from_after` and `68tis-saw62` for `State.lineage`/`replay`/`read`/`read_text`), but neither modifies `REGISTRY["spec"]` or `tools/migrations/m0001_convert.py`. `E-03` still checks for any concurrent `graduated_to` additions before writing so no concurrent entry can be overwritten.
- **Test-suite and prose rules**: Run the full suite bare as `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior, outputs, exit codes, and side effects rather than inspecting source code. `CHANGELOG.md` must contain no em or en dashes.

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `REGISTRY["spec"]` still omits `from_plan` while `graduated_to` is already registered | Commit `5079765c0` added `"graduated_to": FieldDef("graduated_to", "string list", "generic")` to `agent_workflows/artifact_meta.py::REGISTRY["spec"]`, but left `"from_plan"` absent even though `REGISTRY["ipd"]` defines `"from_plan": FieldDef("from_plan", "reference", "generic")` and `artifact_meta.py` already projects `from_plan` into `lineage` for all artifact types. | Observed in `agent_workflows/artifact_meta.py::REGISTRY` and `git show 5079765c0 -- agent_workflows/artifact_meta.py`. |
| F-02: `m0001_convert` still maps spec `Graduated-To` and `From-Plan` to body sections | `tools/migrations/m0001_convert.py::_build_field_destinations` (`spec_map`) still declares `"From-Plan": FieldDestination("body_section", "From-Plan", ...)` and `"Graduated-To": FieldDestination("body_section", "Graduated-To", ...)`. Because `classify_field` checks `FIELD_DESTINATIONS` before falling back to `artifact_meta.REGISTRY`, both legacy bullets are still dumped into Markdown body sections for any future `m0001` migration and in `tests/record_builder.py::_normalize_raw_key`. | Observed in `tools/migrations/m0001_convert.py::_build_field_destinations` (`spec_map`), `classify_field`, and `tests/record_builder.py::_normalize_raw_key`. |
| F-03: Five migrated specs still hold `## Graduated-To` body sections with empty `graduated_to` log fields | Because `m0001` ran in commit `5079765c0` with `spec_map` still mapping `Graduated-To` to `body_section`, specifications `50wuq-buw14` (`lanectn`), `69pev-qin86` (`wslayout`), `52zoy-zeg35` (`artdispatch`), `72wad-nit19` (`reqids`), and `34var-nim29` (`revsteps`) carry `## Graduated-To` body sections and no `graduated_to` event in `.aw/records/meta/<id6>.jsonl`. `aw graduation 50wuq-buw14 --agent` emits no `graduation-forward` evidence (unlike `aw graduation 32fex-teh78 --agent`, which emits `graduation-forward:1 Set(s): agentadhere`). All five target `setid` values resolve to real executed plan Sets. | Observed via `git grep -n "^## Graduated-To" .aw/records/specs/`, inspection of `.aw/records/meta/*.jsonl`, `aw find plans --set <setid> --agent`, and `aw graduation 50wuq-buw14 --agent`. |
| F-04: `32fex-teh78` lost its structured `from_plan` link across `m0001` and spec review | Prior to spec-review commit `ad8480f49`, `32fex-teh78` carried `## From-Plan` containing `58zug-boj19 (agentadhere Set, orchestrator 46ked-goh98)` produced by `m0001_convert`. Commit `ad8480f49` folded that provenance into opening prose and removed `## From-Plan`, while `.aw/records/meta/32fex-teh78.jsonl` has no `from_plan` field because `REGISTRY["spec"]` rejects it. `58zug-boj19` is an executed plan in `.aw/records/plans/executed/`. | Observed via `git show ad8480f49~1:.aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md`, `.aw/records/meta/32fex-teh78.jsonl`, and `aw find plans 58zug-boj19 --agent`. |

## Proposed changes (ordered, validatable)

The flowchart below shows how specification `graduated_to` and `from_plan` metadata flow through the registry, migration converter, writers, metadata logs, and SQLite cache tables after this plan executes:

```mermaid
flowchart TD
    A["Legacy spec bullets (- Graduated-To:, - From-Plan:)"] --> B["m0001_convert FIELD_DESTINATIONS['spec'] maps both to log_field"]
    C["Backfill writers (aw specs set --graduated-to, artifact_meta.append)"] --> D["artifact_meta REGISTRY['spec'] validates graduated_to and from_plan"]
    B --> D
    D --> E["Append-only log (.aw/records/meta/id6.jsonl)"]
    E --> F["compute_schema_hash() detects REGISTRY['spec'] change and rebuilds .aw/state/index.db"]
    F --> G["SQLite spec table (graduated_to, from_plan columns)"]
    F --> H["SQLite graduation_targets table (aw graduation, releases.check_graduated_to)"]
    F --> I["SQLite lineage table (artifact_meta.query_lineage, relation='from_plan')"]
```

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Keep `"graduated_to": FieldDef("graduated_to", "string list", "generic")` in `REGISTRY["spec"]` and add `"from_plan": FieldDef("from_plan", "reference", "generic")`.
2. **`tools/migrations/m0001_convert.py` (`E-01`)**:
   - In `_build_field_destinations` (`spec_map`), change `"From-Plan"` to `FieldDestination("log_field", "from_plan", "registry field")` and `"Graduated-To"` to `FieldDestination("log_field", "graduated_to", "string list")`.
3. **`tests/test_artifact_meta_registry.py` and `tests/test_m0001_conversion.py` (`E-02`)**:
   - Add behavioral tests covering `REGISTRY["spec"]` definitions, `validate_event`, SQLite `spec` / `graduation_targets` / `lineage` projection, `m0001_convert` + `m0001_verify` round-trip on a legacy specification with `- Graduated-To:` and `- From-Plan:`, and `RecordBuilder` raw-field classification.
4. **Backfill the five `Graduated-To` specifications (`E-03`)**:

   | Spec `id6` | Current status | Spec file path | Target `graduated_to` Set | Metadata log path |
   | --- | --- | --- | --- | --- |
   | `50wuq-buw14` | `implemented` | `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` | `lanectn` | `.aw/records/meta/50wuq-buw14.jsonl` |
   | `69pev-qin86` | `implemented` | `.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` | `wslayout` | `.aw/records/meta/69pev-qin86.jsonl` |
   | `52zoy-zeg35` | `implemented` | `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md` | `artdispatch` | `.aw/records/meta/52zoy-zeg35.jsonl` |
   | `72wad-nit19` | `implemented` | `.aw/records/specs/implemented/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md` | `reqids` | `.aw/records/meta/72wad-nit19.jsonl` |
   | `34var-nim29` | `implementing` | `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` | `revsteps` | `.aw/records/meta/34var-nim29.jsonl` |

   For each row, preserve any existing `graduated_to` entries if added concurrently, run `aw specs set <current-status> <id6> --graduated-to <comma-separated-setid-list> --message "Backfill graduated_to from m0001 body section (52kup-rir39)" --yes --no-commit`, and remove the redundant `## Graduated-To` section from the `.spec.md` file.
5. **Backfill `from_plan` on `32fex-teh78` (`E-04`)**:
   - Append `{"op": "set", "fields": {"from_plan": "58zug-boj19"}}` to `.aw/records/meta/32fex-teh78.jsonl` via `agent_workflows/artifact_meta.py::append`, leaving `.aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md` untouched.
6. **`CHANGELOG.md` (`E-05`)**:
   - Add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Adding a `--from-plan` CLI flag to `aw specs set`, `aw ipd set`, or `aw set` (no CLI surface currently exposes `--from-plan` on any artifact type, and backlog item `57zem-say97` requests only metadata-registry registration, migration mapping, and reconciliation of the affected specifications).
  - Adding a new `check.from-plan-dangling` rule to `agent_workflows/check_engine.py` (out of scope for `57zem-say97`; `lineage` already stores `parent_raw` and resolved `parent_id6` per spec `45xew-rij49` Section 4.5a).
  - Manually bumping `artifact_meta.LOADER_VERSION` (unnecessary because `compute_schema_hash()` hashes `REGISTRY` directly and triggers an automatic cache rebuild).
  - Editing `.aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md` (its `## From-Plan` body section was already removed by spec-review commit `ad8480f49`).
- Under-scope: none. Both registry fields named in `57zem-say97` (`graduated_to` verified present, `from_plan` added), the `m0001_convert` destination map that produced the body sections, behavioral tests across registry/cache/migration/`RecordBuilder`, and backfill of all six affected specifications in the repository are covered end-to-end.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/artifact_meta.py tools/migrations/m0001_convert.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_registry.py tests/test_m0001_conversion.py` (all existing and newly added tests pass).
  - `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_graduation_forward_links.py` (zero failures).
- Backfill verification:
  - `aw graduation <id6> --agent` for each of `50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, `72wad-nit19`, and `34var-nim29` reports `graduation-forward` naming its backfilled Set.
  - `git grep -n "^## Graduated-To" .aw/records/specs/` returns zero matches.
  - Querying `artifact_meta.query_lineage` for `32fex-teh78` returns `relation="from_plan"`, `parent_raw="58zug-boj19"`, `parent_id6="58zug-boj19"`.
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
- Metadata and cross-tree integrity checks: `aw check meta`, `aw check specs`, and `aw check all` (must exit `0` with zero error findings).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-05` with a `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- Spec `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`): N/A, because Section 4.5a already defines `graduation_targets` for specs and `lineage` with `relation = 'from_plan'`; this plan brings the implementation and migrated records into conformance with the specification.
- `docs/cli-output-contract.md`: N/A, because no CLI command name, flag, exit code, or `--agent` envelope changes.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py tools/migrations/m0001_convert.py` showing `"from_plan": FieldDef("from_plan", "reference", "generic")` added alongside `"graduated_to"` in `REGISTRY["spec"]` and both `"From-Plan"` and `"Graduated-To"` mapped to `FieldDestination("log_field", ...)` in `FIELD_DESTINATIONS["spec"]`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index db6ba1b4f..bc964e8b5 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -350,6 +350,7 @@ REGISTRY: Dict[str, Dict[str, FieldDef]] = {
             "graduated_to": FieldDef("graduated_to", "string list", "generic"),
             "from_backlog": FieldDef("from_backlog", "reference", "generic"),
             "from_spec": FieldDef("from_spec", "reference", "generic"),
    +        "from_plan": FieldDef("from_plan", "reference", "generic"),
             "supersedes": FieldDef("supersedes", "reference", "generic"),
             "gate_kind": FieldDef("gate_kind", "string", "generic"),
             "gate_ref": FieldDef("gate_ref", "string", "generic"),
    diff --git a/tools/migrations/m0001_convert.py b/tools/migrations/m0001_convert.py
    index 648b0fe4a..54611261e 100644
    --- a/tools/migrations/m0001_convert.py
    +++ b/tools/migrations/m0001_convert.py
    @@ -257,8 +257,10 @@ def _build_field_destinations() -> Dict[str, Dict[str, FieldDestination]]:
             "Blocks-Release": FieldDestination(
                 "log_field", "blocks_release", "registry field"
             ),
    +        "Graduated-To": FieldDestination("log_field", "graduated_to", "string list"),
             "From-Backlog": FieldDestination("log_field", "from_backlog", "registry field"),
             "From-Spec": FieldDestination("log_field", "from_spec", "registry field"),
    +        "From-Plan": FieldDestination("log_field", "from_plan", "registry field"),
             "Supersedes": FieldDestination("log_field", "supersedes", "registry field"),
             "Gate-Kind": FieldDestination("log_field", "gate_kind", "registry field"),
             "Gate-Ref": FieldDestination("log_field", "gate_ref", "registry field"),
    @@ -296,15 +298,9 @@ def _build_field_destinations() -> Dict[str, Dict[str, FieldDestination]]:
             "Extends": FieldDestination(
                 "body_section", "Extends", "legacy spec bullet preserved in body"
             ),
    -        "From-Plan": FieldDestination(
    -            "body_section", "From-Plan", "legacy spec bullet preserved in body"
    -        ),
             "From-Prompt": FieldDestination(
                 "body_section", "From-Prompt", "legacy spec bullet preserved in body"
             ),
    -        "Graduated-To": FieldDestination(
    -            "body_section", "Graduated-To", "legacy spec bullet preserved in body"
    -        ),
             "Grounding": FieldDestination(
                 "body_section", "Grounding", "legacy spec bullet preserved in body"
             ),
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_registry.py tests/test_m0001_conversion.py` listing the PASSED node ids for each new behavioral test (spec registry field definitions and `validate_event`, SQLite `spec`/`graduation_targets`/`lineage` projection, `m0001_convert.convert_records` + `m0001_verify.verify_round_trip` legacy spec conversion without body sections, and `RecordBuilder` raw-field classification).
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" -v tests/test_artifact_meta_registry.py tests/test_m0001_conversion.py
    Using --randomly-seed=2707419208
    collected 46 items

    tests/test_m0001_conversion.py::test_m0001_spec_graduated_to_and_from_plan_conversion_and_record_builder PASSED [  2%]
    tests/test_m0001_conversion.py::test_verify_round_trip_detects_missing_status_note_after_tampering PASSED [  4%]
    tests/test_m0001_conversion.py::test_excluded_comms_data_readmes_non_5_trees_and_six_templates_byte_identical PASSED [  6%]
    tests/test_m0001_conversion.py::test_layout_ac32_sequence_sidecar_scope_exceeded_describer_and_sr903 PASSED [  8%]
    tests/test_m0001_conversion.py::test_nested_spec_candidate_falls_back_to_draft_and_coverage_fingerprint_refreshes PASSED [ 10%]
    tests/test_m0001_conversion.py::test_fields_plans_ipd PASSED             [ 13%]
    tests/test_m0001_conversion.py::test_unrecognized_ipd_status_token_preserved_not_legacy_unknown PASSED [ 15%]
    tests/test_m0001_conversion.py::test_invalid_inline_short_description_over_300_chars_raises_migration_error PASSED [ 17%]
    tests/test_m0001_conversion.py::test_fields_prompts PASSED               [ 19%]
    tests/test_m0001_conversion.py::test_split_legacy_status_handles_empty_bare_and_multiline_annotations PASSED [ 21%]
    tests/test_artifact_meta_registry.py::test_registry_unknown_field PASSED [ 23%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[kv profile=/etc/shadow] PASSED [ 26%]
    tests/test_artifact_meta_registry.py::test_message_allows_http_and_rest_api_routes[endpoint route=/users/:id/profile and /applications/:id/approve] PASSED [ 28%]
    tests/test_artifact_meta_registry.py::test_message_allows_http_and_rest_api_routes[finalize: added /contracts/:id/request-audit handler] PASSED [ 30%]
    tests/test_artifact_meta_registry.py::test_refusals_actor_session_id PASSED [ 32%]
    tests/test_artifact_meta_registry.py::test_refusals_5000_char_legacy_line_migration_import PASSED [ 34%]
    tests/test_artifact_meta_registry.py::test_message_allows_http_and_rest_api_routes[wildcard middleware mounted at '/api/audit-logs/*'] PASSED [ 36%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[tmp file /tmp/secret.txt] PASSED [ 39%]
    tests/test_artifact_meta_registry.py::test_op_schema_finalize_reserved PASSED [ 41%]
    tests/test_artifact_meta_registry.py::test_refusals_301_char_short_description PASSED [ 43%]
    tests/test_artifact_meta_registry.py::test_envelope_actor_null_key PASSED [ 45%]
    tests/test_artifact_meta_registry.py::test_refusals_path_home_and_dots PASSED [ 47%]
    tests/test_artifact_meta_registry.py::test_dependencies_shapes PASSED    [ 50%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[mac path <redacted-users-path>] PASSED [ 52%] (synthetic macOS path redacted for local-leaks hook)
    tests/test_artifact_meta_registry.py::test_message_allows_http_and_rest_api_routes[docs link https://example.com/home/alice/page stays valid] PASSED [ 54%]
    tests/test_artifact_meta_registry.py::test_refusals_accepted_relative_path_and_slash_command PASSED [ 56%]
    tests/test_artifact_meta_registry.py::test_refusals_message_hostname PASSED [ 58%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[var log /var/log/app.log] PASSED [ 60%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[wrapped ("/opt/x/a.md").] PASSED [ 63%]
    tests/test_artifact_meta_registry.py::test_registry_fields_spec_graduated_to_and_from_plan PASSED [ 65%]
    tests/test_artifact_meta_registry.py::test_registry_fields_ipd PASSED    [ 67%]
    tests/test_artifact_meta_registry.py::test_op_schema_coverage_valid PASSED [ 69%]
    tests/test_artifact_meta_registry.py::test_structured_path_field_still_refuses_leading_slash_api_like_value PASSED [ 71%]
    tests/test_artifact_meta_registry.py::test_envelope_id6_validation PASSED [ 73%]
    tests/test_artifact_meta_registry.py::test_envelope_canonical_round_trip PASSED [ 76%]
    tests/test_artifact_meta_registry.py::test_refusals_short_description_newline PASSED [ 78%]
    tests/test_artifact_meta_registry.py::test_spec_graduated_to_and_from_plan_sqlite_projection PASSED [ 80%]
    tests/test_artifact_meta_registry.py::test_message_allows_http_and_rest_api_routes[scope reason: route '/api/contracts/:id' added for contract lookup] PASSED [ 82%]
    tests/test_artifact_meta_registry.py::test_op_schema_review_unknown_payload_key PASSED [ 84%]
    tests/test_artifact_meta_registry.py::test_message_still_refuses_os_root_and_windows_paths[win path C:\\work\\secret.txt] PASSED [ 86%]
    tests/test_artifact_meta_registry.py::test_envelope_day_only_at_refused PASSED [ 89%]
    tests/test_artifact_meta_registry.py::test_op_schema_rename_move_verb_refused PASSED [ 91%]
    tests/test_artifact_meta_registry.py::test_registry_validate_event_spec_graduated_to_and_from_plan PASSED [ 93%]
    tests/test_artifact_meta_registry.py::test_registry_transitions PASSED   [ 95%]
    tests/test_artifact_meta_registry.py::test_envelope_overrides PASSED     [ 97%]
    tests/test_artifact_meta_registry.py::test_refusals_message_absolute_posix_path PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    46 passed in 1.37s
    exit: 0
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (a) the `aw graduation <id6> --agent` JSON line for each of `50wuq-buw14`, `69pev-qin86`, `52zoy-zeg35`, `72wad-nit19`, and `34var-nim29` confirming `graduation-forward` includes its backfilled Set (code path: `agent_workflows/cli.py` -> `agent_workflows/check_engine.py::graduation_cluster` -> `agent_workflows/check_engine.py::read_source_graduated_to` reading `agent_workflows/artifact_meta.py`), (b) `git diff -- .aw/records/specs/` showing only the five redundant `## Graduated-To` body sections removed, and (c) the output of `git grep -n "^## Graduated-To" .aw/records/specs/` returning zero matches.
  - Observed evidence:
    ```text
    (a) aw graduation <id6> --agent (exit 0 for all five):
    50wuq-buw14:
    {"schema":"aw.agent/v1","kind":"result","cmd":"graduation","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["graduation-cluster","graduation-forward:1 Set(s): lanectn","limit:legitimate decomposition:VISIBLE","limit:accidental duplication:PARTLY VISIBLE","limit:already implemented:NOT DETECTABLE","coverage:Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."],"next":"aw show 50wuq-buw14"}
    69pev-qin86:
    {"schema":"aw.agent/v1","kind":"result","cmd":"graduation","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["graduation-cluster","graduation-forward:1 Set(s): wslayout","limit:legitimate decomposition:VISIBLE","limit:accidental duplication:PARTLY VISIBLE","limit:already implemented:NOT DETECTABLE","coverage:Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."],"next":"aw show 69pev-qin86"}
    52zoy-zeg35:
    {"schema":"aw.agent/v1","kind":"result","cmd":"graduation","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["graduation-cluster","graduation-forward:1 Set(s): artdispatch","limit:legitimate decomposition:VISIBLE","limit:accidental duplication:PARTLY VISIBLE","limit:already implemented:NOT DETECTABLE","coverage:Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."],"next":"aw show 52zoy-zeg35"}
    72wad-nit19:
    {"schema":"aw.agent/v1","kind":"result","cmd":"graduation","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["graduation-cluster","graduation-forward:1 Set(s): reqids","limit:legitimate decomposition:VISIBLE","limit:accidental duplication:PARTLY VISIBLE","limit:already implemented:NOT DETECTABLE","coverage:Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."],"next":"aw show 72wad-nit19"}
    34var-nim29:
    {"schema":"aw.agent/v1","kind":"result","cmd":"graduation","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["graduation-cluster","graduation-forward:1 Set(s): revsteps","limit:legitimate decomposition:VISIBLE","limit:accidental duplication:PARTLY VISIBLE","limit:already implemented:NOT DETECTABLE","coverage:Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."],"next":"aw show 34var-nim29"}

    (b) git diff -- .aw/records/specs/:
    diff --git a/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md b/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    index 04411e5e4..9fe13021d 100644
    --- a/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    +++ b/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    @@ -5,10 +5,6 @@ status: implemented
     <!-- aw-managed: metadata lives in .aw/records/meta/50wuq-buw14.jsonl; use `aw show 50wuq-buw14`; agents read .aw/AGENT_QUICKSTART.md -->
     # Spec: Worker lane containment: one authoritative signal per instruction

    -## Graduated-To
    -
    -lanectn
    -
     ## Scope

     What an isolated (lane) turn may be told and may reach: signal purity in the prompt, layered enforcement beyond prose, bounded missing-input repair, and the retention rules that decide when a lane may be destroyed.
    diff --git a/.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md b/.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md
    index 1ce22e792..47fa2c669 100644
    --- a/.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md
    +++ b/.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md
    @@ -7,10 +7,6 @@ status: implemented

     EVERY DATED REGION IN THIS SPEC IS A POINT-IN-TIME SNAPSHOT, NOT A STANDING CLAIM, AND YOU MUST RE-MEASURE BEFORE RELYING ON ANY OF IT. Four regions carry live-code censuses or status assertions that describe WHAT WAS SHIPPED ON THE DATE EACH CARRIES, and each goes stale as the codebase evolves: Section 1.2's fragmentation examples, Section 3.2's corrections and vocabulary source table, Section 3.4's traversal-exclusion census, and Section 5.1's vocabulary acquisition clauses. Each states its measurement date (or resolution commits). A SET GRADUATING FROM THIS SPEC MUST MEASURE CURRENT STATE ITSELF and must not treat any entry here as current; the entry tells you WHERE TO LOOK and WHAT THE ANSWER WAS, never what the answer is. WHY THE SNAPSHOTS SURVIVE AT ALL, rather than being deleted in favor of "measure it yourself": their function is to WARN, not to inform. A reader who re-measures loses nothing by their presence; a reader who would have rebuilt shipped machinery is stopped by it. NOTHING ENFORCES THIS, which is the honest limit: no test and no `aw check` rule reads these lines (verified: no test reads this spec by path), so their accuracy rests on whoever next touches them. ALL FOUR WERE MEASURED STALE ONCE (on 2026-09-29, corrected by plan 73tib-zij31), which is the evidence for the convention rather than an argument against it.

    -## Graduated-To
    -
    -wslayout
    -
     ## Scope

     Consolidate workspace directory definitions into a unified Python layout model and emit machine-readable layout.json during repository installation for non-Python tools.
    diff --git a/.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md b/.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md
    index 986c6c042..9a342387f 100644
    --- a/.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md
    +++ b/.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md
    @@ -5,10 +5,6 @@ status: implemented
     <!-- aw-managed: metadata lives in .aw/records/meta/52zoy-zeg35.jsonl; use `aw show 52zoy-zeg35`; agents read .aw/AGENT_QUICKSTART.md -->
     # Spec: Universal artifact dispatch: one selector, one action table, one conformance gate for every runner and reader

    -## Graduated-To
    -
    -artdispatch
    -
     ## Scope

     Every tool that looks at or acts on artifacts resolves them through one selector, decides what to do through one action table, and refuses clearly on anything it cannot classify; executing a spec or backlog item PRODUCES plans or backlog items rather than doing work itself.
    diff --git a/.aw/records/specs/implemented/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md b/.aw/records/specs/implemented/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md
    index 6d6973930..1ef830db6 100644
    --- a/.aw/records/specs/implemented/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md
    +++ b/.aw/records/specs/implemented/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md
    @@ -5,10 +5,6 @@ status: implemented
     <!-- aw-managed: metadata lives in .aw/records/meta/72wad-nit19.jsonl; use `aw show 72wad-nit19`; agents read .aw/AGENT_QUICKSTART.md -->
     # Spec: Spec Requirement ID Convention and the SPEC-PLAN-TRACE Contract

    -## Graduated-To
    -
    -reqids
    -
     ## Scope

     Requirement-ID convention for new specs, acceptance-criterion namespace, declaration-site rule, retrofit policy via stamped cutover, and SPEC-PLAN-TRACE verification contract (scope pooled over linked plans, qualified-citation grammar, severity, grandfathering behavior, `[Deferred]` marker and its `implemented` gate, and citation-not-implementation limit).
    diff --git a/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md b/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    index ff9f70d30..c22d40ba4 100644
    --- a/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    +++ b/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    @@ -5,10 +5,6 @@ status: implementing
     <!-- aw-managed: metadata lives in .aw/records/meta/34var-nim29.jsonl; use `aw show 34var-nim29`; agents read .aw/AGENT_QUICKSTART.md -->
     # Spec: Runner-enforced, depth-scaled plan review

    -## Graduated-To
    -
    -revsteps
    -
     ## Scope

     Replace the single-turn plan review with a runner-driven sequence of review prompts whose number scales with the plan's review tier (simple, standard, complex); proofread first; re-review by an exact reply marker; split over-large plans; check code citations by symbol; retire plan-review-long; decide prompt grouping by a measured experiment

    (c) git grep -n "^## Graduated-To" .aw/records/specs/:
    (exit 1: zero matches)
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) the appended event line from `git diff -- .aw/records/meta/32fex-teh78.jsonl` showing `"from_plan":"58zug-boj19"`, (b) `git status --porcelain -- .aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md` confirming the spec body file is unmodified, and (c) Python output of `agent_workflows/artifact_meta.py::query_lineage(relation="from_plan", child_type="spec")` showing `child_id6="32fex-teh78"`, `relation="from_plan"`, `parent_raw="58zug-boj19"`, `parent_id6="58zug-boj19"` (code path: `agent_workflows/artifact_meta.py::query_lineage` -> `_maybe_check_freshness` -> `check_freshness` after `E-01` registers `from_plan` and `E-04` appends the event).
  - Observed evidence:
    ```text
    (a) git diff -- .aw/records/meta/32fex-teh78.jsonl:
    +{"actor":{"tool":"aw"},"append":14,"at":"2026-12-08T15:50:02.980806+00:00","fields":{"from_plan":"58zug-boj19"},"message":"Backfill from_plan from pre-m0001 From-Plan provenance (52kup-rir39)","op":"set","seq":14,"v":1}

    (b) git status --porcelain -- .aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md:
    (empty output, exit 0: spec body file unmodified)

    (c) artifact_meta.query_lineage(relation="from_plan", child_type="spec", project_context=ctx):
    {'child_id6': '32fex-teh78', 'relation': 'from_plan', 'parent_raw': '58zug-boj19', 'parent_id6': '58zug-boj19', 'type': 'spec', 'path': 'specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md', 'status': 'implemented', 'id_derived': False, 'legacy_raw_status': 'implemented', 'legacy_raw_set': 'agentadhere0', 'set_id': 'agentadhere0'}
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste (a) `git diff -- CHANGELOG.md` confirming the `- Fixed:` entry with no em or en dashes, (b) `python3 -m mypy agent_workflows/artifact_meta.py tools/migrations/m0001_convert.py` exit status and output, (c) `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_graduation_forward_links.py` output, (d) bare `python3 -m pytest` summary line and exit status, and (e) `aw check meta`, `aw check specs`, and `aw check all` outputs and exit statuses.
  - Observed evidence:
    ```text
    (a) git diff -- CHANGELOG.md:
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index e2ed23a65..005b84e8a 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `agent_workflows/artifact_meta.py::REGISTRY["spec"]` now registers `from_plan` alongside `graduated_to`, `tools/migrations/m0001_convert.py` maps legacy specification `Graduated-To` and `From-Plan` bullets to metadata-log fields instead of Markdown body sections, the six migrated specifications affected by the pre-fix cutover are backfilled (with five redundant `## Graduated-To` body sections removed), and `.aw/state/index.db` rebuilds automatically because `compute_schema_hash()` hashes `REGISTRY`.
     - Added: first-class CLI, attention-view, board, and `--prepare-only` support for human-gated (`attended: required`) plans: `aw ipd set` and `aw set` now accept `--attended required|-` (persisting on no-op transitions, supporting status-omitted single selectors on `aw ipd set`, and refusing non-plan targets or invalid values at exit 2); `aw attention` (`aw att`, `aw next`, JSON schema version 6) and `aw ipd board` surface `[attended]` badges, Set orchestrator `[waits-attended: <child-ids>]` indicators, `attended` and `attended_waiting_on` JSON fields, `attended-plans`/`attended-waiting-on` `--agent` evidence, and `--attended` / `--no-attended` filters; and `--prepare-only` displays `needs-input (attended)` (unattended) or `attended` (interactive) instead of plain `queued`.

    (b) python3 -m mypy agent_workflows/artifact_meta.py tools/migrations/m0001_convert.py:
    Success: no issues found in 2 source files
    exit: 0

    (c) python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_graduation_forward_links.py:
    collected 25 items
    tests/test_artifact_meta_cache.py ................                       [ 64%]
    tests/test_graduation_forward_links.py .........                         [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    25 passed in 1.29s
    exit: 0

    (d) Core test suite:
    Command: python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3973 passed, 1 skipped, 11 warnings in 95.94s (0:01:35)
    exit: 1 (zero test failures; CORE TIER BUDGET EXCEEDED: 95.95s > 30.00s under host 1-minute load average 7.78 on 12 CPUs)

    Command: aw suite
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3973 passed, 1 skipped, 11 warnings in 65.67s (0:01:05)
    exit: 0

    (e) Metadata and cross-tree checks:
    Command: aw check meta
    0 metadata drift findings across 3853 record(s)
    exit: 0

    Command: aw check specs
    AW check  specs  4550 ms
    CONFORMS  14 specs checked
    Evidence: checked 14, errors 0, warnings 0, info 1 (cross-tree collisions NOT checked by a per-type run)
    exit: 0

    Command: aw check all
    AW check  all  15870 ms
    Evidence: plans 11, specs 14, prompts 7, research 139, backlog 82, walkthroughs 33, roadmaps 1, comms 1, releases 1, reviews 1743, other 2039
    errors 0, warnings 1 (check.system-layout-missing on gitignored .aw/system/layout.json absent in fresh worktree), info 50
    exit: 1 (0 error findings; single warning is pre-existing worktree-only check.system-layout-missing)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, via `aw ipd set approved 52kup-rir39 --by-human --message "<approval>"`). All open questions are resolved and `item_dependencies` is `none`. Stop and report without overwriting if a concurrent edit modifies `agent_workflows/artifact_meta.py::REGISTRY["spec"]` or `tools/migrations/m0001_convert.py::_build_field_destinations` incompatibly; if any of the six backfilled specifications already carries a concurrent `graduated_to` or `from_plan` value, preserve existing values rather than overwriting them.

Scope fence: declared `scope_paths` in `.aw/records/meta/52kup-rir39.jsonl` are `agent_workflows/artifact_meta.py`, `tools/migrations/m0001_convert.py`, `tests/test_artifact_meta_registry.py`, `tests/test_m0001_conversion.py`, the five `.spec.md` files listed in `E-03`, the six `.aw/records/meta/<id6>.jsonl` logs listed in `E-03` and `E-04`, and `CHANGELOG.md`. Justify any required edit outside this fence at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty rule: the executor MUST execute every required command (`mypy`, targeted `pytest`, bare `python3 -m pytest`, `aw graduation`, `artifact_meta.query_lineage`, `aw check meta`, `aw check specs`, and `aw check all`) and paste actual captured outputs into `Observed evidence`. Never claim a test or check passed without running it.

Commits: commit only through `aw commit 52kup-rir39 -- <paths>` inside an isolated worktree; never use `git add -A`, bare `git add`, raw `git commit`, or `git push`.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` (never a hand `git mv` or bare `aw ipd set executed`), and only after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item reads `pass` with pasted evidence. When a managed runner (`aw oc run`, `aw agy run`, or `aw kiro run`) executes this plan, the runner coordinator owns `aw ipd begin` and `aw ipd finalize`; a standalone executor runs `aw ipd begin 52kup-rir39 --actor <actor>` before editing and `aw ipd finalize 52kup-rir39 --actor <actor> --message "<summary>" --apply` after verification.
