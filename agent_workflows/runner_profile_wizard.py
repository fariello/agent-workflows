"""The reusable runner-profile interview: pick a model, pick a variant, preview, save.

`runprofile` Order 02 (`83goj-huj21`) E-02 / E-04. This module turns "I want to type `gem` instead of
`--model google/gemini-3.7-flash --variant high`" into a saved profile, WITHOUT the user editing
JSON or remembering a flag set. It is the human-facing half of the feature; the schema, the store,
the mutations and the resolution all belong to `agent_workflows.runner_profiles`
(`runprofile` Order 01, `55mur-nob14`) and are CONSUMED here, never re-implemented. Order 05
(`63fit-mey99`) decides where `aw setup` calls :func:`run_wizard`; keeping the interview here is what
makes that possible without duplicating any of it.

DEPENDENCY-INJECTED ON PURPOSE, and this is the design's load-bearing choice. Every input, every
line of output, the model catalog, and the store's read/write path arrive as :class:`WizardIO`
fields. Nothing here calls `input()`, `print()`, `subprocess`, or `store_path()` directly, so the
whole interview is unit-testable from a scripted transcript with no TTY, no OpenCode installation,
and no user configuration on disk. A wizard that could only be tested by hand is a wizard whose
cancel path is never tested, and the cancel path is exactly where a wizard corrupts a config.

FIVE BEHAVIORS THIS FILE EXISTS TO GUARANTEE. Each one is a way a plausible implementation would
have been wrong, and each had a named falsifier in `tests/test_runner_profile_wizard.py` (deleted
in `19313eed`; behavior 1 and the manual-entry path are asserted by
`tests/test_runner_profile_wizard_discovery.py` while behaviors 2-5 remain without a live guard):

1. DISCOVERY FAILURE IS NEVER GREEN-WASHED, AND NEVER FATAL. `oc_models.discover_models` reports
   an unavailable catalog with a NAMED reason (missing binary, timeout, nonzero exit, unparseable,
   no models). The interview states that reason verbatim and falls through to EXACT MANUAL ENTRY,
   because the model the user most wants may be a private one their catalog never lists. It does
   not pretend the catalog was empty, and it does not refuse to create the profile.
2. A LARGE CATALOG STAYS USABLE. The maintainer's own installation lists 140 models today
   (measured: `opencode models | wc -l` = 140), which is already past "dump it and ask for a
   number". Selection is case-insensitive substring FILTERING plus bounded PAGING
   (:data:`PAGE_SIZE`), stdlib-only; no fuzzy-search dependency.
3. VARIANT SUPPORT IS NOT OVERCLAIMED. OpenCode documents `--variant` as
   "model variant (provider-specific reasoning effort, e.g., high, max, minimal)" (measured from
   `opencode run --help`). So the common choices are offered LABELED as provider-specific, a
   custom exact value is always accepted, and "provider default" is stored as NO variant rather
   than as a guessed string. The wizard validates SHAPE and discovered membership; it never
   claims a provider accepts a value, and it never launches a paid model to find out.
4. THE PREVIEW IS EXACT. Before the save question the user sees the stored profile fields AND the
   equivalent OpenCode argv fragment, built from the same resolved values that will be written.
   An approximate preview would be worse than none, because it would be trusted.
5. NOTHING IS WRITTEN UNLESS THE USER CONFIRMS. Cancellation, EOF, KeyboardInterrupt, an
   exhausted retry budget, and a declined save all return without calling the writer at all, so a
   declined flow leaves the config bytes BYTE-IDENTICAL (asserted by byte comparison in the tests,
   not merely by inspection). Since 2026-09-12 the save question DEFAULTS TO YES, which is a
   change to what Enter does and NOT a change to this property: the user still has to reach that
   question, having chosen a model and seen the exact preview, and can still decline or quit.

DEFAULTS ARE TWO SEPARATE QUESTIONS WITH DIFFERENT POLARITIES (E-04, amended 2026-09-12). Saving
`gem` must not silently change what an unqualified `aw oc run` does: that is a different decision
from creating an alias, so it is a different question. "Make NAME the default OpenCode profile?"
defaults YES only when NO default profile exists yet, because adopting a first default displaces
nothing; once a default exists the question reverts to NO so pressing Enter can never demote a
profile the user chose earlier, possibly onto a costlier model. "Make OpenCode the default IPD
runner?" keeps its NO default and is asked only when it would actually change something, because
it affects host-neutral dispatch for a user who may not want it. DECLINING EITHER PRESERVES ITS
PRIOR VALUE. Every accepted change lands in ONE atomic write (`runner_profiles.save`), so a wizard
cannot leave a half-applied configuration.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from agent_workflows import oc_models, runner_profiles as rp, term as _term

#: Models shown per page when the (possibly filtered) catalog is longer than this.
PAGE_SIZE = 20

#: Attempts allowed for one question before the interview gives up and writes nothing. Bounded so
#: a scripted/pipe-fed caller cannot loop forever, and so a confused user is not trapped.
MAX_ATTEMPTS = 5

#: The common variant words, offered as a CONVENIENCE and labeled provider-specific. This is not a
#: capability claim: OpenCode's own help calls `--variant` provider-specific, so a provider may
#: accept none of these, and a provider may accept something not listed (hence the custom option).
COMMON_VARIANTS: Tuple[str, ...] = ("low", "medium", "high", "max")

#: Default Codex reasoning-effort choices offered when discovered model metadata does not narrow
#: the set. Custom values are always accepted when valid under `runner_profiles.FIELD_RE`.
COMMON_CODEX_EFFORTS: Tuple[str, ...] = (
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
    "ultra",
)

#: Catalog sources emitted by :func:`discover_codex_models`.
CATALOG_SOURCE_CODEX_CACHE = "codex-cache"
CATALOG_SOURCE_CODEX_BUNDLED = "codex-bundled"

#: Display labels used in runner-specific default prompts and save guidance.
_RUNNER_LABELS: Mapping[str, str] = {
    "oc": "OpenCode",
    "agy": "Antigravity",
    "kiro": "Kiro",
    "codex": "Codex",
}

#: Default runner when callers omit `runner=`. Kept as `"oc"` for backward compatibility;
#: `run_wizard`, `run_session`, `select_model`, `ask_model_manual`, and `validate_optional_field`
#: accept any registered runner via `runner=`.
RUNNER = "oc"

_CANCEL_WORDS = frozenset(("q", "quit", "cancel", "abort"))


class CodexModelCatalog(oc_models.ModelCatalog):
    """Read-only Codex model catalog carrying optional per-model reasoning-effort metadata."""

    reasoning_levels: Mapping[str, Tuple[str, ...]]

    def __new__(
        cls,
        models: Tuple[str, ...] = (),
        source: str = oc_models.CATALOG_SOURCE_NONE,
        reason: str = "",
        detail: str = "",
        reasoning_levels: Optional[Mapping[str, Tuple[str, ...]]] = None,
    ) -> "CodexModelCatalog":
        obj = super().__new__(
            cls, models=models, source=source, reason=reason, detail=detail
        )
        normalized: Dict[str, Tuple[str, ...]] = {
            slug: tuple(levels) for slug, levels in (reasoning_levels or {}).items()
        }
        object.__setattr__(obj, "reasoning_levels", normalized)
        return obj


def _parse_codex_models_payload(
    payload: Any,
) -> Tuple[Tuple[str, ...], Dict[str, Tuple[str, ...]]]:
    """Extract validated flat Codex model slugs and per-model reasoning levels from JSON."""

    entries: Any = (
        payload.get("models", []) if isinstance(payload, Mapping) else payload
    )
    if not isinstance(entries, list):
        return (), {}
    seen_models: Dict[str, None] = {}
    reasoning: Dict[str, Tuple[str, ...]] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        slug = entry.get("slug")
        if (
            not isinstance(slug, str)
            or not slug
            or len(slug) > rp.MAX_MODEL_LEN
            or not rp.FLAT_MODEL_RE.match(slug)
        ):
            continue
        seen_models.setdefault(slug, None)
        raw_levels = entry.get("supported_reasoning_levels")
        if isinstance(raw_levels, list):
            seen_efforts: Dict[str, None] = {}
            for item in raw_levels:
                effort = item.get("effort") if isinstance(item, Mapping) else item
                if isinstance(effort, str) and rp.FIELD_RE.match(effort):
                    seen_efforts.setdefault(effort, None)
            if seen_efforts:
                reasoning[slug] = tuple(seen_efforts)
    return tuple(seen_models), reasoning


def discover_codex_models(
    *,
    codex: str = "codex",
    which_fn: Optional[Callable[[str], Optional[str]]] = None,
    runner: Optional[Callable[..., Any]] = None,
    homedir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout: float = oc_models.CATALOG_TIMEOUT,
) -> CodexModelCatalog:
    """Discover Codex models read-only via `~/.codex` cache with bundled CLI fallback.

    First probes `~/.codex/models_cache.json` (and `~/.codex/config.toml`) via
    :func:`agent_workflows.oc_models._probe_codex`. When the binary is installed but no local
    models are cached, falls back to ``codex debug models --bundled`` through the injectable
    ``runner`` callable (`shell=False`, bounded timeout). Every failure returns a named
    unavailability reason so the wizard never green-washes discovery failures.
    """

    environ = os.environ if env is None else env
    home = (
        Path(environ.get("HOME", str(Path.home()))).expanduser()
        if homedir is None
        else Path(homedir)
    )
    if which_fn is not None:

        def _probe_which(cmd: str) -> Optional[str]:
            return which_fn(codex if cmd == "codex" else cmd)

    else:

        def _probe_which(cmd: str) -> Optional[str]:
            return shutil.which(codex if cmd == "codex" else cmd)

    harness = oc_models._probe_codex(_probe_which, home)
    if not harness.installed or not harness.executable:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_MISSING_BINARY,
            detail=harness.notes or f"{codex!r} not found on PATH",
        )

    if harness.models:
        valid_seen: Dict[str, None] = {}
        for slug in harness.models:
            if (
                isinstance(slug, str)
                and 0 < len(slug) <= rp.MAX_MODEL_LEN
                and rp.FLAT_MODEL_RE.match(slug)
            ):
                valid_seen.setdefault(slug, None)
        reasoning: Dict[str, Tuple[str, ...]] = {}
        cache_path = home / ".codex" / "models_cache.json"
        if cache_path.is_file():
            try:
                raw_cache = json.loads(cache_path.read_text(encoding="utf-8"))
                _, reasoning = _parse_codex_models_payload(raw_cache)
            except (OSError, ValueError):
                reasoning = {}
        if valid_seen:
            return CodexModelCatalog(
                models=tuple(valid_seen),
                source=CATALOG_SOURCE_CODEX_CACHE,
                reasoning_levels=reasoning,
            )

    run_fn = subprocess.run if runner is None else runner
    argv = [harness.executable, "debug", "models", "--bundled"]
    try:
        proc = run_fn(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_TIMED_OUT,
            detail=f"codex debug models --bundled timed out after {timeout:g}s",
        )
    except (FileNotFoundError, OSError) as exc:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_MISSING_BINARY,
            detail=str(exc),
        )

    returncode = getattr(proc, "returncode", 1)
    if returncode != 0:
        stderr_text = oc_models.strip_ansi(getattr(proc, "stderr", "") or "").strip()
        detail = (
            stderr_text.splitlines()[0][:200] if stderr_text else f"exit {returncode}"
        )
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_NONZERO_EXIT,
            detail=detail,
        )

    stdout_text = oc_models.strip_ansi(getattr(proc, "stdout", "") or "").strip()
    if not stdout_text:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_NO_MODELS,
            detail="codex debug models --bundled returned empty output",
        )
    try:
        payload = json.loads(stdout_text)
    except ValueError:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_UNPARSEABLE,
            detail="codex debug models --bundled did not return valid JSON",
        )

    models, reasoning = _parse_codex_models_payload(payload)
    if not models:
        return CodexModelCatalog(
            models=(),
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_NO_MODELS,
            detail="codex debug models --bundled listed no usable models",
        )
    return CodexModelCatalog(
        models=models,
        source=CATALOG_SOURCE_CODEX_BUNDLED,
        reasoning_levels=reasoning,
    )


def validate_optional_field(
    kind: str, value: str, model: str, runner: str = RUNNER
) -> str:
    """Validate a ``variant``/``agent``/``effort`` token through the SCHEMA's own public validator.

    There is no public single-field validator in `runner_profiles`, and reaching for its private
    `_validate_field` would couple this module to an internal name. Instead this round-trips a
    minimal profile document through the public :func:`runner_profiles.parse_profile`, which is the
    exact code path a saved profile takes: a value accepted here is therefore guaranteed storable,
    and one refused here would have been refused at save time anyway. ``kind`` is ``"variant"``,
    ``"agent"``, or ``"effort"``; raises :class:`runner_profiles.ProfileSchemaError`.
    """

    if kind not in (
        "variant",
        "agent",
        "effort",
    ):  # pragma: no cover - programming error
        raise ValueError(f"kind must be 'variant', 'agent', or 'effort', got {kind!r}")
    canonical = rp.canonical_runner(runner)
    probe = rp.parse_profile(
        "probe", {"runner": canonical, "model": model, kind: value}
    )
    validated = getattr(probe, kind)
    assert isinstance(validated, str)  # parse_profile guarantees it for a present value
    return validated


class WizardCancelled(Exception):
    """The user cancelled (explicit quit word, EOF, interrupt, or an exhausted retry budget).

    Raised INTERNALLY and converted into a :class:`WizardResult` with ``saved=False`` by
    :func:`run_wizard`, so a caller never has to catch it to keep the config intact.
    """


@dataclass
class WizardIO:
    """The whole outside world, injected.

    ``ask`` receives one prompt string and returns the raw line; it must raise ``EOFError`` at end
    of input and may raise ``KeyboardInterrupt``, both of which the interview treats as a cancel.
    ``emit`` receives one line of output. ``discover`` returns an :class:`oc_models.ModelCatalog`.
    ``load``/``save`` are the store boundary; leaving ``save`` unset makes the whole interview
    provably incapable of writing, which is how the read-only tests are written.
    """

    ask: Callable[[str], str]
    emit: Callable[[str], None]
    discover: Callable[[], oc_models.ModelCatalog] = oc_models.discover_models
    load: Callable[[], rp.ProfileConfig] = rp.load
    save: Optional[Callable[[rp.ProfileConfig], Any]] = None

    def line(self, text: str = "") -> None:
        self.emit(text)


@dataclass
class WizardResult:
    """What the interview did. ``saved`` is FALSE for every non-save path.

    ``config`` is the configuration as it stands after the interview (unchanged when nothing was
    saved), so a caller such as `aw setup` can chain a second profile without reloading.
    """

    saved: bool
    name: Optional[str] = None
    profile: Optional[rp.LaunchProfile] = None
    config: Optional[rp.ProfileConfig] = None
    made_default_profile: bool = False
    made_default_runner: bool = False
    cancelled: bool = False
    reason: str = ""
    messages: List[str] = field(default_factory=list)


# ==================================================================================================
# Question primitives
# ==================================================================================================


def _read(io: WizardIO, prompt: str) -> str:
    """Ask one question, converting EOF/interrupt/quit-word into :class:`WizardCancelled`."""

    try:
        raw = io.ask(prompt)
    except EOFError:
        raise WizardCancelled("end of input") from None
    except KeyboardInterrupt:
        raise WizardCancelled("interrupted") from None
    if raw is None:
        raise WizardCancelled("end of input")
    answer = str(raw).strip()
    if answer.lower() in _CANCEL_WORDS:
        raise WizardCancelled("cancelled at the prompt")
    return answer


def ask_yes_no(io: WizardIO, question: str, default: bool = False) -> bool:
    """Ask a yes/no question with an EXPLICIT rendered default; empty input takes the default.

    THE DEFAULT LETTER IS BOLD when the stream is a capable TTY, so the answer Enter will give is
    visible at a glance rather than inferred from letter case alone (maintainer request
    2026-09-12). Case still carries the meaning in monochrome and when piped, so the cue is
    REDUNDANT rather than load-bearing, matching the status-label convention in `term.py`.

    EOF and interrupt remain a cancel rather than a silent yes, so an unattended pipe can never
    accept a change no matter which way the default points.
    """

    suffix = _term.yes_no_suffix(default)
    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, f"{question} {suffix} ").lower()
        if not answer:
            return default
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        io.line("  Please answer y or n (or 'q' to cancel).")
    raise WizardCancelled("too many invalid answers")


def ask_profile_name(io: WizardIO, cfg: rp.ProfileConfig, replace: bool = False) -> str:
    """Ask for a profile name, validating it against the SCHEMA's grammar (never a local copy).

    An existing name is refused unless ``replace``, matching `runner_profiles.add_profile`'s
    no-clobber rule: overwriting `gem` because the user forgot it existed is how a run ends up on
    an unintended, possibly far more expensive, model.
    """

    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, "Profile name (e.g. gem): ")
        if not answer:
            io.line("  A name is required (or 'q' to cancel).")
            continue
        try:
            name = rp.validate_profile_name(answer)
        except rp.ProfileSchemaError as exc:
            io.line(f"  {exc}")
            continue
        if name in cfg.profiles and not replace:
            io.line(
                f"  Profile {name!r} already exists "
                f"({cfg.profiles[name].model}). Choose another name, or re-run with --replace."
            )
            continue
        return name
    raise WizardCancelled("too many invalid profile names")


# ==================================================================================================
# Model selection (E-02): discovery, filtering, paging, exact manual entry
# ==================================================================================================


def filter_models(models: Sequence[str], needle: str) -> Tuple[str, ...]:
    """Case-insensitive substring filter, preserving catalog order (deterministic, stdlib-only)."""

    if not needle:
        return tuple(models)
    lowered = needle.lower()
    return tuple(m for m in models if lowered in m.lower())


def _report_catalog(
    io: WizardIO, catalog: oc_models.ModelCatalog, runner: str = RUNNER
) -> None:
    """State plainly where the list came from, or why there is no list. Never green-wash."""

    if catalog.source == oc_models.CATALOG_SOURCE_CLI:
        io.line(f"Found {len(catalog.models)} model(s) via 'opencode models'.")
        return
    if catalog.source == CATALOG_SOURCE_CODEX_CACHE:
        io.line(f"Found {len(catalog.models)} Codex model(s) from ~/.codex.")
        return
    if catalog.source == CATALOG_SOURCE_CODEX_BUNDLED:
        io.line(
            f"Found {len(catalog.models)} Codex model(s) via 'codex debug models --bundled'."
        )
        return
    if catalog.source == oc_models.CATALOG_SOURCE_CONFIG:
        io.line(
            f"Model discovery via 'opencode models' was unavailable ({catalog.reason}"
            f"{': ' + catalog.detail if catalog.detail else ''})."
        )
        io.line(
            f"Using the {len(catalog.models)} model id(s) declared in your OpenCode config "
            "instead. Your private models may not be listed; you can always type an exact id."
        )
        return
    io.line(
        f"Model discovery is unavailable ({catalog.reason or 'no models found'}"
        f"{': ' + catalog.detail if catalog.detail else ''})."
    )
    canonical = rp.canonical_runner(runner)
    if canonical in ("codex", "agy", "kiro"):
        io.line("Enter the exact model identifier you want to use.")
    else:
        io.line("Enter the exact provider/model identifier you want to use.")


def ask_model_manual(io: WizardIO, runner: str = RUNNER) -> str:
    """Ask for an EXACT model identifier, validated by the schema's own grammar.

    ALWAYS REACHABLE, by design: a private or brand-new model may be absent from any catalog, and
    a wizard that could only offer discovered models would simply refuse to configure it.
    """

    canonical = rp.canonical_runner(runner)
    if canonical == "codex":
        prompt = "Exact model slug (e.g. gpt-5.3-codex or o3): "
    elif canonical in ("agy", "kiro"):
        prompt = "Exact model identifier: "
    else:
        prompt = "Exact provider/model (e.g. google/gemini-3.7-flash): "

    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, prompt)
        if not answer:
            io.line("  A model identifier is required (or 'q' to cancel).")
            continue
        try:
            return rp.validate_model(answer, runner=canonical)
        except rp.ProfileSchemaError as exc:
            io.line(f"  {exc}")
    raise WizardCancelled("too many invalid model identifiers")


def select_model(
    io: WizardIO, catalog: oc_models.ModelCatalog, runner: str = RUNNER
) -> str:
    """Choose a model: numeric pick from a filtered/paged catalog, or exact manual entry.

    The commands are deliberately few and always visible: a NUMBER picks, `/<text>` filters,
    `m` types an exact id, `n`/`p` page, `q` cancels. Every path returns a schema-valid model, so
    the caller never has to re-validate.
    """

    canonical = rp.canonical_runner(runner)
    if not catalog.available:
        return ask_model_manual(io, runner=canonical)

    models: Tuple[str, ...] = tuple(catalog.models)
    needle = ""
    page = 0

    for _attempt in range(MAX_ATTEMPTS * 4):
        shown = filter_models(models, needle)
        if not shown:
            io.line(f"  No model matches {needle!r}.")
            needle, page = "", 0
            continue
        pages = max(1, (len(shown) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = max(0, min(page, pages - 1))
        start = page * PAGE_SIZE
        window = shown[start : start + PAGE_SIZE]

        io.line("")
        header = f"Models ({len(shown)}"
        if needle:
            header += f" matching {needle!r}"
        header += f"), page {page + 1}/{pages}:"
        io.line(header)
        for offset, model in enumerate(window, start=start + 1):
            io.line(f"  [{offset}] {model}")
        io.line(
            "Enter a number to pick, '/<text>' to filter, 'm' to type an exact id, "
            + ("'n' next page, 'p' previous page, " if pages > 1 else "")
            + "'q' to cancel."
        )

        answer = _read(io, "Model: ")
        lowered = answer.lower()
        if not answer:
            io.line("  Pick a number, or 'm' to type an exact id.")
            continue
        if answer.startswith("/"):
            needle, page = answer[1:].strip(), 0
            continue
        if lowered == "m":
            return ask_model_manual(io, runner=canonical)
        if lowered == "n":
            if page + 1 < pages:
                page += 1
            else:
                io.line("  Already on the last page.")
            continue
        if lowered == "p":
            if page > 0:
                page -= 1
            else:
                io.line("  Already on the first page.")
            continue
        if answer.isdigit():
            index = int(answer)
            if 1 <= index <= len(shown):
                # Validate even a DISCOVERED id against the schema's grammar for this runner.
                return rp.validate_model(shown[index - 1], runner=canonical)
            io.line(f"  {index} is out of range (1-{len(shown)}).")
            continue
        io.line("  Unrecognized input. Enter a number, '/<text>', 'm', or 'q'.")
    raise WizardCancelled("too many invalid model selections")


# ==================================================================================================
# Variant, effort, and agent selection (E-02)
# ==================================================================================================


def select_variant(io: WizardIO, model: str, runner: str = RUNNER) -> Optional[str]:
    """Choose a variant, or ``None`` for the provider's own default (stored as NO variant).

    The menu says PROVIDER-SPECIFIC because it is: OpenCode's `--variant` help calls it
    "provider-specific reasoning effort", so a listed word may be rejected by a given provider and
    an unlisted one may work. Option [1] stores nothing rather than guessing a word, which is the
    only honest representation of "whatever this model does by default".
    """

    io.line("")
    io.line(
        f"Variant for {model} (provider-specific; a provider may accept none of these):"
    )
    io.line("  [1] Provider default (store no variant)")
    for index, word in enumerate(COMMON_VARIANTS, start=2):
        io.line(f"  [{index}] {word}")
    io.line(f"  [{len(COMMON_VARIANTS) + 2}] Enter an exact custom variant")

    custom_choice = str(len(COMMON_VARIANTS) + 2)
    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, "Variant [1]: ")
        if not answer or answer == "1":
            return None
        if answer == custom_choice:
            for _inner in range(MAX_ATTEMPTS):
                custom = _read(io, "Exact variant value: ")
                if not custom:
                    io.line("  Enter a value, or 'q' to cancel.")
                    continue
                try:
                    return validate_optional_field(
                        "variant", custom, model, runner=runner
                    )
                except rp.ProfileSchemaError as exc:
                    io.line(f"  {exc}")
            raise WizardCancelled("too many invalid variant values")
        if answer.isdigit():
            index = int(answer)
            if 2 <= index <= len(COMMON_VARIANTS) + 1:
                return COMMON_VARIANTS[index - 2]
        io.line(f"  Pick 1-{custom_choice}, or 'q' to cancel.")
    raise WizardCancelled("too many invalid variant selections")


def select_effort(
    io: WizardIO,
    model: str,
    *,
    runner: str = "codex",
    supported_efforts: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Choose a reasoning effort, or ``None`` for the host/model default (stored as NO effort)."""

    valid_supported: List[str] = []
    seen: Dict[str, None] = {}
    for item in supported_efforts or ():
        if isinstance(item, str) and rp.FIELD_RE.match(item) and item not in seen:
            seen[item] = None
            valid_supported.append(item)
    choices: Tuple[str, ...] = (
        tuple(valid_supported) if valid_supported else COMMON_CODEX_EFFORTS
    )

    io.line("")
    io.line(f"Reasoning effort for {model}:")
    io.line("  [1] Host/model default (store no effort)")
    for index, word in enumerate(choices, start=2):
        io.line(f"  [{index}] {word}")
    custom_choice = str(len(choices) + 2)
    io.line(f"  [{custom_choice}] Enter an exact custom effort")

    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, "Reasoning effort [1]: ")
        if not answer or answer == "1":
            return None
        if answer == custom_choice:
            for _inner in range(MAX_ATTEMPTS):
                custom = _read(io, "Exact effort value: ")
                if not custom:
                    io.line("  Enter a value, or 'q' to cancel.")
                    continue
                try:
                    return validate_optional_field(
                        "effort", custom, model, runner=runner
                    )
                except rp.ProfileSchemaError as exc:
                    io.line(f"  {exc}")
            raise WizardCancelled("too many invalid effort values")
        if answer.isdigit():
            index = int(answer)
            if 2 <= index <= len(choices) + 1:
                return validate_optional_field(
                    "effort", choices[index - 2], model, runner=runner
                )
        io.line(f"  Pick 1-{custom_choice}, or 'q' to cancel.")
    raise WizardCancelled("too many invalid effort selections")


