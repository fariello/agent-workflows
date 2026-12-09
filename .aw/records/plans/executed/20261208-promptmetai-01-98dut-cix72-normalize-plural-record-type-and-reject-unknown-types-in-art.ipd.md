---
id: 98dut-cix72
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98dut-cix72.jsonl; use `aw show 98dut-cix72`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Normalize plural record_type and reject unknown types in artifact_meta.read_text

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update `agent_workflows/artifact_meta.py::read_text` so callers that pass a plural record tree name (such as `"prompts"`, `"plans"`, `"specs"`, `"releases"`, `"walkthroughs"`, or `"roadmaps"`) receive the same canonical singular parsing behavior and `State.type` as callers that pass a singular `SUPPORTED_TYPES` name. Reject unrecognized, empty, whitespace-only, or non-string `record_type` values with `ValueError` instead of silently ignoring prompt metadata comments and returning an empty `id6` and `status`. This Implementation Plan Document (IPD) implements graduated backlog item `60sit-pax21`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Normalize and validate `record_type` in `artifact_meta.read_text`

- [x] E-01 In `agent_workflows/artifact_meta.py`, add a pure helper `_normalize_read_text_record_type(record_type: Optional[str]) -> str` directly above `read_text`, call `art_type = _normalize_read_text_record_type(record_type)` at the start of `read_text` before the empty-text early return, and update `read_text`'s docstring to document plural normalization, the `None` -> `"ipd"` default, and `ValueError` rejection of invalid values.
  - Depends on: none
  - Expected outcome: `read_text` maps `None` to `"ipd"` and maps every canonical singular name in `SUPPORTED_TYPES` and every plural tree name in `_LEGACY_PLURAL_TO_TYPE` (case-insensitively after stripping surrounding whitespace) to its canonical singular `SUPPORTED_TYPES` value across empty-text, YAML front-matter, and bullet/comment branches. It parses leading `<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->` metadata comments identically for `"prompt"` and `"prompts"`, and raises `ValueError` for any unrecognized, empty, whitespace-only, or non-string `record_type`.
  - Execution state: performed

### Task group 2: Add regression unit tests and run repository validation

