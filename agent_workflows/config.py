"""User configuration for the agent-workflows CLI (JSON, stdlib only).

The config remembers where a user keeps repos so `install all` / `setup` need no
re-interview. The config directory is resolved in precedence order:
``AW_CONFIG_DIR`` > ``$XDG_CONFIG_HOME/agent-workflows`` > ``~/.config/agent-workflows``.
A dedicated ``AW_CONFIG_DIR`` variable exists so runner containment can sandbox
agent-workflows user config without overriding ``XDG_CONFIG_HOME``, which would also
relocate opencode, gh, and git configuration. It is NEVER written directly under ``~/``
(DECISIONS D46 / spec Goal 4).

Schema (config_version 2) - a FIXED allowlist of NON-sensitive keys; no secret or
per-project sensitive data is ever stored (spec Non-goal; IPD-2 R-5). All repository
management settings are grouped under the single ``repos`` mapping:

    {
      "config_version": 2,
      "repos": {
        "search":    [ "~/src", ... ],   # dirs to discover repos under
        "installed": [ "~/src/foo", ... ],  # the explicit allowlist install-all uses
        "ignore":    [ "*/vendor/*", ... ], # fnmatch globs, discovery-only NOISE filter
        "exclude":   [ "~/src/legacy", "*/never-install/*", ... ] # deliberate NEVER-install blocklist
      },
      "defaults":     { "backup": true, "prune": true }
    }

``repos.ignore`` and ``repos.exclude`` are distinct: ``repos.ignore`` is a discovery-only
fnmatch NOISE filter (hide uninteresting paths from discovery), while ``repos.exclude`` is a
deliberate, user-curated blocklist of repos that must NEVER be installed into.
``repos.exclude`` is honored by discovery AND guards an explicitly targeted install
(interactive continue prompt; non-interactive skip).

Schema version 1 used flat top-level keys (``search_roots``, ``repos`` as a list, ``ignore``,
``exclude``). ``normalize()`` migrates a v1 config forward automatically, keyed on the SHAPE of
``repos`` rather than the recorded version, so a hand-edited file with a stale version still
migrates. A config whose ``config_version`` is NEWER than this module understands is never
normalized-and-dropped: ``load()`` returns it untouched and ``save()`` refuses to overwrite it
(fail closed), because normalizing an unknown shape would silently discard the user's search
roots, repo allowlist, and never-install blocklist.

Paths are stored ``~``-preserved (portable, human-readable) and expanded at use-time.
Writes are atomic (temp file + ``os.replace``) so an interrupted write cannot corrupt an
existing config.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

CONFIG_VERSION = 2
CONFIG_DIR_ENV = "AW_CONFIG_DIR"
_APP_DIR = "agent-workflows"
_CONFIG_NAME = "config.json"

# The only keys ever persisted. Anything else on load is dropped (R-5). `normalize()`
# enforces this allowlist by rebuilding the output from `default_config()`.
_ALLOWED_TOP_KEYS = frozenset(
    {
        "config_version",
        "repos",
        "defaults",
        "aw_home",
        "color_depth",
        "bell",
        "title_style",
    }
)
_ALLOWED_REPOS_KEYS = frozenset({"search", "installed", "exclude", "ignore"})
_ALLOWED_DEFAULT_KEYS = frozenset({"backup", "prune", "migrate_layout", "leftovers"})

#: The allowed values for ``defaults.leftovers``.
LEFTOVERS_VALUES: Tuple[str, ...] = ("keep", "remove", "defer")

#: The tiers a user may pin ``color_depth`` to, in ladder order (spec `40guz-bip54` R9.3a.1/R9.3a.4).
#:
#: DUPLICATED AS LITERALS RATHER THAN IMPORTED FROM ``term``, and that is the one deliberate
#: duplication here. ``term`` resolves the depth and therefore reads this config store
#: (``term._configured_color_depth``), so importing ``term`` here would close an import cycle
#: between the two modules. The direction chosen keeps the DEPENDENCY one-way (term -> config) and
#: is the direction that cannot deadlock at import. The duplication is made SAFE rather than merely
#: accepted: ``tests/test_term.py`` asserts this tuple equals ``term.COLOR_DEPTHS`` exactly, so the
#: two cannot drift silently, which is the only real cost of duplicating a three-element enum.
COLOR_DEPTH_VALUES: Tuple[str, ...] = ("none", "16", "256")

#: Allowed values for ``title_style`` (duplicated as literals to keep tab_status -> config one-way).
TITLE_STYLE_VALUES: Tuple[str, ...] = ("short", "medium", "long", "none")

# The v1 flat keys and the v2 nested subkeys they migrate into (E-02). Kept as an explicit
# mapping so the migration is data, not scattered conditionals.
_LEGACY_KEY_MAP = {
    "search_roots": "search",
    "repos": "installed",
    "exclude": "exclude",
    "ignore": "ignore",
}


class ConfigError(Exception):
    """Raised on invalid configuration key or value."""


@dataclass(frozen=True)
class ConfigKeySpec:
    """One declarative config key: its name, type, help text, and value constraint.

    ``allowed_values`` CONSTRAINS AN ENUM-VALUED KEY, and it is declarative rather than a check
    hand-written at the setter (plan `47pas-hax28` OQ-01, route chosen at execution). Two reasons decided
    it. FIRST, the alternative already exists here in its hand-rolled form and shows the cost:
    ``_ALLOWED_REPOS_KEYS`` is validated by a bespoke ``if canon_key == "repos"`` branch inside
    ``set_config_value``, so every future enum key would add another branch to one function and the
    constraint would live away from the key it constrains. SECOND, a declarative field is READABLE BY
    OTHER SURFACES: ``aw config show`` and shell completion can offer the accepted values without
    re-deriving them, which a setter-local ``if`` cannot expose.

    ``None`` means unconstrained, which is every pre-existing key, so no existing entry changes
    behavior. An empty tuple would mean "no value is acceptable" and is refused as a schema defect.
    """

    key: str
    type_name: str
    description: str
    read_only: bool = False
    allowed_values: Optional[Tuple[str, ...]] = None


CONFIG_SCHEMA: Dict[str, ConfigKeySpec] = {
    "config_version": ConfigKeySpec(
        key="config_version",
        type_name="int",
        description="Configuration schema version",
        read_only=True,
    ),
    "repos": ConfigKeySpec(
        key="repos",
        type_name="dict",
        description="Repository management settings mapping",
    ),
    "repos.search": ConfigKeySpec(
        key="repos.search",
        type_name="list[path]",
        description="Search root directories for repository discovery",
    ),
    "repos.installed": ConfigKeySpec(
        key="repos.installed",
        type_name="list[path]",
        description="Explicit repository allowlist for install operations",
    ),
    "repos.ignore": ConfigKeySpec(
        key="repos.ignore",
        type_name="list[str]",
        description="fnmatch globs to filter noisy discovery paths",
    ),
    "repos.exclude": ConfigKeySpec(
        key="repos.exclude",
        type_name="list[path|glob]",
        description="Deliberate never-install repository blocklist",
    ),
    "defaults": ConfigKeySpec(
        key="defaults",
        type_name="dict",
        description="Default operational flags mapping",
    ),
    "defaults.backup": ConfigKeySpec(
        key="defaults.backup",
        type_name="bool",
        description="Whether to create backups before modifying repositories",
    ),
    "defaults.prune": ConfigKeySpec(
        key="defaults.prune",
        type_name="bool",
        description="Whether to prune stale workflow shims on install",
    ),
    "defaults.migrate_layout": ConfigKeySpec(
        key="defaults.migrate_layout",
        type_name="bool",
        description="Whether to migrate legacy .agents/ layout to .aw/ on install",
    ),
    "defaults.leftovers": ConfigKeySpec(
        key="defaults.leftovers",
        type_name="str",
        description="Default disposition for legacy layout leftovers (keep, remove, defer)",
        allowed_values=LEFTOVERS_VALUES,
    ),
    "aw_home": ConfigKeySpec(
        key="aw_home",
        type_name="path",
        description="Configured toolkit home directory",
    ),
    "color_depth": ConfigKeySpec(
        key="color_depth",
        type_name="str",
        description=(
            "Pin the terminal color depth (256, 16, or none) instead of detecting it. "
            "NO_COLOR still disables color regardless of this setting."
        ),
        allowed_values=COLOR_DEPTH_VALUES,
    ),
    "bell": ConfigKeySpec(
        key="bell",
        type_name="bool",
        description=(
            "Emit a terminal bell (BEL, 0x07) on attention-worthy runner events "
            "(default: true). Overridden per invocation by --bell / --no-bell."
        ),
    ),
    "title_style": ConfigKeySpec(
        key="title_style",
        type_name="str",
        description=(
            "Terminal window title style for runners outside Zellij "
            "(short, medium, long, or none; default: medium). Setting 'none' also "
            "disables Zellij tab status prefixes. Overridden per invocation by --title-style."
        ),
        allowed_values=TITLE_STYLE_VALUES,
    ),
}


_PROJECT_FEDERATION_FIXED_KEYS = frozenset(
    {
        "federation",
        "federation.name",
        "federation.peers",
        "federation.ref",
        "federation.paths",
    }
)


def is_project_federation_key(key: str) -> bool:
    """Return True iff ``key`` names a project-scoped federation config key (D11)."""
    if not isinstance(key, str):
        return False
    raw = key.strip()
    if not raw or any(ch.isspace() for ch in raw):
        return False
    low = raw.lower()
    if low in _PROJECT_FEDERATION_FIXED_KEYS:
        return True
    return low.startswith("federation.paths.") and len(raw) > len("federation.paths.")


def parse_set_args(tokens: Sequence[str]) -> Tuple[str, str]:
    """Parse flexible assignment syntax: 'var val', 'var=val', 'var = val', 'var to val'."""
    if not tokens:
        raise ConfigError(
            "Missing variable name and value. Usage: aw config set <varname> [to|=| = ] <value>"
        )
    first = str(tokens[0]).strip()
    if "=" in first:
        k, v = first.split("=", 1)
        rest = [v] + list(tokens[1:]) if v else list(tokens[1:])
        val_str = " ".join(str(x) for x in rest).strip()
        if not val_str:
            raise ConfigError(
                f"Missing value for '{k.strip()}'. Usage: aw config set {k.strip()} = <value>"
            )
        return k.strip(), val_str

    varname = first
    rest_tokens = list(tokens[1:])
    if not rest_tokens:
        raise ConfigError(
            f"Missing value for '{varname}'. Usage: aw config set {varname} <value>"
        )

    if rest_tokens[0] in ("=", "to", ":"):
        rest_tokens = rest_tokens[1:]
        if not rest_tokens:
            raise ConfigError(
                f"Missing value for '{varname}'. Usage: aw config set {varname} = <value>"
            )

    val_str = " ".join(str(x) for x in rest_tokens).strip()
    return varname, val_str


def parse_add_args(tokens: Sequence[str]) -> Tuple[str, str]:
    """Parse 'add <value> to <varname>', 'add <value> <varname>', or 'add <varname> <value>'."""
    if not tokens:
        raise ConfigError(
            "Missing value and variable name. Usage: aw config add <value> to <varname>"
        )
    toks = [str(x) for x in tokens]
    to_indices = [i for i, t in enumerate(toks) if t.lower() == "to"]
    if to_indices:
        idx = to_indices[-1]
        val_parts = toks[:idx]
        var_parts = toks[idx + 1 :]
        if not val_parts:
            raise ConfigError(
                "Missing value before 'to'. Usage: aw config add <value> to <varname>"
            )
        if not var_parts:
            raise ConfigError(
                "Missing variable name after 'to'. Usage: aw config add <value> to <varname>"
            )
        return " ".join(val_parts).strip(), " ".join(var_parts).strip()

    if len(toks) == 1:
        raise ConfigError(
            "Missing variable name. Usage: aw config add <value> to <varname>"
        )

    first_raw = toks[0].strip()
    last_raw = toks[-1].strip()
    first = first_raw.lower()
    last = last_raw.lower()
    if last in CONFIG_SCHEMA or is_project_federation_key(last_raw):
        return " ".join(toks[:-1]).strip(), last_raw
    if first in CONFIG_SCHEMA or is_project_federation_key(first_raw):
        return " ".join(toks[1:]).strip(), first_raw

    return " ".join(toks[:-1]).strip(), last_raw


def parse_remove_args(tokens: Sequence[str]) -> Tuple[str, str]:
    """Parse 'remove <value> from <varname>', 'remove <value> <varname>', or 'remove <varname> <value>'."""
    if not tokens:
        raise ConfigError(
            "Missing value and variable name. Usage: aw config remove <value> from <varname>"
        )
    toks = [str(x) for x in tokens]
    from_indices = [i for i, t in enumerate(toks) if t.lower() == "from"]
    if from_indices:
        idx = from_indices[-1]
        val_parts = toks[:idx]
        var_parts = toks[idx + 1 :]
        if not val_parts:
            raise ConfigError(
                "Missing value before 'from'. Usage: aw config remove <value> from <varname>"
            )
        if not var_parts:
            raise ConfigError(
                "Missing variable name after 'from'. Usage: aw config remove <value> from <varname>"
            )
        return " ".join(val_parts).strip(), " ".join(var_parts).strip()

    if len(toks) == 1:
        raise ConfigError(
            "Missing variable name. Usage: aw config remove <value> from <varname>"
        )

    first_raw = toks[0].strip()
    last_raw = toks[-1].strip()
    first = first_raw.lower()
    last = last_raw.lower()
    if last in CONFIG_SCHEMA or is_project_federation_key(last_raw):
        return " ".join(toks[:-1]).strip(), last_raw
    if first in CONFIG_SCHEMA or is_project_federation_key(first_raw):
        return " ".join(toks[1:]).strip(), first_raw

    return " ".join(toks[:-1]).strip(), last_raw


def parse_is_args(tokens: Sequence[str]) -> Tuple[str, str]:
    """Parse 'is <value> in <varname>' or 'is <value> <varname>'."""
    if not tokens:
        raise ConfigError(
            "Missing value and variable name. Usage: aw config is <value> in <varname>"
        )
    toks = [str(x) for x in tokens]
    in_indices = [i for i, t in enumerate(toks) if t.lower() == "in"]
    if in_indices:
        idx = in_indices[-1]
        val_parts = toks[:idx]
        var_parts = toks[idx + 1 :]
        if not val_parts:
            raise ConfigError(
                "Missing value before 'in'. Usage: aw config is <value> in <varname>"
            )
        if not var_parts:
            raise ConfigError(
                "Missing variable name after 'in'. Usage: aw config is <value> in <varname>"
            )
        return " ".join(val_parts).strip(), " ".join(var_parts).strip()

    if len(toks) == 1:
        raise ConfigError(
            "Missing variable name. Usage: aw config is <value> in <varname>"
        )

    first_raw = toks[0].strip()
    last_raw = toks[-1].strip()
    first = first_raw.lower()
    last = last_raw.lower()
    if last in CONFIG_SCHEMA or is_project_federation_key(last_raw):
        return " ".join(toks[:-1]).strip(), last_raw
    if first in CONFIG_SCHEMA or is_project_federation_key(first_raw):
        return " ".join(toks[1:]).strip(), first_raw

    return " ".join(toks[:-1]).strip(), last_raw


def _normalize_item_for_key(
    item_raw: str, spec: ConfigKeySpec
) -> Tuple[str, Optional[Path]]:
    """Return (stored_string, resolved_path_if_path)."""
    s = item_raw.strip()
    if spec.type_name in ("list[path]", "list[path|glob]"):
        stored = _preserve_home(s)
        try:
            expanded = expand_path(stored).resolve()
        except Exception:
            expanded = None
        return stored, expanded
    return s, None


def _item_matches(
    target_stored: str,
    target_expanded: Optional[Path],
    entry_stored: str,
    is_path: bool,
) -> bool:
    if target_stored == entry_stored:
        return True
    if is_path:
        try:
            entry_expanded = expand_path(entry_stored).resolve()
            if target_expanded is not None and entry_expanded == target_expanded:
                return True
        except Exception:
            pass
    return False


# --------------------------------------------------------------------------------------
# Nested-key resolution (E-04): ONE helper the mutators and readers share, so dotted-key
# handling is not reimplemented per verb.
# --------------------------------------------------------------------------------------


def _resolve_nested(cfg: Dict[str, Any], canon_key: str) -> Any:
    """Read a top-level or single-dotted key (``repos.search``, ``defaults.backup``).

    Returns None when the parent is absent or is not a mapping.
    """

    if "." not in canon_key:
        return cfg.get(canon_key)
    parent, child = canon_key.split(".", 1)
    container = cfg.get(parent)
    if not isinstance(container, dict):
        return None
    return container.get(child)


def _assign_nested(cfg: Dict[str, Any], canon_key: str, value: Any) -> None:
    """Write a top-level or single-dotted key, creating the parent mapping as needed."""

    if "." not in canon_key:
        cfg[canon_key] = value
        return
    parent, child = canon_key.split(".", 1)
    container = cfg.get(parent)
    if not isinstance(container, dict):
        container = {}
    else:
        container = dict(container)
    container[child] = value
    cfg[parent] = container


def _delete_nested(cfg: Dict[str, Any], canon_key: str) -> None:
    """Remove a top-level or single-dotted key from the mapping if present."""

    if "." not in canon_key:
        cfg.pop(canon_key, None)
        return
    parent, child = canon_key.split(".", 1)
    container = cfg.get(parent)
    if isinstance(container, dict) and child in container:
        container = dict(container)
        container.pop(child, None)
        cfg[parent] = container


def _bare_repos_list_verb_error(action: str, example: str) -> "ConfigError":
    """Build the actionable error for a list verb aimed at the ``repos`` MAPPING (E-05).

    ``repos`` was a ``list[path]`` in schema v1, so ``aw config add <path> to repos`` used to
    work. It is now a mapping, and the generic "it is not a list" message would not tell the
    user where their path should go. Name the subkeys explicitly instead.
    """

    return ConfigError(
        f"Cannot {action} 'repos': it is now a group of settings, not a list. "
        "Use one of: repos.installed (the explicit repository allowlist, which is what the "
        "old flat 'repos' key was), repos.search (discovery search roots), "
        "repos.exclude (the never-install blocklist), or repos.ignore (discovery noise globs). "
        f"For example: {example}"
    )


def add_config_item(
    varname: str,
    item_raw: str,
    cfg: Optional[Dict[str, Any]] = None,
    auto_save: bool = True,
) -> Tuple[Dict[str, Any], str, List[str], bool, str]:
    """Add an item to a list-typed config key."""
    if cfg is None:
        cfg = load()
    else:
        cfg = dict(cfg)

    norm_key = varname.strip().lower()
    if norm_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{varname}'. Valid keys: {valid_keys}")

    spec = CONFIG_SCHEMA[norm_key]
    if not spec.type_name.startswith("list["):
        if norm_key == "repos":
            raise _bare_repos_list_verb_error(
                "add item to", "aw config add <value> to repos.installed"
            )
        raise ConfigError(
            f"Cannot add item to '{norm_key}': it is not a list (type is {spec.type_name})."
        )
    if spec.read_only:
        raise ConfigError(
            f"Config key '{norm_key}' is read-only and cannot be modified."
        )

    stored, expanded = _normalize_item_for_key(item_raw, spec)
    current_list: List[str] = list(_resolve_nested(cfg, norm_key) or [])

    is_path = spec.type_name in ("list[path]", "list[path|glob]")
    already_present = any(
        _item_matches(stored, expanded, e, is_path) for e in current_list
    )

    if already_present:
        return cfg, norm_key, current_list, False, stored

    current_list.append(stored)
    _assign_nested(cfg, norm_key, current_list)
    normalized = normalize(cfg)
    if auto_save:
        save(normalized)
    return (
        normalized,
        norm_key,
        list(_resolve_nested(normalized, norm_key) or []),
        True,
        stored,
    )


def remove_config_item(
    varname: str,
    item_raw: str,
    cfg: Optional[Dict[str, Any]] = None,
    auto_save: bool = True,
) -> Tuple[Dict[str, Any], str, List[str], bool, str]:
    """Remove a matching item from a list-typed config key."""
    if cfg is None:
        cfg = load()
    else:
        cfg = dict(cfg)

    norm_key = varname.strip().lower()
    if norm_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{varname}'. Valid keys: {valid_keys}")

    spec = CONFIG_SCHEMA[norm_key]
    if not spec.type_name.startswith("list["):
        if norm_key == "repos":
            raise _bare_repos_list_verb_error(
                "remove item from", "aw config remove <value> from repos.installed"
            )
        raise ConfigError(
            f"Cannot remove item from '{norm_key}': it is not a list (type is {spec.type_name})."
        )
    if spec.read_only:
        raise ConfigError(
            f"Config key '{norm_key}' is read-only and cannot be modified."
        )

    stored, expanded = _normalize_item_for_key(item_raw, spec)
    current_list: List[str] = list(_resolve_nested(cfg, norm_key) or [])
    is_path = spec.type_name in ("list[path]", "list[path|glob]")

    kept = []
    removed = False
    for e in current_list:
        if not removed and _item_matches(stored, expanded, e, is_path):
            removed = True
        else:
            kept.append(e)

    if not removed:
        return cfg, norm_key, current_list, False, stored

    _assign_nested(cfg, norm_key, kept)
    normalized = normalize(cfg)
    if auto_save:
        save(normalized)
    return (
        normalized,
        norm_key,
        list(_resolve_nested(normalized, norm_key) or []),
        True,
        stored,
    )


def is_config_item_present(
    varname: str,
    item_raw: str,
    cfg: Optional[Dict[str, Any]] = None,
) -> Tuple[str, bool, str]:
    """Check whether an item is present in a list-typed config key."""
    if cfg is None:
        cfg = load()
    norm_key = varname.strip().lower()
    if norm_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{varname}'. Valid keys: {valid_keys}")

    spec = CONFIG_SCHEMA[norm_key]
    if not spec.type_name.startswith("list["):
        if norm_key == "repos":
            raise _bare_repos_list_verb_error(
                "check membership in", "aw config is <value> in repos.installed"
            )
        raise ConfigError(
            f"Cannot check membership in '{norm_key}': it is not a list (type is {spec.type_name})."
        )

    stored, expanded = _normalize_item_for_key(item_raw, spec)
    current_list: List[str] = list(_resolve_nested(cfg, norm_key) or [])
    is_path = spec.type_name in ("list[path]", "list[path|glob]")

    present = any(_item_matches(stored, expanded, e, is_path) for e in current_list)
    return norm_key, present, stored


def get_config_value(
    key: str,
    cfg: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Any]:
    """Get the value of a config key (top-level or dotted)."""
    if cfg is None:
        cfg = load()
    norm_key = key.strip().lower()
    if norm_key in ("backup", "defaults.backup"):
        return "defaults.backup", cfg.get("defaults", {}).get("backup", True)
    if norm_key in ("prune", "defaults.prune"):
        return "defaults.prune", cfg.get("defaults", {}).get("prune", True)
    if norm_key in ("migrate_layout", "defaults.migrate_layout"):
        return "defaults.migrate_layout", cfg.get("defaults", {}).get(
            "migrate_layout", None
        )
    if norm_key in ("leftovers", "defaults.leftovers"):
        return "defaults.leftovers", cfg.get("defaults", {}).get("leftovers", None)

    if norm_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{key}'. Valid keys: {valid_keys}")

    if norm_key == "defaults":
        return "defaults", cfg.get("defaults", {"backup": True, "prune": True})
    if norm_key == "repos":
        value = cfg.get("repos")
        if not isinstance(value, dict):
            return "repos", default_config()["repos"]
        return "repos", value
    return norm_key, _resolve_nested(cfg, norm_key)


def set_config_value(
    key: str,
    raw_value: Any,
    cfg: Optional[Dict[str, Any]] = None,
    auto_save: bool = True,
) -> Tuple[Dict[str, Any], str, Any]:
    """Validate, coerce, set a config key, and optionally save config.json atomically."""
    if cfg is None:
        cfg = load()
    else:
        cfg = dict(cfg)

    norm_key = key.strip().lower()
    if norm_key in ("backup", "defaults.backup"):
        canon_key = "defaults.backup"
    elif norm_key in ("prune", "defaults.prune"):
        canon_key = "defaults.prune"
    elif norm_key in ("migrate_layout", "defaults.migrate_layout"):
        canon_key = "defaults.migrate_layout"
    elif norm_key in ("leftovers", "defaults.leftovers"):
        canon_key = "defaults.leftovers"
    else:
        canon_key = norm_key

    if canon_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{key}'. Valid keys: {valid_keys}")

    spec = CONFIG_SCHEMA[canon_key]
    if spec.read_only:
        raise ConfigError(
            f"Config key '{canon_key}' is read-only and cannot be modified."
        )

    if isinstance(raw_value, str) and raw_value.strip().lower() in ("-", "unset"):
        if canon_key in (
            "defaults.migrate_layout",
            "defaults.leftovers",
            "color_depth",
            "bell",
            "title_style",
            "aw_home",
        ):
            norm_cfg, _ = unset_config_value(canon_key, cfg, auto_save=auto_save)
            return norm_cfg, canon_key, None

    type_name = spec.type_name
    parsed_value: Any = None

    if type_name == "bool":
        if isinstance(raw_value, bool):
            parsed_value = raw_value
        elif isinstance(raw_value, str):
            s = raw_value.strip().lower()
            if s in ("true", "1", "yes", "on", "t", "y"):
                parsed_value = True
            elif s in ("false", "0", "no", "off", "f", "n"):
                parsed_value = False
            else:
                raise ConfigError(
                    f"Invalid boolean value for '{canon_key}': '{raw_value}'. Expected true/false, yes/no, 1/0."
                )
        else:
            raise ConfigError(f"Invalid boolean value for '{canon_key}': {raw_value}")
    elif type_name == "path":
        if raw_value is None or (
            isinstance(raw_value, str) and raw_value.strip() in ("", "none", "null")
        ):
            parsed_value = None
        elif isinstance(raw_value, (str, Path)):
            parsed_value = _preserve_home(str(raw_value).strip())
        else:
            raise ConfigError(f"Invalid path value for '{canon_key}': {raw_value}")
    elif type_name in ("list[path]", "list[str]", "list[path|glob]"):
        if isinstance(raw_value, list):
            items = raw_value
        elif isinstance(raw_value, str):
            s = raw_value.strip()
            if s.startswith("[") and s.endswith("]"):
                try:
                    loaded = json.loads(s)
                    items = loaded if isinstance(loaded, list) else [s]
                except Exception:
                    items = [x.strip() for x in s[1:-1].split(",") if x.strip()]
            elif "," in s:
                items = [x.strip() for x in s.split(",") if x.strip()]
            elif s in ("", "[]", "none", "null"):
                items = []
            else:
                items = [s]
        else:
            raise ConfigError(f"Invalid list value for '{canon_key}': {raw_value}")

        if type_name in ("list[path]", "list[path|glob]"):
            parsed_value = [_preserve_home(str(x)) for x in items]
        else:
            parsed_value = [str(x) for x in items]
    elif type_name == "dict":
        if isinstance(raw_value, dict):
            parsed_value = raw_value
        elif isinstance(raw_value, str):
            try:
                loaded = json.loads(raw_value)
                if isinstance(loaded, dict):
                    parsed_value = loaded
                else:
                    raise ValueError
            except Exception:
                raise ConfigError(f"Invalid dict JSON for '{canon_key}': '{raw_value}'")
        else:
            raise ConfigError(f"Invalid dict value for '{canon_key}': {raw_value}")
    else:
        parsed_value = raw_value

    # The DECLARATIVE value constraint (`ConfigKeySpec.allowed_values`). Applied to every key that
    # declares one, so an enum key is constrained by its own schema entry rather than by a branch
    # added here. The message NAMES THE ACCEPTED SET because a bare "invalid value" leaves the user
    # guessing, and criterion A12c of spec `40guz-bip54` requires the set be named.
    allowed_values = spec.allowed_values
    if allowed_values is not None:
        candidate = (
            str(parsed_value if parsed_value is not None else "").strip().lower()
        )
        if candidate not in allowed_values:
            allowed = ", ".join(allowed_values)
            raise ConfigError(
                f"Invalid value for '{canon_key}': '{raw_value}'. Accepted values: {allowed}."
            )
        parsed_value = candidate

    if canon_key == "repos":
        unknown = sorted(set(parsed_value) - _ALLOWED_REPOS_KEYS)
        if unknown:
            allowed = ", ".join(sorted(_ALLOWED_REPOS_KEYS))
            raise ConfigError(
                f"Unknown key(s) in 'repos': {', '.join(unknown)}. "
                f"Allowed keys: {allowed}."
            )

    if canon_key == "aw_home":
        if parsed_value is None:
            cfg.pop("aw_home", None)
        else:
            cfg["aw_home"] = parsed_value
    else:
        _assign_nested(cfg, canon_key, parsed_value)

    normalized = normalize(cfg)
    if auto_save:
        save(normalized)

    _, final_val = get_config_value(canon_key, normalized)
    return normalized, canon_key, final_val


def unset_config_value(
    key: str,
    cfg: Optional[Dict[str, Any]] = None,
    auto_save: bool = True,
) -> Tuple[Dict[str, Any], str]:
    """Unset (remove) a config key, and optionally save config.json atomically."""
    if cfg is None:
        cfg = load()
    else:
        cfg = dict(cfg)

    norm_key = key.strip().lower()
    if norm_key in ("backup", "defaults.backup"):
        canon_key = "defaults.backup"
    elif norm_key in ("prune", "defaults.prune"):
        canon_key = "defaults.prune"
    elif norm_key in ("migrate_layout", "defaults.migrate_layout"):
        canon_key = "defaults.migrate_layout"
    elif norm_key in ("leftovers", "defaults.leftovers"):
        canon_key = "defaults.leftovers"
    else:
        canon_key = norm_key

    if canon_key not in CONFIG_SCHEMA:
        valid_keys = ", ".join(sorted(CONFIG_SCHEMA.keys()))
        raise ConfigError(f"Unknown config key '{key}'. Valid keys: {valid_keys}")

    spec = CONFIG_SCHEMA[canon_key]
    if spec.read_only:
        raise ConfigError(
            f"Config key '{canon_key}' is read-only and cannot be modified."
        )

    if canon_key == "aw_home":
        cfg.pop("aw_home", None)
    elif canon_key == "color_depth":
        cfg.pop("color_depth", None)
    elif canon_key == "bell":
        cfg.pop("bell", None)
    elif canon_key == "title_style":
        cfg.pop("title_style", None)
    else:
        _delete_nested(cfg, canon_key)

    normalized = normalize(cfg)
    if canon_key.startswith("defaults."):
        subkey = canon_key.split(".", 1)[1]
        if subkey in ("migrate_layout", "leftovers") and "defaults" in normalized:
            normalized["defaults"].pop(subkey, None)

    if auto_save:
        save(normalized)

    return normalized, canon_key


# --------------------------------------------------------------------------------------
# Project-scoped federation config helpers (Set awfed Order 02, 70qiz-veg50 E-03)
# --------------------------------------------------------------------------------------


def _parse_project_federation_key(key: str) -> Tuple[str, Optional[str]]:
    """Classify a project federation key, preserving peer name case for validation."""
    from agent_workflows import project_schema as _ps

    raw = key.strip()
    low = raw.lower()
    if low in _PROJECT_FEDERATION_FIXED_KEYS:
        return low, None
    if low.startswith("federation.paths."):
        peer_name = raw[len("federation.paths.") :]
        if not _ps.validate_federation_name(peer_name):
            raise ConfigError(
                f"Invalid federation peer name {peer_name!r} in '{key}': "
                "must be lowercase ASCII kebab-case (matching [a-z][a-z0-9-]*) (D4)."
            )
        return f"federation.paths.{peer_name}", peer_name
    raise ConfigError(
        f"Unknown project federation key '{key}'. "
        "Valid federation keys: federation.name, federation.peers, federation.ref, federation.paths.<name>."
    )


def _resolve_federation_config_files(
    repo_dir: Optional[str | Path] = None,
) -> Tuple[Path, Any, Path, Path]:
    """Resolve ``(repo_root, project_context, project_json_path, local_json_path)`` via D8(a)."""
    from agent_workflows import project_context as _pc
    from agent_workflows import project_schema as _ps

    explicit = str(repo_dir) if repo_dir is not None and str(repo_dir).strip() else None
    repo_root = _pc.resolve_verb_repo_root(explicit)
    refusal = _pc.nonsurveyable_root_refusal(
        "config", repo_root, explicit_dir=bool(explicit)
    )
    if not refusal.may_proceed:
        raise ConfigError(refusal.human_message)

    try:
        ctx = _pc.resolve_project_context(target_repo=str(repo_root))
    except _pc.ProjectContextError as exc:
        raise ConfigError(f"Cannot resolve project context for {repo_root}: {exc}")

    physical = ctx.physical_classes or {}
    proj_path_str = physical.get(_ps.RootClass.CONFIG_PROJECT.value)
    local_path_str = physical.get(_ps.RootClass.CONFIG_LOCAL.value)
    if not proj_path_str or not local_path_str:
        raise ConfigError(
            f"Project context for {repo_root} is missing config_project or config_local paths."
        )
    return repo_root, ctx, Path(proj_path_str), Path(local_path_str)


def _read_json_mapping(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Failed to read {path}: {exc}")
    if not isinstance(loaded, dict):
        raise ConfigError(f"Expected JSON object in {path}.")
    return loaded


def _write_json_mapping_atomic(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, str(path))
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _ensure_tracked_federation_backend(ctx: Any) -> None:
    from agent_workflows import project_schema as _ps

    backend_err = _ps.check_federation_backend_supported(ctx.records_backend)
    if backend_err is not None:
        raise ConfigError(
            f"{backend_err}: tracked federation configuration requires records_backend='repository' "
            f"(current backend: {ctx.records_backend!r}; D8(b))."
        )


def _sync_registry_federation_name(
    repo_root: Path, ctx: Any, federation_name: str
) -> List[str]:
    """Refresh AW_HOME registry federation_name after project.json update (warning-only, R2.2)."""
    from agent_workflows import project_registry as _pr

    try:
        _pr.register_or_update_project(
            repo_path=str(repo_root),
            aw_home=str(ctx.effective_aw_home),
            project_id=ctx.project_id,
            delivery_mode=ctx.delivery_mode,
            records_backend=ctx.records_backend,
            enabled_hosts=list(ctx.enabled_hosts),
            federation_name=federation_name,
        )
        return []
    except (_pr.ProjectRegistryError, OSError) as exc:
        return [
            f"Could not update AW_HOME registry for federation.name ({exc}); "
            f"project.json was updated. Run `aw project attach {ctx.project_id}` to sync manually."
        ]


def _parse_federation_peers_list(raw_value: Any) -> List[str]:
    from agent_workflows import project_schema as _ps

    if isinstance(raw_value, list):
        items = [str(x).strip() for x in raw_value if str(x).strip()]
    elif isinstance(raw_value, str):
        s = raw_value.strip()
        if s in ("", "[]", "none", "null"):
            items = []
        elif s.startswith("[") and s.endswith("]"):
            try:
                loaded = json.loads(s)
                if isinstance(loaded, list):
                    items = [str(x).strip() for x in loaded if str(x).strip()]
                else:
                    raise ConfigError(
                        f"Invalid federation.peers list value: '{raw_value}'"
                    )
            except json.JSONDecodeError:
                items = [x.strip() for x in s[1:-1].split(",") if x.strip()]
        elif "," in s:
            items = [x.strip() for x in s.split(",") if x.strip()]
        else:
            items = [s]
    else:
        raise ConfigError(f"Invalid federation.peers list value: {raw_value!r}")

    deduped: List[str] = []
    seen: set[str] = set()
    for item in items:
        if not _ps.validate_federation_name(item):
            raise ConfigError(
                f"Invalid federation peer name {item!r}: "
                "must be lowercase ASCII kebab-case (matching [a-z][a-z0-9-]*) (D4)."
            )
        if item not in seen:
            seen.add(item)
            deduped.append(item)
    return deduped


def get_project_federation_value(
    key: str, *, repo_dir: Optional[str | Path] = None
) -> Tuple[str, Any, Path]:
    """Read a project-scoped federation key from tracked project.json or machine-local local.json."""
    from agent_workflows import project_schema as _ps

    canon_key, peer_name = _parse_project_federation_key(key)
    _, _, proj_json, local_json = _resolve_federation_config_files(repo_dir)

    if peer_name is not None or canon_key == "federation.paths":
        raw_local = _read_json_mapping(local_json)
        parsed_local = _ps.parse_local_binding(raw_local) if raw_local else None
        paths_map = (
            dict((parsed_local.federation or {}).get("paths") or {})
            if parsed_local is not None and isinstance(parsed_local.federation, dict)
            else {}
        )
        if canon_key == "federation.paths":
            return canon_key, paths_map, local_json
        return canon_key, paths_map.get(peer_name), local_json

    raw_proj = _read_json_mapping(proj_json)
    fed_block: Optional[Dict[str, Any]] = None
    if raw_proj and raw_proj.get("federation") is not None:
        try:
            parsed_proj = _ps.parse_portable_policy(raw_proj)
            fed_block = parsed_proj.federation
        except ValueError as exc:
            raise ConfigError(f"Invalid federation config in {proj_json}: {exc}")

    if canon_key == "federation":
        return canon_key, fed_block, proj_json
    if canon_key == "federation.name":
        return (
            canon_key,
            fed_block.get("name") if isinstance(fed_block, dict) else None,
            proj_json,
        )
    if canon_key == "federation.peers":
        return (
            canon_key,
            list(fed_block.get("peers") or []) if isinstance(fed_block, dict) else [],
            proj_json,
        )
    if canon_key == "federation.ref":
        return (
            canon_key,
            fed_block.get("ref") if isinstance(fed_block, dict) else None,
            proj_json,
        )
    raise ConfigError(f"Unknown project federation key '{key}'.")


def set_project_federation_value(
    key: str,
    raw_value: Any,
    *,
    repo_dir: Optional[str | Path] = None,
) -> Tuple[str, Any, Path, List[str]]:
    """Set a project-scoped federation key atomically with D4/D8(b) guards and registry sync."""
    from agent_workflows import project_schema as _ps

    canon_key, peer_name = _parse_project_federation_key(key)
    if canon_key in ("federation", "federation.paths"):
        raise ConfigError(
            f"Cannot set container key '{canon_key}' directly. "
            "Use federation.name, federation.peers, federation.ref, or federation.paths.<name>."
        )

    repo_root, ctx, proj_json, local_json = _resolve_federation_config_files(repo_dir)

    # Machine-local binding: local.json federation.paths.<name>
    if peer_name is not None:
        if not isinstance(raw_value, (str, Path)) or not str(raw_value).strip():
            raise ConfigError(
                f"Invalid path value for '{canon_key}': expected a non-empty path."
            )
        path_val = str(raw_value).strip()
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in path_val):
            raise ConfigError(
                f"Invalid path value for '{canon_key}': control characters are not allowed."
            )
        if ".." in path_val.replace("\\", "/").split("/"):
            raise ConfigError(
                f"Invalid path value for '{canon_key}': path traversal '..' is not allowed."
            )

        raw_local = _read_json_mapping(local_json)
        if not raw_local:
            raw_local = {"schema_version": 2, "project_id": ctx.project_id}
        local_fed = raw_local.get("federation")
        fed_dict = dict(local_fed) if isinstance(local_fed, dict) else {}
        paths_dict = (
            dict(fed_dict["paths"]) if isinstance(fed_dict.get("paths"), dict) else {}
        )
        paths_dict[peer_name] = path_val
        fed_dict["paths"] = paths_dict
        raw_local["federation"] = fed_dict
        try:
            validated_local = _ps.parse_local_binding(raw_local)
        except ValueError as exc:
            raise ConfigError(str(exc))
        _write_json_mapping_atomic(local_json, validated_local.to_dict())
        return canon_key, path_val, local_json, []

    # Tracked project.json federation keys (D8(b) backend guard)
    _ensure_tracked_federation_backend(ctx)
    raw_proj = _read_json_mapping(proj_json)
    if not raw_proj:
        raw_proj = {
            "schema_version": 2,
            "preset": _ps.Preset.PRIVATE_TARGET.value,
            "delivery_mode": ctx.delivery_mode,
            "records_backend": ctx.records_backend,
        }

    existing_fed = raw_proj.get("federation")
    fed_dict = dict(existing_fed) if isinstance(existing_fed, dict) else {}
    warnings: List[str] = []

    if canon_key == "federation.name":
        if not isinstance(raw_value, str) or not _ps.validate_federation_name(
            raw_value.strip()
        ):
            raise ConfigError(
                f"Invalid federation.name {raw_value!r}: "
                "must be lowercase ASCII kebab-case (matching [a-z][a-z0-9-]*) (D4)."
            )
        new_name = raw_value.strip()
        fed_dict["name"] = new_name
        if "peers" not in fed_dict or not isinstance(fed_dict.get("peers"), list):
            fed_dict["peers"] = []
        raw_proj["federation"] = fed_dict
        try:
            validated_proj = _ps.parse_portable_policy(raw_proj)
        except ValueError as exc:
            raise ConfigError(str(exc))
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        warnings.extend(_sync_registry_federation_name(repo_root, ctx, new_name))
        return canon_key, new_name, proj_json, warnings

    # D4: federation.name is required before writing federation.peers or federation.ref
    if not fed_dict.get("name") or not _ps.validate_federation_name(
        fed_dict.get("name")
    ):
        raise ConfigError(
            f"Cannot set '{canon_key}' before federation.name is configured; "
            "set it first with: aw config set federation.name <name> (D4)."
        )

    if canon_key == "federation.peers":
        peers_list = _parse_federation_peers_list(raw_value)
        fed_dict["peers"] = peers_list
        raw_proj["federation"] = fed_dict
        try:
            validated_proj = _ps.parse_portable_policy(raw_proj)
        except ValueError as exc:
            raise ConfigError(str(exc))
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        return canon_key, peers_list, proj_json, []

    if canon_key == "federation.ref":
        ref_val = str(raw_value).strip() if isinstance(raw_value, str) else ""
        if not _ps.validate_federation_ref(ref_val):
            raise ConfigError(
                f"Invalid federation.ref {raw_value!r}: unsafe or malformed git ref."
            )
        fed_dict["ref"] = ref_val
        raw_proj["federation"] = fed_dict
        try:
            validated_proj = _ps.parse_portable_policy(raw_proj)
        except ValueError as exc:
            raise ConfigError(str(exc))
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        return canon_key, ref_val, proj_json, []

    raise ConfigError(f"Unknown project federation key '{key}'.")


def unset_project_federation_value(
    key: str, *, repo_dir: Optional[str | Path] = None
) -> Tuple[str, Path, List[str]]:
    """Unset a project-scoped federation key atomically with D4/D8(b) guards."""
    from agent_workflows import project_schema as _ps

    canon_key, peer_name = _parse_project_federation_key(key)
    if canon_key in ("federation", "federation.paths"):
        raise ConfigError(
            f"Cannot unset container key '{canon_key}' directly. "
            "Use federation.name, federation.peers, federation.ref, or federation.paths.<name>."
        )

    repo_root, ctx, proj_json, local_json = _resolve_federation_config_files(repo_dir)

    if peer_name is not None:
        if not local_json.is_file():
            return canon_key, local_json, []
        raw_local = _read_json_mapping(local_json)
        local_fed = raw_local.get("federation")
        if not isinstance(local_fed, dict):
            return canon_key, local_json, []
        paths_dict = local_fed.get("paths")
        if not isinstance(paths_dict, dict) or peer_name not in paths_dict:
            return canon_key, local_json, []
        new_paths = dict(paths_dict)
        new_paths.pop(peer_name, None)
        new_fed = dict(local_fed)
        if new_paths:
            new_fed["paths"] = new_paths
            raw_local["federation"] = new_fed
        else:
            new_fed.pop("paths", None)
            if new_fed:
                raw_local["federation"] = new_fed
            else:
                raw_local.pop("federation", None)
        validated_local = _ps.parse_local_binding(raw_local)
        _write_json_mapping_atomic(local_json, validated_local.to_dict())
        return canon_key, local_json, []

    _ensure_tracked_federation_backend(ctx)
    if not proj_json.is_file():
        return canon_key, proj_json, []
    raw_proj = _read_json_mapping(proj_json)
    existing_fed = raw_proj.get("federation")
    if not isinstance(existing_fed, dict):
        return canon_key, proj_json, []

    fed_dict = dict(existing_fed)
    warnings: List[str] = []

    if canon_key == "federation.name":
        existing_peers = fed_dict.get("peers")
        has_peers = isinstance(existing_peers, list) and len(existing_peers) > 0
        has_ref = bool(fed_dict.get("ref"))
        if has_peers or has_ref:
            raise ConfigError(
                "Cannot unset federation.name while federation.peers or federation.ref is still configured; "
                "unset them first (D4)."
            )
        raw_proj.pop("federation", None)
        validated_proj = _ps.parse_portable_policy(raw_proj)
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        warnings.extend(_sync_registry_federation_name(repo_root, ctx, ""))
        return canon_key, proj_json, warnings

    if canon_key == "federation.peers":
        fed_dict["peers"] = []
        raw_proj["federation"] = fed_dict
        validated_proj = _ps.parse_portable_policy(raw_proj)
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        return canon_key, proj_json, []

    if canon_key == "federation.ref":
        if "ref" not in fed_dict:
            return canon_key, proj_json, []
        fed_dict.pop("ref", None)
        raw_proj["federation"] = fed_dict
        validated_proj = _ps.parse_portable_policy(raw_proj)
        _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
        return canon_key, proj_json, []

    raise ConfigError(f"Unknown project federation key '{key}'.")


def add_project_federation_item(
    key: str, item_raw: str, *, repo_dir: Optional[str | Path] = None
) -> Tuple[str, List[str], bool, str, Path]:
    """Add a peer name to tracked ``federation.peers`` with D4 and D8(b) guards."""
    from agent_workflows import project_schema as _ps

    canon_key, _ = _parse_project_federation_key(key)
    if canon_key != "federation.peers":
        raise ConfigError(
            f"Cannot add item to '{canon_key}': only 'federation.peers' is a list."
        )
    peer = item_raw.strip()
    if not _ps.validate_federation_name(peer):
        raise ConfigError(
            f"Invalid federation peer name {peer!r}: "
            "must be lowercase ASCII kebab-case (matching [a-z][a-z0-9-]*) (D4)."
        )

    _, ctx, proj_json, _ = _resolve_federation_config_files(repo_dir)
    _ensure_tracked_federation_backend(ctx)
    raw_proj = _read_json_mapping(proj_json)
    existing_fed = raw_proj.get("federation")
    if not isinstance(existing_fed, dict) or not _ps.validate_federation_name(
        existing_fed.get("name")
    ):
        raise ConfigError(
            "Cannot add to 'federation.peers' before federation.name is configured; "
            "set it first with: aw config set federation.name <name> (D4)."
        )

    fed_dict = dict(existing_fed)
    peers_list = list(fed_dict.get("peers") or [])
    if peer in peers_list:
        return canon_key, peers_list, False, peer, proj_json

    peers_list.append(peer)
    fed_dict["peers"] = peers_list
    raw_proj["federation"] = fed_dict
    try:
        validated_proj = _ps.parse_portable_policy(raw_proj)
    except ValueError as exc:
        raise ConfigError(str(exc))
    _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
    return canon_key, peers_list, True, peer, proj_json


def remove_project_federation_item(
    key: str, item_raw: str, *, repo_dir: Optional[str | Path] = None
) -> Tuple[str, List[str], bool, str, Path]:
    """Remove a peer name from tracked ``federation.peers`` with D8(b) guard."""
    from agent_workflows import project_schema as _ps

    canon_key, _ = _parse_project_federation_key(key)
    if canon_key != "federation.peers":
        raise ConfigError(
            f"Cannot remove item from '{canon_key}': only 'federation.peers' is a list."
        )
    peer = item_raw.strip()

    _, ctx, proj_json, _ = _resolve_federation_config_files(repo_dir)
    _ensure_tracked_federation_backend(ctx)
    raw_proj = _read_json_mapping(proj_json)
    existing_fed = raw_proj.get("federation")
    if not isinstance(existing_fed, dict):
        return canon_key, [], False, peer, proj_json

    peers_list = list(existing_fed.get("peers") or [])
    if peer not in peers_list:
        return canon_key, peers_list, False, peer, proj_json

    kept = [p for p in peers_list if p != peer]
    fed_dict = dict(existing_fed)
    fed_dict["peers"] = kept
    raw_proj["federation"] = fed_dict
    validated_proj = _ps.parse_portable_policy(raw_proj)
    _write_json_mapping_atomic(proj_json, validated_proj.to_dict())
    return canon_key, kept, True, peer, proj_json


def is_project_federation_item_present(
    key: str, item_raw: str, *, repo_dir: Optional[str | Path] = None
) -> Tuple[str, bool, str]:
    """Check membership of a peer name in tracked ``federation.peers``."""
    canon_key, _ = _parse_project_federation_key(key)
    if canon_key != "federation.peers":
        raise ConfigError(
            f"Cannot check membership in '{canon_key}': only 'federation.peers' is a list."
        )
    peer = item_raw.strip()
    _, val, _ = get_project_federation_value(canon_key, repo_dir=repo_dir)
    peers_list = list(val) if isinstance(val, list) else []
    return canon_key, peer in peers_list, peer


def config_dir() -> Path:
    """Return the config directory, honoring AW_CONFIG_DIR, else XDG_CONFIG_HOME, else ~/.config.

    Precedence:
      1. ``$AW_CONFIG_DIR`` (names the directory itself; honored only when set, non-empty,
         absolute after ``expanduser()``, and not ``Path.home()``). A dedicated variable
         exists so runner containment can sandbox agent-workflows config without overriding
         ``XDG_CONFIG_HOME``, which would relocate opencode, gh, and git configuration.
      2. ``$XDG_CONFIG_HOME/agent-workflows``
      3. ``~/.config/agent-workflows``

    Never returns ``~/`` itself; always an absolute directory.
    """
    raw_override = os.environ.get(CONFIG_DIR_ENV)
    env_home = os.environ.get("HOME")
    homes = {Path.home()}
    if env_home and env_home.strip():
        homes.add(Path(env_home.strip()))
    if raw_override and raw_override.strip():
        candidate = Path(raw_override.strip()).expanduser()
        if candidate.is_absolute() and candidate not in homes:
            return candidate

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        base = Path(xdg).expanduser()
    else:
        home_dir = (
            Path(env_home.strip()) if (env_home and env_home.strip()) else Path.home()
        )
        base = home_dir / ".config"
    return base / _APP_DIR


def config_path() -> Path:
    """Return the full path to config.json."""

    return config_dir() / _CONFIG_NAME


def default_config() -> Dict[str, Any]:
    """Return a fresh, empty config at the current schema version."""

    return {
        "config_version": CONFIG_VERSION,
        "repos": {
            "search": [],
            "installed": [],
            "exclude": [],
            "ignore": [],
        },
        "defaults": {"backup": True, "prune": True},
    }


def _preserve_home(path: str) -> str:
    """Store an absolute path ``~``-preserved when it is under the home dir.

    ``/home/u/src`` -> ``~/src`` (portable); paths outside home are left absolute.
    """

    try:
        home = str(Path.home())
    except (RuntimeError, OSError):
        return path
    norm = os.path.normpath(path)
    if norm == home:
        return "~"
    prefix = home + os.sep
    if norm.startswith(prefix):
        rel = norm[len(prefix) :]
        # Store with forward slashes so the config is portable across OSes; both
        # os.path.expanduser and pathlib.Path accept "/" on Windows at expand-time.
        return "~/" + rel.replace(os.sep, "/")
    # Normalize separators in stored absolute paths too, for a portable, stable config.
    return norm.replace(os.sep, "/")


def expand_path(stored: str) -> Path:
    """Expand a stored path (``~`` and environment vars) at use-time.

    Handles the tilde and Windows-style ``%VAR%``/``$VAR`` via expandvars.
    """

    return Path(os.path.expandvars(os.path.expanduser(stored)))


def _coerce_repo_list(subkey: str, value: Any) -> Optional[List[str]]:
    """Coerce one ``repos.*`` list value, or return None when it is not a list.

    Path-typed subkeys are stored ``~``-preserved; ``ignore`` holds plain fnmatch globs.
    """

    if not isinstance(value, list):
        return None
    if subkey == "ignore":
        return [str(v) for v in value]
    return [_preserve_home(str(v)) for v in value]


def normalize(config: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce an arbitrary mapping into a valid config, dropping unknown keys (R-5).

    Accepts EITHER the v2 nested shape or the legacy v1 flat shape and always returns the
    nested shape. Missing keys are filled from defaults; list values are coerced to lists of
    ``~``-preserved strings; ``defaults`` keeps only the allowed boolean keys.

    Migration (E-02) is decided by the SHAPE of ``repos``, not by ``config_version``, so a
    hand-edited file carrying a stale version still migrates. A legacy flat key is honored ONLY
    when its nested counterpart is absent, which makes the migration idempotent and keeps a
    partially migrated file from double-applying or losing the newer value.
    """

    out = default_config()
    if not isinstance(config, dict):
        return out

    raw_repos = config.get("repos")
    nested: Dict[str, Any] = raw_repos if isinstance(raw_repos, dict) else {}
    for subkey in _ALLOWED_REPOS_KEYS:
        coerced = _coerce_repo_list(subkey, nested.get(subkey))
        if coerced is not None:
            out["repos"][subkey] = coerced

    # Legacy v1 flat keys migrate in only where the nested counterpart is absent.
    for legacy_key, subkey in _LEGACY_KEY_MAP.items():
        if legacy_key == "repos" and not isinstance(raw_repos, list):
            # v2 `repos` is the mapping handled above; only a LIST is the v1 allowlist.
            continue
        if subkey in nested:
            continue
        coerced = _coerce_repo_list(subkey, config.get(legacy_key))
        if coerced is not None:
            out["repos"][subkey] = coerced

    defaults = config.get("defaults")
    if isinstance(defaults, dict):
        for k in _ALLOWED_DEFAULT_KEYS:
            spec = CONFIG_SCHEMA.get(f"defaults.{k}")
            raw_val = defaults.get(k)
            if spec is None or raw_val is None:
                continue
            if spec.type_name == "bool" and isinstance(raw_val, bool):
                out["defaults"][k] = raw_val
            elif spec.type_name == "str" and isinstance(raw_val, str):
                val_str = raw_val.strip().lower()
                if spec.allowed_values is None or val_str in spec.allowed_values:
                    out["defaults"][k] = val_str

    aw_home_val = config.get("aw_home")
    if isinstance(aw_home_val, str) and aw_home_val.strip():
        out["aw_home"] = _preserve_home(aw_home_val.strip())

    # `color_depth` survives normalization ONLY when it is one of the accepted tiers. An
    # out-of-enum value (reachable only by hand-editing past `set_config_value`'s refusal) is
    # DROPPED rather than kept or raised, which is the same fail-open direction
    # `term._configured_color_depth` takes: a presentation preference must never be the reason a
    # command cannot load its config. It is absent from `default_config()` on purpose, so "unset"
    # is a real state distinct from "pinned", and detection stays the default path.
    depth_val = config.get("color_depth")
    if isinstance(depth_val, str) and depth_val.strip().lower() in COLOR_DEPTH_VALUES:
        out["color_depth"] = depth_val.strip().lower()

    bell_val = config.get("bell")
    if isinstance(bell_val, bool):
        out["bell"] = bell_val

    title_style_val = config.get("title_style")
    if (
        isinstance(title_style_val, str)
        and title_style_val.strip().lower() in TITLE_STYLE_VALUES
    ):
        out["title_style"] = title_style_val.strip().lower()

    # config_version is managed by migrate(); keep the current version on write.
    out["config_version"] = CONFIG_VERSION

    # `_ALLOWED_TOP_KEYS` is the ACTUAL final allowlist (R-5), applied unconditionally rather
    # than relied on implicitly: `out` is built from `default_config()`, so today nothing can
    # slip through, but this keeps that guarantee true if a future edit adds a key to
    # `default_config()` without allowlisting it. Not an assert, which `-O` would strip.
    return {key: value for key, value in out.items() if key in _ALLOWED_TOP_KEYS}