def ask_agent(io: WizardIO, model: str, runner: str = RUNNER) -> Optional[str]:
    """Optionally bind an agent. Empty input means "no agent", which is the default."""

    runner_label = _RUNNER_LABELS.get(rp.canonical_runner(runner), runner)
    for _attempt in range(MAX_ATTEMPTS):
        answer = _read(io, f"{runner_label} agent (optional; press Enter for none): ")
        if not answer:
            return None
        try:
            return validate_optional_field("agent", answer, model, runner=runner)
        except rp.ProfileSchemaError as exc:
            io.line(f"  {exc}")
    raise WizardCancelled("too many invalid agent values")


# ==================================================================================================
# Preview (E-02): the EXACT profile and the EXACT argv fields
# ==================================================================================================


def opencode_argv_fields(profile: rp.LaunchProfile) -> List[str]:
    """The `opencode run` flags this profile expands to, in the order the runner appends them.

    Mirrors `oc_runipd.run_opencode` (`agent_workflows/oc_runipd.py:5068-5073`: `--model`, then
    `--variant`, then `--agent`, each only when set), so the preview is the real expansion rather
    than a plausible-looking one. An absent field prints nothing, which is exactly what the runner
    does: "pass no argument and let the host use its own default".
    """

    fields: List[str] = ["--model", profile.model]
    if profile.variant:
        fields += ["--variant", profile.variant]
    if profile.agent:
        fields += ["--agent", profile.agent]
    return fields