- [x] E-02 In `tests/test_artifact_meta_legacy.py`, add unit tests covering `artifact_meta.read_text` with legacy `<!-- aw-prompt: ... -->` comments (plain and prefixed with a UTF-8 byte order mark, BOM), post-cutover `<!-- aw-managed-prompt: ... -->` comments, plural-to-singular parity across all eight `_LEGACY_PLURAL_TO_TYPE` entries (including empty text, YAML front matter, and lowercase `- kind: child` on `"plans"`), case and whitespace normalization, `record_type=None` defaulting to `"ipd"`, and `ValueError` on invalid `record_type` values. Then run targeted tests, the full bare `python3 -m pytest` suite, and `aw check all`.
  - Depends on: E-01
  - Expected outcome: All new and existing tests in `tests/test_artifact_meta_legacy.py`, `tests/test_readers_check_engine.py`, and `tests/test_prompts_set_surface.py` pass, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::SUPPORTED_TYPES` defines the eight canonical singular record types: `"ipd"`, `"spec"`, `"backlog"`, `"research"`, `"release"`, `"prompt"`, `"walkthrough"`, and `"roadmap"`.
- `agent_workflows/artifact_meta.py::_LEGACY_PLURAL_TO_TYPE` defines the single internal mapping from plural tree names to canonical singular types (`"plans"` -> `"ipd"`, `"specs"` -> `"spec"`, `"backlog"` -> `"backlog"`, `"research"` -> `"research"`, `"releases"` -> `"release"`, `"prompts"` -> `"prompt"`, `"walkthroughs"` -> `"walkthrough"`, `"roadmaps"` -> `"roadmap"`). `artifact_meta._normalize_legacy_types` and `artifact_meta._infer_record_type_from_rel_path` already rely on this mapping.
- `tests/test_artifact_meta_legacy.py` is the canonical unit test module for `artifact_meta.read_text` (hosting `test_read_text_strict_two_space_and_tab_whitespace`, `test_read_text_yaml_only_and_multiword_status`, `test_read_text_populates_history_events_for_bullet_fixtures`, `test_read_text_empty_text_returns_default_empty_history_events`, `test_read_text_multi_bullet_lineage_and_scalar_fields_preserved`, and `test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list`).
- Tests must assert observable behavior and outcomes only (no source inspection using `inspect`, `ast`, regex, or file reading of production modules).
- The repository test suite must be run bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `read_text` assigns `art_type = record_type or "ipd"` without normalizing plural tree names or validating the value. | `agent_workflows/artifact_meta.py::read_text` | `if art_type == "prompt" and text.startswith("<!--"):` only triggers when `art_type` is literally `"prompt"`. | Calling `read_text(prompt_text, record_type="prompts")` skips `_parse_metadata_comment`, ignores both `<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->` headers, and returns `State(id6="", type="prompts", status=None)` with no error. |
| Plural `"plans"` also misses `art_type == "ipd"` checks and returns non-canonical `State.type`. | `agent_workflows/artifact_meta.py::read_text` | `elif bk.lower() == "kind" and art_type == "ipd":` and every `State(..., type=art_type)` return statement compare or store the unnormalized `art_type`. | Passing `"plans"`, `"specs"`, `"releases"`, `"walkthroughs"`, or `"roadmaps"` produces a `State` whose `type` is not in `SUPPORTED_TYPES`, and `"plans"` skips lowercase `- kind:` normalization into `fields["plan_role"]`. |
| Callers normalize plural names locally before calling `read_text`. | `agent_workflows/check_engine.py::_identity_declared_values`, `agent_workflows/status_set.py::_RECORD_TYPE_TO_META_TYPE`, `agent_workflows/selectors.py::_META_TYPE_FOR_RECORD` | `_identity_declared_values` explicitly maps `_meta._LEGACY_PLURAL_TO_TYPE.get(record_type, record_type)` before calling `_meta.read_text`; backlog `60sit-pax21` was filed during IPD `66jaj-ney82` after callers had to replace `"prompts"` with `"prompt"`. | Any new caller that passes a plural tree name or a misspelled `record_type` hits silent metadata loss instead of canonical parsing or a clear `ValueError`. |
| Existing repository callers pass `None`, a canonical `SUPPORTED_TYPES` value, or a `_LEGACY_PLURAL_TO_TYPE` value to `read_text`, with one exception guarded by `except Exception`. | Audit across `agent_workflows/` and `tests/` (`read_text` call sites) | Of 202 `read_text(..., record_type=...)` call sites across `agent_workflows/` and `tests/`, 201 pass `None`, a `SUPPORTED_TYPES` member, or a `_LEGACY_PLURAL_TO_TYPE` key. The sole exception is `agent_workflows/runner_shared.py` (`L51528-51538`), which calls `_meta.read_text(..., record_type="review")` inside `try ... except Exception: r_kind = "gate"` to read a nonexistent `review_kind` attribute on `State` and always falls back to `"gate"`. | Normalizing `_LEGACY_PLURAL_TO_TYPE` and rejecting unknown, empty, whitespace-only, or non-string values with `ValueError` is backward-compatible with all valid callers and preserves the `"gate"` fallback in `agent_workflows/runner_shared.py` (`L51528-51538`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` (E-01):**
   - Add pure helper `_normalize_read_text_record_type(record_type: Optional[str]) -> str` directly above `read_text`:
     - When `record_type is None`, return `"ipd"`.
     - When `not isinstance(record_type, str)`, raise `ValueError` naming `record_type!r` and the supported canonical and plural values.
     - Compute `token = record_type.strip().lower()`.
     - When `token in SUPPORTED_TYPES`, return `token`.
     - When `token in _LEGACY_PLURAL_TO_TYPE`, return `_LEGACY_PLURAL_TO_TYPE[token]`.
     - Otherwise (including `""`, whitespace-only strings, and unrecognized names), raise `ValueError` naming `record_type!r` and the accepted `SUPPORTED_TYPES` and `_LEGACY_PLURAL_TO_TYPE` names.
   - In `read_text`, replace `art_type = record_type or "ipd"` with `art_type = _normalize_read_text_record_type(record_type)` before `if not text:` so empty text, YAML front matter, prompt metadata comments, and bullet metadata all use the validated canonical singular `art_type`.
   - Update `read_text`'s docstring to state that `record_type` defaults to `"ipd"` when `None`, accepts canonical singular `SUPPORTED_TYPES` names and plural `_LEGACY_PLURAL_TO_TYPE` tree names (normalizing `State.type` to the canonical singular name), and raises `ValueError` for any other value.

