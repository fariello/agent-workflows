#!/usr/bin/env python3
"""Unified leak-sanitizer engine: detect (``--check``) and optionally rewrite (``--fix``)
identifying info that must not live in a public artifact.

This is the single deterministic source of truth (P8) behind every leak surface:
- the ``aw check-local-leaks`` CLI subcommand (and the broader ``aw sanitize`` alias),
- the pre-commit hook,
- the ``tests/test_local_leaks.py`` / ``tests/test_leak_sanitizer.py`` regression guards,
- the interactive ``/aw-assess local-leaks`` lens.

It supersedes and absorbs the D92/D93 ``local_leaks`` detection engine (which now
re-exports from here) and folds in the peer ideas contributed by pubrun's
``sanitize_paths.py``: an opt-in ``--fix`` rewrite, hostname derivation, an
off-by-default IP ruleset, a staged-blob scan mode for the hook, and a layered config.
Credit: pubrun for ``--fix`` / hostname / off-by-default-IP / layered-config.

Severity split (D93, preserved):
- ``fail`` patterns fail the non-interactive gate (pre-commit + CI): STRUCTURAL patterns
  (home paths, the maintainer's local-checkout dir style, session ids, private repo
  names) plus curated repo-committed and user-level entries.
- ``warn`` patterns are ADVISORY only (auto-derived from the environment: hostname,
  ``$USER``/``$USERNAME``, git identity, sibling-dir names): surfaced for a human to
  confirm, never fail CI. Hostname stays warn-only unless a config ``[rules]`` entry
  raises it to fail (OQ4).

Scan modes: working tree (default, tracked files via ``git ls-files``), git history
(``git log -p -U0`` added lines, bounded), a built wheel (zip entries), and STAGED blob
content (``git show :<path>``) for the pre-commit hook.

Sensitive literals are ASSEMBLED FROM FRAGMENTS so this source never contains a plain
copy of a leak token (keeps the module off its own leak list and immune to a
history-rewrite replace-map). Stdlib only (zero runtime deps).

Exit code (CLI): 0 = clean, 1 = fail-severity leak(s), 2 = usage/environment error.
"""

from __future__ import annotations

import functools
import os
import re
import shlex
import socket
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from agent_workflows import agent_schema
from agent_workflows.artifact_core import replacement_mode
from agent_workflows.home_path_patterns import HOME_PATH_RULES

# --- Fragment-assembled sensitive literals ---------------------------------------------------
# Never write these tokens as plain substrings; assemble them so this file is self-clean.
_H = "gfa" + "riello"  # the maintainer's username fragment
_ACCT = (
    "test_" + "user_1"
)  # a second local account used in the cross-user security test
_R1 = "her" + "mes-agent"
_R2 = "uri" + "-ai-info"
_R3 = "rho" + "dy-pact"
_VC = "~/" + "VC"
_EMAIL = _H + "@fariel.com"  # the PUBLIC author email (allowed)
_REMOTE = (
    "git@github.com:fa" + "riello/agent-workflows.git"
)  # PUBLIC repo origin (allowed)

# --- Structural + curated patterns (severity: fail) ------------------------------------------
# These fail the non-interactive gate. Conservative and specific to avoid false positives.
_FAIL_PATTERNS: dict[str, re.Pattern[str]] = {
    # Any user's real POSIX home dir, derived from home_path_patterns. Generic doc placeholders (u, alice, user, USER, <...>) allowed.
    "home-path": re.compile(HOME_PATH_RULES["home-path"][0]),
    # macOS home dirs, derived from home_path_patterns.
    "users-path": re.compile(HOME_PATH_RULES["users-path"][0]),
    # Windows home dirs (C:\Users\<name>), both slash forms, derived from home_path_patterns.
    "windows-home": re.compile(HOME_PATH_RULES["windows-home"][0]),
    # The maintainer's local-checkout dir style.
    "vc-home": re.compile(re.escape(_VC) + r"(?:/|\b)"),
    # Private / sibling repo names that must never appear in tracked files.
    "private-repo": re.compile(
        r"\b(?:" + "|".join(map(re.escape, (_R1, _R2, _R3))) + r")\b"
    ),
    # A second local account used in the security test.
    "other-account": re.compile(r"\b" + re.escape(_ACCT) + r"\b"),
    # Real captured session ids (opencode `ses_` + a long token). `ses_<redacted>` is allowed.
    "session-id": re.compile(r"\bses_(?!<redacted>)[0-9A-Za-z]{8,}"),
    # A bare maintainer handle that is NOT the public author email/remote.
    "handle": re.compile(re.escape(_H) + r"(?!@fariel\.com)"),
}

# --- Fix rewrites (severity: fail patterns that CAN be auto-rewritten by --fix) --------------
# Map a matched leak class to a safe, portable replacement. All three home classes (POSIX, macOS,
# and Windows) are auto-rewritten drive-preservingly by delegating to agent_schema.redact_home_paths
# as the single definition of the rewrite. Identity, private-repo, and session tokens are NOT
# auto-rewritten because there is no safe generic replacement (a human must decide); ``--fix``
# reports those as "needs manual edit" rather than guessing.

# --- IP rulesets (severity: fail, but CONFIG-GATED OFF by default, OQ4/E4) --------------------
# IPv4 and a conservative IPv6. Off unless config enables [ip] enabled = true. Loopback and the
# documentation/private placeholder ranges are never flagged (too noisy, rarely identifying).
_IP_PATTERNS: dict[str, re.Pattern[str]] = {
    "ipv4": re.compile(
        r"\b(?!0\.0\.0\.0\b)(?!127\.)(?!10\.)(?!192\.168\.)"
        r"(?:(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])\.){3}"
        r"(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])\b"
    ),
    "ipv6": re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){2,7}[0-9A-Fa-f]{1,4}\b"),
}

# Line-level allowlist: if a matched LINE contains any of these public identifiers, ignore it.
_ALLOWED_LINE_SUBSTRINGS: tuple[str, ...] = (
    _EMAIL,  # public author email
    _REMOTE,  # public repo origin
    "/home/u/src",  # documented portable example in config.py docstring
    "/home/alice/data",  # test fixture
)