def get_color_depth(cfg: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Return the user's PINNED color depth, or ``None`` when unset or unreadable.

    THE ONE READER of the ``color_depth`` pin, called by ``term.resolve_color_depth``'s pin rung.
    It returns ``None`` (never raises, never a default tier) for every failure mode, because the
    caller is a STYLING decision: the correct response to an unreadable config is to fall through
    to detection, not to crash a command or to force a tier the user did not ask for.

    Note what this function deliberately does NOT do: it does not consult ``NO_COLOR`` and it does
    not decide whether color is on at all. Those sit ABOVE the pin in R9.3a.2's precedence chain and
    belong to ``term``; a config reader that second-guessed them would be a second definition of the
    color decision.
    """

    try:
        source = load() if cfg is None else cfg
    except Exception:
        return None
    if not isinstance(source, dict):
        return None
    value = source.get("color_depth")
    if not isinstance(value, str):
        return None
    token = value.strip().lower()
    return token if token in COLOR_DEPTH_VALUES else None


def get_bell(cfg: Optional[Dict[str, Any]] = None) -> Optional[bool]:
    """Return the user's configured terminal bell preference, or ``None`` when unset/unreadable.

    Fail-open reader parallel to :func:`get_color_depth`. ``term.should_bell`` treats ``None``
    as enabled (the default) and layers ``--bell`` / ``--no-bell`` above this setting.
    """

    try:
        source = load() if cfg is None else cfg
    except Exception:
        return None
    if not isinstance(source, dict):
        return None
    value = source.get("bell")
    return value if isinstance(value, bool) else None


def get_title_style(cfg: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Return the user's configured runner title style, or ``None`` when unset/unreadable.

    Fail-open reader parallel to :func:`get_color_depth`. ``tab_status.resolve_title_style``
    treats ``None`` as ``"medium"`` (the default) and layers ``--title-style`` above this.
    """

    try:
        source = load() if cfg is None else cfg
    except Exception:
        return None
    if not isinstance(source, dict):
        return None
    value = source.get("title_style")
    if not isinstance(value, str):
        return None
    token = value.strip().lower()
    return token if token in TITLE_STYLE_VALUES else None


def get_aw_home(explicit_flag: Optional[str] = None) -> Tuple[Path, str]:
    """Resolve effective AW_HOME and explain the source without side effects (spec Section 7.1).

    Precedence:
      1. explicit_flag (--aw-home flag)
      2. AW_HOME environment variable
      3. saved user config value (config.json)
      4. built-in default (~/.aw)
    """
    from agent_workflows.project_context import _resolve_effective_aw_home

    aw_home_abs, _, detail = _resolve_effective_aw_home(aw_home=explicit_flag)
    return Path(aw_home_abs), detail


def config_version_of(config: Any) -> int:
    """Return a config mapping's declared ``config_version``, defaulting to 1.

    A missing or non-integer version is treated as the original schema version 1, which is
    what an un-versioned hand-written file effectively is. ``bool`` is rejected because it is
    an ``int`` subclass and a ``true`` there is a typo, not a version.
    """

    if not isinstance(config, dict):
        return CONFIG_VERSION
    raw = config.get("config_version")
    if isinstance(raw, bool) or not isinstance(raw, int):
        return 1
    return raw


def is_future_version(config: Any) -> bool:
    """True when the config was written by a NEWER aw than this one (E-03).

    Such a config must never be normalized-and-written: ``normalize()`` rebuilds from
    ``default_config()`` and drops keys it does not recognize, so persisting the result would
    silently destroy settings this version cannot see, including ``repos.exclude``, the
    never-install blocklist that guards ``aw install``.
    """

    return config_version_of(config) > CONFIG_VERSION


def migrate(config: Dict[str, Any]) -> Dict[str, Any]:
    """Migrate an older-versioned config forward to the current schema.

    Version 1 (flat repository keys) migrates into version 2 (the nested ``repos`` mapping)
    inside ``normalize()``, which keys the migration on shape so an unversioned or
    stale-versioned file is handled too. A config from a FUTURE version is returned UNCHANGED
    rather than normalized, so nothing is dropped; ``save()`` then refuses to overwrite it.
    Future versions add ordered upgrade steps here.
    """

    if is_future_version(config):
        return config
    return normalize(config)


def load() -> Dict[str, Any]:
    """Load the config, returning a fresh default if none exists or it is unreadable.

    Normally returns a normalized config (unknown/sensitive keys dropped, R-5). A config
    written by a NEWER aw is returned as-is (passthrough) so its settings are visible rather
    than silently emptied; ``save()`` refuses to write over it (E-03).
    """

    path = config_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_config()
    return migrate(raw)


def save(config: Dict[str, Any]) -> Path:
    """Atomically write the config (normalized) and return its path.

    Creates the config directory as needed. Never writes under ``~/`` directly. Uses a
    temp file in the same directory + ``os.replace`` so a crash mid-write cannot corrupt
    an existing config.

    Fails closed (E-03) when the config in hand, or the file already on disk, declares a
    ``config_version`` newer than this aw understands: refusing to write is strictly safer
    than normalizing an unknown shape and destroying settings this version cannot see.
    """

    path = config_path()

    if is_future_version(config):
        raise ConfigError(
            f"Refusing to write {path}: the configuration in memory declares "
            f"config_version {config_version_of(config)}, but this aw understands up to "
            f"{CONFIG_VERSION}. Nothing was changed. Upgrade aw "
            "(for example 'pip install --upgrade agent-workflows') to manage this config."
        )

    if path.is_file():
        try:
            on_disk = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            on_disk = None
        if is_future_version(on_disk):
            raise ConfigError(
                f"Refusing to overwrite {path}: it was written by a newer aw "
                f"(config_version {config_version_of(on_disk)}; this aw understands up to "
                f"{CONFIG_VERSION}). Nothing was changed. Upgrade aw "
                "(for example 'pip install --upgrade agent-workflows') to manage this config."
            )

    path.parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(normalize(config), indent=2, sort_keys=True) + "\n"

    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".config.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, str(path))
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return path


def repo_setting(config: Dict[str, Any], subkey: str) -> List[str]:
    """Return one ``repos.*`` list from a config mapping, or [] when absent/malformed.

    The single read path for the nested layout, so callers never index the raw mapping and a
    hand-broken config degrades to empty rather than raising.
    """

    repos = config.get("repos")
    if not isinstance(repos, dict):
        return []
    value = repos.get(subkey)
    return list(value) if isinstance(value, list) else []


def set_repo_setting(
    config: Dict[str, Any], subkey: str, values: Sequence[str]
) -> Dict[str, Any]:
    """Write one ``repos.*`` list into a config mapping in place and return it.

    The single write path for the nested layout, so callers never have to create or repair the
    ``repos`` container themselves. Raises on an unknown subkey rather than writing a key that
    ``normalize()`` would silently drop on save.
    """

    if subkey not in _ALLOWED_REPOS_KEYS:
        allowed = ", ".join(sorted(_ALLOWED_REPOS_KEYS))
        raise ConfigError(f"Unknown repos subkey '{subkey}'. Allowed keys: {allowed}.")
    repos = config.get("repos")
    if not isinstance(repos, dict):
        repos = {}
        config["repos"] = repos
    repos[subkey] = list(values)
    return config


def is_configured() -> bool:
    """True if a config file exists with at least one search root or installed repo.

    Tests the nested LISTS, never the ``repos`` container: the default mapping is a non-empty
    dict, so a container truthiness check would report every brand-new user as configured and
    suppress the smart-default setup path.
    """

    if not config_path().is_file():
        return False
    cfg = load()
    return bool(repo_setting(cfg, "search") or repo_setting(cfg, "installed"))


def expanded_search_roots(config: Dict[str, Any]) -> List[Path]:
    """Return the config's search roots (``repos.search``) expanded to absolute Paths."""

    return [expand_path(p) for p in repo_setting(config, "search")]


def expanded_repos(config: Dict[str, Any]) -> List[Path]:
    """Return the config's repo allowlist (``repos.installed``) expanded to absolute Paths."""

    return [expand_path(p) for p in repo_setting(config, "installed")]


def ignore_patterns(config: Dict[str, Any]) -> List[str]:
    """Return the config's discovery noise globs (``repos.ignore``) as plain strings.

    These are fnmatch globs, never paths, so they are returned unexpanded.
    """

    return repo_setting(config, "ignore")


def expanded_excludes(config: Dict[str, Any]) -> List[str]:
    """Return the config's ``repos.exclude`` entries with ``~``/vars expanded, as strings.

    Entries may be absolute repo paths OR fnmatch globs (a deliberate NEVER-install
    blocklist), so this returns expanded STRINGS (not resolved ``Path`` objects) suitable
    for both exact-path comparison and ``fnmatch`` matching by the discovery/install guard.
    A leading ``~`` (or ``$VAR``) is expanded; a glob with no ``~`` is returned unchanged.
    """

    out: List[str] = []
    for e in repo_setting(config, "exclude"):
        raw = str(e)
        expanded = os.path.expandvars(os.path.expanduser(raw))
        # An entry that expansion CHANGED is a path: normalize it so `~/src/x` does not come back
        # with mixed separators on Windows (a backslash home joined to `/src/x`). An unexpanded entry is left
        # byte-for-byte, since it may be an fnmatch glob.
        out.append(os.path.normpath(expanded) if expanded != raw else raw)
    return out


# --------------------------------------------------------------------------------------
# ipddeps Order 75zec-yag10 (spec 76hik-sih74 2.11): the ONE dependency-schema cutover marker.
#
# Recorded in the COMMITTED, portable project policy (`.aw/config/project.json`) as the
# `dependency_schema_cutover` key. It is read here (not via the XDG user config, which drops
# unknown keys) with a fail-open default: an ABSENT or unreadable marker means "no cutover in
# effect", so EVERY existing plan is grandfathered and the corpus is NEVER mass-failed. When the
# marker IS set, only IPDs authored on/after its `date` (YYYY-MM-DD) must carry a resolved
# Item-Dependencies statement; older plans stay grandfathered (advisory).
# --------------------------------------------------------------------------------------

DEPENDENCY_SCHEMA_CUTOVER_KEY = "dependency_schema_cutover"
CUTOVERS_KEY = "cutovers"

# ---- TWO DIFFERENT DATES, AND CONFUSING THEM IS THE RECURRING MISTAKE ----------------------------
#
# Written out because the distinction has now cost two review round trips (most recently plan `90noc-joc23`
# OQ-03, 2026-09-21, which was escalated to the maintainer as a contradiction and turned out not to be
# one). A cutover involves TWO dates that look alike and are not the same quantity:
#
#   1. THE FEATURE INTRODUCTION DATE - the value in this dict. It is a fact about THE TOOLKIT: "the
#      rule began to exist on this date." It is the SAME for every repository, it is history rather
#      than policy, and it CANNOT be discovered at runtime - no repository contains a record of when
#      some other codebase gained a rule. That is precisely why it is hardcoded here.
#
#   2. THE ENFORCEMENT BOUNDARY - the value stamped into `.aw/config/project.json` under
#      `cutovers.<feature>`. It is a fact about ONE REPOSITORY: "artifacts older than this are
#      grandfathered HERE." It DIFFERS per repository and it is what `check`/`lint` actually read to
#      pick the `error` tier over the advisory one.
#
# DATE 1 IS THE INPUT TO A SEARCH, NOT THE BOUNDARY, which is the part that gets misread.
# `_find_install_history_cutover` walks the target repo's `installs.jsonl` and returns the FIRST
# install at or after date 1; that RESULT becomes date 2. Worked example from this very repository:
# `spec_id6` is introduced at `2026-08-28` here, while this repo's stamped boundary is `2026-08-29`,
# because that is when this repo first installed a toolkit carrying the rule. A repository that first
# installed in October gets an October boundary from the identical `2026-08-28`.
#
# SO "the cutover must not be a hardcoded calendar date, it must be stamped into project.json
# dynamically" IS SATISFIED by adding an entry here. The enforcement boundary remains dynamic and
# per-repository; registration only supplies the one fact that cannot be computed.
#
# WHAT GOES WRONG IF YOU DO NOT REGISTER A FEATURE: `resolve_cutover_date` falls through to its
# tier-3 fail-open `None`, so the `error` tier is unreachable and the rule ships as DECORATION - it
# warns forever and never refuses. `check_engine.CARRIER_CUTOVER_DATE`'s own comment records this same
# exposure in the opposite direction.
#
# AND WHAT GOES WRONG IF YOU "FIX" THIS BY STAMPING THE CURRENT INSTALL DATE INSTEAD (rejected as
# option (b) of `90noc-joc23` OQ-03): the boundary becomes TODAY for every existing repository, which
# permanently grandfathers every artifact that already violates the new rule. The install-history
# search exists specifically to avoid that, so replacing it with "now" is strictly worse than the
# hardcoded date it removes, not merely more literal.
#
# TO ADD A FEATURE: put its introduction date here, and let `sync_cutovers_on_install` stamp the
# per-repo boundary. Do not invent a second mechanism; three shipped features use this one.
KNOWN_FEATURE_CUTOVERS: Dict[str, str] = {
    "spec_id6": "2026-08-28",
    "dependency_schema": "2026-09-01",
    "carrier_obligations": "2026-09-19",
    # setidlen `90noc-joc23` E-02. Registered per OQ-03's maintainer resolution (option (a)): the value
    # here is the FEATURE INTRODUCTION date (date 1 above), never the enforcement boundary, so the
    # directive "the cutover must be stamped into project.json dynamically" is satisfied by this
    # registration rather than violated by it. Leaving it OUT is the failure mode the block comment
    # above names: `resolve_cutover_date` would fail open to `None` forever, the `error` tier would
    # be unreachable, and the length rule would ship as decoration.
    "setid_length": "2026-09-23",
    # promptid6 `76pux-ber13` E-03. The prompts id6-in-filename adoption, the exact twin of `spec_id6`
    # above. Registered for the reason the block comment gives: WITHOUT the entry
    # `resolve_cutover_date` falls through to its tier-3 `None` in any repository that has not hand
    # written the key, and `check_engine._prompt_requires_id6` would then lean on its module fallback
    # forever instead of a per-repo stamped boundary. The value is the FEATURE INTRODUCTION date, not
    # the enforcement boundary; `sync_cutovers_on_install` stamps the per-repo boundary from it.
    "prompt_id6": "2026-09-21",
    # walkthroughid6 `68bub-ret15` E-03. The walkthroughs id6-in-filename adoption, the exact twin of
    # `prompt_id6` and `spec_id6` above. Registered for the reason the block comment gives: WITHOUT
    # the entry `resolve_cutover_date` falls through to its tier-3 `None` in any repository that has
    # not hand written the key, and `check_engine._walkthrough_requires_id6` would then lean on its
    # module fallback forever instead of a per-repo stamped boundary. The value is the FEATURE
    # INTRODUCTION date, not the enforcement boundary; `sync_cutovers_on_install` stamps the per-repo
    # boundary from it.
    "walkthrough_id6": "2026-09-27",
    # gateatrest `69cey-kep21` E-01: release-gate close backstop at-rest whole-tree arm. Registered
    # for the reason the block comment gives: WITHOUT the entry `resolve_cutover_date` falls
    # through to its tier-3 `None` in any repository that has not hand written the key, and
    # `check_engine.check_release_gate_consistency`'s at-rest arm would skip every item.
    # The value is the FEATURE INTRODUCTION date, not the enforcement boundary;
    # `sync_cutovers_on_install` stamps the per-repo boundary from it.
    "release_gate_at_rest": "2026-10-01",
    # gradcover `61faj-cof29` E-04: graduation completeness check. Registered for the reason the block comment
    # gives: WITHOUT the entry `resolve_cutover_date` falls through to its tier-3 `None` in any
    # repository that has not hand written the key, and `check_engine.check_graduation_incomplete`
    # would skip every item. The value is the FEATURE INTRODUCTION date, not the enforcement boundary;
    # `sync_cutovers_on_install` stamps the per-repo boundary from it.
    "graduation_ready": "2026-10-06",
    # reqids `49cod-cab33` E-06 / spec `72wad-nit19` Section 5.1. Registered per the block comment above:
    # the value here is the FEATURE INTRODUCTION date, never the enforcement boundary;
    # `sync_cutovers_on_install` stamps the per-repo boundary from it.
    # Leaving it OUT is the failure mode the block comment above names: `resolve_cutover_date`
    # would fail open to `None` forever in any repository without a stamped key or install history,
    # and `spec_plan_trace` would grandfather every spec forever (the decoration mode).
    "spec_requirement_ids": "2026-10-01",
    # legacyfin `60vux-heg35` E-01. `aw ipd begin` and its receipt shipped 2026-08-24 (94f36a10b). A plan
    # approved before this repo's boundary could not have been begun, so finalize derives its
    # baseline from git instead of refusing it; after the boundary a missing receipt is a skipped
    # step and needs `--without-receipt REASON`. See `plan_predates_cutover`.
    "ipd_begin_receipt": "2026-08-24",
    # legacyfin `60vux-heg35` E-01. The plan format reached its current required set on 2026-10-08, when
    # `IPD-M113` made `Readiness` required (the newest of the required fields and headings). A pending
    # plan dated before this repo's boundary gets the reduced legacy check in `ipd_lint.lint_file`.
    "ipd_plan_format": "2026-10-08",
    # artifact-ids `77wuy-hek50` E-02 / spec `76yeh-wib20` R2.6. Registered per the block comment above:
    # the value here is the FEATURE INTRODUCTION date, never the enforcement boundary;
    # `sync_cutovers_on_install` stamps the per-repo boundary into `.aw/config/project.json`
    # under `cutovers.mnemonic_setid`, and `resolve_cutover_date(repo_root, "mnemonic_setid", ...)`
    # fails open when unstamped so no second cutover stamper is introduced.
    "mnemonic_setid": "2026-12-04",
    # retorphan `99xak-miq88` E-03 / backlog `93cak-vah64`: superseded gate-only release-gate drop
    # check. Registered per the block comment above: the value here is the FEATURE INTRODUCTION
    # date, never the enforcement boundary; `sync_cutovers_on_install` stamps the per-repo
    # boundary into `.aw/config/project.json` under `cutovers.retired_plan_gate`, and
    # `resolve_cutover_date(repo_root, "retired_plan_gate", compact=True)` fails open to `None`
    # when unstamped so historical superseded plans are not flagged retroactively.
    "retired_plan_gate": "2026-12-19",
    # oqv2scaffold `54suy-gox90` E-01 / backlog `28wet-toy35`: enforce structured `aw.question/v2`
    # open questions and reject non-human (`executor`/`agent`) owners on post-cutover plans
    # (`IPD-Q503`). Registered per the block comment above: the value here is the FEATURE
    # INTRODUCTION date, never the enforcement boundary; `sync_cutovers_on_install` stamps the
    # per-repo boundary into `.aw/config/project.json` under `cutovers.open_questions_v2`, and
    # `resolve_cutover_date(repo_root, "open_questions_v2", compact=True)` fails open to `None`
    # when unstamped so pre-cutover plans and unstamped repositories remain grandfathered.
    "open_questions_v2": "2026-12-31",
}


def plan_predates_cutover(
    repo_root: "os.PathLike[str] | str", feature: str, date: Optional[str]
) -> bool:
    """True iff ``date`` is strictly earlier than this repository's stamped ``feature`` cutover.

    THE ONE legacy predicate the finalize receipt gate, the lint format gate and the `aw commit`/`aw
    test` warning share, so they cannot disagree about whether a plan is legacy. FAIL CLOSED: an
    unresolvable cutover or an unparseable date is NOT legacy, so a repository that never stamped the
    boundary keeps the strict behavior rather than silently exempting everything.

    ``date`` accepts ``YYYY-MM-DD``, ``YYYYMMDD`` or a git ISO timestamp (its date prefix is used).
    """

    if not date:
        return False
    raw = str(date).strip()
    m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})", raw)
    if not m:
        return False
    compact = "".join(m.groups())
    try:
        cutover = resolve_cutover_date(repo_root, feature, compact=True)
    except Exception:
        return False
    if not cutover:
        return False
    return compact < cutover