def kiro_argv_fields(profile: rp.LaunchProfile) -> List[str]:
    """The Kiro CLI V3 flags this profile expands to (`--model`, `--effort`, `--agent`)."""

    fields: List[str] = ["--model", profile.model]
    if profile.effort:
        fields += ["--effort", profile.effort]
    if profile.agent:
        fields += ["--agent", profile.agent]
    return fields


def codex_argv_fields(profile: rp.LaunchProfile) -> List[str]:
    """The Codex CLI launch flags this profile expands to (`-m`, optional `-c model_reasoning_effort=...`).

    Mirrors `host_capability_registry.build_codex_exec_argv`: `-m <model>` followed by
    `-c model_reasoning_effort=<toml-quoted-effort>` when `profile.effort` is set.
    """

    fields: List[str] = ["-m", profile.model]
    if profile.effort:
        fields += ["-c", f"model_reasoning_effort={json.dumps(profile.effort)}"]
    return fields


def preview_lines(name: str, profile: rp.LaunchProfile) -> List[str]:
    """The exact preview block: stored fields, then the equivalent launch configuration.

    DELIBERATELY PLAIN TEXT. Two `aw oc profile` code paths in `cli.py` reuse this for their own
    non-interactive previews, and the block is asserted by substring in the tests, so styling
    belongs at the DISPLAY seam (`emit_preview`) rather than baked into the strings.
    """

    lines = [
        "",
        f"Profile {name!r} will be stored as:",
        f"  runner:  {profile.runner}",
        f"  model:   {profile.model}",
    ]
    if profile.runner == "kiro":
        lines.append(
            f"  effort:  {profile.effort if profile.effort else '(host default)'}"
        )
        lines.append(
            f"  agent:   {profile.agent if profile.agent else '(lane-local policy)'}"
        )
    elif profile.runner == "codex":
        lines.append(
            f"  effort:  {profile.effort if profile.effort else '(host default)'}"
        )
    else:
        lines.append(
            f"  variant: {profile.variant if profile.variant else '(provider default)'}"
        )
        lines.append(f"  agent:   {profile.agent if profile.agent else '(none)'}")
    if profile.validate is not None:
        lines.append(f"  validate: {profile.validate}")
    if profile.runner == "agy":
        lines += [
            "",
            "Antigravity effect (applies only as defaults.profiles.agy; only validate changes a run):",
            "  The driver launches runners.agy.DEFAULT_MODEL; execution_profile is ignored on this host.",
        ]
    elif profile.runner == "kiro":
        lines += [
            "",
            "Equivalent Kiro CLI V3 launch fields (requires current V3 qualification):",
            f"  kiro-cli chat --v3 {' '.join(kiro_argv_fields(profile))}",
        ]
    elif profile.runner == "codex":
        lines += [
            "",
            "Equivalent Codex launch:",
            f"  codex exec {' '.join(codex_argv_fields(profile))}",
        ]
    else:
        lines += [
            "",
            "Equivalent OpenCode launch:",
            f"  opencode run {' '.join(opencode_argv_fields(profile))}",
        ]
    return lines


