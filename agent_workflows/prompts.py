"""Owner verbs for the operational prompt STAGING tree (`.aw/records/prompts/`).

IPD `99xuj-yas97`: `aw prompts new` mints a CONFORMING staged prompt so a prompt is a tooled artifact
like every other record in this repo, instead of a hand-named file with hand-written metadata.

IPD `76pux-ber13`: a staged prompt now carries an ``<id6>`` in BOTH its filename and its one metadata
comment, so it is a CITABLE artifact like every other record type. This REVERSES `99xuj-yas97` OQ-02 on
the maintainer's explicit instruction (2026-09-20), which is recorded here rather than presented as
a bug nobody noticed: the legacy form was a resolved choice made on the evidence available then.

What this module owns, and why each property is load-bearing:

* the FILENAME, derived (never hand-typed) as the ONE uniform clustered grammar
  ``YYYYMMDD-<setid>-NN-<id6>-<slug>.prompt.md``, assembled by
  ``artifact_naming.build_clustered_name(..., artifact_type="prompt")``. The id6 is what makes a
  staged prompt resolvable by every `aw` verb (`aw find`, a `From-*`/`consumed-by` citation, the
  research pairing that puts an originating prompt at ``NN=00``); without it a prompt was invisible
  to the whole selector vocabulary. A PRE-CUTOVER legacy ``YYYYMMDD-HHMM-NN-<slug>.prompt.md`` name
  stays valid and is grandfathered by ``check_engine._prompt_requires_id6``; convert one on demand
  with ``aw rename prompts <legacy> --to-id6``;
* the ``<setid>``, taken from ``--set`` or DEFAULTED to the kebab slug (a singleton set of one, the
  same rule ``research_cmd.plan_new`` applies to a lone doc), so the verb needs no new required flag;
* the ``NN`` ORDER WITHIN THE SET (`76pux-ber13` OQ-01), which is what ``NN`` means in the clustered
  grammar. It REPLACES the former per-minute sequence, whose only reader was this module's own
  minting path, and whose collision purpose is dissolved outright by a repository-unique id6 in the
  name. A second prompt in the SAME set gets ``NN=02``; a singleton gets ``01``;
* the single leading ``<!-- aw-prompt: ... -->`` metadata comment, emitted as exactly ONE line and as
  an HTML comment, now carrying ``Id:`` and ``Set:`` so the handle is readable from INSIDE the file
  and not only from its name. Both properties are contractual, not cosmetic (approved spec
  `prompt-purity lint` P4/P5, R1): an HTML comment is invisible when the file is pasted into a chat,
  and confining the metadata to one line means nothing before the prompt body can be mistaken for
  prompt content. YAML front-matter is forbidden for exactly this reason (it renders as visible
  text), and so is a ``- Id:`` BULLET, which would land as visible text above the prompt body;
* NO body boilerplate. The prompt-purity contract requires the file to contain only the prompt
  addressed to the target AI, so a helpful template would itself be a violation (OQ-03).

Deliberately NOT here: ``aw prompts check`` (the prompt-purity lint) is owned by its own approved
spec, and prompt LIFECYCLE movement stays a ``git mv`` per the staging README. This module also never
writes to or promotes from the gitignored ``untracked/`` quarantine lane.

Stdlib only; Python 3.9 compatible.
"""

from __future__ import annotations

import datetime as _dt
import re
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as _meta
from agent_workflows import artifact_naming as _naming

# The recognized prompt kinds. DERIVED from the measured corpus (`run-once`, `research`, and
# `session-handoff` are the kinds actually in use across `.aw/records/prompts/`) plus the approved
# purity spec, NOT from the staging README, which historically documented a YAML `front-matter Kind:`
# the spec explicitly forbids (IPD 99xuj-yas97 F9). A closed set: an unknown kind is refused rather than
# silently written into a tracked artifact.
PROMPT_KINDS = ("run-once", "research", "session-handoff")

# The default lifecycle bucket a freshly minted prompt lands in, and its `Status:` value. Minting is
# always into the tracked staging lane; the lifecycle is the directory (staging README).
DEFAULT_STATUS = "pending"
PENDING_BUCKET = "pending"

# Plain-text constant alias of the metadata trailer owned by `artifact_meta.py`.
_METADATA_TRAILER = _meta.PROMPT_METADATA_TRAILER

# The legacy faceted staging name: YYYYMMDD-HHMM-NN-<slug>.prompt.md. KEPT as a READER only: the
# grandfathered corpus still uses it (17 files at the 20260920 measurement) and `_existing_id6s`
# below must recognize such a name to skip it rather than mis-parse it. Nothing BUILDS one any more;
# `artifact_naming.build_clustered_name` is the only assembler (IPD 76pux-ber13 E-01).
# The legacy staged name YYYYMMDD-HHMM-NN-<slug>.prompt.md is read by THE ONE file-name library.
_STAGED_NAME_RE = _naming._LEGACY_TIMESTAMP_RE