def _format_date(date_str: str, compact: bool = True) -> str:
    """Format a date string (ISO YYYY-MM-DD or timestamp or compact YYYYMMDD)."""
    clean = date_str.split("T")[0].strip()
    digits = clean.replace("-", "")
    if len(digits) >= 8:
        yyyy = digits[:4]
        mm = digits[4:6]
        dd = digits[6:8]
        if compact:
            return f"{yyyy}{mm}{dd}"
        return f"{yyyy}-{mm}-{dd}"
    return date_str


def _find_install_history_cutover(
    repo_root: Path,
    feature: str,
    *,
    aw_home: Optional["os.PathLike[str] | str"] = None,
) -> Optional[str]:
    """Find the first install date in installs.jsonl on or after the feature introduction."""
    intro_date = KNOWN_FEATURE_CUTOVERS.get(feature)
    if not intro_date:
        return None
    intro_compact = _format_date(intro_date, compact=True)

    from agent_workflows.project_context import (
        checkout_main_root,
        resolve_project_context,
    )

    history_paths = [
        repo_root / ".aw" / "state" / "durable" / "history" / "installs.jsonl",
        repo_root / ".aw" / "state" / "history" / "installs.jsonl",
    ]
    primary_root = checkout_main_root(repo_root)
    if primary_root is not None:
        try:
            if primary_root.resolve() != repo_root.resolve():
                history_paths.extend(
                    [
                        primary_root
                        / ".aw"
                        / "state"
                        / "durable"
                        / "history"
                        / "installs.jsonl",
                        primary_root / ".aw" / "state" / "history" / "installs.jsonl",
                    ]
                )
        except OSError:
            pass

    entries: List[str] = []
    for hpath in history_paths:
        if hpath.is_file():
            try:
                for line in hpath.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                        ts = record.get("timestamp") or record.get("last_installed_at")
                        if isinstance(ts, str) and ts.strip():
                            entries.append(ts.strip())
                    except Exception:
                        continue
            except OSError:
                pass
            if entries:
                break

    if not entries:
        try:
            ctx = resolve_project_context(
                target_repo=str(repo_root),
                aw_home=str(aw_home) if aw_home is not None else None,
            )
            dur_class = ctx.physical_classes.get("state_durable")
            if dur_class:
                home_hist = Path(dur_class) / "history" / "installs.jsonl"
                if home_hist.is_file():
                    try:
                        for line in home_hist.read_text(encoding="utf-8").splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                record = json.loads(line)
                                ts = record.get("timestamp") or record.get(
                                    "last_installed_at"
                                )
                                if isinstance(ts, str) and ts.strip():
                                    entries.append(ts.strip())
                            except Exception:
                                continue
                    except OSError:
                        pass
        except Exception:
            pass

    if not entries:
        return None

    # Sort timestamps chronologically
    sorted_dates = sorted(set(_format_date(e, compact=True) for e in entries))
    for d in sorted_dates:
        if d >= intro_compact:
            return d
    return None


