"""Native, zero-runtime-dependency shell completion generators for the ``aw`` CLI.

tabcomp Order 01 (24yir-dig71): STATIC completion. ``introspect_cli_tree`` walks the argparse action
tree of the real CLI parser into a plain dict (subcommands + flags + positional ``choices``), applying
one explicit command-visibility policy so only genuine user commands are surfaced.
``generate_{bash,zsh,fish}_completion`` turn that tree into self-contained completion scripts binding
all three console-script aliases (``aw``, ``agentwf``, ``agent-workflows``). A command offers its OWN
arguments in the slot after its name, and a command that declares none offers NOTHING (compargs
13pug-yov93): the bash generator used to end its `case` with an unconditional top-level fallback, so every
command without a `case` arm (31 of 48 when the fix landed) suggested the whole command list, and
``aw completion in<TAB>`` offered ``index`` - a token the verb then rejected. Treat that count as a
census taken once, not a property: it moves with the command population, and the FIX does not depend on
it. Every token that originates from the parser
(command names, flags, and help text used as Zsh/Fish descriptions) is shell-escaped for its target
shell before interpolation, because this CLI's help text contains shell-special characters
(backticks and ``$``); no emitted script can be broken or injected by help text.

tabcomp Order 02 (80nox-tuj41): DYNAMIC contextual completion. ``complete_query`` answers a live
"complete this token stream" query from the CURRENT repository state - subcommands/flags in command
position, then contextual artifact tokens (plan/spec/backlog ``id6`` handles, Set ids, run ids) and
the per-type status vocabularies - and is exposed to the shells via the hidden ``aw __complete``
subcommand (see ``cli._run_dunder_complete``). It reuses the existing artifact authorities
(``agent_workflows.selectors``, ``.plans_index``, ``.artifact_core``, ``.artifact_naming``,
``.ipd_schema``, ``.attention_contract``, ``.backlog``) rather than re-scanning ad hoc. Two verified
shape facts drive the implementation: ``selectors.resolve_selectors`` needs a ``record_type`` and
returns ``pathlib.Path`` objects (NOT bare id6 tokens, so this module extracts the id6 from each
path via the naming grammar), and the CLI status arguments are free-form ``nargs="+"`` (NOT argparse
``choices``, so the status vocabularies come from ``ipd_schema``/``attention_contract``/``backlog``).
THAT STATUS FACT IS STILL TRUE, and is narrower than it reads now that this module DOES read positional
``choices`` (compargs 13pug-yov93): exactly three positionals carry them - ``migrate-layout action``,
``path root``, and ``completion target`` (given real ``choices`` by 13pug-yov93 E-08 so the reported
``aw completion <TAB>`` case became completable at all). Statuses are not among them.
A hard latency budget (<50ms) forbids the unscoped resolver sweep (measured ~500ms over the full
``executed/`` history); dynamic scans are therefore scoped to ACTIVE dispositions (``pending``/
``reusable`` plans, live specs/backlog) and capped.

tabcomp Order 03 (70cof-bud50): DROP-IN installation. ``resolve_completion_dir`` /
``install_shell_completion`` / ``uninstall_shell_completion`` write the generated script into the
shell's own auto-discovery directory (XDG-first, matching ``config.config_dir``'s precedence), bind
the console-script aliases per SHELL-SPECIFIC rules (bash command-name files, one ``#compdef``-bound
zsh ``_aw``, fish's in-file multi-``complete -c``), and never SILENTLY write ``~/.bashrc``/
``~/.zshrc``/``config.fish`` - the ONLY rc write in this module is the fenced remediation stanza of
compinert Order 01 below, applied only on explicit TTY consent, never under ``--yes`` and never
non-interactively. Every written file carries ``INSTALL_SENTINEL`` so install refuses to clobber a
foreign completion and uninstall removes only what this tool created.

compinert Order 01 (26cij-zaw10): CAN THE INSTALL ACTUALLY TAKE EFFECT? A drop-in file is only completed
if the shell's completion FRAMEWORK is loaded, and on many systems bash-completion is sourced only
by ``/etc/profile.d/bash_completion.sh`` (LOGIN shells), so a new terminal tab gets no completion at
all and the drop-in is inert. ``completion_framework_status`` reports that precondition as three
SEPARATE facts (entry script present / reachable from an interactive non-login shell / the user's rc
already sources it) so the caller can distinguish "install a package" from "add one line", and
``remediation_snippet``/``install_rc_stanza``/``remove_rc_stanza`` print and (ONLY on explicit TTY
consent) apply the one-line fix inside PAIRED FENCE MARKERS so it can be removed and upgraded.

THE NO-SILENT-WRITE PROMISE, STATED PRECISELY (compinert 26cij-zaw10, maintainer ruling 2026-09-12). The
drop-in installer itself still writes NO user rc/dotfile at all. The ONLY code here that can touch
``~/.bashrc`` is ``install_rc_stanza``/``remove_rc_stanza``, which write nothing unless their caller
passes explicit human consent obtained on a TTY; ``--yes`` is deliberately NOT consent, and a
non-interactive run never writes. Reading an rc file to report fact (c) is a READ, never a write.

This module is stdlib-only (``argparse``/``os``/``shlex``/``pathlib``/``subprocess``); it does NOT
import third-party completion libraries, and the ``argcomplete`` ecosystem hook lives in ``cli``
behind a soft import (no new runtime dependency). ``subprocess`` is used for exactly one thing: the
interactive-shell probe below, because asking bash what it loaded is ground truth where parsing rc
files to guess it is not.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from agent_workflows import config as _config
from agent_workflows import versioning as _versioning
from agent_workflows._cli_vocab import SUPPORTED_SHELLS as SUPPORTED_SHELLS

# The three console-script entrypoints (pyproject.toml [project.scripts]). Completion binds all three.
ENTRYPOINTS = ("aw", "agentwf", "agent-workflows")

# Command aliases recognized across dynamic and static shell completions.
_COMMAND_ALIASES: Dict[str, str] = {
    "lane": "lanes",
    "spec": "specs",
    "release": "releases",
    "conf": "config",
    "att": "next",
    "todo": "next",
    "attention": "next",
    "sanitize": "check-local-leaks",
    "clear-title": "reset-title",
    "restore-title": "reset-title",
    "opencode": "oc",
    "antigravity": "agy",
    "kiro-cli": "kiro",
    "openai-codex": "codex",
}


def _aliases_for(command: str, node: Optional[Dict[str, Any]] = None) -> List[str]:
    """Return all known aliases mapping to canonical ``command`` at ``node``."""
    subcmds = set(node.get("subcommands", {})) if node is not None else set()
    aliases = {
        alias
        for alias, canon in _COMMAND_ALIASES.items()
        if canon == command and alias not in subcmds
    }
    if node is not None:
        for alias, target in node.get("subcommand_aliases", {}).items():
            if target == command and alias not in subcmds:
                aliases.add(alias)
    return sorted(aliases)


def _visible_subcommands(
    action: argparse._SubParsersAction,
) -> List[str]:
    """Return the user-facing primary subcommand names of one ``_SubParsersAction``.

    The single command-visibility policy (24yir-dig71 E-01):
      * only names that have a ``_choices_actions`` help entry are primary commands - this EXCLUDES
        argparse aliases (``att``, ``spec``, ``sanitize``, ``antigravity``, ``opencode``), which share
        their parent's parser object and carry no separate help entry;
      * a help entry whose ``help`` is ``argparse.SUPPRESS`` (hidden) is excluded;
      * the internal pre-commit/pre-push gate family (any name ending in ``-gate``:
        ``ipd-executed-gate``, ``ipd-status-untooled-gate``, ``backlog-blocking-close-gate``,
        ``ipd-dependency-statement-gate``, ``precommit-scope-gate``, ``prepush-authorization-gate``)
        is excluded - they are machine hooks, never typed by a user.

    NOTE: the pre-argparse forwarding pseudo-commands ``oc``/``opencode``, ``agy``/``antigravity``,
    and ``pwatch`` are intercepted in ``cli._dispatch`` BEFORE parsing and have no argparse subtree,
    so their nested commands are not statically completable and are out of scope for this child.
    """
    names: List[str] = []
    for choice_action in action._choices_actions:
        name = choice_action.dest
        if choice_action.help is argparse.SUPPRESS:
            continue
        if name.endswith("-gate"):
            continue
        names.append(name)
    return names


def _flags_of(parser: argparse.ArgumentParser) -> List[Dict[str, str]]:
    """Return this parser's option flags as ``[{"flag": "--x", "help": "..."}]`` (sorted, deduped).

    Skips the ``_SubParsersAction`` (its option strings, if any, are not user flags) and any option
    whose help is ``argparse.SUPPRESS``. The primary long flag is preferred; every option string of
    a visible option is emitted so short flags complete too.
    """
    out: List[Dict[str, str]] = []
    seen = set()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            continue
        if getattr(action, "help", None) is argparse.SUPPRESS:
            continue
        for opt in action.option_strings:
            if opt and opt not in seen:
                seen.add(opt)
                out.append({"flag": opt, "help": action.help or ""})
    out.sort(key=lambda d: d["flag"])
    return out


def _flag_choices_of(parser: argparse.ArgumentParser) -> Dict[str, List[str]]:
    """Return ``{flag: [choices...]}`` for visible option flags declaring argparse ``choices``."""
    out: Dict[str, List[str]] = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            continue
        if getattr(action, "help", None) is argparse.SUPPRESS:
            continue
        if not action.option_strings or not action.choices:
            continue
        vals = sorted({str(c) for c in action.choices})
        for opt in action.option_strings:
            if opt:
                out[opt] = list(vals)
    return out


def _flag_takes_value_of(parser: argparse.ArgumentParser) -> List[str]:
    """Return sorted visible option strings that consume a following argument token."""
    out: set[str] = set()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            continue
        if getattr(action, "help", None) is argparse.SUPPRESS:
            continue
        if not action.option_strings:
            continue
        if action.nargs == 0:
            continue
        for opt in action.option_strings:
            if opt:
                out.add(opt)
    return sorted(out)


def _merge_flag_metadata(target: Dict[str, Any], source: Dict[str, Any]) -> None:
    """Merge ``flags``, ``flag_choices``, and ``flag_takes_value`` from ``source`` into ``target``."""
    by_flag: Dict[str, str] = {
        f["flag"]: f.get("help", "") for f in target.get("flags", []) if f.get("flag")
    }
    for f in source.get("flags", []):
        flag = f.get("flag")
        if not flag:
            continue
        if flag not in by_flag or (not by_flag[flag] and f.get("help")):
            by_flag[flag] = f.get("help", "")
    target["flags"] = [{"flag": k, "help": by_flag[k]} for k in sorted(by_flag)]

    choices: Dict[str, List[str]] = {
        k: list(v) for k, v in target.get("flag_choices", {}).items()
    }
    for k, vals in source.get("flag_choices", {}).items():
        merged = sorted(set(choices.get(k, [])) | {str(v) for v in vals})
        if merged:
            choices[k] = merged
    target["flag_choices"] = choices

    takes = set(target.get("flag_takes_value", [])) | set(
        source.get("flag_takes_value", [])
    )
    target["flag_takes_value"] = sorted(takes)


def _has_remainder_action(parser: argparse.ArgumentParser) -> bool:
    return any(a.nargs == argparse.REMAINDER for a in parser._actions)


def _find_parser_node(
    root: argparse.ArgumentParser, path: Sequence[str]
) -> Optional[argparse.ArgumentParser]:
    cur: argparse.ArgumentParser = root
    for seg in path:
        sp = next(
            (a for a in cur._actions if isinstance(a, argparse._SubParsersAction)),
            None,
        )
        if sp is None or seg not in sp.choices:
            return None
        cur = sp.choices[seg]
    return cur


def _find_tree_node(
    tree: Dict[str, Any], path: Sequence[str]
) -> Optional[Dict[str, Any]]:
    cur: Dict[str, Any] = tree
    for seg in path:
        sub = cur.get("subcommands", {}).get(seg)
        if sub is None:
            return None
        cur = sub
    return cur


def _attach_delegated_subtrees(
    parser: argparse.ArgumentParser,
    tree: Dict[str, Any],
    walk: Callable[[argparse.ArgumentParser], Dict[str, Any]],
) -> None:
    """Attach delegated ``REMAINDER`` parser subtrees/flags onto ``tree`` without mutating ``parser``.

    Subcommands in ``cli._build_parser()`` that forward ``argparse.REMAINDER`` tails to standalone
    parsers (``oc runipd``, ``agy runipd``, ``oc/agy review``, ``oc/agy integrate``,
    ``agy sessions/view``, ``run as/ipd``, ``pwatch``, ``runners``) declare no flags on their
    thin wrapper parser. Walking their real target parsers here keeps one single source of truth
    across ``introspect_cli_tree``, ``complete_query``, and all three static shell generators.
    """

    def _ready(path: Tuple[str, ...]) -> Optional[Dict[str, Any]]:
        pnode = _find_parser_node(parser, path)
        if pnode is None or not _has_remainder_action(pnode):
            return None
        return _find_tree_node(tree, path)

    oc_tree: Optional[Dict[str, Any]] = None
    agy_tree: Optional[Dict[str, Any]] = None
    kiro_tree: Optional[Dict[str, Any]] = None
    codex_tree: Optional[Dict[str, Any]] = None

    def _get_oc_tree() -> Dict[str, Any]:
        nonlocal oc_tree
        if oc_tree is None:
            from agent_workflows.runners import oc

            oc_tree = walk(oc.build_parser())
        return oc_tree

    def _get_agy_tree() -> Dict[str, Any]:
        nonlocal agy_tree
        if agy_tree is None:
            from agent_workflows.runners import agy

            agy_tree = walk(agy.build_parser())
        return agy_tree

    def _get_kiro_tree() -> Dict[str, Any]:
        nonlocal kiro_tree
        if kiro_tree is None:
            from agent_workflows.runners import kiro

            kiro_tree = walk(kiro.build_parser())
        return kiro_tree

    def _get_codex_tree() -> Dict[str, Any]:
        nonlocal codex_tree
        if codex_tree is None:
            from agent_workflows.runners import codex

            codex_tree = walk(codex.build_parser())
        return codex_tree

    def _attach_runner(
        runipd_path: Tuple[str, ...],
        review_path: Tuple[str, ...],
        integrate_path: Tuple[str, ...],
        get_runner_tree: Callable[[], Dict[str, Any]],
    ) -> None:
        run_node = _ready(runipd_path)
        if run_node is not None:
            rtree = get_runner_tree()
            run_node["subcommands"].update(rtree.get("subcommands", {}))
            run_node["subcommand_aliases"].update(rtree.get("subcommand_aliases", {}))
            _merge_flag_metadata(run_node, rtree)
            start_node = rtree.get("subcommands", {}).get("start")
            if start_node is not None:
                # Implicit-start shim: `aw oc run [SEL] --flag` accepts `start`'s flags directly.
                _merge_flag_metadata(run_node, start_node)

        rev_node = _ready(review_path)
        if rev_node is not None:
            rtree = get_runner_tree()
            _merge_flag_metadata(rev_node, rtree)
            start_node = rtree.get("subcommands", {}).get("start")
            if start_node is not None:
                _merge_flag_metadata(rev_node, start_node)

        int_node = _ready(integrate_path)
        if int_node is not None:
            rtree = get_runner_tree()
            _merge_flag_metadata(int_node, rtree)
            sub_int = rtree.get("subcommands", {}).get("integrate")
            if sub_int is not None:
                _merge_flag_metadata(int_node, sub_int)

    _attach_runner(
        ("oc", "runipd"), ("oc", "review"), ("oc", "integrate"), _get_oc_tree
    )
    _attach_runner(
        ("agy", "runipd"), ("agy", "review"), ("agy", "integrate"), _get_agy_tree
    )
    _attach_runner(
        ("kiro", "runipd"), ("kiro", "review"), ("kiro", "integrate"), _get_kiro_tree
    )
    _attach_runner(
        ("codex", "runipd"),
        ("codex", "review"),
        ("codex", "integrate"),
        _get_codex_tree,
    )

    for path in (("run", "as"), ("run", "ipd")):
        node = _ready(path)
        if node is not None:
            for get_rt in (
                _get_oc_tree,
                _get_agy_tree,
                _get_kiro_tree,
                _get_codex_tree,
            ):
                rtree = get_rt()
                _merge_flag_metadata(node, rtree)
                start_node = rtree.get("subcommands", {}).get("start")
                if start_node is not None:
                    _merge_flag_metadata(node, start_node)

    verb_router_meta: Dict[str, Any] = {
        "flags": [
            {
                "flag": "--as",
                "help": "Launch with a named runner profile.",
            },
            {
                "flag": "--host",
                "help": "Override the runner host (oc, agy, kiro, or codex).",
            },
        ],
        "flag_choices": {"--host": ["agy", "codex", "kiro", "oc"]},
        "flag_takes_value": ["--as", "--host"],
    }
    for path in (("review",), ("exec",), ("plan",), ("validate",)):
        node = _ready(path)
        if node is not None:
            for get_rt in (
                _get_oc_tree,
                _get_agy_tree,
                _get_kiro_tree,
                _get_codex_tree,
            ):
                rtree = get_rt()
                _merge_flag_metadata(node, rtree)
                start_node = rtree.get("subcommands", {}).get("start")
                if start_node is not None:
                    _merge_flag_metadata(node, start_node)
            _merge_flag_metadata(node, verb_router_meta)

    simple_delegates: Tuple[
        Tuple[Tuple[str, ...], Callable[[], argparse.ArgumentParser]], ...
    ] = (
        (
            ("oc", "prompt"),
            lambda: __import__(
                "agent_workflows.runners.oc", fromlist=["build_prompt_parser"]
            ).build_prompt_parser(),
        ),
        (
            ("agy", "prompt"),
            lambda: __import__(
                "agent_workflows.runners.agy", fromlist=["build_prompt_parser"]
            ).build_prompt_parser(),
        ),
        (
            ("kiro", "prompt"),
            lambda: __import__(
                "agent_workflows.runners.kiro", fromlist=["build_prompt_parser"]
            ).build_prompt_parser(),
        ),
        (
            ("codex", "prompt"),
            lambda: __import__(
                "agent_workflows.runners.codex", fromlist=["build_prompt_parser"]
            ).build_prompt_parser(),
        ),
        (
            ("agy", "sessions"),
            lambda: __import__(
                "agent_workflows.agy_sessions", fromlist=["build_parser"]
            ).build_parser(),
        ),
        (
            ("agy", "view"),
            lambda: __import__(
                "agent_workflows.agy_view", fromlist=["build_parser"]
            ).build_parser(),
        ),
        (
            ("pwatch",),
            lambda: __import__(
                "agent_workflows.pwatch", fromlist=["build_parser"]
            ).build_parser(),
        ),
        (
            ("runners",),
            lambda: __import__(
                "agent_workflows.runners_monitor", fromlist=["build_parser"]
            ).build_parser(),
        ),
    )
    for path, builder in simple_delegates:
        node = _ready(path)
        if node is not None:
            dtree = walk(builder())
            _merge_flag_metadata(node, dtree)
            if dtree.get("subcommands"):
                node["subcommands"].update(dtree["subcommands"])
            if dtree.get("subcommand_aliases"):
                node["subcommand_aliases"].update(dtree["subcommand_aliases"])


def _positional_choices(parser: argparse.ArgumentParser) -> List[str]:
    """Return the argparse ``choices`` of this parser's FIRST user-facing positional, else ``[]``.

    compargs 13pug-yov93 E-02. A command's arguments are not always subparsers: ``aw migrate-layout`` and
    ``aw path`` express theirs as a positional with a fixed ``choices`` vocabulary, which
    ``introspect_cli_tree``'s subparser-only walk could not see, so the generated script had nothing
    true to offer for them. Only the FIRST positional is read, because the completion scripts
    complete the slot immediately after the command name and a later positional's vocabulary is not
    valid there.

    DELIBERATELY SILENT for an unconstrained positional (a path, a selector, an id6): a positional
    with no ``choices`` declares no vocabulary, and inventing one is how the fall-through defect this
    function was added to fix began. Dynamic values come from ``complete_query`` instead.
    """
    for action in parser._actions:
        if action.option_strings:
            continue
        if isinstance(action, argparse._SubParsersAction):
            continue
        if getattr(action, "help", None) is argparse.SUPPRESS:
            continue
        if action.choices:
            return [str(c) for c in action.choices]
        return []
    return []


def introspect_cli_tree(parser: argparse.ArgumentParser) -> Dict[str, Any]:
    """Recursively extract the user-facing command tree from an argparse parser (24yir-dig71 E-01).

    Returns ``{"flags": [...], "flag_choices": {...}, "flag_takes_value": [...], "subcommands": {name: <same shape>}, "choices": [...], "subcommand_aliases": {alias: primary}}``
    without mutating the parser. Models the recursion on ``cli._apply_descriptions`` (it walks
    ``_SubParsersAction.choices``), but applies the ``_visible_subcommands`` policy so internal gate
    commands and hidden aliases are absent from the tree.

    ``choices`` (compargs 13pug-yov93 E-02) carries the fixed vocabulary of the node's FIRST user-facing
    positional, captured under its OWN key rather than merged into ``subcommands``: choice tokens are
    not subcommands (they do not nest and carry no flags of their own), so conflating them would make
    a generator emit a third level for something that cannot have one. An unconstrained positional
    deliberately contributes NOTHING, because a positional with no ``choices`` declares no vocabulary
    and guessing one is the defect class this key exists to end.
    """

    def walk(node: argparse.ArgumentParser) -> Dict[str, Any]:
        tree: Dict[str, Any] = {
            "flags": _flags_of(node),
            "flag_choices": _flag_choices_of(node),
            "flag_takes_value": _flag_takes_value_of(node),
            "subcommands": {},
            "subcommand_aliases": {},
            "choices": _positional_choices(node),
        }
        for action in node._actions:
            if isinstance(action, argparse._SubParsersAction):
                primary_names = _visible_subcommands(action)
                for k, sub in action.choices.items():
                    if k not in primary_names:
                        for prim in primary_names:
                            if action.choices.get(prim) is sub:
                                tree["subcommand_aliases"][k] = prim
                                break
                for name in primary_names:
                    sub = action.choices.get(name)
                    if sub is not None:
                        tree["subcommands"][name] = walk(sub)
        return tree

    result = walk(parser)
    _attach_delegated_subtrees(parser, result, walk)
    return result


def _node_candidates(node: Dict[str, Any]) -> List[str]:
    """The tokens valid in the slot right after ``node``'s command name: subcommands + choices + subcommand_aliases.

    compargs 13pug-yov93 E-03. MERGED, not either/or, so a command that ever gains multiple kinds completes
    all of them.
    """
    return sorted(
        set(node.get("subcommands", {}))
        | set(node.get("choices", []) or [])
        | set(node.get("subcommand_aliases", {}))
    )


def _all_command_paths(tree: Dict[str, Any]) -> List[List[str]]:
    """Flatten the tree into every command path (list of tokens), deepest-first-friendly order."""
    paths: List[List[str]] = []

    def rec(node: Dict[str, Any], prefix: List[str]) -> None:
        for name, sub in sorted(node.get("subcommands", {}).items()):
            path = prefix + [name]
            paths.append(path)
            rec(sub, path)

    rec(tree, [])
    return paths


def _top_level(tree: Dict[str, Any]) -> List[str]:
    return sorted(tree.get("subcommands", {}).keys())


# --------------------------------------------------------------------------------------
# Per-shell escaping. Help text in this CLI contains backticks and `$`; every emitted token that
# originates from the parser is escaped for its target shell before interpolation.
# --------------------------------------------------------------------------------------


def _bash_word(token: str) -> str:
    """POSIX single-word quote (safe inside a bash `words="..."`-style list via shlex.quote)."""
    return shlex.quote(token)


def _zsh_desc(text: str) -> str:
    """Escape a description for a Zsh `_arguments`/`_values` ``'name:desc'`` spec (single-quoted).

    Collapse to one line, then escape the Zsh-special chars that would break a single-quoted spec or
    inject: a single quote (close the quote), backslash, backtick, ``$`` (command/param expansion),
    and the ``:`` / ``[`` / ``]`` that are structural in `_arguments` specs.
    """
    t = " ".join(text.split())
    t = t.replace("\\", "\\\\")
    t = t.replace("'", "'\\''")
    for ch in ("`", "$", ":", "[", "]"):
        t = t.replace(ch, "\\" + ch)
    return t


def _fish_word(token: str) -> str:
    """Single-quote a token for Fish (only ``'`` and ``\\`` are special inside single quotes)."""
    return "'" + token.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _fish_desc(text: str) -> str:
    """One-line, single-quote-safe description body for a Fish ``-d '...'``."""
    t = " ".join(text.split())
    return t.replace("\\", "\\\\").replace("'", "\\'")


# --------------------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------------------


def _brief_desc(text: str, limit: int = 96) -> str:
    """Shorten a flag help string to one concise clause for shell completion menus."""
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    dot = collapsed.find(". ")
    if 0 < dot <= limit:
        return collapsed[: dot + 1]
    cut = collapsed.rfind(" ", 0, limit - 2)
    if cut <= 0:
        cut = limit - 3
    return collapsed[:cut].rstrip(" ,;:") + "..."


def _zsh_word(token: str) -> str:
    """Single-quote a token for Zsh."""
    return "'" + token.replace("'", "'\\''") + "'"


def _zsh_flag_spec(flag: str, desc: str) -> str:
    """Format one ``'flag:description'`` entry for Zsh ``_describe``."""
    f_esc = flag.replace("\\", "\\\\").replace("'", "'\\''").replace(":", "\\:")
    d_esc = _zsh_desc(_brief_desc(desc)) if desc else ""
    return f"'{f_esc}:{d_esc}'" if d_esc else f"'{f_esc}'"


def _group_flag_choices(
    flag_choices: Dict[str, List[str]],
) -> List[Tuple[List[str], List[str]]]:
    """Group option strings sharing identical choice lists for compact case arms."""
    grouped: Dict[Tuple[str, ...], List[str]] = {}
    for flag in sorted(flag_choices):
        vals = tuple(sorted({str(v) for v in flag_choices[flag]}))
        if vals:
            grouped.setdefault(vals, []).append(flag)
    return [
        (flags, list(vals))
        for vals, flags in sorted(grouped.items(), key=lambda kv: kv[1])
    ]


def _node_has_bash_or_zsh_content(node: Dict[str, Any]) -> bool:
    if _node_candidates(node) or node.get("flags") or node.get("flag_choices"):
        return True
    return any(
        _node_has_bash_or_zsh_content(sc) for sc in node.get("subcommands", {}).values()
    )


def generate_bash_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a self-contained Bash completion script binding all three entrypoints (24yir-dig71 E-02).

    Emits a single ``_aw_completion`` function that offers the top-level commands in the command
    slot, then, in the slot after a command, THAT COMMAND'S OWN arguments: its nested subcommands,
    subcommand aliases, and the fixed ``choices`` vocabulary of its first positional. A command with
    none of these offers NOTHING, so bash falls back to its own default (filenames) instead of
    proposing a token that cannot be valid there. Flags (per-command, including delegated parsers)
    are offered when the current word starts with ``-``, and option ``choices`` are offered when
    the previous word is a choices-bearing flag. Every command, choice and flag token is
    ``shlex.quote``d before being placed in the completion word list.

    THE FALL-THROUGH IS GONE ON PURPOSE (compargs 13pug-yov93 E-01). This function used to end its `case`
    with an unconditional top-level ``COMPREPLY=``, so any command without a `case` arm (31 of 48 when
    the fix landed) suggested the whole command list: ``aw completion in<TAB>`` offered ``index``, which
    the verb then rejected. Do not reintroduce a default arm; an empty ``COMPREPLY`` is the correct
    answer when the parser declares no vocabulary for the position.
    """
    if tree is None:
        tree = _lazy_tree()
    top = tree.get("subcommands", {})
    top_names = " ".join(_bash_word(n) for n in sorted(top))
    root_flags_str = " ".join(
        _bash_word(f["flag"]) for f in tree.get("flags", []) if f.get("flag")
    )
    root_takes_val = sorted(set(tree.get("flag_takes_value", [])))

    def emit_flag_choices(node: Dict[str, Any], indent: str) -> List[str]:
        grouped = _group_flag_choices(node.get("flag_choices", {}))
        if not grouped:
            return []
        out = [f'{indent}case "$prev" in']
        for flags, vals in grouped:
            pat = "|".join(_bash_word(f) for f in flags)
            vals_str = " ".join(_bash_word(v) for v in vals)
            out.append(f"{indent}    {pat})")
            out.append(
                f'{indent}        COMPREPLY=( $(compgen -W {shlex.quote(vals_str)} -- "$cur") )'
            )
            out.append(f"{indent}        return 0")
            out.append(f"{indent}        ;;")
        out.append(f"{indent}esac")
        return out

    def emit_level(node: Dict[str, Any], depth: int, indent: str) -> List[str]:
        subcmds = node.get("subcommands", {})
        sub_aliases = node.get("subcommand_aliases", {})
        lines: List[str] = []

        children_with_content = [
            (name, subcmds[name])
            for name in sorted(subcmds)
            if _node_has_bash_or_zsh_content(subcmds[name])
        ]
        if not children_with_content:
            return lines

        word_expr = (
            '"${COMP_WORDS[_off]}"'
            if depth == 0
            else f'"${{COMP_WORDS[_off+{depth}]}}"'
        )
        lines.append(f"{indent}case {word_expr} in")
        for name, child in children_with_content:
            patterns = [_bash_word(name)]
            if depth == 0:
                patterns += [_bash_word(a) for a in _aliases_for(name, node)]
            else:
                patterns += [
                    _bash_word(a)
                    for a, target in sorted(sub_aliases.items())
                    if target == name
                ]
            pattern_str = "|".join(patterns)

            lines.append(f"{indent}    {pattern_str})")
            child_lines = emit_level(child, depth + 1, indent + "            ")
            if child_lines:
                lines.append(
                    f"{indent}        if (( COMP_CWORD > _off + {depth + 1} )); then"
                )
                lines.extend(child_lines)
                lines.append(f"{indent}        fi")

            lines.extend(emit_flag_choices(child, indent + "        "))

            child_flags = " ".join(
                _bash_word(f["flag"]) for f in child.get("flags", []) if f.get("flag")
            )
            if child_flags:
                lines.append(f'{indent}        if [[ "$cur" == -* ]]; then')
                lines.append(
                    f'{indent}            COMPREPLY=( $(compgen -W {shlex.quote(child_flags)} -- "$cur") )'
                )
                lines.append(f"{indent}            return 0")
                lines.append(f"{indent}        fi")

            cands = _node_candidates(child)
            if cands:
                cands_str = " ".join(_bash_word(c) for c in cands)
                lines.append(
                    f"{indent}        if (( COMP_CWORD == _off + {depth + 1} )); then"
                )
                lines.append(
                    f'{indent}            COMPREPLY=( $(compgen -W {shlex.quote(cands_str)} -- "$cur") )'
                )
                lines.append(f"{indent}            return 0")
                lines.append(f"{indent}        fi")

            lines.append(f"{indent}        return 0")
            lines.append(f"{indent}        ;;")
        lines.append(f"{indent}esac")
        return lines

    cases = emit_level(tree, 0, "    ")
    root_choice_lines = emit_flag_choices(tree, "        ")

    skip_loop = [
        "    local _off=1",
        "    while (( _off < COMP_CWORD )); do",
        '        case "${COMP_WORDS[_off]}" in',
    ]
    if root_takes_val:
        pat = "|".join(_bash_word(f) for f in root_takes_val)
        skip_loop += [
            f"            {pat})",
            "                _off=$((_off + 2))",
            "                ;;",
        ]
    skip_loop += [
        "            -*)",
        "                _off=$((_off + 1))",
        "                ;;",
        "            *)",
        "                break",
        "                ;;",
        "        esac",
        "    done",
    ]

    lines = [
        "# bash completion for aw (agent-workflows). Generated by `aw completion bash`.",
        "# Source it:  source <(aw completion bash)",
        "_aw_completion() {",
        "    local cur prev words cword",
        "    COMPREPLY=()",
        '    cur="${COMP_WORDS[COMP_CWORD]}"',
        '    prev=""',
        "    if (( COMP_CWORD > 0 )); then",
        '        prev="${COMP_WORDS[COMP_CWORD-1]}"',
        "    fi",
        *skip_loop,
        "    if (( _off > COMP_CWORD )); then",
        *root_choice_lines,
        "        return 0",
        "    fi",
        "    if (( COMP_CWORD == _off )); then",
        '        if [[ "$cur" == -* ]]; then',
        f'            COMPREPLY=( $(compgen -W {shlex.quote(root_flags_str)} -- "$cur") )',
        "        else",
        f'            COMPREPLY=( $(compgen -W {shlex.quote(top_names)} -- "$cur") )',
        "        fi",
        "        return 0",
        "    fi",
        *cases,
        # compargs 13pug-yov93 E-01: NO default arm and NO post-`esac` fallback. A command with no arm
        # leaves COMPREPLY empty, which is bash's signal to use its own default completion.
        "    return 0",
        "}",
        f"complete -F _aw_completion {' '.join(ENTRYPOINTS)}",
        "",
    ]
    return "\n".join(lines)


def generate_zsh_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a native Zsh ``#compdef`` completion script binding all three entrypoints (24yir-dig71 E-02).

    Completes top-level commands, nested subcommands, positional ``choices``, per-command flags
    (with ``_zsh_desc``-escaped descriptions via ``_describe``), and option ``choices`` at every
    command depth, including delegated parsers (``agy run``, ``oc run``, etc.).
    """
    if tree is None:
        tree = _lazy_tree()
    top = tree.get("subcommands", {})
    top_specs = " ".join(_zsh_word(name) for name in sorted(top))
    root_takes_val = sorted(set(tree.get("flag_takes_value", [])))

    def emit_flag_choices(node: Dict[str, Any], indent: str) -> List[str]:
        grouped = _group_flag_choices(node.get("flag_choices", {}))
        if not grouped:
            return []
        out = [f'{indent}case "$prev" in']
        for flags, vals in grouped:
            pat = "|".join(_zsh_word(f) for f in flags)
            vals_str = " ".join(_zsh_word(v) for v in vals)
            out.append(f"{indent}    ({pat})")
            out.append(f"{indent}        _values 'value' {vals_str}")
            out.append(f"{indent}        return 0")
            out.append(f"{indent}        ;;")
        out.append(f"{indent}esac")
        return out

    def emit_flags_block(node: Dict[str, Any], indent: str) -> List[str]:
        flags = [f for f in node.get("flags", []) if f.get("flag")]
        if not flags:
            return []
        specs = [_zsh_flag_spec(f["flag"], f.get("help", "")) for f in flags]
        out = [
            f'{indent}if [[ "$cur" == -* ]]; then',
            f"{indent}    _opts=(",
        ]
        for spec in specs:
            out.append(f"{indent}        {spec}")
        out += [
            f"{indent}    )",
            f"{indent}    _describe -t options 'option' _opts",
            f"{indent}    return 0",
            f"{indent}fi",
        ]
        return out

    def emit_level(node: Dict[str, Any], depth: int, indent: str) -> List[str]:
        subcmds = node.get("subcommands", {})
        sub_aliases = node.get("subcommand_aliases", {})
        lines: List[str] = []

        children_with_content = [
            (name, subcmds[name])
            for name in sorted(subcmds)
            if _node_has_bash_or_zsh_content(subcmds[name])
        ]
        if not children_with_content:
            return lines

        word_expr = '"${words[_off]}"' if depth == 0 else f'"${{words[_off+{depth}]}}"'
        lines.append(f"{indent}case {word_expr} in")
        for name, child in children_with_content:
            patterns = [_zsh_word(name)]
            if depth == 0:
                patterns += [_zsh_word(a) for a in _aliases_for(name, node)]
            else:
                patterns += [
                    _zsh_word(a)
                    for a, target in sorted(sub_aliases.items())
                    if target == name
                ]
            pattern_str = "|".join(patterns)

            lines.append(f"{indent}    ({pattern_str})")
            child_lines = emit_level(child, depth + 1, indent + "            ")
            if child_lines:
                lines.append(
                    f"{indent}        if (( CURRENT > _off + {depth + 1} )); then"
                )
                lines.extend(child_lines)
                lines.append(f"{indent}        fi")

            lines.extend(emit_flag_choices(child, indent + "        "))
            lines.extend(emit_flags_block(child, indent + "        "))

            cands = _node_candidates(child)
            if cands:
                sub_specs = " ".join(_zsh_word(s) for s in cands)
                lines.append(
                    f"{indent}        if (( CURRENT == _off + {depth + 1} )); then"
                )
                lines.append(f"{indent}            _values 'subcommand' {sub_specs}")
                lines.append(f"{indent}            return 0")
                lines.append(f"{indent}        fi")

            lines.append(f"{indent}        return 0")
            lines.append(f"{indent}        ;;")
        lines.append(f"{indent}esac")
        return lines

    cases = emit_level(tree, 0, "    ")
    root_choice_lines = emit_flag_choices(tree, "        ")
    root_flags_lines = emit_flags_block(tree, "        ")

    skip_loop = [
        "    local _off=2",
        "    while (( _off < CURRENT )); do",
        '        case "${words[_off]}" in',
    ]
    if root_takes_val:
        pat = "|".join(_zsh_word(f) for f in root_takes_val)
        skip_loop += [
            f"            ({pat})",
            "                (( _off += 2 ))",
            "                ;;",
        ]
    skip_loop += [
        "            (-*)",
        "                (( _off += 1 ))",
        "                ;;",
        "            (*)",
        "                break",
        "                ;;",
        "        esac",
        "    done",
    ]

    lines = [
        f"#compdef {' '.join(ENTRYPOINTS)}",
        "# zsh completion for aw (agent-workflows). Generated by `aw completion zsh`.",
        "_aw_completion() {",
        '    local curcontext="$curcontext" cur prev',
        "    local -a _opts",
        '    cur="${words[CURRENT]}"',
        '    prev=""',
        '    (( CURRENT > 1 )) && prev="${words[CURRENT-1]}"',
        *skip_loop,
        "    if (( _off > CURRENT )); then",
        *root_choice_lines,
        "        return 0",
        "    fi",
        "    if (( CURRENT == _off )); then",
        *root_flags_lines,
        f"        _values 'command' {top_specs}",
        "        return 0",
        "    fi",
        *cases,
        "    return 0",
        "}",
        '_aw_completion "$@"',
        "",
    ]
    return "\n".join(lines)


def _fish_flag_line(
    entry: str,
    cond: str,
    flag: str,
    desc: str,
    choices: Optional[List[str]] = None,
) -> Optional[str]:
    if flag.startswith("--") and len(flag) > 2:
        flag_spec = f"-l {_fish_word(flag[2:])}"
    elif flag.startswith("-") and len(flag) == 2:
        flag_spec = f"-s {_fish_word(flag[1:])}"
    else:
        return None
    parts = [f"complete -c {entry} -n {cond} {flag_spec}"]
    if choices:
        parts.append(f"-x -a {_fish_word(' '.join(choices))}")
    if desc:
        parts.append(f"-d '{_fish_desc(_brief_desc(desc))}'")
    return " ".join(parts)


def generate_fish_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a native Fish ``complete -c`` completion script binding all three entrypoints (E-02).

    Top-level commands and root flags complete when ``__fish_use_subcommand`` holds; each command's
    own arguments (subcommands, aliases, positional ``choices``) and flags (including delegated
    parsers and option ``choices``) complete under its ``__fish_seen_subcommand_from`` scope.
    The secondary console-script aliases inherit ``aw``'s full completion via Fish's ``-w`` wrap.
    """
    if tree is None:
        tree = _lazy_tree()
    top = tree.get("subcommands", {})
    primary_entry = ENTRYPOINTS[0]

    lines = [
        "# fish completion for aw (agent-workflows). Generated by `aw completion fish`.",
    ]
    for name in sorted(top):
        lines.append(
            f"complete -c {primary_entry} -n __fish_use_subcommand -a {_fish_word(name)}"
        )
    root_flag_choices = tree.get("flag_choices", {})
    for f in tree.get("flags", []):
        flag = f.get("flag", "")
        if not flag:
            continue
        line = _fish_flag_line(
            primary_entry,
            "__fish_use_subcommand",
            flag,
            f.get("help", ""),
            root_flag_choices.get(flag),
        )
        if line:
            lines.append(line)

    def walk_fish(
        node: Dict[str, Any],
        ancestor_patterns: List[str],
        ancestor_tokens: set[str],
    ) -> None:
        subcmds = node.get("subcommands", {})
        sub_aliases = node.get("subcommand_aliases", {})
        for name in sorted(subcmds):
            child = subcmds[name]
            if not ancestor_patterns:
                patterns = [name] + _aliases_for(name, node)
            else:
                patterns = [name] + [
                    a for a, target in sorted(sub_aliases.items()) if target == name
                ]

            cond_clause = "__fish_seen_subcommand_from " + " ".join(patterns)
            current_ancestors = ancestor_patterns + [cond_clause]
            current_tokens = ancestor_tokens | set(patterns)
            full_cond = "; and ".join(current_ancestors)

            child_sub_tokens = sorted(
                (
                    set(child.get("subcommands", {}))
                    | set(child.get("subcommand_aliases", {}))
                )
                - current_tokens
            )
            if child_sub_tokens:
                own_cond = (
                    f"{full_cond}; and not __fish_seen_subcommand_from "
                    + " ".join(child_sub_tokens)
                )
            else:
                own_cond = full_cond

            own_cond_q = _fish_word(own_cond)
            for c in _node_candidates(child):
                lines.append(
                    f"complete -c {primary_entry} -n {own_cond_q} -a {_fish_word(c)}"
                )
            child_flag_choices = child.get("flag_choices", {})
            for f in child.get("flags", []):
                flag = f.get("flag", "")
                if not flag:
                    continue
                line = _fish_flag_line(
                    primary_entry,
                    own_cond_q,
                    flag,
                    f.get("help", ""),
                    child_flag_choices.get(flag),
                )
                if line:
                    lines.append(line)
            walk_fish(child, current_ancestors, current_tokens)

    walk_fish(tree, [], set())
    for alias_entry in ENTRYPOINTS[1:]:
        lines.append(f"complete -c {alias_entry} -w {primary_entry}")

    lines.append("")
    return "\n".join(lines)


def _collect_flags(tree: Dict[str, Any], acc: set) -> None:
    for f in tree.get("flags", []):
        acc.add(f["flag"])
    for sub in tree.get("subcommands", {}).values():
        _collect_flags(sub, acc)


def _lazy_parser() -> argparse.ArgumentParser:
    """Build the real CLI parser on demand (avoids a circular import at module load)."""
    from agent_workflows import cli

    return cli._build_parser()


_CACHED_DEFAULT_TREE: Optional[Dict[str, Any]] = None


def _lazy_tree() -> Dict[str, Any]:
    """Return the cached introspected tree for the default CLI parser."""
    global _CACHED_DEFAULT_TREE
    if _CACHED_DEFAULT_TREE is None:
        _CACHED_DEFAULT_TREE = introspect_cli_tree(_lazy_parser())
    return _CACHED_DEFAULT_TREE


def _lazy_profile_parser() -> argparse.ArgumentParser:
    """Build the standalone ``aw-profile`` CLI parser on demand."""
    from agent_workflows import aw_profile

    return aw_profile.build_parser()


_PROFILE_DIR_FLAGS = frozenset({"--runs-dir", "--scan", "--cache-dir"})
_PROFILE_FILE_FLAGS = frozenset({"--out"})


def generate_profile_bash_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a self-contained Bash completion script for ``aw-profile``."""
    if tree is None:
        tree = introspect_cli_tree(_lazy_profile_parser())
    subcmds = tree.get("subcommands", {})
    sub_names = " ".join(_bash_word(n) for n in sorted(subcmds))
    root_flags = " ".join(
        _bash_word(f["flag"]) for f in tree.get("flags", []) if f.get("flag")
    )

    lines: List[str] = [
        "# Bash completion for aw-profile (generated from aw_profile.build_parser())",
        "_aw_profile_completion() {",
        "  local cur prev cmd",
        '  cur="${COMP_WORDS[COMP_CWORD]}"',
        '  prev=""',
        "  if [[ $COMP_CWORD -ge 1 ]]; then",
        '    prev="${COMP_WORDS[COMP_CWORD-1]}"',
        "  fi",
        "",
        "  # Path completions for directory- and file-taking flags",
        '  case "$prev" in',
        "    --runs-dir|--scan|--cache-dir)",
        '      COMPREPLY=( $(compgen -d -- "$cur") )',
        "      return 0",
        "      ;;",
        "    --out)",
        '      COMPREPLY=( $(compgen -f -- "$cur") )',
        "      return 0",
        "      ;;",
        "  esac",
        "",
        "  if [[ $COMP_CWORD -eq 1 ]]; then",
        '    if [[ "$cur" == -* ]]; then',
        f'      COMPREPLY=( $(compgen -W "{root_flags}" -- "$cur") )',
        "    else",
        f'      COMPREPLY=( $(compgen -W "{sub_names}" -- "$cur") )',
        "    fi",
        "    return 0",
        "  fi",
        "",
        '  cmd="${COMP_WORDS[1]}"',
        '  case "$cmd" in',
    ]
    for name in sorted(subcmds):
        node = subcmds[name]
        flags_str = " ".join(
            _bash_word(f["flag"]) for f in node.get("flags", []) if f.get("flag")
        )
        lines.append(f"    {_bash_word(name)})")
        lines.append('      if [[ "$cur" == -* ]]; then')
        lines.append(f'        COMPREPLY=( $(compgen -W "{flags_str}" -- "$cur") )')
        if name == "ingest":
            lines.append("      else")
            lines.append('        COMPREPLY=( $(compgen -f -- "$cur") )')
        lines.append("      fi")
        lines.append("      return 0")
        lines.append("      ;;")
    lines += [
        "  esac",
        "  return 0",
        "}",
        "complete -F _aw_profile_completion aw-profile",
        "",
    ]
    return "\n".join(lines)


def generate_profile_zsh_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a native Zsh ``#compdef aw-profile`` completion script."""
    if tree is None:
        tree = introspect_cli_tree(_lazy_profile_parser())
    subcmds = tree.get("subcommands", {})

    lines: List[str] = [
        "#compdef aw-profile",
        "# Zsh completion for aw-profile (generated from aw_profile.build_parser())",
        "",
        "_aw_profile_subcommands() {",
        "  local -a subcmds",
        "  subcmds=(",
    ]
    for name in sorted(subcmds):
        desc = _zsh_desc(subcmds[name].get("help", ""))
        lines.append(f"    '{name}:{desc}'")
    lines += [
        "  )",
        "  _describe -t subcommands 'aw-profile command' subcmds",
        "}",
        "",
        "_aw-profile() {",
        "  local context state line",
        "  _arguments -C \\",
        "    '(-h --help)'{-h,--help}'[Show help and exit]' \\",
        "    '1:command:_aw_profile_subcommands' \\",
        "    '*::arg:->args'",
        "",
        '  case "$state" in',
        "    args)",
        '      case "$words[1]" in',
    ]
    for name in sorted(subcmds):
        node = subcmds[name]
        lines.append(f"        {name})")
        arg_specs: List[str] = []
        for f in node.get("flags", []):
            flag = f.get("flag", "")
            if not flag:
                continue
            desc = _zsh_desc(f.get("help", ""))
            if flag in _PROFILE_DIR_FLAGS:
                arg_specs.append(f"            '*{flag}[{desc}]:directory:_files -/'")
            elif flag in _PROFILE_FILE_FLAGS:
                arg_specs.append(f"            '{flag}[{desc}]:file:_files'")
            elif flag in ("--max-depth", "--level", "--since", "--until", "--batch"):
                arg_specs.append(f"            '{flag}[{desc}]:value:'")
            elif flag == "--inspect":
                arg_specs.append(f"            '{flag}[{desc}]::count:'")
            else:
                arg_specs.append(f"            '{flag}[{desc}]'")
        if name == "ingest":
            arg_specs.append("            '*:bundle or trace:_files'")
        lines.append("          _arguments \\")
        lines.append(" \\\n".join(arg_specs))
        lines.append("          ;;")
    lines += [
        "      esac",
        "      ;;",
        "  esac",
        "}",
        "",
        'if [[ "$funcstack[1]" == "_aw-profile" ]]; then',
        '  _aw-profile "$@"',
        "fi",
        "",
    ]
    return "\n".join(lines)


def generate_profile_fish_completion(tree: Dict[str, Any] | None = None) -> str:
    """Emit a native Fish completion script for ``aw-profile``."""
    if tree is None:
        tree = introspect_cli_tree(_lazy_profile_parser())
    subcmds = tree.get("subcommands", {})
    sub_names_list = " ".join(sorted(subcmds))

    lines: List[str] = [
        "# Fish completion for aw-profile (generated from aw_profile.build_parser())",
        "complete -c aw-profile -f",
    ]
    for name in sorted(subcmds):
        desc = _fish_desc(subcmds[name].get("help", ""))
        lines.append(
            f"complete -c aw-profile -n '__fish_use_subcommand' -a {_fish_word(name)} -d '{desc}'"
        )
    for name in sorted(subcmds):
        node = subcmds[name]
        cond = f"__fish_seen_subcommand_from {name}"
        if name == "ingest":
            lines.append(f"complete -c aw-profile -n '{cond}' -F")
        for f in node.get("flags", []):
            flag = f.get("flag", "")
            if not flag:
                continue
            desc = _fish_desc(f.get("help", ""))
            if flag.startswith("--"):
                flag_spec = f"-l {flag[2:]}"
            elif flag.startswith("-") and len(flag) == 2:
                flag_spec = f"-s {flag[1:]}"
            else:
                continue
            if flag in _PROFILE_DIR_FLAGS:
                lines.append(
                    f"complete -c aw-profile -n '{cond}' {flag_spec} -r -a '(__fish_complete_directories)' -d '{desc}'"
                )
            elif flag in _PROFILE_FILE_FLAGS:
                lines.append(
                    f"complete -c aw-profile -n '{cond}' {flag_spec} -r -F -d '{desc}'"
                )
            else:
                lines.append(
                    f"complete -c aw-profile -n '{cond}' {flag_spec} -d '{desc}'"
                )
    # Keep root help available before any subcommand is chosen.
    lines.append(
        f"complete -c aw-profile -n 'not __fish_seen_subcommand_from {sub_names_list}' -s h -l help -d 'Show help and exit'"
    )
    lines.append("")
    return "\n".join(lines)


_PROFILE_GENERATORS = {
    "bash": generate_profile_bash_completion,
    "zsh": generate_profile_zsh_completion,
    "fish": generate_profile_fish_completion,
}


def generate_profile(shell: str) -> str:
    """Generate the ``aw-profile`` completion script for ``shell`` (bash|zsh|fish)."""
    return _PROFILE_GENERATORS[shell]()


# Re-export the flatten helper for tests / child 02.
all_command_paths = _all_command_paths
top_level_commands = _top_level


_GENERATORS = {
    "bash": generate_bash_completion,
    "zsh": generate_zsh_completion,
    "fish": generate_fish_completion,
}


def generate(shell: str) -> str:
    """Generate the completion script for ``shell`` (bash|zsh|fish); raises KeyError otherwise."""
    return _GENERATORS[shell]()


# ======================================================================================
# tabcomp Order 02 (80nox-tuj41): dynamic, repository-state contextual completion.
#
# `complete_query(words, cword, repo_root)` is the single query engine the shells reach through
# `aw __complete` (cli._run_dunder_complete). It returns BARE prefix-matching candidate tokens for
# the word at index `cword`, reusing the artifact authorities. Everything here is stdlib-only and
# fails SOFT: any lookup error yields [] (a completion query must never raise into a live shell).
# ======================================================================================

# The maximum number of dynamic candidates returned for one query. Interactive completion never
# needs a huge list, and a cap keeps a pathological repository from blowing the latency budget.
_MAX_DYNAMIC = 200

# Entity subcommands whose id6-bearing positionals we complete, mapped to the `selectors`
# record_type used to enumerate their active artifacts. `find` accepts a leading record-type token
# and is handled specially in `_entity_record_type`.
_ENTITY_RECORD_TYPE: Dict[str, str] = {
    "ipd": "plans",
    "specs": "specs",
    "spec": "specs",  # argparse alias of `specs`
    "backlog": "backlog",
}

# Plan-status directories that are ACTIVE (a user completes an id6 against these; the terminal
# executed/superseded/not-executed history is excluded to honor the <50ms budget - a full-history
# resolver sweep measured ~500ms, vs ~5ms for a pending-scoped scan).
_ACTIVE_PLAN_DISPOSITIONS = ("pending", "reusable")


def _repo_root(repo_root: Optional[Path]) -> Path:
    return Path(repo_root) if repo_root is not None else Path.cwd()


def _id6_of_path(p: Path) -> Optional[str]:
    """Extract the artifact's own id6 from its filename via the naming grammar (NOT a substring
    scan of the whole stem, which would pick up incidental 6-char words like ``wizard``)."""
    from agent_workflows import artifact_naming as _an

    m = _an.parse_clustered(p.name) or _an.parse_uniform_permissive(p.name)
    if m:
        try:
            return m.group("id6")
        except IndexError:  # pragma: no cover - defensive
            return None
    return None


def _prefix_filter(candidates: List[str], prefix: str) -> List[str]:
    """Deduped, sorted, capped prefix match (empty prefix matches all)."""
    seen: Dict[str, None] = {}
    for c in candidates:
        if c and c.startswith(prefix) and c not in seen:
            seen[c] = None
    return sorted(seen)[:_MAX_DYNAMIC]


def _active_plan_states(repo_root: Optional[Path] = None) -> List[Any]:
    """Active plan ``artifact_meta.State`` rows (pending + reusable only, per the latency budget).

    Queries ``artifact_meta.query(type="ipd")`` directly instead of scanning plan files or reading
    static index manifests, and filters rows to the active disposition directories.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _am
    from agent_workflows import plans_index as _pindex
    from agent_workflows.project_context import project_records_dir

    root = _repo_root(repo_root)
    plans_dir = project_records_dir(root) / "plans"
    if not plans_dir.is_dir() and (root / ".agents" / "plans").is_dir():
        plans_dir = root / ".agents" / "plans"
    if not plans_dir.is_dir():
        return []
    active_roots = [
        (plans_dir / disp).resolve()
        for disp in _ACTIVE_PLAN_DISPOSITIONS
        if (plans_dir / disp).is_dir()
    ]
    if not active_roots:
        return []
    ignored_dirs = _core.get_ignored_dirs(plans_dir)
    pdir_res = plans_dir.resolve()
    try:
        ctx, records_root, scan_repo = _pindex._meta_context_for_plans_dir(pdir_res)
        with _am.scan_once(), _am.ephemeral_if_uninitialized():
            res = _am.query(type="ipd", project_context=ctx, include_fields=False)
    except Exception:
        return []
    out: List[Any] = []
    for st in res.rows:
        if not st.path:
            continue
        try:
            abs_p = _am.source_path(st.path, records_root, scan_repo).resolve()
        except Exception:
            continue
        if abs_p.name in _pindex._EXCLUDE_NAMES:
            continue
        if not any(abs_p.is_relative_to(ar) for ar in active_roots):
            continue
        if _core.is_ignored_path(abs_p, pdir_res, ignored_dirs):
            continue
        out.append(st)
    return out


def plan_id6_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Active plan ``id6`` handles (pending + reusable only, per the latency budget).

    Answered from ``artifact_meta.query(type="ipd")`` scoped to the active disposition directories.
    """
    out: List[str] = []
    for st in _active_plan_states(repo_root):
        if not st.id_derived and st.id6:
            out.append(st.id6)
    return out


def set_id_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Active Set ids from ``artifact_meta.query(type="ipd")`` over active plans (terse id only)."""
    from agent_workflows import plans_index as _pindex

    out: List[str] = []
    for st in _active_plan_states(repo_root):
        sid = _pindex._state_set_id(st)
        if sid:
            out.append(sid)
    return out


def run_id_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Run ids: the directory names directly under the resolved runs root (NOT a `selectors` record
    type - runs are enumerated straight from the filesystem)."""
    from agent_workflows.runner_shared import path_is_within_analytics, state_root

    root = _repo_root(repo_root)
    runs_dir = state_root(root)
    out: List[str] = []
    try:
        if runs_dir.is_dir():
            for child in sorted(runs_dir.iterdir()):
                if (
                    child.is_dir()
                    and child.name.startswith("run-")
                    and not path_is_within_analytics(child, root)
                ):
                    out.append(child.name)
    except OSError:
        pass
    return out


_SYNTH_TERMINAL_RUN_STATES: frozenset[str] = frozenset(
    {
        "finalized-clean",
        "finalized-with-limitations",
        "superseded",
        "cancelled",
    }
)

_SYNTH_RUN_SELECTOR_LEAVES: frozenset[str] = frozenset(
    {
        "status",
        "findings",
        "resume",
        "accept",
        "reject",
        "decide",
        "cancel",
        "finalize",
        "import",
    }
)


def synth_active_run_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Active synth run ids: ``run-*`` directories under ``state_root`` with ``driver.id == 'synth'``
    and non-terminal state (37jip-mej96 Section 3.6, IPD 12boz-zix68 E-02).

    Reads only each candidate's ``state.json`` directly without constructing the CLI parser so
    dynamic completion stays comfortably within the 50 ms budget.
    """
    from agent_workflows.runner_shared import (
        path_is_within_analytics,
        resolve_analytics_roots,
        state_root,
    )

    root = _repo_root(repo_root)
    runs_dir = state_root(root)
    out: List[str] = []
    try:
        if not runs_dir.is_dir():
            return out
        analytics_roots = resolve_analytics_roots(
            root, resolved_state_root=runs_dir.resolve()
        )
        for child in sorted(runs_dir.iterdir()):
            if (
                not child.name.startswith("run-")
                or not child.is_dir()
                or path_is_within_analytics(
                    child, root, analytics_roots=analytics_roots
                )
            ):
                continue
            state_file = child / "state.json"
            try:
                raw = json.loads(state_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(raw, dict):
                continue
            driver = raw.get("driver")
            if not isinstance(driver, dict) or driver.get("id") != "synth":
                continue
            state = str(raw.get("state") or "")
            if state in _SYNTH_TERMINAL_RUN_STATES:
                continue
            out.append(child.name)
    except OSError:
        pass
    return out


def release_selector_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Selectors accepted by ``aw releases show``: every release ``id6``, every ``Version`` string,
    and the ``next`` sentinel (IPD 31sem-gud71 E-04).

    Sourced from ``releases.list_releases`` (the SAME reader the verb itself uses), not a second
    filesystem walk, so completion can never offer a token the verb would reject. The releases tree is
    tiny (one record per release), so it is scanned unscoped without threatening the latency budget."""
    from agent_workflows import releases as _releases

    root = _repo_root(repo_root)
    out: List[str] = []
    try:
        records = _releases.list_releases(root)
    except Exception:
        return out
    for rec in records:
        if rec.id6:
            out.append(rec.id6)
        if rec.version:
            out.append(rec.version)
    # `next` is only a real selector when exactly one release is planned (the resolver's own rule).
    try:
        if _releases.resolve_release(root, "next") is not None:
            out.append("next")
    except Exception:
        pass
    return out


def lane_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Lane IDs and lane branches: extracted from refs/heads/aw/lane/."""
    root = _repo_root(repo_root)
    try:
        proc = subprocess.run(
            ["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/aw/lane/"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
            timeout=1,
        )
        if proc.returncode != 0:
            return []
        cands = set()
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            cands.add(line)
            lane_id = line.removeprefix("aw/lane/")
            if lane_id:
                cands.add(lane_id)
        return sorted(cands)
    except Exception:
        return []


def _effective_repo_root(
    words: Sequence[str], cword: int, repo_root: Optional[Path]
) -> Path:
    """Resolve the repository root for dynamic completion, honoring an earlier ``--dir``/``--repo``."""
    limit = min(cword, len(words))
    idx = 1
    while idx < limit:
        tok = words[idx]
        if tok in ("--dir", "--repo") and idx + 1 < limit:
            val = words[idx + 1].strip()
            if val:
                return Path(val)
            idx += 2
            continue
        if tok.startswith("--dir="):
            val = tok.split("=", 1)[1].strip()
            if val:
                return Path(val)
        elif tok.startswith("--repo="):
            val = tok.split("=", 1)[1].strip()
            if val:
                return Path(val)
        idx += 1
    return _repo_root(repo_root)


def federation_peer_candidates(repo_root: Optional[Path] = None) -> List[str]:
    """Return sorted declared federation peer names from tracked ``federation.peers`` (awfed-07).

    Never raises: returns ``[]`` when the repository has no ``federation`` block or cannot be read.
    """
    root = _repo_root(repo_root)
    try:
        from agent_workflows import federation as _fed

        fed_cfg = _fed.read_project_federation_config(root)
    except Exception:
        return []
    if not isinstance(fed_cfg, dict):
        return []
    raw_peers = fed_cfg.get("peers")
    if not isinstance(raw_peers, list):
        return []
    return sorted({str(p) for p in raw_peers if isinstance(p, str) and p})


def federation_config_key_candidates(
    repo_root: Optional[Path] = None, *, list_only: bool = False
) -> List[str]:
    """Return dynamic ``aw config`` project federation key candidates (awfed-07).

    Always offers ``federation.name``, ``federation.peers``, and ``federation.ref`` (or
    ``federation.peers`` alone when ``list_only=True`` for ``add``/``remove``/``is``), plus
    ``federation.paths.<name>`` for every declared peer and any existing local binding pin.
    Never raises.
    """
    if list_only:
        return ["federation.peers"]
    keys = {"federation.name", "federation.peers", "federation.ref"}
    for peer in federation_peer_candidates(repo_root):
        keys.add(f"federation.paths.{peer}")
    root = _repo_root(repo_root)
    try:
        local_path = root / ".aw" / "config" / "local.json"
        if local_path.is_file():
            raw = json.loads(local_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                fed_local = raw.get("federation")
                if isinstance(fed_local, dict):
                    paths_map = fed_local.get("paths")
                    if isinstance(paths_map, dict):
                        for peer_name in paths_map:
                            if isinstance(peer_name, str) and peer_name:
                                keys.add(f"federation.paths.{peer_name}")
    except Exception:
        pass
    return sorted(keys)


def _complete_comma_separated(candidates: Sequence[str], prefix: str) -> List[str]:
    """Complete either a single token or the trailing item of a comma-separated list."""
    if "," not in prefix:
        return _prefix_filter(list(candidates), prefix)
    head, tail = prefix.rsplit(",", 1)
    chosen = {part.strip() for part in head.split(",") if part.strip()}
    remaining = [c for c in candidates if c not in chosen and c.startswith(tail)]
    return [f"{head},{c}" for c in sorted(set(remaining))]


def _config_positionals_before(words: Sequence[str], cword: int) -> List[str]:
    """Extract non-option positional tokens after ``aw config`` / ``aw conf`` up to ``cword``."""
    pos: List[str] = []
    limit = min(cword, len(words))
    skip_next = False
    value_flags = {"--dir", "--fields", "--title-style"}
    for idx in range(2, limit):
        tok = words[idx]
        if skip_next:
            skip_next = False
            continue
        if tok.startswith("-"):
            if "=" not in tok and tok in value_flags:
                skip_next = True
            continue
        pos.append(tok)
    return pos


def entity_id6_candidates(
    record_type: str, repo_root: Optional[Path] = None
) -> List[str]:
    """Active ``id6`` handles for a `selectors` record type (``plans``/``specs``/``backlog``),
    returned as BARE id6 tokens extracted from each resolved path's name via the naming grammar.

    Plans are scoped to the active dispositions (latency budget); specs/backlog are enumerated via
    ``selectors.record_dirs`` (their trees are small - status subdirs, not a 300+ history).
    """
    if record_type == "plans":
        return plan_id6_candidates(repo_root)

    from agent_workflows import selectors

    root = _repo_root(repo_root)
    out: List[str] = []
    try:
        dirs = selectors.record_dirs(root, record_type)
    except Exception:
        return out
    for d in dirs:
        try:
            for p in d.rglob("*.md"):
                if record_type == "research":
                    from agent_workflows import research_contract as _rc

                    if _rc.companion_owner_stem(p, d) is not None:
                        continue
                i = _id6_of_path(p)
                if i:
                    out.append(i)
        except OSError:
            continue
    return out


def status_candidates(record_type: str) -> List[str]:
    """The status vocabulary VALID for ``record_type`` (plan vs. spec vs. backlog differ), sourced
    from the real single-source-of-truth modules - NOT a hardcoded global list and NOT argparse
    ``choices`` (the CLI status args are free-form ``nargs="+"``)."""
    if record_type == "plans":
        from agent_workflows import ipd_schema

        return sorted(ipd_schema.RECOGNIZED_STATUS)
    if record_type == "specs":
        from agent_workflows import attention_contract

        return sorted(attention_contract.SPEC_STATUSES)
    if record_type == "backlog":
        from agent_workflows import backlog

        return sorted(backlog.STATUSES)
    if record_type == "research":
        from agent_workflows import research_contract

        return sorted(research_contract.STATUSES)
    if record_type == "all":
        from agent_workflows import attention

        return sorted(attention.selector_vocabulary())
    return []


def _entity_record_type(words: List[str], cword: int) -> Optional[str]:
    """Map the command context to a `selectors` record_type for id6 completion, or None.

    `aw ipd <...>`   -> plans      `aw specs/spec <...>` -> specs
    `aw backlog <...>` -> backlog  `aw find <type> <...>` -> that <type> if it names one.
    """
    if cword < 2:
        return None
    cmd = words[1]
    if cmd == "find":
        # `aw find <record_type> <selector...>`: the record type is words[2].
        if cword >= 3 and len(words) > 2:
            rt = words[2]
            if rt in ("plans", "specs", "backlog", "research"):
                return rt
        return None
    return _ENTITY_RECORD_TYPE.get(cmd)


def _is_status_position(words: List[str], cword: int) -> Optional[str]:
    """If the word at `cword` is a STATUS argument position, return the record_type whose status
    vocabulary applies; else None.

    The recognized shapes (verified against the real CLI):
      * ``aw ipd set <status> <selector...>``        -> plan statuses at cword 3
      * ``aw specs set --status <status>``           -> spec statuses right after ``--status``
      * ``aw specs set <path> --status <status>``    (same)
      * ``aw backlog set <selector> --status <s>``   -> backlog statuses after ``--status``
      * ``aw find <type> --status-not <status>``     -> type statuses after ``--status-not``
      * ``aw att --status-not <status>``            -> attention statuses after ``--status-not``
    We complete a status when the PREVIOUS token is ``--status``, ``--status-not``, ``-s``, or ``-S``,
    or in the ``ipd set`` positional slot (index 3, i.e. the token right after ``set``).
    """
    if cword >= 1 and words[cword - 1] in (
        "--status",
        "--not-status",
        "--status-not",
        "-s",
        "-S",
    ):
        # Find the owning entity command earlier in the line.
        if len(words) > 1:
            cmd = words[1]
            rt = _ENTITY_RECORD_TYPE.get(cmd)
            if rt:
                return rt
            if cmd in ("find", "index", "group", "rename", "archive"):
                if len(words) > 2 and words[2] in (
                    "plans",
                    "specs",
                    "backlog",
                    "research",
                ):
                    return words[2]
                return "all"
            if cmd in ("research",):
                return "research"
            if cmd in ("partition",):
                for i in range(len(words) - 1):
                    if words[i] in ("-t", "--type") and words[i + 1] in (
                        "plans",
                        "specs",
                        "backlog",
                    ):
                        return words[i + 1]
                return "plans"
            if cmd in (
                "oc",
                "opencode",
                "agy",
                "antigravity",
                "kiro",
                "kiro-cli",
                "codex",
                "openai-codex",
            ):
                if len(words) > 2 and words[2] in ("run", "runipd", "runagy", "review"):
                    return "all"
                return None
            if cmd == "run":
                if len(words) > 2 and words[2] in ("as", "ipd"):
                    return "all"
                return None
            if cmd in (
                "attention",
                "att",
                "next",
                "todo",
                "search",
                "show",
                "set",
                "review",
                "rev",
                "exec",
                "plan",
                "grad",
                "graduate",
                "validate",
                "approve",
            ):
                return "all"
    # `aw ipd set <status>` positional (status is the first positional after `set`).
    if cword == 3 and len(words) > 2 and words[1] == "ipd" and words[2] == "set":
        return "plans"
    return None


def _walk_command_path(
    tree: Dict[str, Any], tokens: Sequence[str]
) -> Tuple[Dict[str, Any], bool]:
    """Walk ``tokens`` down ``tree``, skipping option tokens and their values.

    Returns ``(node, hit_positional)`` where ``hit_positional`` is True once a non-option token
    does not match any child subcommand of the current node.
    """
    node = tree
    skip_next = False
    hit_positional = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok.startswith("-"):
            if "=" not in tok and tok in node.get("flag_takes_value", []):
                skip_next = True
            continue
        if hit_positional:
            continue
        subcmds = node.get("subcommands", {})
        sub = subcmds.get(tok)
        if sub is None:
            alias_target = node.get("subcommand_aliases", {}).get(tok)
            if alias_target:
                sub = subcmds.get(alias_target)
        if sub is None and node is tree:
            norm_tok = _COMMAND_ALIASES.get(tok)
            if norm_tok:
                sub = subcmds.get(norm_tok)
        if sub is None:
            hit_positional = True
            continue
        node = sub
    return node, hit_positional


def _flag_choice_candidates(words: List[str], cword: int) -> Optional[List[str]]:
    """Return option value choices when ``words[cword - 1]`` is a value-taking flag, else None.

    Returns a non-empty list when the flag declares argparse ``choices``, an empty list ``[]``
    when it takes a free-form value (preventing false subcommand suggestions), and ``None`` when
    the previous token is not a value-taking option.
    """
    if cword < 1 or cword - 1 >= len(words):
        return None
    prev = words[cword - 1]
    if not prev.startswith("-") or "=" in prev:
        return None
    tree = _lazy_tree()
    node, _ = _walk_command_path(tree, words[1 : cword - 1])
    choices = node.get("flag_choices", {}).get(prev)
    if choices is not None:
        return list(choices)
    if prev in node.get("flag_takes_value", []):
        return []
    return None


def _subcommand_candidates(words: List[str], cword: int) -> List[str]:
    """Static subcommand/flag candidates for the command position, reusing the introspected tree.

    Position 1 -> top-level commands; position 2 -> the first command's own arguments (its
    subcommands, subcommand aliases, AND its first positional's fixed ``choices``); position 3+ ->
    nested subcommands/choices along the command path; a word starting with ``-`` -> that context's flags.
    This mirrors the generated static scripts so ``__complete`` and the offline scripts agree on the
    static layer.

    THE CHOICES HALF IS WHY THAT PARITY SENTENCE IS STILL TRUE (compargs 13pug-yov93 E-05). When the static
    generators learned to emit positional ``choices``, this function had to learn it in the same
    change: otherwise ``aw migrate-layout <TAB>`` would offer eight actions through an offline script
    and nothing through ``aw __complete``, and the two surfaces would disagree in the file that
    documents their agreement. Positional ``choices`` are STATIC vocabulary by this contract's own
    definition (fixed in the parser, not read from disk), so they belong in the mirrored layer.
    Both surfaces read the SAME ``introspect_cli_tree`` key through the SAME ``_node_candidates``
    helper, so they cannot drift by construction rather than by discipline.
    """
    tree = _lazy_tree()
    cur = words[cword] if cword < len(words) else ""
    node, hit_positional = _walk_command_path(tree, words[1:cword])

    # Flag context: offer flags of the current subcommand path (even after positionals).
    if cur.startswith("-"):
        return [f["flag"] for f in node.get("flags", [])]

    if hit_positional:
        return []

    if node is tree:
        return list(tree.get("subcommands", {}).keys())

    return _node_candidates(node)


def complete_query(
    words: List[str], cword: int, repo_root: Optional[Path] = None
) -> List[str]:
    """Return prefix-matching completion candidates for the token at ``cword`` (tabcomp-02 E-01).

    ``words`` is the full command token list (``["aw", "ipd", "lint", "b"]``); ``cword`` is the index
    of the word being completed. Returns BARE tokens (subcommands, flags, ``id6`` handles, Set ids,
    run ids, status enums) matching the current prefix, evaluated against the CURRENT repository
    state. Never raises: any failure yields the best static answer (or []).

    Layering (first match wins for the DYNAMIC layer, then merged with static subcommands):
      1. If completing a STATUS position, return that record type's status vocabulary.
      1b. Else if completing the value of an option flag, return its argparse ``choices`` (or ``[]``).
      2. Else if in an entity command's id6 position, return that type's active id6 handles.
      3. Else if completing ``aw run``/``aw runs`` targets, return Set ids + run ids.
      4. Always fall back to / include the static subcommand-or-flag candidates for the position.
    """
    if cword < 0:
        return []
    prefix = words[cword] if cword < len(words) else ""

    # Dynamic value completion for `aw attention|next|att|todo --projects=<prefix>`.
    if (
        cword >= 2
        and len(words) > 1
        and words[1] in ("next", "attention", "att", "todo")
        and prefix.startswith("--projects=")
    ):
        val_prefix = prefix.split("=", 1)[1]
        eff_root = _effective_repo_root(words, cword, repo_root)
        peers = federation_peer_candidates(eff_root)
        return [
            f"--projects={item}"
            for item in _complete_comma_separated(peers, val_prefix)
        ]

    # A flag prefix is always a static-flag query (never an artifact).
    if prefix.startswith("-"):
        return _prefix_filter(_subcommand_candidates(words, cword), prefix)

    # 1. Status positions -> ONLY that record type's status vocabulary (a pure dynamic answer; the
    #    static subcommand layer is deliberately skipped, both for correctness - subcommand names are
    #    not valid there - and to avoid the parser-build cost inside the <50ms budget).
    status_rt = _is_status_position(words, cword)
    if status_rt is not None:
        return _prefix_filter(status_candidates(status_rt), prefix)

    # 1a. Dynamic flag value for `aw attention|next|att|todo --projects <peer>[,<peer>]` (awfed-07).
    if (
        cword >= 3
        and len(words) > 1
        and words[1] in ("next", "attention", "att", "todo")
        and cword - 1 < len(words)
        and words[cword - 1] == "--projects"
    ):
        eff_root = _effective_repo_root(words, cword, repo_root)
        return _complete_comma_separated(federation_peer_candidates(eff_root), prefix)

    # 1b. Value slot of a value-taking option flag (e.g. `aw agy run --action <TAB>`).
    flag_vals = _flag_choice_candidates(words, cword)
    if flag_vals is not None:
        return _prefix_filter(flag_vals, prefix)

    # 1c. Dynamic `aw config` / `aw conf` project federation keys (awfed-07).
    if cword >= 3 and len(words) > 1 and words[1] in ("config", "conf"):
        pos = _config_positionals_before(words, cword)
        if pos:
            cfg_verb = pos[0]
            rest = pos[1:]
            eff_root = _effective_repo_root(words, cword, repo_root)
            if cfg_verb in ("get", "set", "unset") and len(rest) == 0:
                return _prefix_filter(
                    federation_config_key_candidates(eff_root), prefix
                )
            if cfg_verb == "add" and (
                (len(rest) >= 2 and rest[-1].lower() == "to")
                or (len(rest) == 0 and prefix.startswith("federation."))
            ):
                return _prefix_filter(
                    federation_config_key_candidates(eff_root, list_only=True), prefix
                )
            if cfg_verb in ("remove", "rm") and (
                (len(rest) >= 2 and rest[-1].lower() == "from")
                or (len(rest) == 0 and prefix.startswith("federation."))
            ):
                return _prefix_filter(
                    federation_config_key_candidates(eff_root, list_only=True), prefix
                )
            if cfg_verb == "is" and (
                (len(rest) >= 2 and rest[-1].lower() == "in")
                or (len(rest) == 0 and prefix.startswith("federation."))
            ):
                return _prefix_filter(
                    federation_config_key_candidates(eff_root, list_only=True), prefix
                )

    # 2. Entity id6 positions (aw ipd/specs/backlog/find ...). Only when PAST the subcommand slot
    #    (cword >= 3 so a real selector/positional is being typed, e.g. `aw ipd lint <id6>`); the
    #    token in the subcommand slot itself is completed by the static layer (step 4). If the
    #    nested position declares static subcommands or choices (e.g. `aw ipd dependencies <TAB>`),
    #    those take precedence over id6 enumeration.
    entity_rt = _entity_record_type(words, cword)
    if entity_rt is not None and cword >= 3:
        static_cands = _subcommand_candidates(words, cword)
        if static_cands:
            return _prefix_filter(static_cands, prefix)
        try:
            return _prefix_filter(entity_id6_candidates(entity_rt, repo_root), prefix)
        except Exception:
            return []

    # 2b. `aw releases show <selector>` / `aw release show <selector>` -> release id6s + versions +
    #     `next` (IPD 31sem-gud71 E-04). A pure dynamic answer for the same reason as steps 1-2: no
    #     subcommand name is valid in the selector slot.
    if (
        cword >= 3
        and len(words) > 2
        and words[1] in ("releases", "release")
        and words[2] == "show"
    ):
        try:
            return _prefix_filter(release_selector_candidates(repo_root), prefix)
        except Exception:
            return []

    # 2c. `aw oc|agy|kiro|codex integrate <lane>` -> lane ids + branches.
    if (
        cword >= 3
        and len(words) > 2
        and words[1]
        in (
            "oc",
            "opencode",
            "agy",
            "antigravity",
            "kiro",
            "kiro-cli",
            "codex",
            "openai-codex",
        )
        and words[2] == "integrate"
    ):
        try:
            return _prefix_filter(lane_candidates(repo_root), prefix)
        except Exception:
            return []

    # 2d. `aw synth <verb> <run>` -> active synth run ids only (<50 ms budget, no parser build).
    if (
        cword == 3
        and len(words) > 2
        and words[1] == "synth"
        and words[2] in _SYNTH_RUN_SELECTOR_LEAVES
    ):
        try:
            return _prefix_filter(synth_active_run_candidates(repo_root), prefix)
        except Exception:
            return []

    # 3. Run-family TARGET positions -> Set ids + run ids (pure dynamic answer).
    #
    # runnamecollapse 74koy-sar61 E-08: `run` and `runs` used to be ONE completion surface, which is now
    # wrong in both directions, because the two nouns no longer take the same thing in the same slot:
    #
    #   * `aw runs <TAB>`        -> a TARGET (bare viewer), so offer set ids + run ids.
    #   * `aw runs <leaf> <TAB>` -> a TARGET for that leaf, so offer them here too.
    #   * `aw run <TAB>`         -> a WRITER LEAF (start/record/cancel/finalize), NOT a target. It is
    #                              left to the static subcommand layer below. Offering run ids here
    #                              suggested a shape `aw run` no longer accepts.
    #   * `aw run <leaf> <TAB>`  -> a TARGET for that writer leaf, so offer them.
    #
    # The retired noun therefore still COMPLETES, but it completes its own real surface (its four
    # leaves) instead of targets it cannot take. That is the E-08 decision, asserted in
    # `tests/test_completion.py`.
    if cword == 2 and words[1] == "runs":
        # The FIRST slot after `runs` is genuinely ambiguous by design (that is what the parser's
        # routing action resolves), so completion must offer BOTH what can legally appear there: the
        # nine viewer leaf names AND the targets. Offering only targets hid `aw runs status` from tab
        # completion entirely; offering only leaves would hide every run id.
        try:
            dynamic = set_id_candidates(repo_root) + run_id_candidates(repo_root)
        except Exception:
            dynamic = []
        return _prefix_filter(_subcommand_candidates(words, cword) + dynamic, prefix)
    if cword >= 3 and words[1] == "runs":
        try:
            return _prefix_filter(
                set_id_candidates(repo_root) + run_id_candidates(repo_root), prefix
            )
        except Exception:
            return []
    if cword >= 3 and words[1] == "run":
        try:
            return _prefix_filter(
                set_id_candidates(repo_root) + run_id_candidates(repo_root), prefix
            )
        except Exception:
            return []

    # 4. Static subcommand / flag layer (command names / flags in the command position).
    return _prefix_filter(_subcommand_candidates(words, cword), prefix)


# ======================================================================================
# tabcomp Order 03 (70cof-bud50) E-01: DROP-IN auto-discovery installation.
#
# The core promise, stated precisely since compinert 26cij-zaw10: we NEVER SILENTLY edit `~/.bashrc`,
# `~/.zshrc`, or `config.fish`. The drop-in install below writes NO rc/dotfile at all; the ONLY rc
# write in this module is the fenced remediation stanza (`install_rc_stanza`), which requires
# explicit consent from a human on a TTY, refuses under `--yes`, and never fires non-interactively.
# Instead of editing an rc file, we write the generated
# script into the shell's own auto-discovery directory, which every modern bash-completion
# / zsh `fpath` / fish `completions` setup loads on demand:
#
#   bash  ${XDG_DATA_HOME:-~/.local/share}/bash-completion/completions/aw
#   zsh   ${XDG_DATA_HOME:-~/.local/share}/zsh/site-functions/_aw
#   fish  ${XDG_CONFIG_HOME:-~/.config}/fish/completions/aw.fish
#
# XDG precedence matches `agent_workflows.config.config_dir` (XDG env var first, then the
# `~/.local/share` / `~/.config` fallback), so this feature does not invent a second convention.
#
# ALIAS BINDING IS SHELL-SPECIFIC (a verified correctness constraint - do NOT blanket-symlink all
# three names in all three shells):
#   - BASH loads a completion file BY COMMAND NAME, so `agentwf` and `agent-workflows` each need
#     their own command-name entry (created as symlinks to the `aw` file).
#   - ZSH binds every alias from the SINGLE `_aw` file's `#compdef aw agentwf agent-workflows`
#     first line, so extra `_agentwf`/`_agent-workflows` files are unnecessary (and would be wrong).
#   - FISH binds every alias from the `complete -c aw` / `-c agentwf` / `-c agent-workflows` lines
#     already inside the one generated `aw.fish`, so no per-alias fish file is needed.
#
# SAFETY: a shared user directory may already hold someone else's `aw` completion. Every file we
# write carries a self-identifying SENTINEL line; we refuse to clobber a file that lacks it, we
# never write or delete THROUGH a symlink pointing somewhere unexpected, and uninstall removes ONLY
# files/symlinks this tool created (sentinel-identified).
# ======================================================================================

# The self-identifying marker written into every file this tool creates. Its presence is the ONLY
# license to overwrite or remove a file in a shared completion directory.
INSTALL_SENTINEL = "# installed-by: agent-workflows (aw completion install)"

# Per-shell drop-in layout: (XDG env var, fallback dir relative to $HOME, subdir, primary filename).
_DROPIN_LAYOUT: Dict[str, Any] = {
    "bash": ("XDG_DATA_HOME", ".local/share", "bash-completion/completions", "aw"),
    "zsh": ("XDG_DATA_HOME", ".local/share", "zsh/site-functions", "_aw"),
    "fish": ("XDG_CONFIG_HOME", ".config", "fish/completions", "aw.fish"),
}

# Companion drop-in filename for the standalone `aw-profile` console script.
_PROFILE_DROPIN_FILENAME: Dict[str, str] = {
    "bash": "aw-profile",
    "zsh": "_aw-profile",
    "fish": "aw-profile.fish",
}


class CompletionInstallError(RuntimeError):
    """A drop-in install/uninstall could not be performed safely (e.g. a foreign file present)."""


def _shell_home() -> Path:
    """The home directory the SHELL sees: ``$HOME`` when set, else ``Path.home()``.

    On POSIX these agree. On Windows ``Path.home()`` reads ``USERPROFILE`` and ignores ``$HOME``,
    but bash (Git Bash, MSYS2, Cygwin) resolves ``~/.bashrc`` and ``~/.local/share`` against
    ``$HOME``, so that is where a completion file or rc stanza must go to be found.
    """
    raw = os.environ.get("HOME")
    return Path(raw) if raw else Path.home()


def _write_text_exact(path: Path, text: str) -> None:
    """Write ``text`` with NO newline translation (a text-mode write emits CRLF on Windows, which
    bash then reads as a stray ``$'\\r'`` on every line)."""
    path.write_bytes(text.encode("utf-8"))


def resolve_completion_dir(shell: str, custom_dir: Optional[Path] = None) -> Path:
    """Return the drop-in auto-discovery directory for ``shell`` (70cof-bud50 E-01).

    ``custom_dir`` overrides everything (``--dir``). Otherwise the shell's XDG base env var wins
    (``XDG_DATA_HOME`` for bash/zsh, ``XDG_CONFIG_HOME`` for fish) and falls back to
    ``~/.local/share`` / ``~/.config`` - the same precedence as ``config.config_dir``.
    """
    if shell not in _DROPIN_LAYOUT:
        raise CompletionInstallError(
            f"unsupported shell {shell!r} (expected one of {', '.join(SUPPORTED_SHELLS)})"
        )
    if custom_dir is not None:
        return Path(custom_dir).expanduser()
    env_var, fallback, subdir, _name = _DROPIN_LAYOUT[shell]
    raw = os.environ.get(env_var)
    base = Path(raw).expanduser() if raw else _shell_home() / fallback
    return base / subdir


def completion_filename(shell: str) -> str:
    """The primary drop-in filename for ``shell`` (``aw`` / ``_aw`` / ``aw.fish``)."""
    if shell not in _DROPIN_LAYOUT:
        raise CompletionInstallError(f"unsupported shell {shell!r}")
    return _DROPIN_LAYOUT[shell][3]


def profile_completion_filename(shell: str) -> str:
    """The companion ``aw-profile`` drop-in filename for ``shell``."""
    if shell not in _PROFILE_DROPIN_FILENAME:
        raise CompletionInstallError(f"unsupported shell {shell!r}")
    return _PROFILE_DROPIN_FILENAME[shell]


def _alias_filenames(shell: str) -> List[str]:
    """Extra command-name files needed to bind the console-script aliases, per shell.

    BASH only: it dispatches completion by command name. Zsh binds all aliases from the single
    ``_aw`` file's ``#compdef`` line and fish from the in-file ``complete -c <name>`` lines, so both
    return an empty list (creating per-alias files there would be wrong, not merely redundant).
    """
    if shell == "bash":
        return [name for name in ENTRYPOINTS if name != "aw"]
    return []


def _with_sentinel(body: str) -> str:
    lines = body.split("\n")
    if lines and lines[0].startswith("#compdef"):
        return "\n".join([lines[0], INSTALL_SENTINEL, *lines[1:]])
    return f"{INSTALL_SENTINEL}\n{body}"


def _script_with_sentinel(shell: str) -> str:
    """The generated completion script carrying the self-identifying sentinel line.

    The sentinel goes on line 1 EXCEPT when the script opens with zsh's ``#compdef`` tag: zsh's
    ``compinit`` autoload only honors ``#compdef`` when it is the FIRST line of the file, so
    prepending anything above it would silently break the alias binding. In that case the sentinel
    becomes line 2 (``_is_ours`` scans the first few lines, so detection is unaffected).
    """
    return _with_sentinel(generate(shell))


def _profile_script_with_sentinel(shell: str) -> str:
    """The generated ``aw-profile`` completion script carrying ``INSTALL_SENTINEL``."""
    return _with_sentinel(generate_profile(shell))


def _is_ours(path: Path) -> bool:
    """True when ``path`` is a file this tool wrote (carries the sentinel) or one of our symlinks.

    A symlink is "ours" when it resolves to a sentinel-bearing file inside the same directory (the
    alias links we create). A dangling or foreign-target symlink is NOT ours, so we never delete or
    write through a link pointing somewhere unexpected.
    """
    try:
        if path.is_symlink():
            target = path.parent / os.readlink(path)
            return target.is_file() and _is_ours(target)
        if not path.is_file():
            return False
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for _ in range(5):  # the sentinel is line 1; allow a little slack.
                line = fh.readline()
                if not line:
                    break
                if line.strip() == INSTALL_SENTINEL:
                    return True
        return False
    except OSError:
        return False


def _foreign(path: Path) -> bool:
    """True when something exists at ``path`` that this tool did not create."""
    return (path.exists() or path.is_symlink()) and not _is_ours(path)


def install_shell_completion(
    shell: str,
    target_dir: Optional[Path] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Write the drop-in completion file (+ per-shell alias binding) for ``shell`` (70cof-bud50 E-01).

    Creates the auto-discovery directory if needed, writes the generated script prefixed with
    ``INSTALL_SENTINEL``, and adds the bash command-name alias symlinks (zsh/fish bind their aliases
    from inside the single generated file). Idempotent: re-running rewrites OUR file and leaves the
    result identical.

    THIS FUNCTION READS AND WRITES NO USER RC/DOTFILE AT ALL. That is unchanged by compinert 26cij-zaw10,
    which added rc handling as SEPARATE functions (``completion_framework_status`` may READ an rc
    file to report a fact; ``install_rc_stanza`` writes one only on explicit TTY consent). Neither is
    called from here, so this remains a pure drop-in write.

    Raises ``CompletionInstallError`` when a FOREIGN (non-sentinel) file or an unexpected symlink
    already occupies a target path - we never clobber another tool's or the user's completion.

    Returns ``{"shell", "dir", "paths", "aliases", "dry_run"}`` where ``paths`` lists every path
    written (or that WOULD be written under ``dry_run``).
    """
    if shell not in _DROPIN_LAYOUT:
        raise CompletionInstallError(
            f"unsupported shell {shell!r} (expected one of {', '.join(SUPPORTED_SHELLS)})"
        )
    directory = resolve_completion_dir(shell, target_dir)
    primary = directory / completion_filename(shell)
    aliases = [directory / name for name in _alias_filenames(shell)]
    profile_dropin = directory / profile_completion_filename(shell)

    # Fail closed BEFORE writing anything: a foreign file at any target aborts the whole install.
    for path in [primary, *aliases, profile_dropin]:
        if _foreign(path):
            raise CompletionInstallError(
                f"refusing to overwrite {path}: it was not created by agent-workflows "
                f"(no {INSTALL_SENTINEL!r} marker). Remove it or pass a different --dir."
            )

    if dry_run:
        return {
            "shell": shell,
            "dir": directory,
            "paths": [primary, *aliases, profile_dropin],
            "aliases": aliases,
            "dry_run": True,
        }

    directory.mkdir(parents=True, exist_ok=True)
    # Write the real file (never through a symlink: any pre-existing entry here is ours, and we
    # unlink it first so a stale link can never redirect the write).
    if primary.is_symlink():
        primary.unlink()
    _write_text_exact(primary, _script_with_sentinel(shell))
    primary.chmod(0o644)

    written = [primary]
    for link in aliases:
        if link.exists() or link.is_symlink():
            link.unlink()
        try:
            link.symlink_to(primary.name)
        except OSError:
            # A filesystem without symlink support still gets working completion via a real copy.
            _write_text_exact(link, _script_with_sentinel(shell))
        written.append(link)

    if profile_dropin.is_symlink():
        profile_dropin.unlink()
    _write_text_exact(profile_dropin, _profile_script_with_sentinel(shell))
    profile_dropin.chmod(0o644)
    written.append(profile_dropin)

    return {
        "shell": shell,
        "dir": directory,
        "paths": written,
        "aliases": aliases,
        "dry_run": False,
    }


def uninstall_shell_completion(
    shell: str,
    target_dir: Optional[Path] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Remove ONLY the drop-in files this tool created for ``shell`` (70cof-bud50 E-01).

    Sentinel-gated: a file or symlink we did not create is left untouched and reported under
    ``skipped``, never deleted. Returns ``{"shell", "dir", "removed", "skipped", "dry_run"}``.

    THIS FUNCTION READS AND WRITES NO USER RC/DOTFILE. Removing the fenced remediation stanza that
    ``install_rc_stanza`` may have appended is ``remove_rc_stanza``'s job, offered by the CLI under
    the same consent rules as the write (``cli._offer_rc_stanza_removal``), so the two directions are
    symmetric without this function acquiring rc authority it does not need.
    """
    if shell not in _DROPIN_LAYOUT:
        raise CompletionInstallError(
            f"unsupported shell {shell!r} (expected one of {', '.join(SUPPORTED_SHELLS)})"
        )
    directory = resolve_completion_dir(shell, target_dir)
    candidates = [
        directory / completion_filename(shell),
        *[directory / name for name in _alias_filenames(shell)],
        directory / profile_completion_filename(shell),
    ]

    removed: List[Path] = []
    skipped: List[Path] = []
    # Remove alias links before the primary so an "ours" link is still resolvable when checked.
    for path in reversed(candidates):
        if not (path.exists() or path.is_symlink()):
            continue
        if not _is_ours(path):
            skipped.append(path)
            continue
        removed.append(path)
        if not dry_run:
            path.unlink()

    return {
        "shell": shell,
        "dir": directory,
        "removed": list(reversed(removed)),
        "skipped": skipped,
        "dry_run": dry_run,
    }


def is_completion_installed(shell: str, target_dir: Optional[Path] = None) -> bool:
    """True when OUR drop-in completion file is already present for ``shell``."""
    try:
        primary = resolve_completion_dir(shell, target_dir) / completion_filename(shell)
    except CompletionInstallError:
        return False
    return _is_ours(primary)


def installed_completion_state(shell: str, target_dir: Optional[Path] = None) -> str:
    """Classify the installed drop-in file for ``shell`` as ``absent``/``current``/``stale``.

    compargs 13pug-yov93 E-06. ``is_completion_installed`` is a PRESENCE check, so an installed script that
    no longer matches what this CLI would generate is indistinguishable from a fresh one: the
    generated file is written once by ``aw completion install`` and NOTHING in the install/upgrade
    path regenerates it, so an upgrade that adds or renames a command leaves the user completing a
    stale vocabulary with no way to find out. This adds the missing third state.

    DETECTION IS A BYTE COMPARISON of the installed body (minus the injected ``INSTALL_SENTINEL``
    line) against a fresh ``generate(shell)``, which is measured sufficient and needs no version
    stamp, timestamp or hash sidecar - each of which would be one more artifact to keep in sync.

    ``absent`` covers both "no file" and "a FOREIGN file" (one without our sentinel), because in both
    cases OUR completion is not installed and the right message is the existing enable-tip, not a
    staleness warning about a file we did not write. READ-ONLY: this never writes or repairs anything.

    Called by ``cli._completion_tip`` during install/setup and centrally by
    ``cli._maybe_notify_stale_completion`` on interactive CLI completion checks.
    """
    try:
        primary = resolve_completion_dir(shell, target_dir) / completion_filename(shell)
    except CompletionInstallError:
        return "absent"
    if not _is_ours(primary):
        return "absent"
    try:
        installed = primary.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "absent"
    body = "\n".join(
        line for line in installed.split("\n") if line.strip() != INSTALL_SENTINEL
    )
    try:
        expected = generate(shell)
    except (
        Exception
    ):  # pragma: no cover - a generator failure is not evidence of staleness
        return "current"
    if body != expected:
        return "stale"

    # Also verify the companion `aw-profile` drop-in is present and current.
    try:
        profile_dropin = resolve_completion_dir(
            shell, target_dir
        ) / profile_completion_filename(shell)
    except CompletionInstallError:
        return "stale"
    if not _is_ours(profile_dropin):
        return "stale"
    try:
        prof_installed = profile_dropin.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "stale"
    prof_body = "\n".join(
        line for line in prof_installed.split("\n") if line.strip() != INSTALL_SENTINEL
    )
    try:
        prof_expected = generate_profile(shell)
    except Exception:  # pragma: no cover
        return "current"
    return "current" if prof_body == prof_expected else "stale"


# --------------------------------------------------------------------------------------
# Notice throttle stamp and version key (71bif-dov31 E-01, E-02)
# --------------------------------------------------------------------------------------

NOTICE_STAMP_FILENAME = "completion-notice.json"


def notice_stamp_path() -> Path:
    """Return the path to the per-user completion notice throttle stamp.

    Deliberately BESIDE ``config.json``, never inside it (following the two existing
    sidecar precedents: ``runner_profiles.store_path``, whose own docstring records the
    reason as '``config.py`` has a fixed allowlist plus a pending restructuring', and
    ``leak_sanitizer.USER_HINTS_FILENAME``). Resolves through ``config.config_dir()``
    and honors ``XDG_CONFIG_HOME``.

    This stamp is a THROTTLE answering 'have I already spoken for this version', and
    NEVER a staleness detector (F-04). Detection remains a pure byte comparison in
    ``installed_completion_state``; the stamp avoids running that ~50ms probe on every
    interactive command.
    """
    return _config.config_dir() / NOTICE_STAMP_FILENAME


def read_notice_stamp() -> Optional[Dict[str, Any]]:
    """Read the per-user completion notice stamp, or None if absent or invalid.

    Fails soft in both directions: returns None for an absent file, an unreadable file,
    malformed JSON, an unexpected schema version (!= 1), or a non-string
    ``last_notified_version``. Treating a corrupt stamp as absent costs one extra probe
    and self-heals on the next write, whereas raising would break commands on a damaged
    cache.
    """
    path = notice_stamp_path()
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        if not isinstance(data, dict):
            return None
        if data.get("schema") != 1:
            return None
        version = data.get("last_notified_version")
        if not isinstance(version, str):
            return None
        return data
    except (OSError, ValueError, TypeError):
        return None


def write_notice_stamp(version_key: str) -> bool:
    """Persist the notice stamp atomically, swallowing all OSErrors.

    Writes ``{"schema": 1, "last_notified_version": version_key}`` atomically via a
    tempfile in the same directory plus ``os.replace``, mirroring ``config.save``, so a
    concurrent reader never observes a half-written file. Creates the parent directory
    as needed.

    Swallows every ``OSError`` and returns a boolean indicating whether persistence
    succeeded: a read-only filesystem or full disk must never turn a working invocation
    into a failure.
    """
    path = notice_stamp_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            json.dumps({"schema": 1, "last_notified_version": version_key}, indent=2)
            + "\n"
        )
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent), prefix=".completion-notice.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_name, str(path))
            return True
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except OSError:
        return False


def notice_version_key(version: Optional[str] = None) -> str:
    """Return the release-plus-rc version key used to throttle completion notices.

    Keys on the PEP 440 release plus any rc identifier (e.g. '1.3.0rc2' or '1.2.0'),
    derived by passing ``agent_workflows.__version__`` (or an explicit ``version``) to
    ``versioning.parse_our_version`` and rendering ``f"{major}.{minor}.{patch}"`` with
    ``rc{n}`` appended when ``Parsed.rc`` is not None.

    Two measured reasons for keying on release-plus-rc rather than raw version:
      1. Checkout churn: in a source checkout, ``__version__`` contains a ``.devN+g<sha>``
         local segment that changes on every commit; keying on the stable release-plus-rc
         avoids re-firing the notice continuously for developers.
      2. Hygiene: the ``+g<sha>`` segment is a machine-identifying string that the leak
         sanitizer keeps out of shared output, so it should not be persisted in cache keys.

    Falls back to the raw version string (e.g. 'unknown') if parsing returns None, and
    never raises.
    """
    try:
        if version is None:
            import agent_workflows

            version = getattr(agent_workflows, "__version__", "unknown")
        parsed = _versioning.parse_our_version(str(version))
        if parsed is None:
            return str(version)
        major, minor, patch = parsed.release
        base = f"{major}.{minor}.{patch}"
        if parsed.rc is not None:
            return f"{base}rc{parsed.rc}"
        return base
    except Exception:
        return str(version) if version is not None else "unknown"


# ======================================================================================
# compinert Order 01 (26cij-zaw10) E-01..E-03: CAN THE INSTALLED COMPLETION ACTUALLY TAKE EFFECT?
#
# THE DEFECT THIS SECTION EXISTS TO FIX. `aw completion install` writes into a directory whose
# whole purpose is AUTO-DISCOVERY BY THE SHELL'S COMPLETION FRAMEWORK, so that framework being
# loaded is a PRECONDITION of the feature working. The installer checked it nowhere, printed an
# unconditional success line, and told the user to "start a new shell" - which is precisely the
# action that does NOT help when the framework is not sourced for interactive shells. Reported
# 2026-09-12: three OK lines, `exec bash`, and `aw <TAB>` still completed nothing. The install was
# correct; the promise it printed was not.
#
# WHY THREE FACTS AND NOT ONE BOOLEAN (E-01). "bash-completion is not installed on this box" needs
# a package manager; "installed but not sourced from ~/.bashrc" needs one line. A boolean collapses
# those into one word and can only give advice that is wrong for one of them. So the status object
# reports them separately:
#   (a) PRESENT      - an entry script exists on this system (and WHERE it is).
#   (b) REACHABLE    - it is actually loaded in an INTERACTIVE NON-LOGIN shell, which is the case
#                      that fails. Answered by ASKING BASH, never by parsing rc files.
#   (c) RC SOURCES   - the user's own rc already sources it (a READ of the rc file, never a write).
#
# ASKING THE SHELL IS GROUND TRUTH. `bash -ic 'echo ${BASH_COMPLETION_VERSINFO-}'` prints `2` when
# the framework is loaded and EMPTY when it is not. Inferring this from rc-file contents is
# guesswork (sourcing is conditional, nested, and machine-specific); running the shell is the fact.
# The probe is cheap (measured ~0.23s) and any failure/timeout yields UNKNOWN, never a confident
# negative, because telling a user their setup is broken on the strength of a failed probe is worse
# than saying we could not tell.
#
# ZSH AND FISH ASK THE SAME QUESTION WITH DIFFERENT ANSWERS (zsh needs `compinit` to have run; fish
# auto-loads its completions directory), so they report UNKNOWN rather than being forced through
# bash's shape. That is deliberately out of scope here (see the plan's deferred section).
# ======================================================================================

#: The bash-completion entry scripts we look for, in the order a system would prefer them. The
#: `/usr/local` and Homebrew paths matter on macOS and on hand-built installs.
_BASH_COMPLETION_ENTRY_SCRIPTS: Tuple[str, ...] = (
    "/usr/share/bash-completion/bash_completion",
    "/usr/local/share/bash-completion/bash_completion",
    "/opt/homebrew/etc/profile.d/bash_completion.sh",
    "/usr/local/etc/profile.d/bash_completion.sh",
    "/etc/bash_completion",
)

#: How long the interactive-shell probe may take before we call the answer UNKNOWN. An rc file can
#: do arbitrary work at startup, so this is a bound on someone else's code, not on ours.
_PROBE_TIMEOUT_SECONDS = 5.0

#: The three reachability verdicts. UNKNOWN is a first-class answer, not an error: it is what we
#: report for a shell whose check is unimplemented and for a probe that failed or timed out.
REACHABLE_YES = "yes"
REACHABLE_NO = "no"
REACHABLE_UNKNOWN = "unknown"

#: Paired fence markers around the rc stanza (E-03 / F-7). A single sentinel line records where a
#: block BEGINS and nothing about where it ENDS, so uninstall would have to hardcode a line count or
#: re-derive the exact text, and both break the moment a release rewords the stanza. A fenced RANGE
#: can be deleted with no knowledge of its contents and REPLACED in place by an upgrade, so a fix to
#: the stanza can actually reach existing users. Same convention `grok`'s installer uses in the same
#: file, so a user reading their rc sees one shape, not two.
RC_FENCE_OPEN = "# >>> agent-workflows (aw completion install) >>>"
RC_FENCE_CLOSE = "# <<< agent-workflows (aw completion install) <<<"

#: The remediation itself. The `BASH_COMPLETION_VERSINFO` guard is LOAD-BEARING, not decoration:
#: without it this re-sources the whole framework in a login shell that already loaded it. The
#: `shopt -oq posix` guard is the same one Debian's own skeleton rc uses (completion must not load
#: in POSIX mode). The loop covers the same entry-script locations the detector does, so the advice
#: we print matches the fact we measured.
_RC_STANZA_BODY = """\
# Load bash-completion for INTERACTIVE NON-LOGIN shells. On many systems the framework
# is sourced only by /etc/profile.d/bash_completion.sh, which runs for LOGIN shells, so
# a new terminal tab or tmux pane gets no completion at all.
# The BASH_COMPLETION_VERSINFO guard makes this a no-op when it is already loaded.
if ! shopt -oq posix && [ -z "${BASH_COMPLETION_VERSINFO-}" ]; then
    for _bc in /usr/share/bash-completion/bash_completion \\
               /usr/local/share/bash-completion/bash_completion \\
               /etc/bash_completion; do
        [ -r "$_bc" ] && . "$_bc" && break
    done
    unset _bc
fi"""


@dataclass(frozen=True)
class FrameworkStatus:
    """Whether an installed drop-in completion can actually take effect, as SEPARATE facts (E-01).

    THE WHOLE POINT IS THAT THESE DO NOT COLLAPSE. ``present=False`` means the user must install a
    package; ``present=True, reachable="no"`` means one line in an rc file fixes it; ``reachable=
    "unknown"`` means we could not tell and must not claim either way. One boolean cannot carry
    three different pieces of advice, and the defect being fixed here was advice that was wrong for
    the failing case.

    Fields:
      ``shell``         the shell this was measured for.
      ``present``       an entry script exists on this system.
      ``entry_script``  which one (``None`` when absent) - printed so a user can verify it.
      ``reachable``     ``yes``/``no``/``unknown``: is the framework LOADED in an interactive
                        NON-LOGIN shell (the case that silently fails).
      ``rc_sources_it`` the user's rc file already sources it (a READ; see ``rc_path``).
      ``rc_path``       the rc file consulted (``None`` when it does not exist).
      ``rc_has_stanza`` OUR fenced stanza (or a hand-added one with the same fence) is already
                        there, so an offer to add it must be a reported no-op, not a duplicate.
      ``detail``        why a probe answered UNKNOWN, for the message and for debugging.
    """

    shell: str
    present: bool
    entry_script: Optional[str] = None
    reachable: str = REACHABLE_UNKNOWN
    rc_sources_it: bool = False
    rc_path: Optional[Path] = None
    rc_has_stanza: bool = False
    detail: str = ""

    @property
    def effective(self) -> bool:
        """True only when completion demonstrably WILL take effect in a new interactive shell."""
        return self.reachable == REACHABLE_YES

    @property
    def needs_remediation(self) -> bool:
        """True for the one state a one-line rc fix repairs: present on the box, not reachable."""
        return self.present and self.reachable == REACHABLE_NO


def find_bash_completion_entry_script(
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Fact (a): the bash-completion entry script present on this system, or ``None`` (E-01).

    Pure lookup over ``_BASH_COMPLETION_ENTRY_SCRIPTS`` (overridable for tests, which is how E-04
    drives the absent state without touching the real filesystem). Readability, not mere existence,
    is the test: an unreadable script cannot be sourced, so it is not usable here.
    """
    for raw in candidates if candidates is not None else _BASH_COMPLETION_ENTRY_SCRIPTS:
        path = Path(raw)
        try:
            if path.is_file() and os.access(path, os.R_OK):
                return str(path)
        except OSError:
            continue
    return None


def probe_bash_completion_loaded(
    timeout: float = _PROBE_TIMEOUT_SECONDS,
) -> Tuple[str, str]:
    """Fact (b): is bash-completion LOADED in an interactive NON-LOGIN shell? (E-01).

    Returns ``(verdict, detail)`` where verdict is ``yes``/``no``/``unknown``.

    THE DISCRIMINATOR IS `bash -ic 'echo ${BASH_COMPLETION_VERSINFO-}'`, and the two flags are the
    whole measurement: ``-i`` makes it INTERACTIVE (so the rc files that decide this are read) and
    the ABSENCE of ``-l`` makes it NON-LOGIN (so ``/etc/profile.d/bash_completion.sh``, which is
    what loads the framework on many systems, does NOT run). That is exactly the shell a new
    terminal tab or tmux pane gives you, which is why this is the case that fails in the field
    while ``bash -lic`` looks fine.

    ANY FAILURE IS UNKNOWN, NEVER "NO". No bash on the box, a timeout, a nonzero exit, an rc file
    that kills the shell: each means we could not measure, and reporting a confident negative from
    an unmeasured state would tell a user their working setup is broken. Writes nothing, and reads
    no file itself - bash reads the user's rc, which is what makes the answer ground truth rather
    than a guess at what those rc files do.
    """
    try:
        proc = subprocess.run(
            ["bash", "-ic", "echo ${BASH_COMPLETION_VERSINFO-}"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return REACHABLE_UNKNOWN, "no `bash` on PATH to probe"
    except subprocess.TimeoutExpired:
        return REACHABLE_UNKNOWN, f"the `bash -ic` probe timed out after {timeout:g}s"
    except OSError as exc:
        return REACHABLE_UNKNOWN, f"the `bash -ic` probe could not run: {exc}"
    if proc.returncode != 0:
        return (
            REACHABLE_UNKNOWN,
            f"the `bash -ic` probe exited {proc.returncode}",
        )
    # An interactive bash prints its own noise (job-control warnings, MOTD fragments) on stderr and
    # sometimes stdout, so take the LAST non-empty stdout line rather than the whole buffer.
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    value = lines[-1] if lines else ""
    if value:
        return REACHABLE_YES, f"BASH_COMPLETION_VERSINFO={value}"
    return (
        REACHABLE_NO,
        "BASH_COMPLETION_VERSINFO is unset in an interactive non-login shell",
    )


def _norm_dir(path: Any) -> str:
    """Normalize a directory path for shell search-path membership comparisons."""
    expanded = os.path.expanduser(str(path))
    try:
        resolved = os.path.realpath(expanded)
    except OSError:
        resolved = os.path.normpath(expanded)
    normed = os.path.normpath(resolved)
    if len(normed) > 1:
        normed = normed.rstrip("/\\")
    return normed


def _split_colon_paths(raw: str) -> list[str]:
    """Split a ``:``-delimited path list without breaking Windows drive prefixes (e.g. ``C:\\...``)."""
    if not raw:
        return []
    entries: list[str] = []
    start = 0
    n = len(raw)
    for i, ch in enumerate(raw):
        if ch != ":":
            continue
        if (
            i - start == 1
            and raw[start].isalpha()
            and i + 1 < n
            and raw[i + 1] in ("/", "\\")
        ):
            continue
        entry = raw[start:i]
        if entry:
            entries.append(entry)
        start = i + 1
    tail = raw[start:]
    if tail:
        entries.append(tail)
    return entries


def probe_zsh_completion_loaded(
    completion_dir: Path,
    timeout: float = _PROBE_TIMEOUT_SECONDS,
) -> Tuple[str, str]:
    """Probe an interactive Zsh shell for ``compinit`` state and ``completion_dir`` in ``$fpath``.

    Returns ``(verdict, detail)`` where verdict is ``yes``/``no``/``unknown``.
    Any subprocess error, timeout, nonzero exit, missing marker, or malformed ``${+_comps}``
    flag maps to ``REACHABLE_UNKNOWN`` rather than a confident negative.
    """
    cmd = [
        "zsh",
        "-ic",
        'printf "__AW_ZSH_PROBE__=%s|%s\\n" "${+_comps}" "${FPATH-}"',
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return REACHABLE_UNKNOWN, "no `zsh` on PATH to probe"
    except subprocess.TimeoutExpired:
        return REACHABLE_UNKNOWN, f"the `zsh -ic` probe timed out after {timeout:g}s"
    except OSError as exc:
        return REACHABLE_UNKNOWN, f"the `zsh -ic` probe could not run: {exc}"
    if proc.returncode != 0:
        return (
            REACHABLE_UNKNOWN,
            f"the `zsh -ic` probe exited {proc.returncode}",
        )

    marker = "__AW_ZSH_PROBE__="
    payload: Optional[str] = None
    for raw_line in reversed(proc.stdout.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(marker):
            payload = stripped[len(marker) :]
            break
    if payload is None or "|" not in payload:
        return (
            REACHABLE_UNKNOWN,
            "the `zsh -ic` probe did not emit the expected marker output",
        )
    flag, raw_fpath = payload.split("|", 1)
    if flag not in ("0", "1"):
        return (
            REACHABLE_UNKNOWN,
            f"the `zsh -ic` probe emitted unexpected compinit flag {flag!r}",
        )

    compinit_loaded = flag == "1"
    target_norm = _norm_dir(completion_dir)
    fpath_entries = _split_colon_paths(raw_fpath)
    in_fpath = any(_norm_dir(entry) == target_norm for entry in fpath_entries)

    if in_fpath and compinit_loaded:
        return (
            REACHABLE_YES,
            f"{completion_dir} is in $fpath and compinit is loaded",
        )
    if not in_fpath and not compinit_loaded:
        return (
            REACHABLE_NO,
            f"{completion_dir} is not in $fpath and compinit is not loaded in an interactive zsh shell",
        )
    if not in_fpath:
        return (
            REACHABLE_NO,
            f"{completion_dir} is not in $fpath in an interactive zsh shell",
        )
    return (
        REACHABLE_NO,
        "compinit is not loaded in an interactive zsh shell",
    )


def probe_fish_completion_loaded(
    completion_dir: Path,
    timeout: float = _PROBE_TIMEOUT_SECONDS,
) -> Tuple[str, str]:
    """Probe an interactive Fish shell for ``completion_dir`` membership in ``$fish_complete_path``.

    Returns ``(verdict, detail)`` where verdict is ``yes``/``no``/``unknown``.
    Any subprocess error, timeout, nonzero exit, or missing marker maps to ``REACHABLE_UNKNOWN``.
    """
    cmd = [
        "fish",
        "-ic",
        'printf "__AW_FISH_PROBE__=%s\\n" (string join ":" -- $fish_complete_path)',
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return REACHABLE_UNKNOWN, "no `fish` on PATH to probe"
    except subprocess.TimeoutExpired:
        return REACHABLE_UNKNOWN, f"the `fish -ic` probe timed out after {timeout:g}s"
    except OSError as exc:
        return REACHABLE_UNKNOWN, f"the `fish -ic` probe could not run: {exc}"
    if proc.returncode != 0:
        return (
            REACHABLE_UNKNOWN,
            f"the `fish -ic` probe exited {proc.returncode}",
        )

    marker = "__AW_FISH_PROBE__="
    payload: Optional[str] = None
    for raw_line in reversed(proc.stdout.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(marker):
            payload = stripped[len(marker) :]
            break
    if payload is None:
        return (
            REACHABLE_UNKNOWN,
            "the `fish -ic` probe did not emit the expected marker output",
        )

    target_norm = _norm_dir(completion_dir)
    entries = _split_colon_paths(payload)
    if any(_norm_dir(entry) == target_norm for entry in entries):
        return REACHABLE_YES, f"{completion_dir} is in $fish_complete_path"
    return (
        REACHABLE_NO,
        f"{completion_dir} is not in $fish_complete_path in an interactive fish shell",
    )


def rc_path_for_shell(shell: str) -> Optional[Path]:
    """Return the interactive startup RC file for ``shell``, or ``None`` for unsupported shells.

    * ``bash``: ``~/.bashrc`` (resolved via ``_shell_home()``).
    * ``zsh``: ``${ZDOTDIR:-$HOME}/.zshrc``.
    * ``fish``: ``${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish``.
    """
    if shell == "bash":
        return _shell_home() / ".bashrc"
    if shell == "zsh":
        zdotdir = os.environ.get("ZDOTDIR")
        base = Path(zdotdir).expanduser() if zdotdir else _shell_home()
        return base / ".zshrc"
    if shell == "fish":
        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        base = (
            Path(xdg_config).expanduser() if xdg_config else _shell_home() / ".config"
        )
        return base / "fish" / "config.fish"
    return None


def _read_rc_text(path: Optional[Path]) -> Optional[str]:
    """Read an rc file's text, or ``None`` when it does not exist / cannot be read.

    READING IS NOT WRITING, and the distinction is drawn deliberately because this feature promises
    nine times over not to WRITE a user rc file. Reporting "your rc already handles this" requires
    looking; it changes nothing, creates nothing, and never touches the file's mtime.
    """
    if path is None:
        return None
    try:
        # newline="": keep the file's own line endings so a rewrite preserves them byte-for-byte.
        with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            return fh.read()
    except OSError:
        return None


def rc_has_our_stanza(text: Optional[str]) -> bool:
    """True when ``text`` already carries the fenced remediation stanza (E-03).

    KEYED ON THE OPENING FENCE, NOT ON AUTHORSHIP, and that is the opposite of the drop-in FILE
    rule on purpose. A foreign file in the completion directory is refused because it is someone
    else's work we must not clobber; a hand-added stanza with this fence means THE USER ALREADY DID
    THE WORK, so the right answer is "already satisfied, nothing to do" rather than appending a
    second copy. Measured on the reporting machine 2026-09-12: exactly that stanza was there,
    """
    return bool(text) and RC_FENCE_OPEN in text  # type: ignore[operator]  # checker-limitation: bool(text) guarantees non-None string operand


def rc_sources_bash_completion(text: Optional[str]) -> bool:
    """True when an rc file's text appears to source bash-completion at all (fact (c)).

    ADVISORY AND DELIBERATELY NOT THE VERDICT. Fact (b) (the probe) decides whether completion
    works; this only explains WHY, and distinguishes "your rc already handles this but something
    else is wrong" from "your rc says nothing about it". A textual scan cannot know whether a
    reference is reached at runtime, which is precisely why it does not get to overrule the probe.
    """
    if not text:
        return False
    return any(
        needle in text
        for needle in ("bash-completion", "bash_completion", "BASH_COMPLETION_VERSINFO")
    )


def rc_sources_zsh_completion(
    text: Optional[str], completion_dir: Optional[Path] = None
) -> bool:
    """Advisory read-only check: True when Zsh RC text appears to configure the completion path."""
    if not text:
        return False
    if RC_FENCE_OPEN in text or "zsh/site-functions" in text:
        return True
    if completion_dir is not None and str(completion_dir) in text:
        return True
    return False


def rc_sources_fish_completion(
    text: Optional[str], completion_dir: Optional[Path] = None
) -> bool:
    """Advisory read-only check: True when Fish config text appears to configure completion paths."""
    if not text:
        return False
    if (
        RC_FENCE_OPEN in text
        or "fish_complete_path" in text
        or "fish/completions" in text
    ):
        return True
    if completion_dir is not None and str(completion_dir) in text:
        return True
    return False


def completion_framework_status(
    shell: str,
    *,
    entry_script_candidates: Optional[Sequence[str]] = None,
    probe: Optional[Callable[[], Tuple[str, str]]] = None,
    rc_path: Optional[Path] = None,
    completion_dir: Optional[Path] = None,
) -> FrameworkStatus:
    """Report whether ``shell``'s completion framework can load, as three separate facts (E-01).

    PURE IN THE SENSE THAT MATTERS: it writes nothing, anywhere. It READS the rc file to report
    fact (c) and it RUNS an interactive shell probe to measure fact (b); neither mutates anything,
    and the rc read is explicitly not a write (see ``_read_rc_text``).

    Every input is INJECTABLE (``entry_script_candidates``, ``probe``, ``rc_path``,
    ``completion_dir``) so tests never depend on the ambient host environment.

    Supports ``bash``, ``zsh``, and ``fish``; unsupported shells report ``REACHABLE_UNKNOWN``.
    """
    if shell == "bash":
        entry = find_bash_completion_entry_script(entry_script_candidates)
        resolved_rc = rc_path if rc_path is not None else rc_path_for_shell(shell)
        rc_text = _read_rc_text(resolved_rc)

        if entry is None:
            # Nothing to source: the framework is not on this box, so no rc line can help. Do NOT probe
            # in this state - a "no" here would invite advice (add a line) that cannot possibly work.
            return FrameworkStatus(
                shell=shell,
                present=False,
                entry_script=None,
                reachable=REACHABLE_NO,
                rc_sources_it=rc_sources_bash_completion(rc_text),
                rc_path=resolved_rc if rc_text is not None else None,
                rc_has_stanza=rc_has_our_stanza(rc_text),
                detail="no bash-completion entry script found on this system",
            )

        verdict, detail = (probe or probe_bash_completion_loaded)()
        return FrameworkStatus(
            shell=shell,
            present=True,
            entry_script=entry,
            reachable=verdict,
            rc_sources_it=rc_sources_bash_completion(rc_text),
            rc_path=resolved_rc if rc_text is not None else None,
            rc_has_stanza=rc_has_our_stanza(rc_text),
            detail=detail,
        )

    if shell == "zsh":
        target_dir = (
            Path(completion_dir).expanduser()
            if completion_dir is not None
            else resolve_completion_dir("zsh")
        )
        resolved_rc = rc_path if rc_path is not None else rc_path_for_shell("zsh")
        rc_text = _read_rc_text(resolved_rc)
        verdict, detail = (
            probe() if probe is not None else probe_zsh_completion_loaded(target_dir)
        )
        return FrameworkStatus(
            shell="zsh",
            present=True,
            entry_script=None,
            reachable=verdict,
            rc_sources_it=rc_sources_zsh_completion(rc_text, target_dir),
            rc_path=resolved_rc if rc_text is not None else None,
            rc_has_stanza=rc_has_our_stanza(rc_text),
            detail=detail,
        )

    if shell == "fish":
        target_dir = (
            Path(completion_dir).expanduser()
            if completion_dir is not None
            else resolve_completion_dir("fish")
        )
        resolved_rc = rc_path if rc_path is not None else rc_path_for_shell("fish")
        rc_text = _read_rc_text(resolved_rc)
        verdict, detail = (
            probe() if probe is not None else probe_fish_completion_loaded(target_dir)
        )
        return FrameworkStatus(
            shell="fish",
            present=True,
            entry_script=None,
            reachable=verdict,
            rc_sources_it=rc_sources_fish_completion(rc_text, target_dir),
            rc_path=resolved_rc if rc_text is not None else None,
            rc_has_stanza=rc_has_our_stanza(rc_text),
            detail=detail,
        )

    return FrameworkStatus(
        shell=shell,
        present=True,
        reachable=REACHABLE_UNKNOWN,
        detail=(
            f"no {shell} completion-framework check is implemented; "
            f"{shell} loads completions by its own rules"
        ),
    )


def _zsh_remediation_body(completion_dir: Optional[Path] = None) -> str:
    default_dir = resolve_completion_dir("zsh")
    is_default = completion_dir is None or _norm_dir(completion_dir) == _norm_dir(
        default_dir
    )
    if is_default:
        dir_assign = (
            '_aw_zsh_dir="${XDG_DATA_HOME:-$HOME/.local/share}/zsh/site-functions"'
        )
    else:
        dir_assign = (
            f"_aw_zsh_dir={shlex.quote(str(Path(completion_dir).expanduser()))}"
        )
    return (
        "# Load agent-workflows zsh completions for interactive shells.\n"
        "typeset -U fpath\n"
        f"{dir_assign}\n"
        'if [ -d "$_aw_zsh_dir" ]; then\n'
        '    fpath=("$_aw_zsh_dir" $fpath)\n'
        "fi\n"
        "unset _aw_zsh_dir\n"
        "autoload -Uz compinit && compinit"
    )


def _fish_remediation_body(completion_dir: Optional[Path] = None) -> str:
    default_dir = resolve_completion_dir("fish")
    is_default = completion_dir is None or _norm_dir(completion_dir) == _norm_dir(
        default_dir
    )
    if is_default:
        dir_lines = (
            'set -l _aw_fish_dir "$HOME/.config/fish/completions"\n'
            'if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"\n'
            '    set _aw_fish_dir "$XDG_CONFIG_HOME/fish/completions"\n'
            "end\n"
        )
    else:
        quoted = _fish_word(str(Path(completion_dir).expanduser()))
        dir_lines = f"set -l _aw_fish_dir {quoted}\n"
    return (
        "# Load agent-workflows fish completions for interactive shells.\n"
        f"{dir_lines}"
        'if test -d "$_aw_fish_dir"; and not contains -- "$_aw_fish_dir" $fish_complete_path\n'
        '    set -gp fish_complete_path "$_aw_fish_dir"\n'
        "end"
    )


def remediation_snippet(
    shell: str = "bash",
    *,
    fenced: bool = False,
    completion_dir: Optional[Path] = None,
) -> str:
    """Return the guarded, idempotent RC remediation snippet for ``shell``.

    ONE SOURCE FOR THE PRINTED AND THE WRITTEN FORM, so the text shown to a user is byte-identical
    to the text appended by ``install_rc_stanza``.
    """
    if shell == "bash":
        body = _RC_STANZA_BODY
    elif shell == "zsh":
        body = _zsh_remediation_body(completion_dir)
    elif shell == "fish":
        body = _fish_remediation_body(completion_dir)
    else:
        raise CompletionInstallError(
            f"unsupported shell {shell!r} (expected one of {', '.join(SUPPORTED_SHELLS)})"
        )
    if not fenced:
        return body
    return f"{RC_FENCE_OPEN}\n{body}\n{RC_FENCE_CLOSE}"


def fallback_sourcing_command(shell: str, completion_dir: Optional[Path] = None) -> str:
    """Return a copy-pasteable direct activation command for immediate standalone use in ``shell``."""
    if shell not in _DROPIN_LAYOUT:
        raise CompletionInstallError(
            f"unsupported shell {shell!r} (expected one of {', '.join(SUPPORTED_SHELLS)})"
        )
    target_dir = (
        Path(completion_dir).expanduser()
        if completion_dir is not None
        else resolve_completion_dir(shell)
    )
    if shell == "bash":
        return f"source {shlex.quote(str(target_dir / 'aw'))}  # or: source <(aw completion bash)"
    if shell == "zsh":
        return f"fpath=({shlex.quote(str(target_dir))} $fpath) && autoload -Uz compinit && compinit"
    return "aw completion fish | source"


def manual_check_command(shell: str) -> str:
    """Return a shell-specific command a user can run to verify ``aw`` completion manually."""
    if shell == "bash":
        return "bash -ic 'complete -p aw'"
    if shell == "zsh":
        return "zsh -ic 'whence -v _aw'"
    if shell == "fish":
        return "fish -ic 'complete -C \"aw \"'"
    return f"{shell} -ic 'complete -p aw'"


def install_rc_stanza(
    rc_path: Path,
    *,
    consent: bool,
    dry_run: bool = False,
    shell: str = "bash",
    completion_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Append the fenced remediation stanza to ``rc_path``, ONLY with explicit consent.

    Never creates an absent RC file: creating a missing startup file can alter which login and
    interactive files the shell reads. Writes atomically via temp file + ``os.replace``.
    """
    rc_path = Path(rc_path)
    if not consent:
        return {
            "action": "declined",
            "rc_path": rc_path,
            "detail": "no explicit consent, so nothing was written",
        }
    existing = _read_rc_text(rc_path)
    if existing is None:
        return {
            "action": "absent",
            "rc_path": rc_path,
            "detail": (
                f"{rc_path} does not exist; refusing to CREATE it (creating it can change which "
                f"startup files {shell} reads). Create it yourself, then paste the snippet above."
            ),
        }
    if rc_has_our_stanza(existing):
        return {
            "action": "already",
            "rc_path": rc_path,
            "detail": f"{rc_path} already carries the fenced stanza; nothing to do",
        }
    block = remediation_snippet(shell=shell, fenced=True, completion_dir=completion_dir)
    if not existing:
        separator = ""
    else:
        separator = "\n" if existing.endswith("\n") else "\n\n"
    new_text = f"{existing}{separator}{block}\n"
    if dry_run:
        return {
            "action": "written",
            "rc_path": rc_path,
            "detail": f"[dry-run] would append the fenced stanza to {rc_path}",
            "dry_run": True,
        }
    tmp = rc_path.parent / f".{rc_path.name}.aw-tmp"
    try:
        _write_text_exact(tmp, new_text)
        os.replace(tmp, rc_path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    stanza_label = (
        "bash-completion stanza" if shell == "bash" else f"{shell} completion stanza"
    )
    return {
        "action": "written",
        "rc_path": rc_path,
        "detail": f"appended the fenced {stanza_label} to {rc_path}",
    }


def remove_rc_stanza(
    rc_path: Path, *, dry_run: bool = False, shell: Optional[str] = None
) -> Dict[str, Any]:
    """Remove the fenced remediation stanza from ``rc_path`` if present.

    Returns ``{"action", "rc_path", "detail"}`` with ``action`` one of ``removed``, ``absent``
    (no such file) or ``none`` (no stanza to remove). Atomic, like the write.
    """
    rc_path = Path(rc_path)
    existing = _read_rc_text(rc_path)
    if existing is None:
        return {
            "action": "absent",
            "rc_path": rc_path,
            "detail": f"{rc_path} does not exist",
        }
    stripped, removed = _strip_fenced_block(existing)
    if not removed:
        return {
            "action": "none",
            "rc_path": rc_path,
            "detail": f"{rc_path} carries no agent-workflows stanza; left untouched",
        }
    if dry_run:
        return {
            "action": "removed",
            "rc_path": rc_path,
            "detail": f"[dry-run] would remove the fenced stanza from {rc_path}",
            "dry_run": True,
        }
    tmp = rc_path.parent / f".{rc_path.name}.aw-tmp"
    try:
        _write_text_exact(tmp, stripped)
        os.replace(tmp, rc_path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    if shell == "bash":
        stanza_label = "bash-completion stanza"
    elif shell in ("zsh", "fish"):
        stanza_label = f"{shell} completion stanza"
    else:
        stanza_label = "completion stanza"
    return {
        "action": "removed",
        "rc_path": rc_path,
        "detail": f"removed the fenced {stanza_label} from {rc_path}",
    }


def _strip_fenced_block(text: str) -> Tuple[str, bool]:
    """Delete every ``RC_FENCE_OPEN``..``RC_FENCE_CLOSE`` range from ``text``.

    Returns ``(new_text, removed_anything)``. An UNTERMINATED opening fence is left ALONE rather
    than deleting to end-of-file: truncating the rest of a user's rc because our closing marker was
    lost would be a far worse failure than leaving a stanza behind. The blank line we inserted
    before the block is absorbed with it, so an install/uninstall round trip restores the file
    byte-for-byte.
    """
    lines = text.splitlines(keepends=True)
    out: List[str] = []
    removed = False
    i = 0
    while i < len(lines):
        if lines[i].strip() == RC_FENCE_OPEN:
            close = None
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == RC_FENCE_CLOSE:
                    close = j
                    break
            if close is None:
                out.append(lines[i])  # unterminated: keep it, never truncate the file.
                i += 1
                continue
            # Absorb the single blank separator line we added ahead of the block, so a round trip
            # is byte-identical rather than leaving a growing run of blank lines.
            if out and out[-1].strip() == "":
                out.pop()
            removed = True
            i = close + 1
            continue
        out.append(lines[i])
        i += 1
    return "".join(out), removed