#: Field labels inside the preview block, emphasized so the VALUES stand out from the scaffolding.
_PREVIEW_FIELDS = ("runner:", "model:", "variant:", "effort:", "agent:", "validate:")


def emit_preview(io: WizardIO, name: str, profile: rp.LaunchProfile) -> None:
    """Print the preview, bolding the two headings and dimming nothing (maintainer request).

    Styling is applied HERE and only when the stream is a capable TTY, so `preview_lines` stays a
    pure text function for its other callers. Every character of the plain block still appears; the
    emphasis is additive, which keeps the preview EXACT as principle 4 of this module requires.
    """

    t = _term.Term()
    for line in preview_lines(name, profile):
        stripped = line.strip()
        if (
            stripped.endswith("will be stored as:")
            or stripped == "Equivalent OpenCode launch:"
            or stripped == "Equivalent Codex launch:"
            or stripped.startswith("Equivalent Kiro CLI V3 launch")
            or stripped.startswith("Antigravity effect")
        ):
            io.line(t.colorize(line, "bold"))
        elif any(stripped.startswith(f) for f in _PREVIEW_FIELDS):
            label, _, value = line.partition(":")
            io.line(f"{t.colorize(label, 'bold')}:{value}")
        elif stripped.startswith(("opencode run ", "codex exec ", "kiro-cli chat ")):
            io.line(t.colorize(line, "cyan"))
        else:
            io.line(line)