def resolve_cutover_date(
    repo_root: "os.PathLike[str] | str",
    feature: str,
    compact: bool = True,
    *,
    aw_home: Optional["os.PathLike[str] | str"] = None,
) -> Optional[str]:
    """Resolve the cutover date for a feature in the target repository.

    Precedence:
    (1) `.aw/config/project.json` under `cutovers.<feature>` or legacy keys.
    (2) target repository install history in `installs.jsonl` matching the install that introduced the feature.
    (3) fail-open `None`.
    """
    root = Path(repo_root)
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(root, aw_home=aw_home) / "project.json"
    data: Dict[str, Any] = {}
    if project_file.is_file():
        try:
            parsed = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                data = parsed
        except (OSError, ValueError):
            data = {}

    # (1) Check cutovers.<feature>
    cutovers = data.get(CUTOVERS_KEY)
    if isinstance(cutovers, dict) and feature in cutovers:
        val = cutovers[feature]
        if isinstance(val, dict):
            val = val.get("date")
        if isinstance(val, str) and val.strip():
            return _format_date(val.strip(), compact=compact)

    # Legacy fallback for dependency_schema
    if feature == "dependency_schema" and DEPENDENCY_SCHEMA_CUTOVER_KEY in data:
        marker = data[DEPENDENCY_SCHEMA_CUTOVER_KEY]
        date = None
        if isinstance(marker, dict):
            date = marker.get("date")
        elif isinstance(marker, str):
            date = marker
        if isinstance(date, str) and date.strip():
            return _format_date(date.strip(), compact=compact)

    # (2) Check install history
    hist_cutover = _find_install_history_cutover(root, feature, aw_home=aw_home)
    if hist_cutover:
        return _format_date(hist_cutover, compact=compact)

    # (3) Fail-open None
    return None