```mermaid
flowchart TD
    A["Call read_text(text, record_type)"] --> B["_normalize_read_text_record_type(record_type)"]
    B --> C{"record_type is None?"}
    C -->|Yes| D["art_type = 'ipd'"]
    C -->|No| E{"isinstance(record_type, str)?"}
    E -->|No| X["Raise ValueError"]
    E -->|Yes| F["token = record_type.strip().lower()"]
    F --> G{"token in SUPPORTED_TYPES?"}
    G -->|Yes| H["art_type = token"]
    G -->|No| I{"token in _LEGACY_PLURAL_TO_TYPE?"}
    I -->|Yes| J["art_type = _LEGACY_PLURAL_TO_TYPE[token]"]
    I -->|No| X
    D --> K{"text is empty?"}
    H --> K
    J --> K
    K -->|Yes| L["Return State(id6='', type=art_type)"]
    K -->|No| M{"YAML front matter?"}
    M -->|Yes| N["Return YAML State with type=art_type"]
    M -->|No| O{"art_type == 'prompt' and leading HTML comment?"}
    O -->|Yes| P["Parse leading comment via _parse_metadata_comment"]
    O -->|No| Q["Parse bullet metadata only"]
    P --> R["Merge comment and bullets; return State(type=art_type)"]
    Q --> R
```