# Paths (repo-relative) exempt from scanning: files that assemble leak fragments at runtime.
_ALLOWED_PATHS: frozenset[str] = frozenset(
    {
        "tests/test_packaging.py",
        "tests/test_local_leaks.py",
        "tests/test_leak_sanitizer.py",
        "agent_workflows/local_leaks.py",
        "agent_workflows/leak_sanitizer.py",
    }
)

# The load-bearing PUBLIC package/repo name is never a leak on its own.
_PACKAGE_NAME = "agent-workflows"

# Generic machine/CI identifiers and generic test-fixture identities that must never be treated as
# personal derived warn tokens.
_GENERIC_DERIVED_TOKENS: frozenset[str] = frozenset(
    {
        _PACKAGE_NAME.lower(),
        "runner",
        "runneradmin",
        "root",
        "ubuntu",
        "circleci",
        "builder",
        "user",
        "test",
        "tester",
        "test user",
        "test runner",
        "test agent",
        "test committer",
        "test author",
        "test@example.com",
        "test@example.invalid",
        "tester@example.com",
        "tester@example.invalid",
        "test@test.com",
        "test@test.local",
        "tests@example.com",
        "test-agent@example.com",
        "committer@example.com",
        "runner@example.com",
        "runner@example.invalid",
    }
)


@dataclass
class Finding:
    location: str  # "path:line" or "commit:path:line" or "wheel:entry"
    rule: str
    severity: str  # "fail" | "warn"
    snippet: str


@dataclass
class Ruleset:
    """The compiled patterns used for a scan, split by severity."""

    fail: dict[str, re.Pattern[str]] = field(default_factory=dict)
    warn: dict[str, re.Pattern[str]] = field(default_factory=dict)
    allow_line_substrings: tuple[str, ...] = ()


# --- Config: repo-committed allowlist + user-level hints -------------------------------------
# ONE canonical config (plan-review PR-003 / OQ2/OQ3): the repo allowlist (public-OK-here,
# travels + CI-deterministic) lives at .agents/local-leaks-allowlist.toml; the user hints
# (personal, never committed) live at <config_dir>/local-leaks-hints.json. Neither is required;
# both are additive. The tracked file's schema is extended (this IPD) to also carry
# [rules] enabled = [...] / [ip] enabled = true / blacklist entries, read by the same minimal
# TOML reader below.
REPO_ALLOWLIST_REL = ".aw/config/local-leaks-allowlist.toml"
# Pre-.aw location, retained ONLY as a read/rewrite fallback so an un-migrated repo (whose
# allowlist still sits at .agents/local-leaks-allowlist.toml) keeps working until the layout
# migration relocates it to .aw/config/. Never the create-default.
LEGACY_REPO_ALLOWLIST_REL = ".agents/local-leaks-allowlist.toml"
USER_HINTS_FILENAME = "local-leaks-hints.json"


def resolve_allowlist_path(repo_root: Path) -> Path:
    """Return the repo allowlist path for ``repo_root`` with clean-delta and legacy compatibility.

    Resolves the project config directory via ``project_context.project_config_dir(repo_root)``
    (falling back to ``repo_root / ".aw" / "config"`` on exception). When ``cfg_dir`` resolves
    outside ``repo_root`` (as in ``clean-delta`` mode), returns
    ``cfg_dir / "local-leaks-allowlist.toml"`` directly without checking
    ``<repo>/.agents/local-leaks-allowlist.toml`` so ``aw sanitize --configure`` never writes
    inside a ``clean-delta`` target repository. When ``cfg_dir`` resolves inside ``repo_root``,
    preserves the existing precedence: ``new_path`` if present, else
    ``repo_root / LEGACY_REPO_ALLOWLIST_REL`` if present, else ``new_path``.
    """
    from . import project_context as _project_context

    try:
        cfg_dir = _project_context.project_config_dir(repo_root)
    except Exception:
        cfg_dir = repo_root / ".aw" / "config"
    new_path = cfg_dir / "local-leaks-allowlist.toml"
    try:
        in_repo = _project_context._is_safe_subpath(
            _project_context._canonical_path(cfg_dir),
            _project_context._canonical_path(repo_root),
        )
    except Exception:
        in_repo = True
    if not in_repo:
        return new_path
    if new_path.exists():
        return new_path
    legacy_path = repo_root / LEGACY_REPO_ALLOWLIST_REL
    if legacy_path.exists():
        return legacy_path
    return new_path


def _parse_simple_toml_lists(text: str) -> dict[str, list[str]]:
    """Minimal TOML reader for flat ``key = ["a", "b"]`` arrays (3.9-safe, no tomllib).

    Only the shapes this allowlist needs are supported: string arrays, one per key, values
    may span lines. Comments (``#``) and other keys are ignored. This avoids a dependency on
    tomllib (3.11+) while the support floor is 3.9. Section headers ([rules], [ip]) are ignored
    for key extraction; a bare ``ip_enabled = true`` / ``key = true`` boolean is also read.

    String values may contain ``]`` (e.g. a regex character class ``[a-z]`` in
    ``fail_patterns``): the array terminator ``]`` is only recognized OUTSIDE a quoted string.
    A value delimited by one quote char may contain the other quote char. There is no escape
    syntax; the config writer selects a delimiter that avoids embedding its own quote and
    rejects a value containing both quote chars (DECISIONS D98 / OQ4).
    """
    result: dict[str, list[str]] = {}
    # Find each ``key = [`` opener, then scan the array body respecting quotes so a ``]`` or a
    # delimiter char inside a quoted string is not mistaken for structure.
    for opener in re.finditer(r"(?m)^\s*([A-Za-z0-9_-]+)\s*=\s*\[", text):
        key = opener.group(1)
        values: list[str] = []
        i = opener.end()  # first char after the '['
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "#":
                nl = text.find("\n", i)
                if nl == -1:
                    break
                i = nl + 1
                continue
            elif ch in "\"'":
                quote = ch
                j = i + 1
                while j < n and text[j] != quote:
                    j += 1
                # Unterminated quote: stop this array (malformed); keep what we have.
                if j >= n:
                    i = j
                    break
                values.append(text[i + 1 : j])
                i = j + 1
            elif ch == "]":
                break  # end of the array (we are outside any quoted string here)
            else:
                i += 1
        result[key] = values
    return result