def plan_cutovers_update(
    repo_root: "os.PathLike[str] | str",
    data: Dict[str, Any],
    *,
    install_timestamp: Optional[str] = None,
    aw_home: Optional["os.PathLike[str] | str"] = None,
) -> Tuple[Dict[str, Any], bool]:
    """Compute updated ``project.json`` data with missing cutovers stamped, without writing to disk.

    Returns ``(updated_data, modified)`` on a copy of ``data``.
    """
    root = Path(repo_root)
    updated: Dict[str, Any] = dict(data)
    raw_cutovers = updated.get(CUTOVERS_KEY)
    if isinstance(raw_cutovers, dict):
        cutovers: Dict[str, Any] = dict(raw_cutovers)
        updated[CUTOVERS_KEY] = cutovers
    else:
        cutovers = {}
        updated[CUTOVERS_KEY] = cutovers

    now_iso = _format_date(
        install_timestamp or time.strftime("%Y-%m-%d", time.gmtime()), compact=False
    )
    modified = False

    for feature, _intro_date in KNOWN_FEATURE_CUTOVERS.items():
        if feature not in cutovers or not cutovers[feature]:
            legacy_date = None
            if (
                feature == "dependency_schema"
                and DEPENDENCY_SCHEMA_CUTOVER_KEY in updated
            ):
                marker = updated[DEPENDENCY_SCHEMA_CUTOVER_KEY]
                if isinstance(marker, dict):
                    legacy_date = marker.get("date")
                elif isinstance(marker, str):
                    legacy_date = marker

            if legacy_date:
                cutovers[feature] = _format_date(legacy_date, compact=False)
                modified = True
            else:
                hist_date = _find_install_history_cutover(
                    root, feature, aw_home=aw_home
                )
                if hist_date:
                    cutovers[feature] = _format_date(hist_date, compact=False)
                    modified = True
                else:
                    cutovers[feature] = now_iso
                    modified = True

    return updated, modified


def sync_cutovers_on_install(
    repo_root: "os.PathLike[str] | str",
    install_timestamp: Optional[str] = None,
    aw_home: Optional["os.PathLike[str] | str"] = None,
) -> Dict[str, str]:
    """Stamp missing cutover dates into `.aw/config/project.json` during install or update.

    Preserves existing dates so a subsequent install/update never alters previously established
    cutover boundaries.
    """
    root = Path(repo_root)
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(root, aw_home=aw_home) / "project.json"
    data: Dict[str, Any] = {}
    if project_file.is_file():
        try:
            parsed = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                data = parsed
        except (OSError, ValueError):
            data = {}

    if not data and not project_file.exists():
        return {}

    updated, modified = plan_cutovers_update(
        root,
        data,
        install_timestamp=install_timestamp,
        aw_home=aw_home,
    )

    if modified:
        project_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_project = project_file.with_name(".tmp_project.json")
        with open(tmp_project, "w", encoding="utf-8", newline="\n") as f:
            json.dump(updated, f, indent=2)
            f.write("\n")
        os.replace(tmp_project, project_file)

    cutovers = updated.get(CUTOVERS_KEY, {})
    return (
        {k: str(v) for k, v in cutovers.items()} if isinstance(cutovers, dict) else {}
    )


def read_dependency_schema_cutover(
    repo_root: "os.PathLike[str] | str",
) -> Optional[Dict[str, Any]]:
    """Return the dependency-schema cutover marker dict from `.aw/config/project.json`, or None.

    The marker (when present) is a small object like ``{"date": "2026-09-01", "commit": "<sha>"}``.
    Fail-open: any read/parse error, a missing file, or a missing key returns None (no cutover ->
    grandfather everything). Pure read; never writes.
    """
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    # Check new cutovers section first
    cutovers = data.get(CUTOVERS_KEY)
    if isinstance(cutovers, dict) and "dependency_schema" in cutovers:
        val = cutovers["dependency_schema"]
        if isinstance(val, dict):
            return val
        if isinstance(val, str) and val.strip():
            return {"date": _format_date(val.strip(), compact=False)}
    marker = data.get(DEPENDENCY_SCHEMA_CUTOVER_KEY)
    if isinstance(marker, dict):
        return marker
    # Tolerate a bare date string for convenience.
    if isinstance(marker, str) and marker.strip():
        return {"date": marker.strip()}
    return None


def dependency_cutover_date(repo_root: "os.PathLike[str] | str") -> Optional[str]:
    """Return the cutover `date` (YYYY-MM-DD) if a marker is set, else None (no cutover)."""
    resolved = resolve_cutover_date(repo_root, "dependency_schema", compact=False)
    if resolved:
        return resolved
    marker = read_dependency_schema_cutover(repo_root)
    if marker is None:
        return None
    date = marker.get("date")
    return date if isinstance(date, str) and date.strip() else None


# --------------------------------------------------------------------------------------
# revgate Order 01 (57mir-sis78) E-05: the ONE review-findings gate threshold.
#
# Recorded in the COMMITTED, portable project policy (`.aw/config/project.json`) as the
# `review_findings_gate` key, read HERE and not via the XDG user config (which drops unknown keys).
# Shape `{"block_at": "high"}`, with a bare string tolerated for convenience. Deliberately NOT
# registered in `CONFIG_SCHEMA`: `project_schema.parse_portable_policy` preserves unknown keys in
# `unknown_fields` and writes them BACK on serialization, so the key round-trips safely, and the
# `dependency_schema_cutover` precedent above is likewise absent from the schema.
#
# THE DEFAULT DIVERGES FROM THAT PRECEDENT ON PURPOSE (maintainer decision, 2026-08-29). The cutover
# marker is fail-OPEN (absent means "no cutover, grandfather everything"); this key is fail-CLOSED:
# an ABSENT key means the gate is ACTIVE at `high`, so a repo gets the protection without having to
# opt in. Opting OUT is explicit, via `{"block_at": "off"}`.
# --------------------------------------------------------------------------------------

REVIEW_FINDINGS_GATE_KEY = "review_findings_gate"

#: Legal `block_at` values: a severity from `review_findings.SEVERITIES`, or `off` to disable.
REVIEW_GATE_THRESHOLDS = ("medium", "high", "blocker", "off")

#: The threshold in force when the key is absent, unreadable, or malformed (fail-CLOSED at `high`).
REVIEW_GATE_DEFAULT = "high"


def read_review_findings_gate(
    repo_root: "os.PathLike[str] | str",
) -> Optional[Dict[str, Any]]:
    """Return the `review_findings_gate` object from `.aw/config/project.json`, or None if unset.

    Never raises: a missing file, unparseable JSON, or a missing key returns None (the caller then
    applies :data:`REVIEW_GATE_DEFAULT`). A bare string is tolerated and normalized to
    ``{"block_at": <string>}``.
    """
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    raw = data.get(REVIEW_FINDINGS_GATE_KEY)
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        return {"block_at": raw.strip()}
    return None


def findings_gate_threshold(repo_root: "os.PathLike[str] | str") -> str:
    """Return the effective gate threshold: one of :data:`REVIEW_GATE_THRESHOLDS`.

    Falls back to :data:`REVIEW_GATE_DEFAULT` (``high``) when the key is absent OR carries a value
    outside the vocabulary. A typo therefore lands on the SAFE side (still gating) rather than
    silently disabling the gate, which is the whole point of a fail-closed default; only an explicit,
    correctly spelled ``off`` disables it.
    """
    marker = read_review_findings_gate(repo_root)
    if marker is None:
        return REVIEW_GATE_DEFAULT
    value = marker.get("block_at")
    if not isinstance(value, str):
        return REVIEW_GATE_DEFAULT
    token = value.strip().lower()
    return token if token in REVIEW_GATE_THRESHOLDS else REVIEW_GATE_DEFAULT


# --------------------------------------------------------------------------------------
# gatekinds Order 01 (43sig-guc84) E-01: repository-policy release gating work kinds.
#
# Work kinds whose live items automatically carry `- Blocks-Release:` (e.g. `bug`, `security`).
# Defaults to `bug` alone, preserving existing behavior when unconfigured.
# Recorded in `.aw/config/project.json` under `release_gate_work_kinds`.
# Accepted shapes:
#   - `{"kinds": ["bug", "security"]}`
#   - `["bug", "security"]` (bare list)
#   - `"bug"` (bare string)
# Explicit empty list `[]` or `{"kinds": []}` disables auto-gating.
#
# Deliberately NOT registered in `CONFIG_SCHEMA`: `project_schema.parse_portable_policy`
# preserves unrecognized keys in `unknown_fields` and writes them BACK on serialization,
# so the key round-trips safely without a schema change (same precedent as `review_findings_gate`).
#
# Posture follows `policy_retry_budget`: malformed values or unknown kinds emit a warning
# and fall back to the default (or drop the unknown kind), never raising.
# --------------------------------------------------------------------------------------

RELEASE_GATE_WORK_KINDS_KEY = "release_gate_work_kinds"

#: Legal work kinds for release gating. Mirrored from `backlog.KINDS` to avoid importing
#: `agent_workflows.backlog` from `config` (following the `REVIEW_GATE_THRESHOLDS` precedent above,
#: which mirrors `review_findings.SEVERITIES`).
RELEASE_GATE_VALID_KINDS: FrozenSet[str] = frozenset(
    {"bug", "feature", "chore", "security", "followup"}
)

RELEASE_GATE_WORK_KINDS_DEFAULT: FrozenSet[str] = frozenset({"bug"})