# ==================================================================================================
# The interview (E-02) + the default questions and the single atomic write (E-04)
# ==================================================================================================


def run_wizard(
    io: WizardIO,
    name: Optional[str] = None,
    *,
    replace: bool = False,
    ask_defaults: bool = True,
    runner: str = RUNNER,
) -> WizardResult:
    """Run one profile interview end to end. Writes AT MOST ONCE, and never without confirmation.

    Sequence: name -> model -> runner-supported options (`variant`/`agent` for OpenCode,
    `effort` for Codex) -> EXACT preview -> save? (default YES) -> default-profile?
    (default YES only when NO default exists yet, else NO) -> default-runner?
    (default NO, and only when it would change something) -> ONE atomic write of everything
    accepted.

    THE DEFAULTS WERE FLIPPED ON 2026-09-12 at the maintainer's request, and what protects the user
    is unchanged: this function still writes AT MOST ONCE, EOF/interrupt/a quit word still cancel
    without writing, and an existing default profile is still never displaced by pressing Enter.

    ``ask_defaults=False`` suppresses both default questions (a caller that has already decided,
    such as a fully specified noninteractive `add`). Every failure and every decline returns
    ``saved=False`` WITHOUT calling ``io.save``, so the stored bytes are untouched.
    """

    messages: List[str] = []

    def note(text: str) -> None:
        messages.append(text)
        io.line(text)

    try:
        cfg = io.load()
    except (rp.ProfileSchemaError, rp.ProfileStoreError) as exc:
        # A malformed store is NOT treated as empty (that would silently launch the host default
        # model); it is reported and nothing is written. `runner_profiles.load` owns that rule.
        note(f"Cannot read your runner profiles: {exc}")
        return WizardResult(saved=False, reason="unreadable-config", messages=messages)

    try:
        canonical = rp.canonical_runner(runner)
        spec = rp.RUNNER_REGISTRY[canonical]
        runner_label = _RUNNER_LABELS.get(canonical, canonical)

        profile_name = (
            rp.validate_profile_name(name)
            if name is not None
            else ask_profile_name(io, cfg, replace=replace)
        )
        if name is not None and profile_name in cfg.profiles and not replace:
            note(
                f"Profile {profile_name!r} already exists "
                f"({cfg.profiles[profile_name].model}); pass --replace to overwrite it. "
                "Nothing was changed."
            )
            return WizardResult(
                saved=False, reason="exists", config=cfg, messages=messages
            )

        discover_fn = (
            discover_codex_models
            if canonical == "codex" and io.discover is oc_models.discover_models
            else io.discover
        )
        catalog = discover_fn()
        _report_catalog(io, catalog, runner=canonical)
        model = select_model(io, catalog, runner=canonical)

        variant: Optional[str] = None
        agent: Optional[str] = None
        effort: Optional[str] = None
        if spec.supports_variant:
            variant = select_variant(io, model, runner=canonical)
        if spec.supports_effort:
            reasoning_map = getattr(catalog, "reasoning_levels", None)
            supported_efforts = (
                reasoning_map.get(model) if isinstance(reasoning_map, Mapping) else None
            )
            effort = select_effort(
                io, model, runner=canonical, supported_efforts=supported_efforts
            )
        if spec.supports_agent:
            agent = ask_agent(io, model, runner=canonical)

        profile = rp.LaunchProfile(
            runner=canonical,
            model=model,
            variant=variant,
            agent=agent,
            effort=effort,
        )
        emit_preview(io, profile_name, profile)

        io.line("")
        # DEFAULT YES (maintainer request 2026-09-12): by this point the user has chosen a model
        # and options, and just been shown a preview, so saving is the obvious intent.
        # Declining stays one keystroke away and still writes nothing.
        if not ask_yes_no(io, f"Save profile {profile_name!r}?", default=True):
            note("Not saved; nothing was changed.")
            return WizardResult(
                saved=False, reason="declined", config=cfg, messages=messages
            )

        # ---- E-04: two SEPARATE default questions, with DIFFERENT polarities (2026-09-12) ----
        make_default_profile = False
        make_default_runner = False
        if ask_defaults:
            current_default = cfg.default_profile_for(canonical)
            if current_default == profile_name:
                # Already the default: asking would imply it might be turned off, which this
                # question cannot do. Say so instead of asking a question with one real answer.
                io.line(
                    f"{profile_name!r} is already your default {runner_label} profile."
                )
                make_default_profile = False
            else:
                # THE DEFAULT POINTS YES ONLY WHEN NO DEFAULT EXISTS YET (maintainer request
                # 2026-09-12, explicitly conditioned). With no default set, accepting is
                # near-certainly what the user wants and the change displaces nothing. But when a
                # default ALREADY exists, Enter must not silently REPLACE it: that would demote a
                # profile the user deliberately chose earlier, possibly onto a costlier model, and
                # is exactly the class of surprise `add_profile`'s no-clobber rule exists to
                # prevent. So the existing-default branch keeps default=False and additionally
                # SHOWS what would be replaced.
                if current_default:
                    io.line(
                        f"Your current default {runner_label} profile is {current_default!r} "
                        f"({cfg.profiles[current_default].model})."
                    )
                make_default_profile = ask_yes_no(
                    io,
                    f"Make {profile_name!r} the default {runner_label} profile?",
                    default=not current_default,
                )
            if cfg.default_runner != canonical:
                # ONLY asked when it would change something. `default_runner` matters for
                # host-neutral dispatch (`95fox-tew89`), so an unrelated user should not be quizzed.
                make_default_runner = ask_yes_no(
                    io, f"Make {runner_label} the default IPD runner?", default=False
                )

        # ---- ONE atomic write of everything accepted ------------------------------------------
        new_cfg = rp.add_profile(cfg, profile_name, profile, replace=replace)
        if make_default_profile:
            new_cfg = rp.set_default_profile(new_cfg, profile_name)
        if make_default_runner:
            new_cfg = rp.set_default_runner(new_cfg, canonical)

        if io.save is None:
            note("No writer was provided; nothing was written.")
            return WizardResult(
                saved=False, reason="no-writer", config=cfg, messages=messages
            )
        try:
            io.save(new_cfg)
        except (rp.RunnerProfileError, OSError) as exc:
            # `runner_profiles.save` validates the WHOLE document first and replaces atomically,
            # so a failure here leaves the previous bytes byte-identical.
            note(f"Could not save: {exc}. Nothing was changed.")
            return WizardResult(
                saved=False, reason="write-failed", config=cfg, messages=messages
            )

        note(
            f"Saved profile {profile_name!r}. Use it with: aw {canonical} run as {profile_name}"
        )
        if make_default_profile:
            note(f"{profile_name!r} is now your default {runner_label} profile.")
        if make_default_runner:
            note(f"{runner_label} is now your default IPD runner.")
        return WizardResult(
            saved=True,
            name=profile_name,
            profile=profile,
            config=new_cfg,
            made_default_profile=make_default_profile,
            made_default_runner=make_default_runner,
            messages=messages,
        )
    except WizardCancelled as exc:
        note(f"Cancelled ({exc}); nothing was changed.")
        return WizardResult(
            saved=False,
            cancelled=True,
            reason="cancelled",
            config=cfg,
            messages=messages,
        )
    except rp.RunnerProfileError as exc:
        note(f"{exc}. Nothing was changed.")
        return WizardResult(
            saved=False, reason="invalid", config=cfg, messages=messages
        )