def _parse_simple_toml_pairs(
    text: str, *, section: str | None = None
) -> dict[str, str]:
    """Read flat ``key = "value"`` or ``key = 'value'`` pairs (3.9-safe, no tomllib).

    When ``section`` is provided (e.g. ``section="normalizations"``), only entries
    within ``[section]`` (up to the next section header or EOF) are read. This handles
    section-blindness by scoping key extraction to the requested table.
    """
    if section is not None:
        lines = text.splitlines()
        in_section = False
        target_lines = []
        sec_header = f"[{section}]"
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_section = stripped == sec_header
                continue
            if in_section:
                target_lines.append(line)
        text = "\n".join(target_lines)

    result: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if (
            not line
            or line.startswith("#")
            or (line.startswith("[") and line.endswith("]"))
        ):
            continue
        m = re.match(
            r"""^(?:([A-Za-z0-9_.-]+)|"([^"]+)"|'([^']+)')\s*=\s*(?:"([^"]*)"|'([^']*)')\s*(?:#.*)?$""",
            line,
        )
        if m:
            key = m.group(1) or m.group(2) or m.group(3)
            val = m.group(4) if m.group(4) is not None else m.group(5)
            result[key] = val
    return result


_parse_simple_toml_strings = _parse_simple_toml_pairs


def _parse_simple_toml_bools(text: str) -> dict[str, bool]:
    """Read flat ``key = true|false`` booleans (for [ip] enabled and [rules] toggles)."""
    result: dict[str, bool] = {}
    for m in re.finditer(r"(?m)^\s*([A-Za-z0-9_-]+)\s*=\s*(true|false)\b", text):
        result[m.group(1)] = m.group(2) == "true"
    return result