def _now() -> _dt.datetime:
    """The local wall clock, isolated in one function so a test can pin it deterministically."""

    return _dt.datetime.now()


def prompts_root(repo_root: Path) -> Path:
    """Prefer an existing `.aw/records/prompts`, else the legacy `.agents/prompts`."""
    from agent_workflows.project_context import project_records_dir

    new = project_records_dir(repo_root) / "prompts"
    if new.exists():
        return new
    legacy = Path(repo_root) / ".agents" / "prompts"
    if legacy.exists():
        return legacy
    return new


def _existing_names(root: Path) -> List[str]:
    """Every markdown filename anywhere in the prompts tree, EXCLUDING the gitignored lanes.

    Whole-tree (not just `pending/`) on purpose: the per-minute sequence must not reuse an `NN`
    belonging to a prompt that has already moved to `executed/` (or any other bucket), or two
    distinct prompts end up sharing a name in the corpus and in every reference to them.
    """

    names: List[str] = []
    if not root.is_dir():
        return names
    for p in root.rglob("*.md"):
        if not p.is_file():
            continue
        parts = set(p.relative_to(root).parts)
        if "local" in parts or "untracked" in parts:
            continue
        names.append(p.name)
    return names


def next_order_for_set(root: Path, set_id: str) -> int:
    """The next free two-digit `NN` (ORDER WITHIN THE SET) for `set_id` across the whole tree.

    `76pux-ber13` OQ-01 resolved `NN` to ORDER WITHIN A SET, which is what it means in the clustered
    grammar; the former per-minute sequence is gone. Whole-tree (not just `pending/`) for the same
    reason the per-minute reader was: a set member that already moved to `executed/` still occupies
    its order, so reusing it would give two members of one set the same position.

    A singleton set (the `--set`-omitted default) therefore gets `01`, and a second prompt named into
    the same set gets `02`.
    """

    highest = 0
    for name in _existing_names(root):
        m = _naming.parse_clustered(name)
        if m is None or m.group("set") != set_id:
            continue
        try:
            nn = int(m.group("nn"))
        except ValueError:
            continue
        highest = max(highest, nn)
    return highest + 1


def _existing_id6s(root: Path) -> set:
    """Every id6 already used by a prompt, from its filename slot AND its metadata comment.

    The per-tree half of the mint collision set. `artifact_core.mint_id6` UNIONS this with the
    repository-wide set rather than replacing it (IPD `33tem-rom28` E-01), so this never has to be
    complete on its own; it exists so a prompt id6 that is somehow absent from the global scan still
    cannot be re-minted.
    """

    ids: set = set()
    if not root.is_dir():
        return ids
    for p in root.rglob("*.md"):
        if not p.is_file():
            continue
        parts = set(p.relative_to(root).parts)
        if "local" in parts or "untracked" in parts:
            continue
        m = _naming.parse_clustered(p.name)
        if m:
            ids.add(m.group("id6"))
        try:
            first = p.read_text(encoding="utf-8").split("\n", 1)[0]
        except (OSError, UnicodeDecodeError):
            continue
        if _meta.has_prompt_metadata_comment(first):
            declared = _meta.read_text(first, record_type="prompt").id6
            if declared and core.is_valid_artifact_id(declared):
                ids.add(declared)
    return ids