def run_session(
    io: WizardIO,
    *,
    replace: bool = False,
    max_profiles: int = 10,
    runner: str = RUNNER,
) -> List[WizardResult]:
    """Run the interview repeatedly, asking "Configure another profile?" between rounds.

    THE LOOP LIVES HERE AND NOWHERE ELSE (E-04). An automatic loop inside a noninteractive
    command would be a surprise at best and an unattended write loop at worst, so only an explicit
    interactive session caller (`aw oc profile add` on a TTY, or `aw setup` via Order 05) opts in.
    ``max_profiles`` bounds the session so a pipe cannot spin.
    """

    results: List[WizardResult] = []
    for _round in range(max(1, max_profiles)):
        result = run_wizard(io, replace=replace, runner=runner)
        results.append(result)
        if result.cancelled:
            break
        try:
            # DEFAULT YES (maintainer request 2026-09-12). Answering no ends the session and
            # keeps everything already saved, so the friendlier default costs nothing.
            if not ask_yes_no(io, "Configure another profile?", default=True):
                break
        except WizardCancelled:
            break
    return results


# ==================================================================================================
# Rendering helpers shared with the CLI verbs (E-03)
# ==================================================================================================


def profile_dict(name: str, profile: rp.LaunchProfile) -> Mapping[str, Any]:
    """One profile as a JSON-ready mapping, including its exact host argv fields.

    Used by `aw <host> profile list/show` for `--json`/`--agent` output. It carries only the
    schema's own fields, so there is no channel through which a credential could appear: the
    schema has no field for one (`runner_profiles.FORBIDDEN_PROFILE_KEYS`).
    """

    out: dict[str, Any] = {
        "name": name,
        "runner": profile.runner,
        "model": profile.model,
        "variant": profile.variant,
        "agent": profile.agent,
        "validate": profile.validate,
        "opencode_args": opencode_argv_fields(profile)
        if profile.runner == "oc"
        else None,
    }
    if profile.runner in ("kiro", "codex") or profile.effort is not None:
        out["effort"] = profile.effort
    if profile.runner == "kiro":
        out["kiro_args"] = kiro_argv_fields(profile)
    if profile.runner == "codex":
        out["codex_args"] = codex_argv_fields(profile)
    return out