def load_repo_allowlist(repo_root: Path) -> dict[str, list[str]]:
    """Read the repo-committed allowlist TOML; return {} if absent/unreadable."""
    p = resolve_allowlist_path(repo_root)
    try:
        return _parse_simple_toml_lists(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return {}


def load_repo_config_bools(repo_root: Path) -> dict[str, bool]:
    """Read boolean toggles ([ip] enabled, [rules] hostname=fail-ish, mute_local_leaks) from the allowlist file."""
    p = resolve_allowlist_path(repo_root)
    try:
        return _parse_simple_toml_bools(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return {}


def is_local_leaks_muted(repo_root: Path) -> bool:
    """Return True when the repo explicitly opted into muting local-identity leak checks."""
    return bool(load_repo_config_bools(repo_root).get("mute_local_leaks", False))


def _config_dir() -> Path:
    try:
        from . import config as _config

        return _config.config_dir()
    except Exception:
        raw_override = os.environ.get("AW_CONFIG_DIR")
        if raw_override and raw_override.strip():
            candidate = Path(raw_override.strip()).expanduser()
            if candidate.is_absolute() and candidate != Path.home():
                return candidate
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        return Path(base).expanduser() / "agent-workflows"


def load_user_hints() -> dict[str, list[str]]:
    """Read the never-committed user hints JSON from the config dir; {} if absent."""
    import json

    p = _config_dir() / USER_HINTS_FILENAME
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, list[str]] = {}
    for k, v in data.items():
        if isinstance(v, list):
            out[k] = [str(x) for x in v]
    return out


# --- Config writers (used by the interactive wizard; schema-cohesive with the loaders) -------
class ConfigValueError(ValueError):
    """A config value cannot be represented by the minimal TOML parser and was rejected."""


def _toml_quote(value: str) -> str:
    """Return ``value`` as a TOML-parser-round-trippable quoted string, or raise.

    The minimal reader (``_parse_simple_toml_lists``) has no escape syntax, so a value is
    delimited by the quote char it does NOT contain (dual-quote selection, DECISIONS D98).
    A value containing BOTH a single and a double quote cannot round-trip and is rejected
    with a named error rather than written and silently mis-read. ``]`` and other regex
    metacharacters are fine (the reader now respects quoting).
    """
    has_dq = '"' in value
    has_sq = "'" in value
    if has_dq and has_sq:
        raise ConfigValueError(
            "value contains both single and double quotes, which the leak-sanitizer config "
            f"format cannot store: {value!r}"
        )
    if has_dq:
        return "'" + value + "'"
    return '"' + value + '"'


def _atomic_write(path: Path, payload: str, *, private: bool = False) -> Path:
    """Write ``payload`` to ``path`` atomically (temp in same dir + os.replace), mkdir parents.

    Mirrors ``config.save`` so a crash mid-write cannot corrupt an existing config file.
    When ``private=True``, retains owner-only 0600 permissions. Otherwise applies ``replacement_mode``.
    """
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".leaks-cfg.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        if not private:
            os.chmod(tmp_name, replacement_mode(path))
        os.replace(tmp_name, str(path))
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return path


def _render_toml_array(key: str, values: list[str]) -> str:
    """Render ``key = ["a", "b"]`` (or ``key = []``) round-trippable by the minimal reader."""
    if not values:
        return f"{key} = []\n"
    quoted = ", ".join(_toml_quote(v) for v in values)
    return f"{key} = [{quoted}]\n"


def write_repo_allowlist(
    repo_root: Path,
    *,
    allow_line_substrings: list[str],
    fail_patterns: list[str],
    ip_enabled: bool,
    hostname_fail: bool,
    mute_local_leaks: Optional[bool] = None,
) -> Path:
    """Write the tracked repo allowlist atomically (``.aw/config/local-leaks-allowlist.toml``,
    or the legacy ``.agents/local-leaks-allowlist.toml`` if that is where it already lives).

    Emits only shapes the minimal reader round-trips (flat string arrays + flat booleans).
    Raises ``ConfigValueError`` (before writing anything) if any list value cannot be stored.
    When ``mute_local_leaks`` is None, preserves any existing ``mute_local_leaks = true``
    setting on disk.
    """
    # Validate every value first so we never write a partially-representable file.
    for v in list(allow_line_substrings) + list(fail_patterns):
        _toml_quote(v)  # raises ConfigValueError on an unrepresentable value
    effective_mute = (
        is_local_leaks_muted(repo_root)
        if mute_local_leaks is None
        else bool(mute_local_leaks)
    )
    header = (
        "# Leak-sanitizer repo allowlist (tracked, travels with the repo, CI-deterministic).\n"
        "# Managed by `aw sanitize --configure`; hand-edits are fine but keep values on one\n"
        "# line and avoid a value containing BOTH ' and \" (the minimal reader has no escape).\n\n"
    )
    body = (
        _render_toml_array("allow_line_substrings", allow_line_substrings)
        + _render_toml_array("fail_patterns", fail_patterns)
        + "\n"
        + f"ip_enabled = {'true' if ip_enabled else 'false'}\n"
        + f"hostname_fail = {'true' if hostname_fail else 'false'}\n"
    )
    if effective_mute:
        body += "mute_local_leaks = true\n"
    return _atomic_write(resolve_allowlist_path(repo_root), header + body)


def write_user_hints(tokens: list[str], patterns: list[str]) -> Path:
    """Write the never-committed user-hints JSON to the config dir atomically (never the repo)."""
    import json

    payload = (
        json.dumps(
            {"tokens": list(tokens), "patterns": list(patterns)},
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    return _atomic_write(_config_dir() / USER_HINTS_FILENAME, payload, private=True)


@functools.lru_cache(maxsize=1)
def _cached_getfqdn() -> str | None:
    try:
        host = socket.gethostname()
        if host and host.lower().endswith(".local"):
            return host
        return socket.getfqdn() or None
    except Exception:
        return None


def derive_warn_tokens(repo_root: Path) -> dict[str, str]:
    """Auto-derive advisory (warn-only) personal tokens from the environment.

    Every source is OPTIONAL and cross-platform: a missing value yields no token (never an
    error). Returns {token: reason}. These NEVER fail the gate (unless raised via config); the
    lens surfaces them.
    """
    tokens: dict[str, str] = {}

    def add(val: str | None, reason: str) -> None:
        if val and len(val) >= 3 and val.lower() not in _GENERIC_DERIVED_TOKENS:
            tokens[val] = reason

    # Home dir basename.
    try:
        add(Path.home().name, "current $HOME basename")
    except Exception:
        pass
    # Username (POSIX $USER, Windows $USERNAME).
    add(os.environ.get("USER"), "$USER")
    add(os.environ.get("USERNAME"), "$USERNAME")
    # Git identity (optional; may be unset in CI).
    for key, why in (("user.name", "git user.name"), ("user.email", "git user.email")):
        try:
            out = subprocess.run(
                ["git", "-C", str(repo_root), "config", "--get", key],
                capture_output=True,
                text=True,
                check=False,
            )
            add(out.stdout.strip() or None, why)
        except Exception:
            pass
    # Hostname (FQDN + node + short label).
    try:
        add(socket.gethostname() or None, "hostname")
    except Exception:
        pass
    try:
        fqdn = _cached_getfqdn()
        add(fqdn, "fqdn")
        if fqdn and "." in fqdn:
            add(fqdn.split(".", 1)[0] or None, "hostname short label")
    except Exception:
        pass
    # Sibling directory names of the repo (the local-checkout layout).
    try:
        import tempfile

        parent = repo_root.resolve().parent
        temp_roots = {
            Path(tempfile.gettempdir()).resolve(),
            Path("/tmp").resolve(),
            Path("/var/tmp").resolve(),
            Path("/private/tmp").resolve(),
        }
        is_temp = parent in temp_roots or any(tr in parent.parents for tr in temp_roots)
        if not is_temp and parent != parent.parent:
            count = 0
            for sib in parent.iterdir():
                if (
                    sib.is_dir()
                    and sib.name != repo_root.name
                    and not sib.name.startswith(".")
                ):
                    add(sib.name, "sibling checkout dir name")
                    count += 1
                    if count >= 100:
                        break
    except Exception:
        pass
    return tokens


# Which auto-derived reasons map to which rule name (so a config toggle can raise one to fail).
_HOSTNAME_REASONS = frozenset({"hostname", "fqdn", "hostname short label"})


def build_ruleset(
    repo_root: Path,
    *,
    include_warn: bool = False,
    derived_tokens: dict[str, str] | None = None,
) -> Ruleset:
    """Assemble the active ruleset: structural fail patterns + curated allowlist + hints,
    and (when include_warn) the advisory auto-derived tokens as warn patterns.

    Config (OQ4): [ip] enabled = true adds the IP patterns as fail; a hostname_fail = true
    toggle promotes the derived hostname tokens from warn to fail. Defaults: home + identity
    fail-rules on; hostname warn-only; IP off.
    """
    bools = load_repo_config_bools(repo_root)
    if bools.get("mute_local_leaks"):
        return Ruleset(fail={}, warn={}, allow_line_substrings=_ALLOWED_LINE_SUBSTRINGS)

    rs = Ruleset(
        fail=dict(_FAIL_PATTERNS), allow_line_substrings=_ALLOWED_LINE_SUBSTRINGS
    )

    repo_cfg = load_repo_allowlist(repo_root)
    extra_allow = tuple(repo_cfg.get("allow_line_substrings", []))
    if extra_allow:
        rs.allow_line_substrings = rs.allow_line_substrings + extra_allow
    for i, pat in enumerate(repo_cfg.get("fail_patterns", [])):
        try:
            rs.fail[f"repo-pattern-{i}"] = re.compile(pat)
        except re.error:
            continue

    # User hints (personal, never committed): additional fail patterns (literal tokens).
    hints = load_user_hints()
    for i, tok in enumerate(hints.get("tokens", [])):
        if tok:
            rs.fail[f"user-hint-{i}"] = re.compile(re.escape(tok))
    for i, pat in enumerate(hints.get("patterns", [])):
        try:
            rs.fail[f"user-pattern-{i}"] = re.compile(pat)
        except re.error:
            continue

    # IP ruleset: OFF by default, opt-in via config `ip_enabled = true` (OQ4/E4). When on it is
    # fail-severity.
    if bools.get("ip_enabled"):
        for name, pat in _IP_PATTERNS.items():
            rs.fail[name] = pat

    hostname_fail = bool(bools.get("hostname_fail"))

    if include_warn or hostname_fail:
        tokens = (
            derived_tokens
            if derived_tokens is not None
            else derive_warn_tokens(repo_root)
        )
        for tok, reason in tokens.items():
            is_host = reason in _HOSTNAME_REASONS
            if is_host and hostname_fail:
                rs.fail[f"hostname:{tok}"] = re.compile(re.escape(tok))
            elif include_warn:
                rs.warn[f"derived:{tok}"] = re.compile(re.escape(tok))

    return rs


_REQUIRED_RULE_SUBSTRINGS: dict[str, tuple[str, ...]] = {
    "home-path": HOME_PATH_RULES["home-path"][1],
    "users-path": HOME_PATH_RULES["users-path"][1],
    "windows-home": HOME_PATH_RULES["windows-home"][1],
    "vc-home": (_VC,),
    "private-repo": (_R1, _R2, _R3),
    "other-account": (_ACCT,),
    "session-id": ("ses_",),
    "handle": (_H,),
}


# --- Text scanning core ----------------------------------------------------------------------
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f]+")


def _format_snippet(line: str, match_col: int, match_len: int) -> str:
    """Return a <= 120 char printable snippet showing the match without terminal control bytes."""
    if len(line) > 120 and match_col >= 100:
        win_start = max(0, match_col - 40)
        win_end = min(len(line), max(win_start + 120, match_col + match_len + 40))
        raw = line[win_start:win_end]
    else:
        raw = line
    if _CONTROL_CHARS_RE.search(raw):
        cleaned = _CONTROL_CHARS_RE.sub(" ", raw).strip()
        return cleaned[:120]
    return raw.strip()[:120]


def scan_text(
    text: str,
    location_prefix: str,
    ruleset: Ruleset,
    *,
    include_warn: bool = False,
) -> list[Finding]:
    """Scan text line-by-line against the ruleset; return findings.

    Binary content is scanned too (E4): a leak inside a binary blob is still flagged rather
    than skipped, so a human can decide.
    """
    if not text:
        return []

    findings: list[Finding] = []
    # Collect rule candidates that could match `text`
    for rule, pat in ruleset.fail.items():
        req = _REQUIRED_RULE_SUBSTRINGS.get(rule)
        if req is not None and not any(s in text for s in req):
            continue
        elif (
            rule.startswith("derived:")
            or rule.startswith("user-hint:")
            or rule.startswith("hostname:")
        ):
            tok = rule.split(":", 1)[1]
            if tok not in text:
                continue

        seen_lines: set[int] = set()
        for m in pat.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            line_end = text.find("\n", m.end())
            line = text[line_start:] if line_end == -1 else text[line_start:line_end]
            if any(sub in line for sub in ruleset.allow_line_substrings):
                continue
            lineno = text.count("\n", 0, m.start()) + 1
            if lineno in seen_lines:
                continue
            seen_lines.add(lineno)
            snippet = _format_snippet(line, m.start() - line_start, m.end() - m.start())
            findings.append(
                Finding(f"{location_prefix}:{lineno}", rule, "fail", snippet)
            )

    if include_warn:
        for rule, pat in ruleset.warn.items():
            req = _REQUIRED_RULE_SUBSTRINGS.get(rule)
            if req is not None and not any(s in text for s in req):
                continue
            elif (
                rule.startswith("derived:")
                or rule.startswith("user-hint:")
                or rule.startswith("hostname:")
            ):
                tok = rule.split(":", 1)[1]
                if tok not in text:
                    continue

            seen_lines = set()
            for m in pat.finditer(text):
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.end())
                line = (
                    text[line_start:] if line_end == -1 else text[line_start:line_end]
                )
                if any(sub in line for sub in ruleset.allow_line_substrings):
                    continue
                lineno = text.count("\n", 0, m.start()) + 1
                if lineno in seen_lines:
                    continue
                seen_lines.add(lineno)
                snippet = _format_snippet(
                    line, m.start() - line_start, m.end() - m.start()
                )
                findings.append(
                    Finding(f"{location_prefix}:{lineno}", rule, "warn", snippet)
                )

    if len(findings) > 1:
        fail_keys = {k: i for i, k in enumerate(ruleset.fail.keys())}
        warn_offset = len(fail_keys)
        warn_keys = {k: i + warn_offset for i, k in enumerate(ruleset.warn.keys())}
        all_keys = {**fail_keys, **warn_keys}

        def _sort_key(f: Finding) -> tuple[int, int]:
            loc = f.location.rsplit(":", 1)[-1]
            ln = int(loc) if loc.isdigit() else 0
            order = all_keys.get(f.rule, 999999)
            return (ln, order)

        findings.sort(key=_sort_key)

    return findings


# --- Scan modes ------------------------------------------------------------------------------
def _tracked_files(repo_root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def _staged_files(repo_root: Path) -> list[str]:
    out = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "diff",
            "--no-renames",
            "--cached",
            "--name-only",
            "--diff-filter=ACM",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def scan_working_tree_counted(
    repo_root: Path, *, include_warn: bool = False
) -> tuple[list[Finding], int]:
    """Scan tracked working tree for maintainer or machine identifying leaks.

    Returns (findings, count). Count is files actually read and scanned; excludes
    _ALLOWED_PATHS and unreadable paths.
    """
    ruleset = build_ruleset(repo_root, include_warn=include_warn)
    findings: list[Finding] = []
    scanned_count = 0
    for rel in _tracked_files(repo_root):
        if rel in _ALLOWED_PATHS:
            continue
        try:
            text = (repo_root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # Binary/unreadable on disk: try the tracked blob so binaries are still scanned (E4).
            try:
                blob = subprocess.run(
                    ["git", "-C", str(repo_root), "show", f"HEAD:{rel}"],
                    capture_output=True,
                    check=False,
                )
                text = blob.stdout.decode("utf-8", "replace")
            except Exception:
                continue
        scanned_count += 1
        findings.extend(scan_text(text, rel, ruleset, include_warn=include_warn))
    return findings, scanned_count


def scan_working_tree(repo_root: Path, *, include_warn: bool = False) -> list[Finding]:
    return scan_working_tree_counted(repo_root, include_warn=include_warn)[0]


def scan_staged_counted(
    repo_root: Path, *, include_warn: bool = False
) -> tuple[list[Finding], int]:
    """Scan STAGED blob content (``git show :<path>``) for the pre-commit hook (pubrun idea).

    Returns (findings, count): count is staged blobs actually scanned (70poz-fay53/80cuy-qiv10).
    """
    ruleset = build_ruleset(repo_root, include_warn=include_warn)
    findings: list[Finding] = []
    scanned_count = 0
    for rel in _staged_files(repo_root):
        if rel in _ALLOWED_PATHS:
            continue
        try:
            blob = subprocess.run(
                ["git", "-C", str(repo_root), "show", f":{rel}"],
                capture_output=True,
                check=False,
            )
            text = blob.stdout.decode("utf-8", "replace")
        except Exception:
            continue
        scanned_count += 1
        findings.extend(scan_text(text, rel, ruleset, include_warn=include_warn))
    return findings, scanned_count


def scan_staged(repo_root: Path, *, include_warn: bool = False) -> list[Finding]:
    """Scan STAGED blob content (``git show :<path>``) for the pre-commit hook (pubrun idea)."""
    return scan_staged_counted(repo_root, include_warn=include_warn)[0]


def scan_history_counted(
    repo_root: Path, *, max_commits: int | None = None, include_warn: bool = False
) -> tuple[list[Finding], int]:
    """Scan added lines across git history via `git log -p -U0`. Bounded by max_commits.

    Returns (findings, count): count is ``commit `` header lines seen (70poz-fay53/80cuy-qiv10).
    """
    ruleset = build_ruleset(repo_root, include_warn=include_warn)
    cmd = ["git", "-C", str(repo_root), "log", "-p", "-U0", "--no-color"]
    if max_commits:
        cmd += [f"-n{max_commits}"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    findings: list[Finding] = []
    commit = ""
    path = ""
    commits_seen = 0
    for line in out.stdout.splitlines():
        if line.startswith("commit "):
            commits_seen += 1
            commit = line.split()[1][:10]
        elif line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            added = line[1:]
            if any(sub in added for sub in ruleset.allow_line_substrings):
                continue
            for rule, pat in ruleset.fail.items():
                if pat.search(added):
                    findings.append(
                        Finding(f"{commit}:{path}", rule, "fail", added.strip()[:120])
                    )
            if include_warn:
                for rule, pat in ruleset.warn.items():
                    if pat.search(added):
                        findings.append(
                            Finding(
                                f"{commit}:{path}", rule, "warn", added.strip()[:120]
                            )
                        )
    return findings, commits_seen


def scan_history(
    repo_root: Path, *, max_commits: int | None = None, include_warn: bool = False
) -> list[Finding]:
    """Scan added lines across git history via `git log -p -U0`. Bounded by max_commits."""
    return scan_history_counted(
        repo_root, max_commits=max_commits, include_warn=include_warn
    )[0]


def scan_wheel_counted(
    wheel_path: Path, repo_root: Path, *, include_warn: bool = False
) -> tuple[list[Finding], int]:
    """Scan the entries of a built wheel/zip for leak tokens.

    Returns (findings, count): count is wheel entries actually read (70poz-fay53/80cuy-qiv10).
    """
    ruleset = build_ruleset(repo_root, include_warn=include_warn)
    findings: list[Finding] = []
    entries_read = 0
    z = zipfile.ZipFile(wheel_path)
    for name in z.namelist():
        try:
            text = z.read(name).decode("utf-8", "replace")
        except Exception:
            continue
        entries_read += 1
        for f in scan_text(
            text, f"{wheel_path.name}!{name}", ruleset, include_warn=include_warn
        ):
            findings.append(f)
    return findings, entries_read


def scan_wheel(
    wheel_path: Path, repo_root: Path, *, include_warn: bool = False
) -> list[Finding]:
    """Scan the entries of a built wheel/zip for leak tokens."""
    return scan_wheel_counted(wheel_path, repo_root, include_warn=include_warn)[0]


# --- Fix (opt-in, interactive by default, NEVER in the hook; E5) -----------------------------
def _rewrite_line(line: str, allow: tuple[str, ...] = ()) -> str:
    """Return the line with home-style absolute paths rewritten to a portable ~ form.

    All three home classes (POSIX /home/<user>, macOS /Users/<user>, and Windows
    <drive>:\\Users\\<user>) are auto-rewritten drive-preservingly by delegating each matched
    span to `agent_schema.redact_home_paths`. Identity, private-repo, and session tokens
    are NOT rewritten (no safe generic replacement) and are reported for manual editing instead.
    Lines matching an allowlisted substring or containing exempt placeholder forms are left
    unchanged.
    """
    if any(sub in line for sub in allow):
        return line

    patterns = (
        _FAIL_PATTERNS["home-path"],
        _FAIL_PATTERNS["users-path"],
        _FAIL_PATTERNS["windows-home"],
    )
    spans: list[tuple[int, int]] = []
    for pat in patterns:
        for m in pat.finditer(line):
            start, end = m.span()
            if end == len(line) or line[end] not in ("/", "\\"):
                match_text = line[start:end]
                trimmed = match_text.rstrip("._-")
                end = start + len(trimmed)
            if start < end:
                spans.append((start, end))

    if not spans:
        return line

    spans.sort(key=lambda s: (s[0], -s[1]))
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if not merged:
            merged.append((start, end))
        else:
            prev_start, prev_end = merged[-1]
            if start <= prev_end:
                merged[-1] = (prev_start, max(prev_end, end))
            else:
                merged.append((start, end))

    for start, end in reversed(merged):
        span_text = line[start:end]
        redacted = agent_schema.redact_home_paths(span_text)
        line = line[:start] + redacted + line[end:]

    return line


def fix_working_tree(
    repo_root: Path,
    *,
    assume_yes: bool = False,
    dry_run: bool = False,
    confirm=None,
) -> tuple[list[str], list[Finding]]:
    """Rewrite auto-fixable leaks in tracked files. Interactive-confirm per file by default.

    Returns (changed_paths, unfixable_findings). ``confirm(path, preview)`` -> bool decides a
    file when not assume_yes; a None confirm with not assume_yes prompts on stdin. Unfixable
    findings (identity/private-repo/session) are returned for the caller to report; they are
    never silently rewritten.
    """
    ruleset = build_ruleset(repo_root)
    changed: list[str] = []
    unfixable: list[Finding] = []
    for rel in _tracked_files(repo_root):
        if rel in _ALLOWED_PATHS:
            continue
        p = repo_root / rel
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        file_findings = scan_text(text, rel, ruleset)
        if not file_findings:
            continue
        new_text_lines = []
        file_changed = False
        for line in text.splitlines(keepends=True):
            stripped = line.rstrip("\n")
            rewritten = _rewrite_line(stripped, allow=ruleset.allow_line_substrings)
            if rewritten != stripped:
                file_changed = True
                new_text_lines.append(rewritten + ("\n" if line.endswith("\n") else ""))
            else:
                new_text_lines.append(line)
        # Record findings that the rewrite did NOT resolve (need a human).
        remaining = scan_text("".join(new_text_lines), rel, ruleset)
        unfixable.extend(remaining)
        if not file_changed:
            continue
        if dry_run:
            changed.append(rel)
            continue
        ok = True
        if not assume_yes:
            preview = "".join(new_text_lines)
            if confirm is not None:
                ok = bool(confirm(rel, preview))
            else:
                ok = _prompt_stdin(rel)
        if ok:
            p.write_text("".join(new_text_lines), encoding="utf-8")
            changed.append(rel)
    return changed, unfixable


def _prompt_stdin(rel: str) -> bool:
    try:
        ans = input(f"Rewrite leak-class paths in {rel}? [y/N] ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


# --- Runner ----------------------------------------------------------------------------------
def run_counted(
    repo_root: Path,
    *,
    history: bool = False,
    max_commits: int | None = None,
    wheel: Path | None = None,
    staged: bool = False,
    include_warn: bool = False,
) -> tuple[list[Finding], list[Finding], int, str]:
    """Run the requested scan; return (fail_findings, warn_findings, examined, unit).

    ``examined`` is how many units the selected mode scanned and ``unit`` names them
    (``files``, ``staged files``, ``commits`` or ``wheel entries``), 70poz-fay53/80cuy-qiv10.
    """
    if wheel is not None:
        findings, examined = scan_wheel_counted(
            wheel, repo_root, include_warn=include_warn
        )
        unit = "wheel entries"
    elif history:
        findings, examined = scan_history_counted(
            repo_root, max_commits=max_commits, include_warn=include_warn
        )
        unit = "commits"
    elif staged:
        findings, examined = scan_staged_counted(repo_root, include_warn=include_warn)
        unit = "staged files"
    else:
        findings, examined = scan_working_tree_counted(
            repo_root, include_warn=include_warn
        )
        unit = "files"
    fails = [f for f in findings if f.severity == "fail"]
    warns = [f for f in findings if f.severity == "warn"]
    return fails, warns, examined, unit


def run(
    repo_root: Path,
    *,
    history: bool = False,
    max_commits: int | None = None,
    wheel: Path | None = None,
    staged: bool = False,
    include_warn: bool = False,
) -> tuple[list[Finding], list[Finding]]:
    """Run the requested scan; return (fail_findings, warn_findings)."""
    fails, warns, _examined, _unit = run_counted(
        repo_root,
        history=history,
        max_commits=max_commits,
        wheel=wheel,
        staged=staged,
        include_warn=include_warn,
    )
    return fails, warns


def main(
    argv: list[str] | None = None,
    *,
    context: Optional[Any] = None,
) -> int:
    import argparse

    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="check-local-leaks",
        description="Detect identifying info (paths, usernames, private repo names, hostnames, "
        "session ids) that must not appear in a public artifact.",
    )
    parser.add_argument("dir", nargs="?", default=".", help="Repo root (default: cwd).")
    parser.add_argument(
        "--history", action="store_true", help="Scan git history (bounded)."
    )
    parser.add_argument(
        "--max-commits", type=int, default=None, help="Bound --history to N commits."
    )
    parser.add_argument(
        "--wheel", default=None, help="Scan a built wheel/zip at this path."
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Scan STAGED blob content (for the pre-commit hook).",
    )
    parser.add_argument(
        "--warn",
        action="store_true",
        help="Also report advisory auto-derived candidates.",
    )
    parser.add_argument(
        "--agent",
        action="store_true",
        help="Machine-parseable output for an LLM caller: one 'path:line\\trule\\tseverity' "
        "per finding, no prose.",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Rewrite auto-fixable home-style paths to ~ (interactive-confirm per file unless "
        "--yes; identity/private tokens are reported, never auto-rewritten).",
    )
    parser.add_argument(
        "--yes",
        "--force",
        dest="assume_yes",
        action="store_true",
        help="With --fix, apply changes without per-file confirmation.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="With --fix, show what would change without writing.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.dir).resolve()
    wheel = Path(args.wheel).resolve() if args.wheel else None

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        OutputContext,
        select_output,
    )

    # Threaded OutputContext (IPD 34yib-tej76) avoids dropping machine flags (--json, --fields)
    # between CLI dispatch and the engine. If context was not provided (e.g. direct argv
    # invocation), resolve it from parsed args as before.
    ctx = context or select_output(args)

    def _emit_error(ctx: OutputContext, summary: str) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="check-local-leaks",
                status="cannot-run",
                exit_code=2,
                summary=summary,
                verified=False,
                complete=False,
                next_actions=[NextAction(command="aw sanitize --help")],
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"check-local-leaks: {summary}", file=sys.stderr)
        return 2

    if args.fix:
        if ctx.is_agent or ctx.is_json:
            # Backlog 19vuq-guh71: a machine caller must never be prompted because input() writes
            # its prompt to stdout, which would corrupt the machine JSON/JSONL stream.
            if not args.assume_yes and not args.dry_run:
                target_arg = shlex.quote(args.dir if args.dir is not None else ".")
                res = CommandResult(
                    command="check-local-leaks",
                    status="cannot-run",
                    exit_code=2,
                    summary="--fix under --agent/--json requires --yes (to apply) or --dry-run (to preview)",
                    verified=False,
                    complete=False,
                    next_actions=[
                        NextAction(command=f"aw sanitize {target_arg} --fix --dry-run")
                    ],
                )
                return get_renderer(ctx).emit(res, ctx)

        try:
            changed, unfixable = fix_working_tree(
                repo_root, assume_yes=args.assume_yes, dry_run=args.dry_run
            )
        except subprocess.CalledProcessError:
            return _emit_error(ctx, "not a git repository or git unavailable")

        if ctx.is_agent or ctx.is_json:
            applied = None
            next_actions = []
            if unfixable:
                exit_code = 1
                status = "findings"
                summary = f"{len(unfixable)} unfixable finding(s) require manual edit"
                if changed:
                    applied = not args.dry_run
            elif args.dry_run and changed:
                exit_code = 0
                status = "preview"
                applied = False
                summary = f"Would rewrite {len(changed)} file(s)"
                target_arg = shlex.quote(args.dir if args.dir is not None else ".")
                next_actions = [
                    NextAction(command=f"aw sanitize {target_arg} --fix --yes")
                ]
            elif changed:
                exit_code = 0
                status = "ok"
                applied = True
                summary = f"Rewrote {len(changed)} file(s)"
            else:
                exit_code = 0
                status = "clean"
                summary = "No auto-fixable local leaks found."

            diagnostics = [
                Diagnostic(
                    location=f.location,
                    rule=f.rule,
                    detail=f.snippet,
                    severity="error" if f.severity == "fail" else "warning",
                )
                for f in unfixable
            ]
            changes = [
                Change(path=rel, kind="modify", applied=not args.dry_run)
                for rel in changed
            ]
            res = CommandResult(
                command="check-local-leaks",
                status=status,
                exit_code=exit_code,
                summary=summary,
                diagnostics=diagnostics,
                changes=changes,
                next_actions=next_actions,
                applied=applied,
            )
            return get_renderer(ctx).emit(res, ctx)

        verb = "would rewrite" if args.dry_run else "rewrote"
        for rel in changed:
            print(f"{verb}: {rel}", file=sys.stderr)
        if unfixable:
            print("Needs manual edit (no safe auto-fix):", file=sys.stderr)
            for f in unfixable:
                print(f"  {f.location}: {f.rule}: {f.snippet}", file=sys.stderr)
            return 1
        if not changed:
            print("No auto-fixable local leaks found.", file=sys.stderr)
        return 0

    muted = is_local_leaks_muted(repo_root)
    if muted:
        fails, warns, examined = [], [], 0
        unit = (
            "wheel entries"
            if wheel is not None
            else "commits"
            if args.history
            else "staged files"
            if args.staged
            else "files"
        )
    else:
        try:
            # --agent stays fail-focused by default (deterministic, low-noise); pass --warn to
            # also include advisory auto-derived candidates.
            fails, warns, examined, unit = run_counted(
                repo_root,
                history=args.history,
                max_commits=args.max_commits,
                wheel=wheel,
                staged=args.staged,
                include_warn=args.warn,
            )
        except subprocess.CalledProcessError:
            return _emit_error(ctx, "not a git repository or git unavailable")
        except (OSError, zipfile.BadZipFile) as exc:
            return _emit_error(ctx, str(exc))

    # 70poz-fay53/80cuy-qiv10: ONE count expression read by the human AND machine branches.
    exit_code = 1 if fails else 0
    status = "clean" if not fails else "findings"
    if muted:
        summary = "Local-identity leak checks muted via .aw/config/local-leaks-allowlist.toml (private repo)."
    elif not fails:
        summary = f"No local leaks found. {examined} {unit} checked."
    else:
        summary = f"{len(fails)} local leak(s) detected across {examined} {unit}"
    if ctx.is_agent or ctx.is_json:
        findings = (*fails, *warns)
        diagnostics = [
            Diagnostic(
                location=f.location,
                rule=f.rule,
                detail=f.snippet,
                severity="error" if f.severity == "fail" else "warning",
            )
            for f in findings
        ]
        scan_val: dict[str, Any] = {
            "fails": len(fails),
            "warns": len(warns),
            "checked": examined,
        }
        if muted:
            scan_val["muted"] = True
        evidence = [
            Evidence(
                key="leak-scan",
                value=dict(scan_val),
                status=status,
            )
        ]
        res = CommandResult(
            command="check-local-leaks",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data=scan_val,
        )
        return get_renderer(ctx).emit(res, ctx)

    if warns:
        print(
            "Advisory (auto-derived) candidates - confirm via /aw-assess local-leaks:",
            file=sys.stderr,
        )
        for w in warns:
            print(f"  [warn] {w.location}: {w.rule}: {w.snippet}", file=sys.stderr)
    if fails:
        print("Local-leak(s) found:", file=sys.stderr)
        for f in fails:
            print(f"  {f.location}: {f.rule}: {f.snippet}", file=sys.stderr)
        print(f"{summary}.", file=sys.stderr)
        print(
            "\nRemove or abstract these (portable placeholder / repo-relative path), "
            "or add a justified entry to .aw/config/local-leaks-allowlist.toml (legacy "
            ".agents/local-leaks-allowlist.toml is still honored) if genuinely public. "
            "'--fix' can rewrite home-style paths.",
            file=sys.stderr,
        )
        return exit_code
    print(summary, file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