def release_gate_work_kinds(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
    allowed_kinds: Optional[Iterable[str]] = None,
) -> FrozenSet[str]:
    """Return the configured set of release-gating work kinds, or the default `frozenset({'bug'})`.

    Reads `.aw/config/project.json` under `release_gate_work_kinds`.
    Accepted shapes:
      - `{"kinds": ["bug", "security"]}`
      - `["bug", "security"]`
      - `"bug"` (or any single kind string)
    An explicit empty list `[]` (or `{"kinds": []}`) is legal and returns `frozenset()`.

    Values are lowercased, stripped, and validated against legal kinds.
    Unknown kinds are dropped with a warning naming the key, the offending kind, and the file.
    Non-list/non-dict garbage warns and falls back to `RELEASE_GATE_WORK_KINDS_DEFAULT`.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return RELEASE_GATE_WORK_KINDS_DEFAULT
    if not isinstance(data, dict):
        return RELEASE_GATE_WORK_KINDS_DEFAULT

    if RELEASE_GATE_WORK_KINDS_KEY not in data:
        return RELEASE_GATE_WORK_KINDS_DEFAULT

    raw = data.get(RELEASE_GATE_WORK_KINDS_KEY)
    if raw is None:
        return RELEASE_GATE_WORK_KINDS_DEFAULT

    valid_kinds = (
        frozenset(allowed_kinds)
        if allowed_kinds is not None
        else RELEASE_GATE_VALID_KINDS
    )

    items_to_process: List[Any]
    if isinstance(raw, dict):
        if "kinds" not in raw:
            _emit(
                f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY} in {project_file} is missing 'kinds' list: {raw!r}. "
                f"Using default {sorted(RELEASE_GATE_WORK_KINDS_DEFAULT)} instead."
            )
            return RELEASE_GATE_WORK_KINDS_DEFAULT
        kinds_val = raw.get("kinds")
        if not isinstance(kinds_val, list):
            _emit(
                f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY}.kinds in {project_file} is {kinds_val!r}, which is not a list. "
                f"Using default {sorted(RELEASE_GATE_WORK_KINDS_DEFAULT)} instead."
            )
            return RELEASE_GATE_WORK_KINDS_DEFAULT
        items_to_process = kinds_val
    elif isinstance(raw, list):
        items_to_process = raw
    elif isinstance(raw, str):
        token = raw.strip()
        if not token:
            _emit(
                f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY} in {project_file} is empty string. "
                f"Using default {sorted(RELEASE_GATE_WORK_KINDS_DEFAULT)} instead."
            )
            return RELEASE_GATE_WORK_KINDS_DEFAULT
        items_to_process = [token]
    else:
        _emit(
            f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY} in {project_file} is {raw!r}, which is not a dict, list, or string. "
            f"Using default {sorted(RELEASE_GATE_WORK_KINDS_DEFAULT)} instead."
        )
        return RELEASE_GATE_WORK_KINDS_DEFAULT

    # Explicit empty list is legal: "no kind auto-gates"
    if not items_to_process:
        return frozenset()

    result_kinds = set()
    unknown_kinds = []

    for item in items_to_process:
        if not isinstance(item, str):
            unknown_kinds.append(repr(item))
            continue
        cleaned = item.strip().lower()
        if cleaned in valid_kinds:
            result_kinds.add(cleaned)
        else:
            unknown_kinds.append(item)

    if unknown_kinds:
        for unk in unknown_kinds:
            _emit(
                f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY} in {project_file} contains unknown kind {unk!r}. "
                "Dropping it."
            )

    if not result_kinds and not items_to_process:
        return frozenset()

    if not result_kinds and unknown_kinds:
        # If all specified kinds were unknown, fall back to default
        _emit(
            f"WARNING: {RELEASE_GATE_WORK_KINDS_KEY} in {project_file} has no valid kinds left after dropping unknown kinds. "
            f"Using default {sorted(RELEASE_GATE_WORK_KINDS_DEFAULT)} instead."
        )
        return RELEASE_GATE_WORK_KINDS_DEFAULT

    return frozenset(result_kinds)


# --------------------------------------------------------------------------------------
# lifepol Order 01 (31dov-jij72) E-02: the lifecycle automation policy (spec 96neb-muh63 Section 6.1).
#
# Recorded in the COMMITTED, portable project policy (`.aw/config/project.json`) as the top-level
# `lifecycle_automation_policy` key, read HERE and not via the XDG user config (which drops unknown
# keys). Shape:
#
#     "lifecycle_automation_policy": {
#         "transitions": {"ipd:reviewed->auto-approved": "deny", "backlog:*->done": "allow"},
#         "conditions": {"C-1": "deny", "C-2": "deny"}
#     }
#
# Deliberately NOT registered in `CONFIG_SCHEMA`: `project_schema.parse_portable_policy` preserves
# unknown keys in `unknown_fields` and writes them BACK on serialization, so the key round-trips
# safely, exactly as `review_findings_gate` and `release_gate_work_kinds` above do.
# --------------------------------------------------------------------------------------

LIFECYCLE_AUTOMATION_POLICY_KEY = "lifecycle_automation_policy"

#: The only subkeys `lifecycle_automation_policy` may carry.
LIFECYCLE_POLICY_SUBKEYS: Tuple[str, ...] = ("transitions", "conditions")

#: The only values a transition or condition rule may carry.
LIFECYCLE_POLICY_ACTIONS: Tuple[str, ...] = ("allow", "deny")


@dataclass(frozen=True)
class LifecyclePolicyConfigError:
    """One reason the configured lifecycle automation policy cannot be honored.

    ``location`` names the offending key path (e.g. ``lifecycle_automation_policy.transitions.<key>``),
    ``code`` is a stable machine token, and ``message`` is the operator-facing explanation.
    """

    location: str
    code: str
    message: str


@dataclass(frozen=True)
class LifecyclePolicyConfigResult:
    """The lifecycle automation policy as read from configuration.

    ``transitions`` maps a canonical pair key (``<type>:<old>-><new>`` or ``<type>:*-><new>``) to
    ``allow``/``deny``; ``conditions`` maps a Section 4.1 POLICY condition id to ``allow``/``deny``.
    Only VALID entries appear in either mapping. ``errors`` is non-empty whenever anything configured
    could not be honored, and a consumer MUST then refuse rather than act on the partial policy.
    ``configured`` is True iff the key was present.
    """

    transitions: Dict[str, str]
    conditions: Dict[str, str]
    errors: Tuple[LifecyclePolicyConfigError, ...] = ()
    source: Optional[str] = None
    configured: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors


def default_lifecycle_automation_policy() -> LifecyclePolicyConfigResult:
    """The shipped default: nothing configured, zero errors (the predicate applies its own defaults)."""
    return LifecyclePolicyConfigResult(transitions={}, conditions={})


def read_lifecycle_automation_policy(
    repo_root: "os.PathLike[str] | str",
) -> LifecyclePolicyConfigResult:
    """Read and validate `lifecycle_automation_policy` from `.aw/config/project.json`. Never raises.

    WHY THIS READER REPORTS ERRORS INSTEAD OF FALLING BACK, which is the deliberate divergence from
    :func:`findings_gate_threshold` (spec ``96neb-muh63`` Sections 5.2 and 6.1, Criterion 9). That
    reader lands a typo on its default, which is safe there because the `review_findings_gate` default
    is fail-CLOSED (``high``). This policy's default is PERMISSIVE (unlisted transitions are permitted
    to automation), so landing a typo on the default would land it on the UNSAFE side: a misspelled
    ``"deny"`` would silently become "allowed". So the shape is the same and the behavior is not:

    * ABSENT file, or a file without the key: the shipped default with ZERO errors.
    * An EXISTING file that cannot be read, is not JSON, or whose root is not an object; a policy value
      that is not an object; an unknown subkey; a non-object ``transitions``/``conditions``; a malformed
      pair key, unknown artifact type or status, or illegal transition; a value outside
      ``allow``/``deny``; an ``allow`` for a Section 6.4 contract-closed pair (from ANY source); an
      unknown condition id; or ANY key naming a Section 4.1 INVARIANT (C-4, the C-5 scope-reason demand,
      the C-6 ``->done`` release gate, C-8, C-9, C-10): the valid remainder plus an explicit
      :class:`LifecyclePolicyConfigError` per problem, which a consumer turns into a fail-closed refusal.
    """
    from agent_workflows import attention_contract as _ac
    from agent_workflows import lifecycle_policy as _lp
    from agent_workflows.project_context import project_config_dir

    key = LIFECYCLE_AUTOMATION_POLICY_KEY
    try:
        project_file = project_config_dir(repo_root) / "project.json"
    except Exception as exc:  # noqa: BLE001 - never raise; report instead
        return LifecyclePolicyConfigResult(
            transitions={},
            conditions={},
            errors=(
                LifecyclePolicyConfigError(
                    "project.json",
                    "unresolvable",
                    f"cannot locate project config: {exc}",
                ),
            ),
        )
    source = str(project_file)
    try:
        text = project_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return LifecyclePolicyConfigResult(transitions={}, conditions={}, source=source)
    except (OSError, UnicodeDecodeError) as exc:
        return LifecyclePolicyConfigResult(
            transitions={},
            conditions={},
            errors=(
                LifecyclePolicyConfigError(
                    "project.json",
                    "unreadable",
                    f"{source} exists but cannot be read: {exc}",
                ),
            ),
            source=source,
        )
    try:
        data = json.loads(text)
    except ValueError as exc:
        return LifecyclePolicyConfigResult(
            transitions={},
            conditions={},
            errors=(
                LifecyclePolicyConfigError(
                    "project.json", "unparseable", f"{source} is not valid JSON: {exc}"
                ),
            ),
            source=source,
        )
    if not isinstance(data, dict):
        return LifecyclePolicyConfigResult(
            transitions={},
            conditions={},
            errors=(
                LifecyclePolicyConfigError(
                    "project.json",
                    "non-object-root",
                    f"{source} root is {type(data).__name__}, not an object",
                ),
            ),
            source=source,
        )
    if key not in data:
        return LifecyclePolicyConfigResult(transitions={}, conditions={}, source=source)

    raw = data.get(key)
    errors: List[LifecyclePolicyConfigError] = []
    transitions: Dict[str, str] = {}
    conditions: Dict[str, str] = {}
    if not isinstance(raw, dict):
        errors.append(
            LifecyclePolicyConfigError(
                key,
                "non-object-policy",
                f"{key} must be an object, got {type(raw).__name__}",
            )
        )
        return LifecyclePolicyConfigResult(
            transitions={},
            conditions={},
            errors=tuple(errors),
            source=source,
            configured=True,
        )

    for sub in raw:
        if sub not in LIFECYCLE_POLICY_SUBKEYS:
            errors.append(
                LifecyclePolicyConfigError(
                    f"{key}.{sub}",
                    "unknown-subkey",
                    f"unknown subkey {sub!r}; allowed: {', '.join(LIFECYCLE_POLICY_SUBKEYS)}",
                )
            )

    raw_transitions = raw.get("transitions", {})
    if not isinstance(raw_transitions, dict):
        errors.append(
            LifecyclePolicyConfigError(
                f"{key}.transitions",
                "non-object-transitions",
                f"transitions must be an object, got {type(raw_transitions).__name__}",
            )
        )
        raw_transitions = {}
    for pair_key, value in raw_transitions.items():
        loc = f"{key}.transitions.{pair_key}"
        parsed = (
            _lp.parse_transition_key(pair_key) if isinstance(pair_key, str) else None
        )
        if parsed is None:
            errors.append(
                LifecyclePolicyConfigError(
                    loc,
                    "malformed-transition-key",
                    f"{pair_key!r} is not '<type>:<old>-><new>' or '<type>:*-><new>' over a canonical "
                    "type and its native statuses, naming a legal transition",
                )
            )
            continue
        action = value.strip().lower() if isinstance(value, str) else None
        if action not in LIFECYCLE_POLICY_ACTIONS:
            errors.append(
                LifecyclePolicyConfigError(
                    loc,
                    "invalid-action",
                    f"value {value!r} is not one of {', '.join(LIFECYCLE_POLICY_ACTIONS)}",
                )
            )
            continue
        kind, old, new = parsed
        if action == "allow":
            authority = _ac.transition_authority_for(kind, old, new)
            if authority.get("contract_closed"):
                errors.append(
                    LifecyclePolicyConfigError(
                        loc,
                        "contract-closed",
                        f"{pair_key!r} is CONTRACT-CLOSED (spec 96neb-muh63 Section 6.4): no policy "
                        "setting may open it to automation",
                    )
                )
                continue
        transitions[_lp.format_transition_key(kind, old, new)] = str(action)

    raw_conditions = raw.get("conditions", {})
    if not isinstance(raw_conditions, dict):
        errors.append(
            LifecyclePolicyConfigError(
                f"{key}.conditions",
                "non-object-conditions",
                f"conditions must be an object, got {type(raw_conditions).__name__}",
            )
        )
        raw_conditions = {}
    for cond_key, value in raw_conditions.items():
        loc = f"{key}.conditions.{cond_key}"
        token = cond_key.strip().upper() if isinstance(cond_key, str) else ""
        if token in _lp.INVARIANT_CONDITION_KEYS:
            errors.append(
                LifecyclePolicyConfigError(
                    loc,
                    "invariant-key",
                    f"{cond_key!r} names a Section 4.1 INVARIANT ("
                    f"{_lp.INVARIANT_CONDITION_KEYS[token]}); invariants are not on the policy surface",
                )
            )
            continue
        if token not in _lp.POLICY_CONDITIONS:
            errors.append(
                LifecyclePolicyConfigError(
                    loc,
                    "unknown-condition",
                    f"{cond_key!r} is not a policy condition; allowed: "
                    f"{', '.join(_lp.POLICY_CONDITIONS)}",
                )
            )
            continue
        action = value.strip().lower() if isinstance(value, str) else None
        if action not in LIFECYCLE_POLICY_ACTIONS:
            errors.append(
                LifecyclePolicyConfigError(
                    loc,
                    "invalid-action",
                    f"value {value!r} is not one of {', '.join(LIFECYCLE_POLICY_ACTIONS)}",
                )
            )
            continue
        conditions[token] = str(action)

    return LifecyclePolicyConfigResult(
        transitions=transitions,
        conditions=conditions,
        errors=tuple(errors),
        source=source,
        configured=True,
    )


# --------------------------------------------------------------------------------------
# qpipe Order 01 (90bof-xow27) E-02: quick-pipeline guarded paths (spec 96kuv-bif43 Section 3.2 rule 5).
#
# Recorded in `.aw/config/project.json` as `{"quickpipe": {"excluded_paths": [...]}}`. A plan whose
# `scope_paths` names one of these paths may not take the quick pipeline. An entry ending in `/` is a
# directory prefix; any other entry matches that exact path only. Package default: empty.
#
# Deliberately NOT registered in `CONFIG_SCHEMA`, for the same reason as `release_gate_work_kinds`:
# `project_schema.parse_portable_policy` preserves the key in `unknown_fields` and round-trips it.
# Posture: a missing file or key returns `()` silently; a malformed shape warns and returns `()`
# (or drops the malformed item). It never raises.
# --------------------------------------------------------------------------------------

QUICKPIPE_CONFIG_KEY = "quickpipe"
QUICKPIPE_EXCLUDED_PATHS_KEY = "excluded_paths"
QUICKPIPE_AUTO_APPROVE_KEY = "auto_approve_without_full_auto"


def normalize_repo_relative_path(raw: str, *, keep_trailing_slash: bool = False) -> str:
    """Normalize ``raw`` to a repo-relative POSIX path, or return ``""`` when nothing remains.

    Converts ``\\`` to ``/``, strips leading ``./``, and collapses redundant ``/`` and ``.``
    segments with ``posixpath.normpath``. When ``keep_trailing_slash`` is True, a trailing ``/`` on
    the input is preserved so a directory-prefix entry stays a prefix. Pure.
    """
    import posixpath as _pp

    s = str(raw).strip().replace("\\", "/")
    if not s:
        return ""
    trailing = keep_trailing_slash and s.endswith("/")
    while s.startswith("./"):
        s = s[2:]
    if not s:
        return ""
    norm = _pp.normpath(s)
    if norm.startswith("//"):
        norm = "/" + norm.lstrip("/")
    if norm in (".", ""):
        return ""
    if trailing and not norm.endswith("/"):
        norm += "/"
    return norm


def quickpipe_excluded_paths(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> Tuple[str, ...]:
    """Return the normalized ``quickpipe.excluded_paths`` entries from `.aw/config/project.json`.

    Returns ``()`` when the file, the ``quickpipe`` key, or ``excluded_paths`` is absent. A
    malformed shape (``quickpipe`` not an object, ``excluded_paths`` not a list) warns via ``warn``
    (default ``sys.stderr``) and returns ``()``; a non-string or empty item is dropped (non-string
    items warn). Entries are normalized by :func:`normalize_repo_relative_path` with a trailing
    ``/`` kept, and de-duplicated in first-seen order. Never raises.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except OSError:
        return ()
    except ValueError:
        _emit(
            f"WARNING: {project_file} is not valid JSON; "
            f"{QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_EXCLUDED_PATHS_KEY} reads as empty."
        )
        return ()
    if not isinstance(data, dict) or QUICKPIPE_CONFIG_KEY not in data:
        return ()
    section = data.get(QUICKPIPE_CONFIG_KEY)
    if section is None:
        return ()
    if not isinstance(section, dict):
        _emit(
            f"WARNING: {QUICKPIPE_CONFIG_KEY} in {project_file} is {section!r}, which is not an "
            f"object. Using empty {QUICKPIPE_EXCLUDED_PATHS_KEY} instead."
        )
        return ()
    if QUICKPIPE_EXCLUDED_PATHS_KEY not in section:
        return ()
    raw = section.get(QUICKPIPE_EXCLUDED_PATHS_KEY)
    if raw is None:
        return ()
    if not isinstance(raw, list):
        _emit(
            f"WARNING: {QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_EXCLUDED_PATHS_KEY} in {project_file} is "
            f"{raw!r}, which is not a list. Using empty {QUICKPIPE_EXCLUDED_PATHS_KEY} instead."
        )
        return ()
    out: List[str] = []
    for item in raw:
        if not isinstance(item, str):
            _emit(
                f"WARNING: {QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_EXCLUDED_PATHS_KEY} in {project_file} "
                f"contains non-string entry {item!r}. Dropping it."
            )
            continue
        norm = normalize_repo_relative_path(item, keep_trailing_slash=True)
        if norm and norm not in out:
            out.append(norm)
    return tuple(out)