def _resolve_set_id(
    repo_root: Path,
    *,
    explicit: Optional[str],
    slug: str,
    id6: Optional[str] = None,
    forbidden_ids: Optional[Iterable[str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Resolve the clustered name's SET slot. Returns ``(set_id, error)``; either may be None.

    Enforces spec ``76yeh-wib20`` R2.1-R2.4:
    1. When an explicit ``--set`` is supplied, validate the raw token through
       ``config.validate_setid_for_authoring`` (letter-first mnemonic syntax, not an ``id10``, not
       equal to ``id6`` or any issued repository artifact ID, length within policy).
    2. When ``--set`` is omitted, derive a deterministic letter-first mnemonic (2 to 14 characters)
       from ``slug`` via ``artifact_naming.derive_mnemonic_set_id(..., default="prompt")`` instead
       of falling back to an artifact ID.
    """

    from agent_workflows import config as _config

    if explicit is not None and explicit != "":
        err, warn = _config.validate_setid_for_authoring(
            repo_root,
            explicit,
            verb="aw prompts new",
            own_id=id6,
            forbidden_ids=forbidden_ids,
        )
        if err:
            return None, err
        if warn:
            sys.stderr.write(f"note: {warn}\n")
        return explicit, None

    pool: set = set(core.global_artifact_ids(repo_root))
    if forbidden_ids is not None:
        for item in forbidden_ids:
            if isinstance(item, str) and item:
                pool.add(item)
    if id6:
        pool.add(id6)
    derived = _naming.derive_mnemonic_set_id(
        slug,
        default="prompt",
        forbidden_ids=pool,
    )
    return derived, None


def build_prompt_name(
    *, date_compact: str, set_id: str, order: int, id6: str, slug: str
) -> str:
    """Assemble the ONE staged-prompt filename via the single naming authority.

    `YYYYMMDD-<setid>-NN-<id6>-<slug>.prompt.md`. Delegates to
    ``artifact_naming.build_clustered_name`` rather than formatting the grammar here, so this module
    cannot emit a name the checker rejects (the single-source property formerly pinned by
    ``tests/test_naming_authority_single_source.py``, deleted in ``19313eed``; no live guard
    currently asserts this).
    """

    return _naming.build_clustered_name(
        date=date_compact,
        set_id=set_id,
        order=order,
        id6=id6,
        slug=slug,
        artifact_type="prompt",
    )


def _today_iso() -> str:
    return _now().date().isoformat()


def run_new(args) -> int:
    """Mint a conforming staged prompt in `.aw/records/prompts/pending/` (dry-run by default).

    Follows the established owner-verb shape (modeled on ``specs.run_new``): resolve the repo root
    through ``project_context.resolve_verb_repo_root``, derive the slug through ``artifact_core.kebab``
    with a length bound, render, honor dry-run as the DEFAULT with ``--apply`` to write, write via
    ``artifact_core.atomic_write``, and emit through the ``CommandResult``/``select_output``/
    ``get_renderer`` pipeline so ``--agent`` and ``--json`` behave like every other verb.

    IPD `76pux-ber13` E-01/E-02: mints an id6 through the ONE mint seam (``artifact_core.mint_id6``),
    resolves the set id from ``--set`` or the slug, and assembles the clustered name through the ONE
    naming authority. The minted id6 goes in the filename AND in the single metadata comment.

    Writes the metadata comment and nothing else: the AGENT writes the prompt body.
    """

    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import emit_usage_refusal, get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        select_output,
    )

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    ctx = select_output(args)

    def _refuse(err_msg: str) -> int:
        msg = err_msg.strip()
        sys.stderr.write(f"{msg}\n")
        return emit_usage_refusal(
            "prompts new",
            msg.removeprefix("aw prompts new: "),
            "aw prompts new --help",
            ctx,
        )

    slug_arg = (getattr(args, "slug", None) or "").strip()
    if not slug_arg:
        return _refuse("aw prompts new: --slug is required")
    slug = core.kebab_slug(slug_arg, 60, "")
    if not slug:
        return _refuse(
            "aw prompts new: --slug must contain at least one alphanumeric character"
        )

    raw_kind = getattr(args, "prompt_kind", None)
    if raw_kind is None:
        raw_kind = getattr(args, "kind", None)
    kind = (raw_kind if raw_kind is not None else "research").strip()
    if kind not in PROMPT_KINDS:
        return _refuse(
            "aw prompts new: unrecognized --prompt-kind {!r}; expected one of {}".format(
                kind, ", ".join(PROMPT_KINDS)
            )
        )

    status = (getattr(args, "status", None) or DEFAULT_STATUS).strip()

    date_iso = (getattr(args, "date", None) or "").strip() or _today_iso()
    if not re.match(r"\A\d{4}-\d{2}-\d{2}\Z", date_iso):
        return _refuse(f"aw prompts new: --date must be YYYY-MM-DD (got {date_iso!r})")
    date_compact = date_iso.replace("-", "")

    # `--time` is ACCEPTED AND IGNORED FOR THE NAME (IPD 76pux-ber13 OQ-01): the clustered grammar has no
    # HHMM slot, so there is nothing for it to fill. It is still VALIDATED rather than silently
    # swallowed, because a caller passing `--time 99` deserves the same refusal it always got, and it
    # is kept rather than removed because the shipped `research-prompt` workflow and existing agent
    # habits pass it; removing it would make argparse exit 2 on a previously valid invocation.
    hhmm = (getattr(args, "time", None) or "").strip()
    if hhmm and not re.match(r"\A\d{4}\Z", hhmm):
        return _refuse(f"aw prompts new: --time must be HHMM (got {hhmm!r})")

    # Validate raw --summary before stripping and before mint_id6, and block comment-closing
    # or pipe-delimiter tokens that could break out of <!-- aw-prompt: ... --> (D-2, D-3).
    raw_summary = getattr(args, "summary", None)
    short_description: Optional[str] = None
    if raw_summary is not None:
        from agent_workflows import attention_contract as _att

        raw_summary_str = str(raw_summary)
        summary_err = _att.refuse_unsafe_descriptive(
            "aw prompts new", "--summary", raw_summary_str, bound_length=True
        )
        if summary_err:
            return _refuse(summary_err)
        if "-->" in raw_summary_str or "|" in raw_summary_str:
            return _refuse("aw prompts new: --summary must not contain '-->' or '|'")
        stripped_summary = raw_summary_str.strip()
        if stripped_summary:
            short_description = stripped_summary

    # Validate explicit --set before scanning, locking, or allocating an artifact ID.
    raw_set = getattr(args, "set", None)
    explicit_set: Optional[str] = None
    if raw_set is not None and raw_set != "":
        resolved_explicit, set_err = _resolve_set_id(
            repo_root, explicit=raw_set, slug=slug
        )
        if set_err:
            prefix = "" if set_err.startswith("aw prompts new:") else "aw prompts new: "
            return _refuse(f"{prefix}{set_err}")
        explicit_set = resolved_explicit

    root = prompts_root(repo_root)
    existing_ids = _existing_id6s(root)
    alloc_existing = set(existing_ids)
    if explicit_set is not None:
        alloc_existing.add(explicit_set)

    apply = bool(getattr(args, "apply", False))
    base_fields: dict = {
        "prompt_kind": kind,
        "status": status,
        "created_day": date_iso,
    }
    for attr, key in (
        ("author", "author"),
        ("targets", "targets"),
        ("concerns", "concerns"),
    ):
        raw_val = getattr(args, attr, None)
        if raw_val is not None:
            text_val = str(raw_val).strip()
            if text_val:
                base_fields[key] = text_val
    if short_description:
        base_fields["short_description"] = short_description

    base_ctx = _meta.legacy_context(repo_root)
    records_root = root.resolve().parent
    create_ctx = type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": str(records_root),
                "state": base_ctx.logical_roots["state"],
            },
            "repo_root": Path(repo_root).resolve(),
        },
    )()

    def _create(allocated_id: str) -> Tuple[Path, str, int, str]:
        if explicit_set is not None:
            resolved_set = explicit_set
        else:
            resolved_set, err_msg = _resolve_set_id(
                repo_root,
                explicit=None,
                slug=slug,
                id6=allocated_id,
                forbidden_ids=existing_ids,
            )
            if err_msg or resolved_set is None:
                raise ValueError(err_msg or "failed to derive mnemonic set id")
        resolved_order = next_order_for_set(root, resolved_set)
        filename = build_prompt_name(
            date_compact=date_compact,
            set_id=resolved_set,
            order=resolved_order,
            id6=allocated_id,
            slug=slug,
        )
        dest_path = root / PENDING_BUCKET / filename
        rel_dest = dest_path.resolve().relative_to(records_root).as_posix()
        fields = dict(base_fields)
        fields["set"] = resolved_set
        fields["order"] = resolved_order
        preview = _meta.create(
            allocated_id,
            "prompt",
            fields,
            "",
            destination=rel_dest,
            dry_run=not apply,
            project_context=create_ctx,
            actor={"tool": "aw prompts new"},
        )
        return dest_path, resolved_set, resolved_order, str(preview["text"])

    try:
        id6, created = core.allocate_and_create(
            repo_root,
            _create,
            existing=alloc_existing,
            dry_run=not apply,
        )
        if not apply:
            created = _create(id6)
    except ValueError as exc:
        msg = str(exc)
        prefix = "" if msg.startswith("aw prompts new:") else "aw prompts new: "
        return _refuse(f"{prefix}{msg}")
    except core.ArtifactIdAllocationError as exc:
        sys.stderr.write(f"aw prompts new: {exc}\n")
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="prompts new",
                status="cannot-run",
                exit_code=2,
                summary=str(exc),
            )
            return get_renderer(ctx).emit(res, ctx)
        return 2

    dest, set_id, order, rendered = created

    data = {
        "path": str(dest),
        "kind": kind,
        "status": status,
        "id": id6,
        "set": set_id,
        "order": order,
        # `sequence` is KEPT as an alias of `order` so an existing agent/JSON consumer of this
        # verb's envelope does not lose a key it reads; the two are the same number now.
        "sequence": order,
    }

    if not apply:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="prompts new",
                status="clean",
                exit_code=0,
                summary=f"would write {dest}",
                changes=[Change(path=str(dest), kind="create", applied=False)],
                data=data,
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stdout.write(f"--- would write {dest} ---\n{rendered}")
        return 0

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="prompts new",
            status="clean",
            exit_code=0,
            summary=f"wrote {dest}",
            changes=[Change(path=str(dest), kind="create", applied=True)],
            data=data,
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    sys.stdout.write(f"aw prompts new: wrote {dest}\n")
    return 0