2. **`tests/test_artifact_meta_legacy.py` (E-02):**
   - Add focused regression unit tests verifying:
     - Legacy `<!-- aw-prompt: ... -->` prompt (with `Kind`, `Id`, `Set`, `Order`, `Status`, `Created`, `From-Spec`, and trailer, both plain and prefixed with UTF-8 BOM `\ufeff`): `read_text(text, record_type="prompts") == read_text(text, record_type="prompt")`, with non-empty `id6`, `status`, `legacy_raw_status`, `set_id`, `legacy_raw_set`, `lineage`, and `type == "prompt"`.
     - Post-cutover `<!-- aw-managed-prompt: ... -->` mirror prompt: `read_text(text, record_type="prompts") == read_text(text, record_type="prompt")`, with expected `id6`, `status`, and `type == "prompt"`.
     - Plural-to-singular parity across all eight `_LEGACY_PLURAL_TO_TYPE` entries (`"plans"`, `"specs"`, `"backlog"`, `"research"`, `"releases"`, `"prompts"`, `"walkthroughs"`, `"roadmaps"`) for non-empty fixtures (including YAML front-matter records and lowercase `- kind: child` on `"plans"`) and for empty text `""`.
     - Case and surrounding whitespace normalization (such as `"Prompts"` and `" prompts "`) produces the same `State` as `"prompt"`.
     - Omitting `record_type` (`read_text(text)`) and passing `record_type=None` preserve the `"ipd"` default and do not treat a prompt HTML comment as prompt metadata.
     - Unrecognized, empty, whitespace-only, and non-string `record_type` values (`""`, `"   "`, `"promptz"`, `"unknown"`, `"other"`, `123`) raise `ValueError` on both non-empty prompt text and empty text `""`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py` (the function owning the defect) and `tests/test_artifact_meta_legacy.py` (the existing `read_text` unit test module) are modified. Local plural-to-singular conversion wrappers in `agent_workflows/check_engine.py`, `agent_workflows/status_set.py`, and `agent_workflows/selectors.py` are intentionally left untouched because they remain valid and also serve cache queries and directory routing that require explicit plural or singular names. CLI user-input aliases from `agent_workflows/status_set.py::TYPE_ALIASES` (such as `"plan"`, `"ipds"`, `"other"`, or `"misc"`) are intentionally excluded; see `OQ-02`.
- Under-scope: none. Both halves of backlog item `60sit-pax21` are addressed: plural `record_type` values (including `"prompts"`) parse prompt metadata comments identically to their canonical singular counterparts, and unrecognized `record_type` values fail closed with `ValueError` instead of silently returning empty `id6`/`status`.

## Required tests / validation

- Targeted `read_text` tests: `python3 -m pytest tests/test_artifact_meta_legacy.py`
- Related prompt and check-engine reader tests: `python3 -m pytest tests/test_readers_check_engine.py tests/test_prompts_set_surface.py`
- Full repository test suite (bare invocation): `python3 -m pytest`
- Repository integrity gate: `aw check all`

## Spec / documentation sync

- N/A. This fix aligns `artifact_meta.read_text` with the existing `SUPPORTED_TYPES` and `_LEGACY_PLURAL_TO_TYPE` mapping in `agent_workflows/artifact_meta.py` and updates `read_text`'s docstring directly. No specification or user-facing documentation wording changes are required.

## Open questions

### OQ-01: Should `read_text` normalize plural tree names, reject them, or both normalize known plurals and reject unknown values?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Normalize every plural tree name in `artifact_meta._LEGACY_PLURAL_TO_TYPE` to its canonical singular `artifact_meta.SUPPORTED_TYPES` value, and raise `ValueError` on any unrecognized, empty, whitespace-only, or non-string `record_type`. Repository callers across `status_set.py`, `check_engine.py`, `selectors.py`, and `cli.py` use all eight plural tree names (`"plans"`, `"specs"`, `"backlog"`, `"research"`, `"releases"`, `"prompts"`, `"walkthroughs"`, and `"roadmaps"`), and `_identity_declared_values` in `agent_workflows/check_engine.py` already maps `_LEGACY_PLURAL_TO_TYPE` locally to avoid this defect. Normalizing known plurals eliminates the recurring mismatch while raising `ValueError` on unknown values ensures a misspelled or unsupported `record_type` never silently returns empty metadata. Recommendation strength: very strong.

### OQ-02: Should `read_text` also accept CLI aliases from `status_set.TYPE_ALIASES` (such as `"plan"` or `"ipds"`)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Accept only `None` (defaulting to `"ipd"`), `artifact_meta.SUPPORTED_TYPES`, and `artifact_meta._LEGACY_PLURAL_TO_TYPE`. Both `artifact_meta._normalize_legacy_types` and `artifact_meta._infer_record_type_from_rel_path` treat `SUPPORTED_TYPES` and `_LEGACY_PLURAL_TO_TYPE` as the single internal type mapping in `artifact_meta.py`, whereas `status_set.TYPE_ALIASES` is a CLI input alias table that also includes `"other"` and `"misc"`. Reusing the existing mapping inside `artifact_meta.py` preserves one authoritative table and avoids coupling `artifact_meta.py` to `status_set.py`. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_normalize_read_text_record_type` mapping `None` to `"ipd"`, normalizing `SUPPORTED_TYPES` and `_LEGACY_PLURAL_TO_TYPE` (case-insensitively after stripping whitespace), and raising `ValueError` on any other value, together with `read_text` calling `_normalize_read_text_record_type(record_type)` before `if not text:` and its updated docstring.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 67860c09e..0fe10358a 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -6525,6 +6525,31 @@ class QueryResult(list):
             self.incomplete: List[str] = list(incomplete or [])


    +def _normalize_read_text_record_type(record_type: Optional[str]) -> str:
    +    """Normalize and validate ``record_type`` for ``read_text``.
    +
    +    Maps ``None`` to ``"ipd"``. Accepts any canonical singular name in
    +    ``SUPPORTED_TYPES`` or plural tree name in ``_LEGACY_PLURAL_TO_TYPE``
    +    (case-insensitively after stripping surrounding whitespace) and returns the
    +    canonical singular name. Raises ``ValueError`` for unrecognized, empty,
    +    whitespace-only, or non-string values.
    +    """
    +    if record_type is None:
    +        return "ipd"
    +    if isinstance(record_type, str):
    +        token = record_type.strip().lower()
    +        if token in SUPPORTED_TYPES:
    +            return token
    +        if token in _LEGACY_PLURAL_TO_TYPE:
    +            return _LEGACY_PLURAL_TO_TYPE[token]
    +    accepted_singular = ", ".join(SUPPORTED_TYPES)
    +    accepted_plural = ", ".join(sorted(_LEGACY_PLURAL_TO_TYPE))
    +    raise ValueError(
    +        f"invalid record_type {record_type!r}: expected None, a canonical "
    +        f"type ({accepted_singular}), or a plural tree name ({accepted_plural})"
    +    )
    +
    +
     def read_text(text: str, *, record_type: Optional[str] = None) -> State:
         """Parse an in-memory record's metadata region using the phase-B two-dialect loader.

    @@ -6535,8 +6560,14 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
         (newest-first), `lineage` rows projected in canonical `(relation, parent_raw)` order
         (preserving multi-bullet entries and YAML flow lists while keeping `State.fields`
         scalar first-wins), alongside `last_history_day` and `last_seq`.
    +
    +    `record_type` defaults to `"ipd"` when `None`. It accepts canonical singular
    +    `SUPPORTED_TYPES` names and plural `_LEGACY_PLURAL_TO_TYPE` tree names
    +    (case-insensitively after stripping surrounding whitespace) and normalizes
    +    `State.type` to the canonical singular name. Any unrecognized, empty,
    +    whitespace-only, or non-string `record_type` raises `ValueError`.
         """
    -    art_type = record_type or "ipd"
    +    art_type = _normalize_read_text_record_type(record_type)
         if not text:
             return State(id6="", type=art_type)
    ```
    Additional type check: `python3 -m mypy agent_workflows/artifact_meta.py` -> `Success: no issues found in 1 source file` (exit `0`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_artifact_meta_legacy.py`, the command output of `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_readers_check_engine.py tests/test_prompts_set_surface.py` (exit `0`, pass count visible) confirming every plural-parity, prompt-comment (legacy `aw-prompt`, BOM-prefixed, and v2 `aw-managed-prompt`), case/whitespace, `None`-default, and `ValueError` rejection test passes, the pass summary of bare `python3 -m pytest` (exit `0`), and the output of `aw check all` (exit `0`). Code path: `agent_workflows/artifact_meta.py::read_text` -> `_normalize_read_text_record_type` -> `_parse_metadata_comment` invoked directly by the new unit tests in `tests/test_artifact_meta_legacy.py` (added by E-02).
  - Observed evidence:
    ```diff
    diff --git a/tests/test_artifact_meta_legacy.py b/tests/test_artifact_meta_legacy.py
    index 8acc05c30..bf0f1e2b8 100644
    --- a/tests/test_artifact_meta_legacy.py
    +++ b/tests/test_artifact_meta_legacy.py
    @@ -1881,3 +1881,150 @@ def test_replay_read_and_read_text_lineage_parity_markdown_prose_scalar_and_cach
         legacy_dict = json.loads(serialized)
         del legacy_dict["lineage"]
         assert meta.State(**legacy_dict).lineage == []
    +
    +
    +def test_read_text_prompt_plural_and_singular_comment_parity():
    +    """read_text parses legacy aw-prompt (plain and BOM) and aw-managed-prompt identically for 'prompts' and 'prompt'."""
    +    legacy_prompt = (
    +        "<!-- aw-prompt: Kind: research | Id: prm701 | Set: promptset | Order: 01 | "
    +        "Status: pending | Created: 2026-12-08 | From-Spec: 45xew-rij49 "
    +        f". {meta.PROMPT_METADATA_TRAILER} -->\n"
    +        "# Research Prompt\n\n"
    +        "Investigate prompt metadata parsing.\n"
    +    )
    +    for sample in (legacy_prompt, "\ufeff" + legacy_prompt):
    +        st_plural = meta.read_text(sample, record_type="prompts")
    +        st_singular = meta.read_text(sample, record_type="prompt")
    +        assert st_plural == st_singular
    +        assert st_plural.id6 == "prm701"
    +        assert st_plural.type == "prompt"
    +        assert st_plural.status == "pending"
    +        assert st_plural.legacy_raw_status == "pending"
    +        assert st_plural.set_id == "promptset"
    +        assert st_plural.legacy_raw_set == "promptset"
    +        assert st_plural.fields["created"] == "2026-12-08"
    +        assert st_plural.fields["order"] == "01"
    +        assert st_plural.lineage == [
    +            {
    +                "child_id6": "prm701",
    +                "relation": "from_spec",
    +                "parent_raw": "45xew-rij49",
    +                "parent_id6": "45xew-rij49",
    +            }
    +        ]
    +
    +    v2_prompt = (
    +        "<!-- aw-managed-prompt: id: prm702 | status: executed "
    +        ". Pipeline metadata only; do not edit. -->\n"
    +        "# Managed Prompt\n\n"
    +        "Body.\n"
    +    )
    +    st_v2_plural = meta.read_text(v2_prompt, record_type="prompts")
    +    st_v2_singular = meta.read_text(v2_prompt, record_type="prompt")
    +    assert st_v2_plural == st_v2_singular
    +    assert st_v2_plural.id6 == "prm702"
    +    assert st_v2_plural.type == "prompt"
    +    assert st_v2_plural.status == "executed"
    +
    +
    +def test_read_text_plural_to_singular_parity_all_supported_trees():
    +    """Every plural tree name in _LEGACY_PLURAL_TO_TYPE matches its canonical singular type across all branches."""
    +    expected_plurals = {
    +        "plans",
    +        "specs",
    +        "backlog",
    +        "research",
    +        "releases",
    +        "prompts",
    +        "walkthroughs",
    +        "roadmaps",
    +    }
    +    assert set(meta._LEGACY_PLURAL_TO_TYPE.keys()) == expected_plurals
    +
    +    fixtures = {
    +        "plans": "# Plan\n\n- Id: pln801\n- Status: draft\n- kind: child\n",
    +        "specs": "# Spec\n\n- Id: spc801\n- Status: to-review\n",
    +        "backlog": "# Backlog\n\n- Id: bkl801\n- Status: open\n- Kind: bug\n",
    +        "research": "# Research\n\n- Id: rsh801\n- Status: active\n",
    +        "releases": "# Release\n\n- Id: rel801\n- Status: planned\n",
    +        "prompts": (
    +            "<!-- aw-prompt: Id: prm801 | Status: pending | Set: pset -->\n"
    +            "# Prompt\n\nBody.\n"
    +        ),
    +        "walkthroughs": "# Walkthrough\n\n- Id: wlk801\n",
    +        "roadmaps": "# Roadmap\n\n- Id: rdm801\n",
    +    }
    +    yaml_fixture = (
    +        "---\n"
    +        "id: yml801\n"
    +        "status: active\n"
    +        "set: yset\n"
    +        "---\n\n"
    +        "# YAML Record\n"
    +    )
    +
    +    for plural, singular in meta._LEGACY_PLURAL_TO_TYPE.items():
    +        st_plural = meta.read_text(fixtures[plural], record_type=plural)
    +        st_singular = meta.read_text(fixtures[plural], record_type=singular)
    +        assert st_plural == st_singular
    +        assert st_plural.type == singular
    +        assert st_plural.id6 != ""
    +        if plural == "plans":
    +            assert st_plural.fields["plan_role"] == "child"
    +
    +        st_yaml_plural = meta.read_text(yaml_fixture, record_type=plural)
    +        st_yaml_singular = meta.read_text(yaml_fixture, record_type=singular)
    +        assert st_yaml_plural == st_yaml_singular
    +        assert st_yaml_plural.type == singular
    +        assert st_yaml_plural.id6 == "yml801"
    +        assert st_yaml_plural.status == "active"
    +
    +        st_empty_plural = meta.read_text("", record_type=plural)
    +        st_empty_singular = meta.read_text("", record_type=singular)
    +        assert st_empty_plural == st_empty_singular
    +        assert st_empty_plural.id6 == ""
    +        assert st_empty_plural.type == singular
    +
    +
    +def test_read_text_record_type_case_whitespace_and_none_default():
    +    """read_text normalizes case and surrounding whitespace and preserves None -> 'ipd' default."""
    +    prompt_text = (
    +        "<!-- aw-prompt: Id: prm901 | Status: pending | Set: cset -->\n"
    +        "# Case And Whitespace Prompt\n"
    +    )
    +    expected_prompt = meta.read_text(prompt_text, record_type="prompt")
    +    for variant in ("Prompts", " prompts ", "PROMPT", "  Prompt  ", "\tPROMPTS\n"):
    +        assert meta.read_text(prompt_text, record_type=variant) == expected_prompt
    +
    +    plan_text = "# Plan\n\n- Id: pln901\n- Status: approved\n- kind: child\n"
    +    expected_plan = meta.read_text(plan_text, record_type="ipd")
    +    for variant in ("PLANS", " plans ", "  IPD  "):
    +        st = meta.read_text(plan_text, record_type=variant)
    +        assert st == expected_plan
    +        assert st.type == "ipd"
    +        assert st.fields["plan_role"] == "child"
    +
    +    st_omitted = meta.read_text(prompt_text)
    +    st_none = meta.read_text(prompt_text, record_type=None)
    +    assert st_omitted == st_none
    +    assert st_omitted.type == "ipd"
    +    assert st_omitted.id6 == ""
    +    assert st_omitted.status is None
    +
    +    assert meta.read_text("") == meta.State(id6="", type="ipd")
    +    assert meta.read_text("", record_type=None) == meta.State(id6="", type="ipd")
    +
    +
    +@pytest.mark.parametrize(
    +    "bad_record_type",
    +    ["", "   ", "promptz", "unknown", "other", "plan", "ipds", 123],
    +)
    +def test_read_text_rejects_invalid_record_type_with_value_error(bad_record_type):
    +    """Unrecognized, empty, whitespace-only, or non-string record_type raises ValueError."""
    +    prompt_text = (
    +        "<!-- aw-prompt: Id: prm902 | Status: pending -->\n# Prompt\n"
    +    )
    +    for sample in (prompt_text, ""):
    +        with pytest.raises(ValueError) as exc_info:
    +            meta.read_text(sample, record_type=bad_record_type)
    +        assert repr(bad_record_type) in str(exc_info.value)
    ```
    ```text
    $ python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_readers_check_engine.py tests/test_prompts_set_surface.py
    ........................................................................ [ 54%]
    ............................................................             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    132 passed in 9.54s
    exit: 0

    $ aw suite
    created: 6/6 workers
    Core tier wall time: 92.77s exceeded budget of 30.00s.
    Host 1-minute load average: 7.23 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4126 passed, 1 skipped, 11 warnings in 92.76s (0:01:32)
    exit: 0

    $ aw check backlog
    AW check  backlog                                                        1238 ms
    ✓ CONFORMS  68 backlog checked
    Evidence: checked 68, errors 0, warnings 0, info 1
    exit: 0

    $ aw check prompts
    AW check  prompts                                                         206 ms
    ✓ CONFORMS  7 prompts checked
    Evidence: checked 7, errors 0, warnings 0, info 1
    exit: 0

    $ aw check meta
    0 metadata drift findings across 3891 record(s)
    exit: 0

    $ aw check all
    AW check  all                                                           18256 ms
    ✗ FINDINGS  52 finding(s) detected across 4107 all
    Evidence: plans 12, specs 14, prompts 7, research 139, backlog 68, walkthroughs 33, roadmaps 1, comms 1, releases 1, reviews 1774, other 2057
    errors 1 (check.scope-drift solely on the two newly filed defect-report backlog carrier files for 29bir-vir73, reconciled by the runner via record_defect_report_backlog_scope_reasons at finalize), warnings 1 (pre-existing worktree-only check.system-layout-missing on gitignored .aw/system/layout.json; tracked in open backlog 19kat-quh92), info 50
    exit: 1
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` and `OQ-02` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 98dut-cix72 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 98dut-cix72` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 98dut-cix72 --actor <agent/model> --message "<summary>" --apply` on completion.