def quickpipe_auto_approve_without_full_auto(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> bool:
    """Return whether ``quickpipe.auto_approve_without_full_auto`` is strictly ``True``.

    Reads ``.aw/config/project.json`` under ``quickpipe.auto_approve_without_full_auto``
    (spec ``96kuv-bif43`` resolved ``OQ-05`` Option (a); plan ``21wid-qam78`` E-01).
    Defaults to ``False`` when the file, the ``quickpipe`` section, or the key is absent.
    Returns ``True`` only when the configured value is strictly boolean ``True``
    (``isinstance(val, bool) and val``). Invalid JSON or non-boolean values (such as
    ``"true"``, ``1``, or ``null``) emit a warning via ``warn`` (default ``sys.stderr``)
    and fail closed to ``False``. Never raises.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    try:
        project_file = project_config_dir(repo_root) / "project.json"
    except Exception:
        return False
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except OSError:
        return False
    except ValueError:
        _emit(
            f"WARNING: {project_file} is not valid JSON; "
            f"{QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_AUTO_APPROVE_KEY} defaults to False."
        )
        return False
    if not isinstance(data, dict):
        _emit(
            f"WARNING: {project_file} does not contain a JSON object; "
            f"{QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_AUTO_APPROVE_KEY} defaults to False."
        )
        return False
    if QUICKPIPE_CONFIG_KEY not in data:
        return False
    section = data.get(QUICKPIPE_CONFIG_KEY)
    if section is None:
        return False
    if not isinstance(section, dict):
        _emit(
            f"WARNING: {QUICKPIPE_CONFIG_KEY} in {project_file} is {section!r}, which is not an "
            f"object. Using False for {QUICKPIPE_AUTO_APPROVE_KEY} instead."
        )
        return False
    if QUICKPIPE_AUTO_APPROVE_KEY not in section:
        return False
    raw = section.get(QUICKPIPE_AUTO_APPROVE_KEY)
    if isinstance(raw, bool):
        return raw
    _emit(
        f"WARNING: {QUICKPIPE_CONFIG_KEY}.{QUICKPIPE_AUTO_APPROVE_KEY} in {project_file} is "
        f"{raw!r}, which is not a boolean. Using False instead."
    )
    return False


# --------------------------------------------------------------------------------------
# retrytier Order 01 (16yut-dam79) E-01/E-02: the ONE repository-policy retry budget.
#
# Spec 76hik-sih74 5.5 declares a THREE-TIER precedence for the correction budget - CLI over
# repository policy over the default of 2 - and this key is the MIDDLE tier's home. Spec 5.5 names
# it `run.retry_budget`, so it is read as the `retry_budget` member of a `run` object rather than as
# a bare top-level key: the spec is `approved` and names a nested path, so honoring it is not a
# style choice. A bare top-level integer is ALSO tolerated for convenience, exactly as both
# precedents below tolerate a bare string, so a repository that writes the obvious flat form is not
# silently ignored.
#
# Recorded in the COMMITTED, portable project policy (`.aw/config/project.json`), read HERE and not
# via the XDG user config (which drops unknown keys). Deliberately NOT registered in `CONFIG_SCHEMA`,
# for the same documented reason the two precedents above are not: `project_schema.parse_portable_policy`
# preserves unrecognized keys in `unknown_fields` and writes them BACK on serialization, so the key
# round-trips safely without a schema change.
#
# THE FAILURE POSTURE IS A THIRD ONE, AND IT IS WRITTEN DOWN HERE SO THE NEXT KEY FOLLOWS IT RATHER
# THAN RE-DERIVING THE QUESTION (maintainer decision, 2026-09-10, recorded verbatim in plan `16yut-dam79`
# OQ-01): "FALL BACK TO THE DEFAULT AND EMIT A VISIBLE WARNING NAMING THE KEY AND THE BAD VALUE."
# The cutover marker is fail-OPEN and silent; `review_findings_gate` falls back to a SAFE default and
# is also silent; NEITHER refuses and neither warns. This key falls back AND WARNS, because a retry
# budget has no safe side (a higher and a lower budget are merely different, not safer), so a silent
# fallback would override a repository that believes it set a policy with no signal anywhere.
#
# IT MUST NOT REFUSE, and the asymmetry with the CLI is DELIBERATE rather than an inconsistency to
# be tidied later: an out-of-range `--retry-budget` raises `RunFlagRefusal` and stops ONE invocation
# that typed it, whereas `.aw/config/project.json` is TRACKED and SHARED, so one typo refusing would
# break EVERY run for every human and agent in the checkout until someone fixed and committed it.
# A per-invocation mistake refuses; a shared-file mistake warns and continues.
#
# THE BOUND IS NOT DEFINED HERE. It is `run_recovery.validate_retry_budget`'s single definition
# (0..10 inclusive, executed plan `40wot-beh99`), reached by the caller
# (`runner_shared.resolve_retry_budget`). This accessor deliberately returns the RAW value and never
# range-checks it, so the bound cannot acquire a second copy in this file.
# --------------------------------------------------------------------------------------

RUN_POLICY_KEY = "run"

#: The member of the `run` object holding spec 5.5's repository-policy correction budget.
RUN_RETRY_BUDGET_MEMBER = "retry_budget"

#: The member of the `run` object holding repository global fix-it turn caps.
RUN_FIX_IT_CAPS_MEMBER: str = "fix_it_caps"

#: Default values for global fix-it turn caps (spec 76hik-sih74 5.5, IPD 99sak-diy81).
FIX_IT_CAPS_DEFAULTS: Dict[str, int] = {
    "per_artifact": 20,
    "per_set_floor": 20,
    "per_set_per_member": 15,
    "per_run_floor": 40,
    "per_run_per_artifact": 10,
}

#: The member of the `run` object holding the active runner conflict policy.
RUN_ON_CONFLICT_MEMBER = "on_conflict"

#: The member of the `run` object holding the worktree isolation policy.
RUN_ISOLATE_MEMBER = "isolate_worktree"

#: The action types governed by repository worktree isolation policy.
ISOLATION_ACTIONS: Tuple[str, ...] = ("execute", "review")

#: The canonical conflict resolution policies accepted in configuration.
VALID_ON_CONFLICT_POLICIES: Tuple[str, ...] = ("drop", "refuse", "force", "prompt")


def read_run_policy(
    repo_root: "os.PathLike[str] | str",
) -> Optional[Dict[str, Any]]:
    """Return the `run` policy object from `.aw/config/project.json`, or None if unset.

    Never raises: a missing file, unparseable JSON, a non-object document, or a missing key returns
    None (the caller then applies its own default). Pure read; never writes.
    """
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    raw = data.get(RUN_POLICY_KEY)
    return raw if isinstance(raw, dict) else None


def policy_retry_budget(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> Optional[int]:
    """Spec 5.5's repository-policy retry budget, or None when this repository sets no policy.

    Returns the RAW integer as written. The 0..10 bound is NOT applied here: it has a single
    definition in `run_recovery.validate_retry_budget` and the caller
    (`runner_shared.resolve_retry_budget`) reaches it, so this layer cannot grow a second copy of it.

    READ FROM `run.retry_budget`, which is the path spec 76hik-sih74 5.5 names. A BARE top-level integer
    under the same member name is also accepted, because a repository owner writing the obvious flat
    form should not be silently ignored; both precedents in this file tolerate a convenience shape
    the same way.

    FALLS BACK AND WARNS ON A MALFORMED VALUE, never raising (maintainer decision, 2026-09-10; see
    the section comment above for the full reasoning and for why the asymmetry with the refusing CLI
    flag is deliberate). A non-integer, a `bool`, or an unparseable value returns None, so the caller
    applies the default, AND emits one warning naming the key, the offending value, and the file, so
    the override is visible rather than silent. `warn` exists for tests and defaults to stderr.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    run_policy = read_run_policy(repo_root)
    if run_policy is not None and RUN_RETRY_BUDGET_MEMBER in run_policy:
        raw = run_policy.get(RUN_RETRY_BUDGET_MEMBER)
        where = f"{RUN_POLICY_KEY}.{RUN_RETRY_BUDGET_MEMBER}"
    else:
        try:
            data = json.loads(project_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or RUN_RETRY_BUDGET_MEMBER not in data:
            return None
        raw = data.get(RUN_RETRY_BUDGET_MEMBER)
        where = RUN_RETRY_BUDGET_MEMBER

    if raw is None:
        # An explicit null is "no policy set", which is a normal way to clear a key, not an error.
        return None
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    _emit(
        f"WARNING: {where} in {project_file} is {raw!r}, which is not an integer. "
        f"Ignoring it and using the default retry budget instead. "
        f"Fix the value in that file to make the repository policy take effect."
    )
    return None


def policy_on_conflict(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> Optional[str]:
    """The repository or user policy for handling active runner conflicts, or None if unset.

    Precedence:
    1. Project policy: ``.aw/config/project.json`` at ``run.on_conflict``
    2. Project policy (flat): ``.aw/config/project.json`` at ``on_conflict``
    3. User config: ``$XDG_CONFIG_HOME/agent-workflows/config.json`` at ``run.on_conflict``,
       ``defaults.on_conflict``, or ``on_conflict``

    Returns one of ('drop', 'refuse', 'force', 'prompt') or None. Normalizes 'ask' to 'prompt'.
    Warns on malformed values and returns None so the default ('drop') applies.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    run_policy = read_run_policy(repo_root)
    raw = None
    where = None

    if run_policy is not None and RUN_ON_CONFLICT_MEMBER in run_policy:
        raw = run_policy.get(RUN_ON_CONFLICT_MEMBER)
        where = f"{RUN_POLICY_KEY}.{RUN_ON_CONFLICT_MEMBER} in {project_file}"
    else:
        try:
            data = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and RUN_ON_CONFLICT_MEMBER in data:
                raw = data.get(RUN_ON_CONFLICT_MEMBER)
                where = f"{RUN_ON_CONFLICT_MEMBER} in {project_file}"
        except (OSError, ValueError):
            pass

    if raw is None:
        try:
            upath = config_path()
            if upath.is_file():
                udata = json.loads(upath.read_text(encoding="utf-8"))
                if isinstance(udata, dict):
                    if (
                        isinstance(udata.get("run"), dict)
                        and RUN_ON_CONFLICT_MEMBER in udata["run"]
                    ):
                        raw = udata["run"].get(RUN_ON_CONFLICT_MEMBER)
                        where = f"run.{RUN_ON_CONFLICT_MEMBER} in {upath}"
                    elif (
                        isinstance(udata.get("defaults"), dict)
                        and RUN_ON_CONFLICT_MEMBER in udata["defaults"]
                    ):
                        raw = udata["defaults"].get(RUN_ON_CONFLICT_MEMBER)
                        where = f"defaults.{RUN_ON_CONFLICT_MEMBER} in {upath}"
                    elif RUN_ON_CONFLICT_MEMBER in udata:
                        raw = udata.get(RUN_ON_CONFLICT_MEMBER)
                        where = f"{RUN_ON_CONFLICT_MEMBER} in {upath}"
        except (OSError, ValueError):
            pass

    if raw is None:
        return None

    if not isinstance(raw, str):
        _emit(
            f"WARNING: {where} is {raw!r}, which is not a string. "
            f"Ignoring it and using the default conflict policy ('drop') instead. "
            f"Fix the value in that file to make the policy take effect."
        )
        return None

    val = raw.strip().lower()
    if val == "ask":
        val = "prompt"

    if val in VALID_ON_CONFLICT_POLICIES:
        return val

    _emit(
        f"WARNING: {where} is {raw!r}, which is not one of {VALID_ON_CONFLICT_POLICIES}. "
        f"Ignoring it and using the default conflict policy ('drop') instead. "
        f"Fix the value in that file to make the policy take effect."
    )
    return None


def policy_isolation(
    repo_root: "os.PathLike[str] | str | None",
    *,
    warn: Any = None,
) -> Dict[str, bool]:
    """The repository-policy worktree isolation defaults per action ('execute', 'review').

    Reads `.aw/config/project.json` under `run.isolate_worktree` (or top-level `isolate_worktree`).
    Accepted shapes:
      - `{"run": {"isolate_worktree": {"execute": true, "review": false}}}`
      - `{"run": {"isolate_worktree": false}}` (bare bool applies to both actions)
    Missing actions default to `True`.

    Posture per the run-policy section's recorded rule ("FALL BACK TO THE DEFAULT AND EMIT A
    VISIBLE WARNING NAMING THE KEY AND THE BAD VALUE"): a non-bool value or unknown action name
    falls back to `True` for that action and warns once. Never raises; not registered in
    `CONFIG_SCHEMA`.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    default_result = {act: True for act in ISOLATION_ACTIONS}
    if not repo_root:
        return default_result

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    run_policy = read_run_policy(repo_root)
    raw = None
    where = None
    if run_policy is not None and RUN_ISOLATE_MEMBER in run_policy:
        raw = run_policy.get(RUN_ISOLATE_MEMBER)
        where = f"{RUN_POLICY_KEY}.{RUN_ISOLATE_MEMBER}"
    else:
        try:
            data = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and RUN_ISOLATE_MEMBER in data:
                raw = data.get(RUN_ISOLATE_MEMBER)
                where = RUN_ISOLATE_MEMBER
        except (OSError, ValueError):
            return default_result

    if raw is None:
        return default_result

    if isinstance(raw, bool):
        return {act: raw for act in ISOLATION_ACTIONS}

    if isinstance(raw, dict):
        result = dict(default_result)
        for key, val in raw.items():
            if key not in ISOLATION_ACTIONS:
                _emit(
                    f"WARNING: {where} in {project_file} contains unknown action {key!r}. "
                    f"Ignoring it and using default (True)."
                )
                continue
            if not isinstance(val, bool):
                _emit(
                    f"WARNING: {where}.{key} in {project_file} is {val!r}, which is not a boolean. "
                    f"Falling back to default (True)."
                )
                result[key] = True
            else:
                result[key] = val
        return result

    _emit(
        f"WARNING: {where} in {project_file} is {raw!r}, which is not a boolean or mapping. "
        f"Falling back to default (True for both actions)."
    )
    return default_result


def policy_fix_it_caps(
    repo_root: "os.PathLike[str] | str | None",
    *,
    warn: Any = None,
) -> Dict[str, int]:
    """The repository-policy global fix-it turn caps (spec 76hik-sih74 5.5, IPD 99sak-diy81).

    Reads `.aw/config/project.json` under `run.fix_it_caps` (or top-level `fix_it_caps`).
    Returns a dictionary mapping the five cap members to non-negative integers.

    Follows the warn-and-default posture: never raises on malformed configuration;
    warns and falls back to default values.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    default_result: Dict[str, int] = dict(FIX_IT_CAPS_DEFAULTS)
    if not repo_root:
        return default_result

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    run_policy = read_run_policy(repo_root)
    raw = None
    where = None
    if run_policy is not None and RUN_FIX_IT_CAPS_MEMBER in run_policy:
        raw = run_policy.get(RUN_FIX_IT_CAPS_MEMBER)
        where = f"{RUN_POLICY_KEY}.{RUN_FIX_IT_CAPS_MEMBER}"
    else:
        try:
            data = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and RUN_FIX_IT_CAPS_MEMBER in data:
                raw = data.get(RUN_FIX_IT_CAPS_MEMBER)
                where = RUN_FIX_IT_CAPS_MEMBER
        except (OSError, ValueError):
            return default_result

    if raw is None:
        return default_result

    if not isinstance(raw, dict):
        _emit(
            f"WARNING: {where} in {project_file} is {raw!r}, which is not a mapping. "
            f"Falling back to default fix-it caps."
        )
        return default_result

    result: Dict[str, int] = dict(default_result)
    for key, val in raw.items():
        if key not in FIX_IT_CAPS_DEFAULTS:
            _emit(
                f"WARNING: unknown member {key!r} with value {val!r} in {where} in {project_file}. "
                f"Dropping it."
            )
            continue
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            result[key] = val
        else:
            _emit(
                f"WARNING: {where}.{key} in {project_file} is {val!r}, which is not a non-negative integer. "
                f"Falling back to default ({default_result[key]})."
            )
            result[key] = default_result[key]

    return result


# --------------------------------------------------------------------------------------
# setidlen Order 01 (90noc-joc23) E-01: the ONE setid LENGTH policy.
#
# TWO SEPARATE THINGS LIVE IN TWO SEPARATE PLACES, and keeping them apart is the whole point of this
# section. The THRESHOLDS (how long a setid may be) are POLICY and live under the optional `setids`
# object in `.aw/config/project.json`. The ENFORCEMENT BOUNDARY (which artifacts the error tier may
# refuse) is a CUTOVER and lives under `cutovers.setid_length`, resolved by the ONE generic
# `resolve_cutover_date` above. There is deliberately NO `setids.cutover_date`: a second place for a
# cutover date is how the two drift, and only `cutovers.<feature>` is resolvable by the shipped
# resolver (plan `90noc-joc23` review, finding PR-401).
#
# THERE IS ALSO NO SECOND STAMPER. `sync_cutovers_on_install` above already stamps every feature in
# `KNOWN_FEATURE_CUTOVERS` (where `setid_length` is now registered), already preserves an existing
# date, and already writes atomically, so a `stamp_setid_cutover_if_missing` helper would be a second
# writer to one JSON file. Do not add one.
#
# THE ERROR THRESHOLD HAS ZERO MARGIN, which is the single most consequential fact about these
# numbers. The longest setid in this repository is `research-prompt-pipeline` at EXACTLY 24
# characters (re-measured at execution 2026-09-23 over 749 unique declared setids: 713 at <= 14, 36
# in the 15-24 band, 0 over 24). So 24 was chosen to sit exactly AT the existing maximum, not with
# room to spare, and the comparison must be `> max_length` rather than `>=`: an off-by-one hard-fails
# a live record. The tests pin 24-conforms / 25-errors for that reason.
#
# Deliberately NOT registered in `CONFIG_SCHEMA` (the XDG user config), for the reason all three
# precedents above record: this is COMMITTED, PORTABLE project policy, and
# `project_schema.parse_portable_policy` round-trips the key through `unknown_fields` regardless.
# `ProjectPolicySchema` does recognize `setids` explicitly (E-01), so a repository that sets it keeps
# it through a policy rewrite rather than relying on the unknown-field path.
# --------------------------------------------------------------------------------------

SETID_POLICY_KEY = "setids"

#: The setid length a Set id is strongly PREFERRED to stay within. Longer is a WARNING, not a refusal.
SETID_WARN_LENGTH_DEFAULT = 14

#: The setid length above which a post-cutover artifact is REFUSED (`error`). See the zero-margin
#: paragraph above: this equals the longest setid that exists, so the comparison is strictly `>`.
SETID_MAX_LENGTH_DEFAULT = 24

#: Whether the length rules apply to PRE-cutover artifacts too. Default False (grandfather history).
SETID_STRICT_DEFAULT = False


@dataclass(frozen=True)
class SetidPolicy:
    """The effective setid length policy for one repository.

    ``cutover_date`` is the compact ``YYYYMMDD`` ENFORCEMENT BOUNDARY resolved through the generic
    :func:`resolve_cutover_date`, or None when this repository has none (fail-OPEN: every artifact is
    grandfathered, so the `error` tier is unreachable until an install stamps the date). ``strict``
    overrides that grandfathering.
    """

    warn_length: int = SETID_WARN_LENGTH_DEFAULT
    max_length: int = SETID_MAX_LENGTH_DEFAULT
    strict: bool = SETID_STRICT_DEFAULT
    cutover_date: Optional[str] = None

    def tier_for(self, setid: str) -> Optional[str]:
        """The severity tier a setid's LENGTH alone earns: ``"error"``, ``"warning"``, or None.

        Pure length judgement with NO date/grandfathering in it: the caller owns the cutover
        decision, because a setid is a SHARED label spanning artifacts with different dates and only
        the caller knows which ARTIFACT it is judging (plan `90noc-joc23` OQ-04).
        """
        length = len(setid or "")
        if length > self.max_length:
            return "error"
        if length > self.warn_length:
            return "warning"
        return None

    def applies_to_artifact_date(self, artifact_date: Optional[str]) -> bool:
        """True when the length rules apply to an artifact carrying this compact ``YYYYMMDD`` date.

        ``strict`` applies them to EVERYTHING. Otherwise an absent cutover grandfathers everything
        (fail-open), and an artifact with no parseable date is treated as PRE-cutover, which mirrors
        `_spec_requires_id6` and `_citation_anchor_applies`: a missing date is its own defect owned by
        another rule, never a second consequence invented here.
        """
        if self.strict:
            return True
        if not self.cutover_date:
            return False
        if not artifact_date:
            return False
        return str(artifact_date) >= str(self.cutover_date)


def read_setid_policy_object(
    repo_root: "os.PathLike[str] | str",
) -> Optional[Dict[str, Any]]:
    """Return the raw `setids` object from `.aw/config/project.json`, or None if unset.

    Never raises: a missing file, unparseable JSON, a non-object document, or a missing key returns
    None (the caller then applies the documented defaults). Pure read; never writes.
    """
    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    raw = data.get(SETID_POLICY_KEY)
    return raw if isinstance(raw, dict) else None


def get_setid_policy(repo_root: "os.PathLike[str] | str") -> SetidPolicy:
    """The effective :class:`SetidPolicy` for a repository (thresholds + resolved cutover boundary).

    Thresholds come from the optional `setids` object, defaulting to
    (:data:`SETID_WARN_LENGTH_DEFAULT`, :data:`SETID_MAX_LENGTH_DEFAULT`,
    :data:`SETID_STRICT_DEFAULT`). A malformed threshold falls back to its default SILENTLY, which
    follows the cutover/`review_findings_gate` precedents rather than `policy_retry_budget`'s warning
    posture: both fallbacks here land on the SAFE side (the shipped, documented contract), so there is
    no override of a repository's intent to announce.

    The cutover is DELEGATED to :func:`resolve_cutover_date` with the ``setid_length`` feature key.
    This function adds NO second reader and the module adds NO second stamper.
    """
    raw = read_setid_policy_object(repo_root) or {}

    def _int(key: str, default: int) -> int:
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            return default
        return value

    strict_raw = raw.get("strict", SETID_STRICT_DEFAULT)
    strict = strict_raw if isinstance(strict_raw, bool) else SETID_STRICT_DEFAULT

    warn_length = _int("warn_length", SETID_WARN_LENGTH_DEFAULT)
    max_length = _int("max_length", SETID_MAX_LENGTH_DEFAULT)
    if max_length < warn_length:
        # An inverted pair would make the WARNING band empty and the error tier fire inside it; the
        # documented contract is warn <= max, so fall back to the shipped pair rather than enforcing
        # a policy nobody can have meant.
        warn_length, max_length = SETID_WARN_LENGTH_DEFAULT, SETID_MAX_LENGTH_DEFAULT

    return SetidPolicy(
        warn_length=warn_length,
        max_length=max_length,
        strict=strict,
        cutover_date=resolve_cutover_date(repo_root, "setid_length", compact=True),
    )


def validate_setid_length_for_authoring(
    repo_root: "os.PathLike[str] | str",
    setid: Optional[str],
    *,
    verb: str,
) -> Tuple[Optional[str], Optional[str]]:
    """The ONE authoring-time setid length guard. Returns ``(error, warning)``, either may be None.

    setidlen `90noc-joc23` E-06. ONE validator, called by every `--set`-taking creation/regrouping verb
    (`aw ipd scaffold`, `aw backlog new`, `aw research new`, `aw group`), rather than a length
    comparison copied into each. That is not tidiness: the maximum has ZERO MARGIN (the longest real
    setid is exactly 24), so four independent comparisons are four chances to disagree about whether
    24 conforms, and only one of those four disagreements has to be wrong to refuse a live record.

    NO CUTOVER IS CONSULTED, DELIBERATELY. A cutover exists to grandfather artifacts that ALREADY
    EXIST; this guard runs when a human or agent is choosing a NEW setid, which is by definition
    post-cutover whatever the boundary says. Applying the boundary here would let a repository with no
    stamped date mint unbounded setids forever, which is the decoration failure mode
    `KNOWN_FEATURE_CUTOVERS` documents.

    ``error`` is a refusal (over `max_length`); ``warning`` is advice (over `warn_length`) and the verb
    MUST still proceed. An empty/None setid returns `(None, None)`: whether `--set` is required is each
    verb's own business, and several legitimately default it.

    NOTE: This length-only guard predates spec ``76yeh-wib20`` R2 (mnemonic set IDs). Authoring verbs
    migrated to mnemonic enforcement (including ``aw specs new``, which now supports ``--set`` and
    derives a mnemonic set ID by default) call :func:`validate_setid_for_authoring`, which enforces
    both mnemonic syntax/no-artifact-ID rules and these ``SetidPolicy`` length thresholds.
    """
    token = (setid or "").strip()
    if not token:
        return None, None
    policy = get_setid_policy(repo_root)
    length = len(token)
    if length > policy.max_length:
        return (
            f"{verb}: --set {token!r} is {length} characters, over the "
            f"{policy.max_length}-character maximum for a setid "
            f"(<= {policy.warn_length} is strongly preferred); choose a shorter Set id",
            None,
        )
    if length > policy.warn_length:
        return (
            None,
            f"{verb}: --set {token!r} is {length} characters; a setid of "
            f"<= {policy.warn_length} characters is strongly preferred "
            f"(over {policy.max_length} is refused)",
        )
    return None, None


def validate_setid_for_authoring(
    repo_root: "os.PathLike[str] | str",
    setid: Optional[str],
    *,
    verb: str,
    own_id: Optional[str] = None,
    forbidden_ids: Optional[Iterable[str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Shared authoring-time mnemonic and length validator for ``--set`` (spec ``76yeh-wib20`` R2).

    Returns ``(None, None)`` only when ``setid`` is ``None`` or the empty string ``""``. Never
    strips ``setid`` before validation, so whitespace-only strings and trailing newlines are
    refused. Unions ``artifact_core.global_artifact_ids(repo_root)`` (queried only when
    ``artifact_core.is_valid_artifact_id(setid)`` holds) with ``forbidden_ids`` and delegates
    to ``artifact_naming.validate_mnemonic_set_id`` using ``get_setid_policy(repo_root)``.
    """
    if setid is None or setid == "":
        return None, None

    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_naming as _naming

    existing = (
        set(_core.global_artifact_ids(repo_root))
        if _core.is_valid_artifact_id(setid)
        else set()
    )
    if forbidden_ids is not None:
        for item in forbidden_ids:
            if isinstance(item, str) and item:
                existing.add(item)

    policy = get_setid_policy(repo_root)
    return _naming.validate_mnemonic_set_id(
        setid,
        own_id=own_id,
        existing_artifact_ids=existing,
        warn_len=policy.warn_length,
        max_len=policy.max_length,
        verb=verb,
    )


# --------------------------------------------------------------------------------------
# artifact-ids Order 13 (77wuy-hek50) E-02: Per-repository artifact ID issuance mode policy
# --------------------------------------------------------------------------------------

#: Portable project policy key in `.aw/config/project.json` for artifact ID issuance (spec 76yeh-wib20 R6.2).
#: Deliberately omitted from XDG user `CONFIG_SCHEMA` because issuance mode is a committed
#: repository policy, not a per-user preference.
ARTIFACT_IDS_POLICY_KEY = "artifact_ids"
ARTIFACT_ID_ISSUANCE_MODES: Tuple[str, ...] = ("id6", "id10")
ARTIFACT_ID_ISSUANCE_MODE_DEFAULT = "id6"
#: Default artifact ID issuance mode stamped by the installer for newly initialized repositories.
ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT = "id10"


def plan_artifact_ids_install_default(
    data: Dict[str, Any],
) -> Tuple[Dict[str, Any], bool]:
    """Return ``(updated_data, modified)`` stamping ``artifact_ids.issuance_mode = "id10"`` if unset.

    Used by the installer for fresh/v2-clean repositories so newly installed repositories issue
    ``id10`` identifiers exclusively without altering an already-configured ``issuance_mode``
    (or a malformed non-object ``artifact_ids`` section).
    """
    updated = dict(data)
    raw_section = updated.get(ARTIFACT_IDS_POLICY_KEY)
    if raw_section is None:
        updated[ARTIFACT_IDS_POLICY_KEY] = {
            "issuance_mode": ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT
        }
        return updated, True
    if not isinstance(raw_section, dict):
        return updated, False
    if raw_section.get("issuance_mode") is not None:
        return updated, False
    new_section = dict(raw_section)
    new_section["issuance_mode"] = ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT
    updated[ARTIFACT_IDS_POLICY_KEY] = new_section
    return updated, True


def stamp_artifact_ids_mode_on_install(
    repo_root: "os.PathLike[str] | str",
    aw_home: Optional["os.PathLike[str] | str"] = None,
) -> str:
    """Stamp ``artifact_ids.issuance_mode = "id10"`` into `.aw/config/project.json` when unset.

    Preserves any already-configured ``issuance_mode`` and all sibling keys. Returns the effective
    issuance mode after any write.
    """
    from agent_workflows.project_context import project_config_dir

    root = Path(repo_root)
    project_file = project_config_dir(root, aw_home=aw_home) / "project.json"
    data: Dict[str, Any] = {}
    if project_file.is_file():
        try:
            parsed = json.loads(project_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                data = parsed
        except (OSError, ValueError):
            data = {}

    if not data and not project_file.exists():
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT

    updated, modified = plan_artifact_ids_install_default(data)
    if modified:
        project_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_project = project_file.with_name(".tmp_project.json")
        with open(tmp_project, "w", encoding="utf-8", newline="\n") as f:
            json.dump(updated, f, indent=2)
            f.write("\n")
        os.replace(tmp_project, project_file)

    section = updated.get(ARTIFACT_IDS_POLICY_KEY)
    if isinstance(section, dict) and isinstance(section.get("issuance_mode"), str):
        return str(section["issuance_mode"])
    return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT


def get_artifact_id_issuance_mode(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> str:
    """Return the configured artifact ID issuance mode from `.aw/config/project.json`.

    Reads ``artifact_ids.issuance_mode`` (defaulting silently to ``"id6"`` when ``project.json``
    is missing/unreadable or when ``artifact_ids`` or ``artifact_ids.issuance_mode`` is absent or
    ``None``). When ``artifact_ids`` is not a JSON object or ``artifact_ids.issuance_mode`` is not
    an exact member of :data:`ARTIFACT_ID_ISSUANCE_MODES`, emits a warning naming the key,
    offending value, and project file via ``warn`` (defaulting to ``sys.stderr``) and falls back
    safely to ``"id6"``.
    """
    import sys as _sys
    from agent_workflows.project_context import project_config_dir

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
    if not isinstance(data, dict):
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT

    if ARTIFACT_IDS_POLICY_KEY not in data:
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT

    section = data.get(ARTIFACT_IDS_POLICY_KEY)
    if section is None:
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
    if not isinstance(section, dict):
        _emit(
            f"WARNING: {ARTIFACT_IDS_POLICY_KEY} in {project_file} is {section!r}, "
            "which is not an object. "
            f"Using default {ARTIFACT_ID_ISSUANCE_MODE_DEFAULT!r} instead."
        )
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT

    if "issuance_mode" not in section:
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT

    raw_mode = section.get("issuance_mode")
    if raw_mode is None:
        return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
    if isinstance(raw_mode, str) and raw_mode in ARTIFACT_ID_ISSUANCE_MODES:
        return raw_mode

    _emit(
        f"WARNING: {ARTIFACT_IDS_POLICY_KEY}.issuance_mode in {project_file} is {raw_mode!r}, "
        f"which is not one of {ARTIFACT_ID_ISSUANCE_MODES!r}. "
        f"Using default {ARTIFACT_ID_ISSUANCE_MODE_DEFAULT!r} instead."
    )
    return ARTIFACT_ID_ISSUANCE_MODE_DEFAULT


# --------------------------------------------------------------------------------------
# cihealth Order 02 (24coq-bop80) E-01: Periodic checkup settings
# --------------------------------------------------------------------------------------

CI_CHECKUP_INTERVAL_COMMITS_KEY = "ci_checkup_interval_commits"
CI_CHECKUP_INTERVAL_COMMITS_DEFAULT = 100

CI_CHECKUP_WORKFLOW_KEY = "ci_checkup_workflow"
CI_CHECKUP_WORKFLOW_DEFAULT = "tests.yml"

CI_CHECKUP_BRANCH_KEY = "ci_checkup_branch"
CI_CHECKUP_BRANCH_DEFAULT = "main"


def ci_checkup_interval_commits(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> int:
    """Return the configured interval in main commits between checkups (default 100; 0 disables).

    Reads `.aw/config/project.json` under `ci_checkup_interval_commits`.
    A non-integer, bool, or negative value emits a warning naming the key, offending value,
    and project file, and falls back to `CI_CHECKUP_INTERVAL_COMMITS_DEFAULT`.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT
    if not isinstance(data, dict):
        return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT

    key = CI_CHECKUP_INTERVAL_COMMITS_KEY
    if key not in data and "ci_checkup_commit_interval" in data:
        key = "ci_checkup_commit_interval"
    if key not in data:
        return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT

    raw = data.get(key)
    if raw is None:
        return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT

    if isinstance(raw, int) and not isinstance(raw, bool):
        if raw >= 0:
            return raw
        _emit(
            f"WARNING: {CI_CHECKUP_INTERVAL_COMMITS_KEY} in {project_file} is {raw!r}, which is negative. "
            f"Using default {CI_CHECKUP_INTERVAL_COMMITS_DEFAULT} instead."
        )
        return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT

    _emit(
        f"WARNING: {CI_CHECKUP_INTERVAL_COMMITS_KEY} in {project_file} is {raw!r}, which is not an integer. "
        f"Using default {CI_CHECKUP_INTERVAL_COMMITS_DEFAULT} instead."
    )
    return CI_CHECKUP_INTERVAL_COMMITS_DEFAULT


def ci_checkup_workflow(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> str:
    """Return the configured CI workflow filename (default 'tests.yml').

    Reads `.aw/config/project.json` under `ci_checkup_workflow`.
    A non-string or empty string emits a warning and falls back to `CI_CHECKUP_WORKFLOW_DEFAULT`.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return CI_CHECKUP_WORKFLOW_DEFAULT
    if not isinstance(data, dict):
        return CI_CHECKUP_WORKFLOW_DEFAULT

    if CI_CHECKUP_WORKFLOW_KEY not in data:
        return CI_CHECKUP_WORKFLOW_DEFAULT

    raw = data.get(CI_CHECKUP_WORKFLOW_KEY)
    if raw is None:
        return CI_CHECKUP_WORKFLOW_DEFAULT

    if isinstance(raw, str):
        cleaned = raw.strip()
        if cleaned:
            return cleaned
        _emit(
            f"WARNING: {CI_CHECKUP_WORKFLOW_KEY} in {project_file} is empty string. "
            f"Using default {CI_CHECKUP_WORKFLOW_DEFAULT!r} instead."
        )
        return CI_CHECKUP_WORKFLOW_DEFAULT

    _emit(
        f"WARNING: {CI_CHECKUP_WORKFLOW_KEY} in {project_file} is {raw!r}, which is not a string. "
        f"Using default {CI_CHECKUP_WORKFLOW_DEFAULT!r} instead."
    )
    return CI_CHECKUP_WORKFLOW_DEFAULT


def ci_checkup_branch(
    repo_root: "os.PathLike[str] | str",
    *,
    warn: Any = None,
) -> str:
    """Return the configured target branch for CI checkup (default 'main').

    Reads `.aw/config/project.json` under `ci_checkup_branch`.
    A non-string or empty string emits a warning and falls back to `CI_CHECKUP_BRANCH_DEFAULT`.
    """
    import sys as _sys

    def _emit(message: str) -> None:
        if warn is None:
            print(message, file=_sys.stderr)
        else:
            warn(message)

    from agent_workflows.project_context import project_config_dir

    project_file = project_config_dir(repo_root) / "project.json"
    try:
        data = json.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return CI_CHECKUP_BRANCH_DEFAULT
    if not isinstance(data, dict):
        return CI_CHECKUP_BRANCH_DEFAULT

    if CI_CHECKUP_BRANCH_KEY not in data:
        return CI_CHECKUP_BRANCH_DEFAULT

    raw = data.get(CI_CHECKUP_BRANCH_KEY)
    if raw is None:
        return CI_CHECKUP_BRANCH_DEFAULT

    if isinstance(raw, str):
        cleaned = raw.strip()
        if cleaned:
            return cleaned
        _emit(
            f"WARNING: {CI_CHECKUP_BRANCH_KEY} in {project_file} is empty string. "
            f"Using default {CI_CHECKUP_BRANCH_DEFAULT!r} instead."
        )
        return CI_CHECKUP_BRANCH_DEFAULT

    _emit(
        f"WARNING: {CI_CHECKUP_BRANCH_KEY} in {project_file} is {raw!r}, which is not a string. "
        f"Using default {CI_CHECKUP_BRANCH_DEFAULT!r} instead."
    )
    return CI_CHECKUP_BRANCH_DEFAULT


CI_RED_EXEMPT_SETS_KEY = "ci_red_exempt_sets"
CI_RED_EXEMPT_SETS_DEFAULT: Tuple[str, ...] = ()


def ci_red_exempt_sets(repo_root: Any = None, *, warn: Any = None) -> List[str]:
    """Read `ci_red_exempt_sets` from `.aw/config/project.json` (36guv-mow72 E-01).

    Returns a list of non-empty setid strings that are exempt from the red-CI
    run-start stop, defaulting to `[]`. If `repo_root` is a Mapping, validates it
    directly as a config dict; otherwise reads `.aw/config/project.json` under
    `repo_root`. Malformed values warn and fall back to `[]`.
    """
    from collections.abc import Mapping as _Mapping
    import sys as _sys
    from agent_workflows.project_context import project_config_dir

    def _emit(msg: str) -> None:
        if warn is None:
            print(msg, file=_sys.stderr)
        else:
            warn(msg)

    if isinstance(repo_root, _Mapping):
        data: Any = repo_root
        project_file: Any = "<dict>"
    else:
        try:
            rpath = Path(repo_root) if repo_root is not None else None
            cfg_dir = project_config_dir(rpath)
        except Exception:
            return list(CI_RED_EXEMPT_SETS_DEFAULT)

        project_file = cfg_dir / "project.json"
        if not project_file.is_file():
            return list(CI_RED_EXEMPT_SETS_DEFAULT)

        try:
            text = project_file.read_text(encoding="utf-8")
            data = json.loads(text)
        except Exception as exc:
            _emit(
                f"WARNING: {CI_RED_EXEMPT_SETS_KEY} in {project_file} could not be read: {exc}. "
                f"Using default {list(CI_RED_EXEMPT_SETS_DEFAULT)!r} instead."
            )
            return list(CI_RED_EXEMPT_SETS_DEFAULT)

        if not isinstance(data, dict):
            _emit(
                f"WARNING: {project_file} does not contain a JSON object. "
                f"Using default {list(CI_RED_EXEMPT_SETS_DEFAULT)!r} instead."
            )
            return list(CI_RED_EXEMPT_SETS_DEFAULT)

    if CI_RED_EXEMPT_SETS_KEY not in data:
        return list(CI_RED_EXEMPT_SETS_DEFAULT)

    raw = data.get(CI_RED_EXEMPT_SETS_KEY)
    if raw is None:
        return list(CI_RED_EXEMPT_SETS_DEFAULT)

    if not isinstance(raw, list):
        _emit(
            f"WARNING: {CI_RED_EXEMPT_SETS_KEY} in {project_file} is {raw!r}, which is not a list of strings. "
            f"Using default {list(CI_RED_EXEMPT_SETS_DEFAULT)!r} instead."
        )
        return list(CI_RED_EXEMPT_SETS_DEFAULT)

    cleaned: List[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            _emit(
                f"WARNING: {CI_RED_EXEMPT_SETS_KEY} in {project_file} contains invalid setid entry {item!r} "
                f"(must be a non-empty string). Using default {list(CI_RED_EXEMPT_SETS_DEFAULT)!r} instead."
            )
            return list(CI_RED_EXEMPT_SETS_DEFAULT)
        cleaned.append(item.strip())

    return cleaned
