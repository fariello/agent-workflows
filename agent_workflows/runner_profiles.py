"""Named runner launch profiles: the versioned, user-local source of truth (schema version 3).

`runprofile` Order 01 (`55mur-nob14`) E-01..E-04. A PROFILE binds a runner to a small set of
STRUCTURED launch fields, so a user can say `gem` instead of repeating
`--model <provider/model> --variant high`. This module is the whole authority for what a
profile IS, where it is STORED, how it is MUTATED, and how a launch is RESOLVED. Later Set
children (the wizard `83goj-huj21`, the OpenCode runner integration `10kok-jaw79`, the host-neutral
dispatch `95fox-tew89`) CONSUME this module; none of them may re-parse or re-store profiles.

WHAT A PROFILE DELIBERATELY IS NOT, because this is the security boundary of the feature:
it is NOT a command, NOT an argv fragment, NOT a shell string, NOT an environment mapping,
NOT an executable path, NOT a prompt, NOT a permission set, and NOT a place for a token or
API key. `execution_profile` does not breach that last one: it REQUESTS one of two named
sandbox profiles and cannot express which paths are writable, so it is a reference to an
already-validated concept rather than a permission set. Every one of those is refused by
name (:data:`FORBIDDEN_PROFILE_KEYS`) with an
explicit message, and any OTHER unrecognized key is refused too. A raw `args` string would
turn `aw run as gem` into a quoting-and-injection surface; a credential field would turn a
convenience file into a secret store. This module never invokes a process: it returns typed
fields and the caller builds its own argv list.

Schema version 3 document (versions 1 and 2 are still READ unchanged; see :data:`SCHEMA_VERSION`)::

    {
      "schema_version": 3,
      "default_runner": "oc",                 # optional; required only for GENERIC dispatch
      "defaults": {
        "profiles": {"oc": "gem"},            # optional per-runner default profile
        "validate": false,                    # optional TRI-STATE verification default
        "verify_with": "opus"                 # optional; the fallback VERIFIER profile
      },
      "roles": {                              # optional; FITNESS FOR TASK, not cost control
        "write-prose": "sonnet",              # each value is a PROFILE REFERENCE, never a model
        "write-code": "opus",
        "check-content": "haiku",
        "verify": "opus"                      # the verifier role, an ENTRY in this same map
      },
      "states": {                             # optional; per-workflow-state default profile
        "graduate": "opus",                   # canonical names only ('plan' is a CLI/API alias)
        "review": "sonnet",
        "execute": "gem",
        "validate": "opus"
      },
      "profiles": {
        "gem": {
          "runner": "oc",                     # required; canonicalized ("opencode" -> "oc")
          "model": "google/gemini-3.7-flash", # required; EXACT provider/model, never guessed
          "variant": "high",                  # optional
          "agent": "build",                   # optional
          "validate": true,                    # optional TRI-STATE verification default
          "verify_with": "opus",              # optional; verify THIS profile's work with 'opus'
          "execution_profile": "hardened"     # optional; REQUEST the OS sandbox (Linux only)
        }
      }
    }

`execution_profile` IS THE ONLY WAY TO ASK FOR THE OS SANDBOX, and it is a per-profile field rather
than a CLI flag DELIBERATELY (`hardreach` Order 01, `36riy-guj55`; maintainer decision recorded as that
plan's OQ-01). The hardened profile binds a worker's writes to its own lane using Landlock, which is
LINUX ONLY, against a platform bar of macOS 100% and Windows 95%. A documented `--hardened` flag on a
cross-platform tool reads as a cross-platform GUARANTEE and would be typed on macOS, where
`select_execution_profile` can only REFUSE; a field the user writes into their own local config makes
the honest, much weaker claim "I asked for this, on this machine".

IT IS A REQUEST, NEVER A CAPABILITY CLAIM, and the difference is the whole safety argument. The
authority on whether hardened mode can be honored is the HOST's EXECUTED probe, and when that probe
says no the run RAISES (`HardModeUnavailableError`) rather than quietly running unsandboxed, because a
user who believes a jail exists when it does not is strictly worse off than one who got an error. This
field cannot influence that probe, cannot widen what the sandbox permits, and cannot name a path: it
selects one of two names this module owns.

THE DEFAULT IS UNCHANGED ON EVERY PLATFORM. Omitting the key means `default` (no OS confinement),
which is what every store written before this field resolves to.

OPENCODE ONLY, BY CONSTRUCTION AND NOT BY OVERSIGHT. `agy_runipd` reads no launch-profile identity at
all, so a stored request is INERT on that host: an agy run IGNORES it rather than refusing it. That is
degradation-by-omission and is stated here and in `docs/runner-profiles.md` rather than left for a
user to discover; making agy REFUSE instead would be a change to that host, not a side effect of this
field.

`validate` IS A TRI-STATE (present-true / present-false / ABSENT) at both levels, and absent
MUST NOT be read as `false`. It records the per-model verification default: the maintainer
measured an independent verifier turn adding only nits on their primary model for roughly 33%
extra cost, so that profile runs with verification OFF, while a cheaper model wants it ON.
Without the field that choice is a flag the operator must remember on every invocation, which
is how backlog `20faz-fik44` (`--validate` defaulting FALSE while `--no-self-finalize` defaulted
TRUE, so self-finalize could never fire) went unnoticed across five overnight runs.

RESOLUTION PRECEDENCE IS EXACT AND TESTED. For a launch field
(`runner`/`model`/`variant`/`agent`)::

    explicit caller field  >  explicitly named profile  >  per-runner default profile  >
    host default (no argument at all)

For `validate`, with an ABSENT level falling THROUGH rather than reading as `false`::

    explicit --validate/--no-validate  >  profile's own `validate`  >
    `defaults.validate`  >  the RESOLVED RUNNER's shipped posture
    (:attr:`RunnerSpec.validate_default` on its :data:`RUNNER_REGISTRY` row)

TIER 4 IS PER HOST, not one global. The two shipped hosts want OPPOSITE defaults, deliberately:
`oc` verification defaults OFF (`oc_runipd`'s `--validate` BooleanOptionalAction defaults False)
while `agy` defaults ON (`agy_runipd` gates its verifier on `not no_verify`, and `--no-verify` is
a `store_true`). One module constant cannot carry two host postures, so the value lives on the
registry row beside the other per-host launch facts. :data:`SHIPPED_VALIDATE_DEFAULT` is retained
as a compatibility name for the `oc` row's value only.

AN EXPLICIT FLAG ALWAYS WINS. A stored default silently overriding an explicit flag would
make the flag a lie, and would reproduce `20faz-fik44` inverted: two independently sensible
defaults quietly cancelling each other out.

`verify_with` NAMES THE PROFILE THAT VERIFIES, on the SAME tri-state discipline
(`runprofile` Order 06, `82zeg-mic81`)::

    explicit --verify-with  >  profile's own `verify_with`  >  `defaults.verify_with`  >
    ABSENT, which means "the verifier uses the EXECUTOR's own launch" (today's behavior)

IT IS A PROFILE REFERENCE, NOT AN INLINE MODEL, and that is the security decision. A bare
model string here would fork the one place a launch identity is defined and would be the
first field to escape this module's validation; a reference reuses a whole ALREADY-VALIDATED
profile, including its `variant` and `agent`. It is therefore NOT in
:data:`FORBIDDEN_PROFILE_KEYS`' neighborhood: it is a NAME, not argv, environment, or a
credential.

ABSENT IS THE WHOLE BACKWARD-COMPATIBILITY STORY. Every profile written before this field
existed, and every run started without one, resolves the verifier to the executor's own
frozen launch and behaves EXACTLY as it does today. Absent is not `false`, not `null`, and
not an error, exactly as for `validate`.

RESOLUTION IS ONE HOP, DELIBERATELY (DECISION 06-82zeg-mic81-D1). `A.verify_with = "B"` means the
verifier launches with B's OWN fields; B's own `verify_with` is INERT while B is being used
as a verifier. Nothing is chased transitively, so a cycle (`A -> B -> A`) is UNREACHABLE BY
CONSTRUCTION rather than merely detected, and a reader of :func:`resolve` does not have to
learn a second, deeper traversal rule than the one every other reference in this module uses.
A DANGLING reference is still refused, at load time, by the same integrity check that refuses
a dangling `defaults.profiles` entry.

`verify_with` IS INDEPENDENT OF `validate`, and conflating them would be a defect: `validate`
decides WHETHER a verifier turn runs at all, `verify_with` decides WHICH profile runs it when
one does. Two switches for one behavior is precisely what the `validate` precedence chain
exists to avoid.

THE `roles` MAP GENERALIZES `verify_with` TO EVERY KIND OF WORK (`actmodel` Order 01,
`20jej-fom75`), and it EXTENDS that field rather than superseding or layering beside it. A role is a
KIND OF WORK, and the vocabulary is closed (:data:`ROLE_NAMES`)::

    write-prose  write-code  write-code-fast  research-online  check-content  verify

IT IS FITNESS FOR TASK, NOT COST CONTROL, and the distinction decides the design. The
maintainer's ruling was explicit: "It is NOT about just getting a cheap model. It's about
getting the best model for the job." A cheap-model story would have justified deferring the
whole mechanism until some cheap action existed to use it; a fitness story applies to EVERY
run, because a mismatched model costs QUALITY on work that was going to happen anyway.

EACH VALUE IS A PROFILE REFERENCE, for exactly `verify_with`'s reason. A bare model string
would fork the one place a launch identity is defined and would be the first field to escape
this module's validation, so a role names a whole ALREADY-VALIDATED profile, and a dangling
role reference is REFUSED AT LOAD TIME by the same integrity check
(:func:`_validate_referential_integrity`).

THE VOCABULARY IS CLOSED RATHER THAN OPEN, and that is a validation decision rather than a
taste one. An arbitrary action key cannot be checked, so a preference for a MISSPELLED action
would be a silent no-op: it would sit in the store looking effective and route nothing. A
closed enum makes that a load-time refusal, which is the same trade `FORBIDDEN_PROFILE_KEYS`
and the dangling-reference check already make everywhere else in this module.

`verify` IS AN ENTRY IN THIS MAP, and it is ONE CHAIN with `verify_with` rather than a second
switch. The role map is a NEW BOTTOM TIER, consulted only where the shipped chain had already
fallen through to ABSENT::

    explicit --verify-with  >  profile's own `verify_with`  >  `defaults.verify_with`  >
    `roles["verify"]`  >  ABSENT ("the verifier uses the EXECUTOR's own launch")

So it can only ADD an answer where there was none; it can never CHANGE an answer an existing
document already produced. Every configuration written before this field resolves
byte-identically, which is asserted rather than assumed.

A ROLE NAMES ONE PROFILE, DELIBERATELY, AND THE PAIR IS AN OPEN QUESTION. The maintainer's
fifth example ("Writing code fast? Gemini 3.8 Flash, with Opus 5 validation") wants a role to
name a PRODUCING model plus a VALIDATING one, and the ruling recorded that as the NEXT step
(`20jej-fom75` OQ-05) rather than part of this one. An object value is therefore REFUSED with a
message naming that open question, so the pair cannot become quietly expressible without a
decision: it crosses `validate` (WHETHER a verifier runs) and `verify_with` (WHICH profile
does), which this module says must not be conflated.

CONSUMER STATUS OF `roles`: `roles["verify"]` is consumed via :func:`resolve` by
`agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py`
(`_audit_launch_options`) as the bottom tier of the `verify_with` chain. The other five roles
(`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`) remain
validated schema entries awaiting consumers; declaring them routes no model until a consumer
wires them.

STORAGE IS USER-LOCAL AND SEPARATE ON PURPOSE. The file is
``<config_dir>/runner-profiles.json`` (:func:`store_path`, reusing
:func:`agent_workflows.config.config_dir` so there is ONE XDG convention), NOT tracked
``.aw/config/**`` and NOT the main ``config.json``. Two independent reasons: a requested model
identifier can be institution-specific and would disclose local topology if committed to a
public project, and ``config.py`` has a pending restructuring whose migration this feature must
not be coupled to. Writes are atomic (temp file in the same directory + ``os.replace``) and
validate the WHOLE new document first, so an interrupted or invalid write leaves the previous
valid bytes byte-identical.

READS DISTINGUISH ABSENT FROM MALFORMED, and that distinction is load-bearing. Absent is
normal (a user with no profiles) and yields an empty config. Malformed or version-unsupported
raises :class:`ProfileSchemaError` rather than behaving as empty, because degrading to empty
would silently launch the HOST DEFAULT model instead of the costly/private one the user
configured, and the operator would only find out from the bill.

Pure stdlib, no third-party imports, no network, no subprocess (D138/D139).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Dict, Mapping, NamedTuple, Optional, Tuple

from agent_workflows import config as _config

# ==================================================================================================
# Constants & vocabularies
# ==================================================================================================

#: The schema version newly constructed stores and role- or state-binding writes emit.
#:
#: BUMPED 1 -> 2 by `runprofile` Order 06 (`82zeg-mic81`) when `verify_with` was added, and 2 -> 3 by
#: `cliverbs` Order 01 (`38xan-quv61`) when top-level `states` became the first consumed new top-level
#: key (the REQUIRED COMPANION bump noted in DECISION 01-20jej-fom75-D2). This schema FAILS CLOSED on an
#: unknown key, so a document carrying `states` is unreadable by an OLDER aw either way; writing
#: schema_version 3 ensures an older aw reports "unsupported schema_version 3 ... Upgrade aw rather
#: than editing the file" instead of "unknown field(s) ['states']", and `save`'s
#: refuse-to-overwrite-a-newer-file guard protects the store from being clobbered.
SCHEMA_VERSION = 3

#: Versions this module can READ. A document declaring anything else fails closed.
#:
#: Versions 1, 2, and 3 are ALL read unchanged, so no existing store is invalidated and NOTHING is
#: silently migrated: a loaded v1 or v2 document keeps its loaded `schema_version` and exact digest
#: until a mutator that writes `states` (`set_state_profile`) or binds a role (`set_role` with a
#: non-``None`` profile) bumps it to version 3. Both `roles`
#: and `states` are accepted at every supported version (the DECISION 01-20jej-fom75-D2 reader rule), so
#: a hand-written store is not punished for carrying them while declaring an older version.
SUPPORTED_SCHEMA_VERSIONS: frozenset = frozenset((1, 2, 3))

#: The store's file name, inside :func:`agent_workflows.config.config_dir`.
STORE_NAME = "runner-profiles.json"

#: The `oc` row's shipped `validate` default, retained as a COMPATIBILITY NAME. FALSE, matching
#: `oc_runipd.py`'s `--validate` (`BooleanOptionalAction`, `default=False`).
#:
#: THE AUTHORITY FOR TIER 4 MOVED TO THE REGISTRY ROW: :func:`resolve` reads
#: ``RUNNER_REGISTRY[<resolved runner>].validate_default``, because the two shipped hosts want
#: OPPOSITE defaults and one global cannot express both. This name is kept because tests and this
#: module's docstring cite it, and it must stay a LITERAL rather than
#: ``RUNNER_REGISTRY["oc"].validate_default``: the registry is defined BELOW this line, so that
#: expression is a module-level forward reference and raises `NameError` at import. A test asserts
#: this literal still equals the `oc` row's value, which is what keeps the two from drifting.
SHIPPED_VALIDATE_DEFAULT = False

#: Top-level document keys. Anything else is refused (no silent widening).
#:
#: ``roles`` is TOP LEVEL rather than per-profile (DECISION 01-20jej-fom75-D1), because a role is a
#: property of the WORK and not of one launch identity: "which model writes prose" no more belongs
#: inside the ``gem`` profile than ``defaults.profiles`` does. Per-profile placement would also let
#: N profiles each declare a role map with no rule saying which wins, which is the "two switches for
#: one behavior" defect this module's precedence chains exist to prevent.
ALLOWED_DOCUMENT_KEYS: frozenset = frozenset(
    ("schema_version", "default_runner", "defaults", "profiles", "roles", "states")
)

#: The CLOSED workflow-state vocabulary for per-state default launch profiles (`cliverbs` Order 01,
#: `38xan-quv61`; spec `12com-duv52` R-08). Each entry maps a canonical workflow state to a profile NAME
#: (which may run on ANY registered runner, since the state profile decides the host when no
#: explicit `--host` / `AW_HOST` / `--as` overrides it).
STATE_NAMES: Tuple[str, ...] = (
    "graduate",
    "review",
    "execute",
    "validate",
)

#: CLI/API input aliases accepted by :func:`validate_state_name` and normalized to canonical
#: :data:`STATE_NAMES`. Stored documents MUST use canonical names only (:func:`parse_states` refuses
#: stored aliases so one state can never carry two bindings).
STATE_ALIASES: Mapping[str, str] = MappingProxyType({"plan": "graduate"})

#: Host executable names checked by :func:`resolve_for_state` during single-host `PATH` fallback
#: (spec `12com-duv52` R-07). Keys are canonical runner names.
#:
#: Kiro (`kiro-cli`) is DELIBERATELY excluded here (spec `72zaw-gop28` D-6): this module is pure
#: stdlib and does not probe binary versions, so auto-detecting `kiro-cli` on `PATH` would trigger
#: multi-host refusal or V2 dispatch on machines carrying an unqualified V2 `kiro-cli` alongside
#: `oc`, `agy`, or `codex`. Kiro is selected explicitly via `--host kiro`, `--as <kiro-profile>`,
#: `AW_HOST=kiro`, `states`, or `default_runner`.
HOST_BINARIES: Dict[str, str] = {
    "oc": "opencode",
    "agy": "agy",
    "codex": "codex",
}

#: The CLOSED role vocabulary: the kinds of work a model can be chosen FOR (`actmodel` Order 01,
#: `20jej-fom75`; DECISION 01-20jej-fom75-D3).
#:
#: THE FIRST FIVE ARE THE MAINTAINER'S OWN CATEGORIES, taken verbatim from the 2026-09-08 ruling
#: ("Writing prose? Sonnet 5. Writing code? Opus 5. Writing code fast? Gemini 3.8 Flash, with Opus 5
#: validation. Doing research online? GPT 5.6 Sol High. Checking content? Haiku.") rather than
#: reinterpreted, so the stored vocabulary is the one the decision was made in.
#:
#: ``verify`` IS THE SIXTH AND IS NOT ONE OF THE FIVE, deliberately. The shipped `verify_with` field
#: had to become an ENTRY in this map rather than remain a parallel field, and mapping it onto
#: ``check-content`` would have been wrong twice: `verify_with` is per-PROFILE ("verify THIS
#: profile's work with X") while ``check-content`` is a kind of work, and the existing
#: `--verify-with` chain would then silently be a second way to set ``check-content``.
#:
#: CLOSED, NOT OPEN, is the validation decision (F-13): an arbitrary action key cannot be checked, so
#: a preference for a misspelled action would be a SILENT NO-OP sitting in the store looking
#: effective. Adding a role is a one-line edit here plus the test that pins this set, which is the
#: point: it is a decision, not a typo.
ROLE_NAMES: Tuple[str, ...] = (
    "write-prose",
    "write-code",
    "write-code-fast",
    "research-online",
    "check-content",
    "verify",
)

#: The role name whose value participates in the `verify_with` precedence chain as its BOTTOM tier
#: (DECISION 01-20jej-fom75-D4). Named rather than spelled inline so :func:`resolve` and the vocabulary
#: cannot drift.
ROLE_VERIFY = "verify"

#: Keys inside the top-level ``defaults`` object. ``profiles`` holds the per-runner default
#: profile map; ``validate`` is the tri-state verification default; ``verify_with`` is the
#: fallback VERIFIER profile name. Keeping the per-runner map NESTED (rather than putting runner
#: names directly in ``defaults``) means a future runner can never collide with a settings key
#: such as ``validate``.
ALLOWED_DEFAULTS_KEYS: frozenset = frozenset(("profiles", "validate", "verify_with"))

#: Keys inside one profile object. ``verify_with`` is a PROFILE NAME (a reference), never an
#: inline model, which is why it is safe to store: see the module docstring.
#:
#: ``execution_profile`` is a CLOSED ENUM naming an already-validated sandbox concept
#: (:data:`EXECUTION_PROFILE_NAMES`), added by `hardreach` Order 01 (`36riy-guj55`). It is safe to store
#: for `verify_with`'s reason, restated because the neighbouring refusals make the boundary sharp:
#: it is a NAME drawn from a two-member vocabulary this module owns, never a path, a root, an argv
#: fragment, or a permission expression. ``permission``/``permissions`` are refused BY NAME right
#: below, and a sandbox REQUEST sits next to that boundary without crossing it: the request does not
#: describe WHICH paths are writable (the sandbox plan decides that, from the lane the driver
#: allocated), it only says WHETHER to ask for the jail at all. The authority on whether the request
#: can be honored stays the host's EXECUTED probe, which this field cannot influence.
ALLOWED_PROFILE_KEYS: frozenset = frozenset(
    (
        "runner",
        "model",
        "variant",
        "agent",
        "effort",
        "validate",
        "verify_with",
        "execution_profile",
    )
)

#: The CLOSED execution-profile vocabulary, mirroring what
#: :func:`agent_workflows.host_sandbox_profile.select_execution_profile` accepts (`hardreach` Order
#: 01, `36riy-guj55`).
#:
#: DUPLICATED AS A LITERAL RATHER THAN IMPORTED, deliberately. `host_sandbox_profile` executes real
#: sandbox probes (subprocesses) at import-adjacent call sites, and this module's own contract is
#: "no subprocess, no network, pure stdlib" (D138/D139), so importing it here to reach two strings
#: would couple the storable-surface validator to a module that runs processes. The two-member set is
#: pinned against the resolver by a test, which is what keeps the copy from drifting.
#:
#: ``default`` IS THE ONLY DEFAULT and stays so on every platform: the hardened enforcement is
#: Linux/Landlock-only, and an unsupported host REFUSES rather than degrading, so a hardened default
#: would make every macOS and Windows run fail outright.
EXECUTION_PROFILE_NAMES: Tuple[str, ...] = ("default", "hardened")

#: Keys refused BY NAME with an explicit reason. Unknown keys are refused anyway; this set
#: exists so the error explains WHY the field will never be added, rather than reading as an
#: oversight a later contributor might "fix". Each entry is a capability that would convert a
#: convenience alias into a command-injection, credential-disclosure, or behavior-override
#: surface.
FORBIDDEN_PROFILE_KEYS: frozenset = frozenset(
    (
        "api_key",
        "apikey",
        "args",
        "argv",
        "auth",
        "bearer",
        "cmd",
        "command",
        "credential",
        "credentials",
        "env",
        "environment",
        "exec",
        "executable",
        "headers",
        "key",
        "password",
        "permission",
        "permissions",
        "prompt",
        "secret",
        "shell",
        "system_prompt",
        "token",
    )
)

#: Structural words in the `run as <profile>` grammar. A profile may not be named one of
#: these, because `aw run as default` would be ambiguous at the grammar level rather than at
#: the lookup level. Command-LIKE names (`status`, `report`, `run`, `show`, `evidence`) remain
#: LEGAL on purpose: a name is only ever resolved AFTER the `as` keyword, so it cannot shadow a
#: real subcommand, and forbidding them would over-reserve the namespace for no safety gain.
RESERVED_PROFILE_NAMES: frozenset = frozenset(("as", "default"))

MAX_PROFILE_NAME_LEN = 32
MAX_MODEL_LEN = 200
MAX_FIELD_LEN = 64

#: Lowercase letters/digits/hyphens, beginning with a letter, bounded.
PROFILE_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,%d}$" % (MAX_PROFILE_NAME_LEN - 1))

#: An EXACT model identifier: two or more `/`-separated segments (so `uri/its_direct/pt3-...`
#: is as valid as `google/gemini-3.7-flash`), drawn from a deliberately narrow character class.
#: The narrowness IS the control: no whitespace, quote, backslash, `$`, backtick, `;`, `&`, or
#: `|` can enter a stored model, so a stored value cannot carry a shell fragment even if some
#: future caller were careless with it.
MODEL_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+:-]*(?:/[A-Za-z0-9][A-Za-z0-9._+:-]*)+$"
)

#: Model identifier grammar for hosts whose native model IDs have no `provider/` prefix (e.g.
#: Antigravity `agy`: `claude-opus-5-5-medium`, `gemini-4-neon-high`). Same narrow shell-safe
#: character class as :data:`MODEL_RE`, allowing 1+ `/`-separated segments.
FLAT_MODEL_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+:-]*(?:/[A-Za-z0-9][A-Za-z0-9._+:-]*)*$"
)

#: Variant / agent: one bounded token from the same narrow class, no separators.
FIELD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,%d}$" % (MAX_FIELD_LEN - 1))

#: Closed Antigravity (`agy`) reasoning-effort variant vocabulary (`37jip-mej96` R-11).
#: Enforced identically on stored profiles (`parse_profile`) and explicit flags (`resolve`).
AGY_VARIANTS: Tuple[str, ...] = ("low", "medium", "high", "xhigh", "max")


class RunnerSpec(NamedTuple):
    """One registered runner (host), the launch fields it supports, and its verification posture.

    THE REGISTRY SEAM. Version 1 of the schema registers TWO rows, OpenCode (`oc`) and
    Antigravity (`agy`), which deliberately differ in every field below because the two hosts
    genuinely differ. Adding a host is ONE ROW here plus that host's own adapter work; it is
    deliberately data rather than a `register_runner()` mutator, so nothing at runtime can widen
    the accepted runner set.

    ``validate_default`` is that host's SHIPPED verification posture, and it is the BOTTOM TIER
    of the `validate` precedence chain ONLY: it is consulted when no explicit flag, no profile
    `validate`, and no `defaults.validate` spoke, so a row can never override an operator's
    typed choice. The field is REQUIRED with no Python default on purpose: a defaulted field
    would let a future host row omit it and silently inherit OpenCode's posture, which is the
    exact class of bug the per-host row exists to remove. Registering a host is therefore a
    DECISION about how that host verifies, and `RunnerSpec(...)` without the field raises
    ``TypeError``.
    """

    name: str
    aliases: Tuple[str, ...]
    supports_variant: bool
    supports_agent: bool
    supports_effort: bool
    validate_default: bool


#: Canonical runner name -> spec. Registered rows are MEASURED from each driver rather than
#: assumed:
#:
#: * ``oc`` (OpenCode): accepts `--model`, `--variant` and `--agent` (`runners/oc.py` appends
#:   exactly those three), and verification defaults OFF (`--validate` defaults False).
#: * ``agy`` (Antigravity): accepts `--model` (flat native IDs via `FLAT_MODEL_RE`) and
#:   `--variant` (closed :data:`AGY_VARIANTS` vocabulary, per spec `37jip-mej96` R-11), does not
#:   support `agent` or `effort`, and verification defaults ON (`--no-verify` is `store_true`, so
#:   a bare run verifies).
#: * ``kiro`` (Kiro CLI V3): accepts `--model`, `--agent`, and `--effort` (distinct from OpenCode
#:   `variant`, per spec `72zaw-gop28` D-5 / `36gad-muc32` OQ-01), does not support `variant`,
#:   and verification defaults ON (fail-closed verification posture).
#: * ``codex`` (OpenAI Codex CLI): accepts `--model` (flat native slugs via `FLAT_MODEL_RE`) and
#:   `--effort` (mapped to `-c model_reasoning_effort=...`), does not support OpenCode `variant` or
#:   `agent`, and verification defaults ON (fail-closed verification posture).
#:
#: Opposite `validate_default` values are the reason this is a per-host field and not a module
#: global: one constant cannot describe all hosts.
RUNNER_REGISTRY: Dict[str, RunnerSpec] = {
    "oc": RunnerSpec(
        name="oc",
        aliases=("opencode",),
        supports_variant=True,
        supports_agent=True,
        supports_effort=False,
        validate_default=False,
    ),
    "agy": RunnerSpec(
        name="agy",
        aliases=("antigravity",),
        supports_variant=True,
        supports_agent=False,
        supports_effort=False,
        validate_default=True,
    ),
    "kiro": RunnerSpec(
        name="kiro",
        aliases=("kiro-cli",),
        supports_variant=False,
        supports_agent=True,
        supports_effort=True,
        validate_default=True,
    ),
    "codex": RunnerSpec(
        name="codex",
        aliases=("openai-codex",),
        supports_variant=False,
        supports_agent=False,
        supports_effort=True,
        validate_default=True,
    ),
}


# ==================================================================================================
# Errors (stable classes; every failure is typed, none is a bare ValueError)
# ==================================================================================================


class RunnerProfileError(Exception):
    """Base class for every runner-profile failure."""


class ProfileSchemaError(RunnerProfileError):
    """A document, profile, name, or field value is structurally invalid or unsupported."""


class ProfileStoreError(RunnerProfileError):
    """The store could not be read or written (I/O), or a write was refused fail-closed."""


class ProfileNotFoundError(RunnerProfileError):
    """A named profile does not exist."""


class ProfileExistsError(RunnerProfileError):
    """A profile of that name already exists and no replacement was authorized."""


class ProfileResolutionError(RunnerProfileError):
    """A launch could not be resolved (dangling default, unknown runner, wrong runner...)."""


# ==================================================================================================
# Typed records (immutable)
# ==================================================================================================


@dataclass(frozen=True)
class LaunchProfile:
    """One named launch profile: structured fields ONLY.

    ``validate`` is a TRI-STATE: ``None`` means "not specified at this level" and falls through
    to the next precedence level. It is NOT the same as ``False``.

    ``verify_with`` is a PROFILE NAME (a reference into the same document), or ``None`` meaning
    "not specified at this level", which ultimately means the verifier reuses the executor's own
    launch. It is never an inline model.

    ``execution_profile`` is one of :data:`EXECUTION_PROFILE_NAMES`, or ``None`` meaning "not
    specified", which resolves to the unprotected ``default`` exactly as it does today. It is a
    REQUEST, not a capability claim: the host's executed probe remains the authority on whether
    ``hardened`` can be honored, and refuses rather than degrading when it cannot.
    """

    runner: str
    model: str
    variant: Optional[str] = None
    agent: Optional[str] = None
    validate: Optional[bool] = None
    verify_with: Optional[str] = None
    execution_profile: Optional[str] = None
    effort: Optional[str] = None

    def to_document(self) -> Dict[str, Any]:
        """Return the JSON object for this profile, omitting absent optional fields."""

        out: Dict[str, Any] = {"runner": self.runner, "model": self.model}
        if self.variant is not None:
            out["variant"] = self.variant
        if self.agent is not None:
            out["agent"] = self.agent
        if self.effort is not None:
            out["effort"] = self.effort
        if self.validate is not None:
            out["validate"] = self.validate
        if self.verify_with is not None:
            out["verify_with"] = self.verify_with
        if self.execution_profile is not None:
            out["execution_profile"] = self.execution_profile
        return out


@dataclass(frozen=True)
class ProfileConfig:
    """The whole stored configuration, plus where it came from.

    ``present`` records whether a file actually existed. Absent (``present=False``) is NORMAL
    and yields an empty config; MALFORMED never reaches here, because :func:`load` raises.
    """

    schema_version: int = SCHEMA_VERSION
    default_runner: Optional[str] = None
    default_profiles: Mapping[str, str] = field(default_factory=dict)
    validate: Optional[bool] = None
    #: ``defaults.verify_with``: the fallback VERIFIER profile name, or ``None`` for unspecified.
    verify_with: Optional[str] = None
    #: The top-level ``roles`` map: role NAME (one of :data:`ROLE_NAMES`) -> profile NAME. EMPTY is
    #: the normal state and means "no role declares a preference", which is every document written
    #: before this field existed. A DEFAULTED field, so every existing construction site is unchanged.
    roles: Mapping[str, str] = field(default_factory=dict)
    #: The top-level ``states`` map: canonical state NAME (one of :data:`STATE_NAMES`) -> profile
    #: NAME. EMPTY is the normal state and means "no workflow state declares a default profile".
    #: Omitted from serialized documents when empty so existing stores keep their exact digest.
    states: Mapping[str, str] = field(default_factory=dict)
    profiles: Mapping[str, LaunchProfile] = field(default_factory=dict)
    source: Optional[Path] = None
    present: bool = False

    def __post_init__(self) -> None:
        # True immutability for the mappings, so a caller cannot mutate a loaded config in
        # place and have the change silently affect an already-resolved launch.
        object.__setattr__(
            self, "default_profiles", MappingProxyType(dict(self.default_profiles))
        )
        object.__setattr__(self, "profiles", MappingProxyType(dict(self.profiles)))
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))
        object.__setattr__(self, "states", MappingProxyType(dict(self.states)))

    # -- reads -------------------------------------------------------------------------------

    def get(self, name: str) -> LaunchProfile:
        """Return one profile by name, or raise :class:`ProfileNotFoundError`."""

        validate_profile_name(name)
        try:
            return self.profiles[name]
        except KeyError:
            known = ", ".join(sorted(self.profiles)) or "(none)"
            raise ProfileNotFoundError(
                f"no runner profile named {name!r} (known profiles: {known}). "
                f"Create it with 'aw oc profile add {name}'."
            ) from None

    def default_profile_for(self, runner: str) -> Optional[str]:
        """Return the per-runner default profile NAME, or None when none is configured."""

        return self.default_profiles.get(canonical_runner(runner))

    def profile_for_role(self, role: str) -> Optional[str]:
        """Return the profile NAME this role prefers, or ``None`` when the role is unset.

        Validates the ROLE NAME, so a caller asking for a role that is not in the vocabulary gets a
        typed refusal rather than a silent ``None`` that reads as "no preference configured". That
        distinction is the whole reason the vocabulary is closed (DECISION 01-20jej-fom75-D3): a misspelled
        role must be a visible error, not an inert lookup miss.

        Returns a NAME, not a launch, exactly as ``verify_with`` does: the caller resolves the name
        with its own :func:`resolve` call, which keeps resolution ONE HOP.
        """

        return self.roles.get(validate_role_name(role))

    def profile_for_state(self, state: str) -> Optional[str]:
        """Return the profile NAME bound to workflow ``state``, or ``None`` when unset.

        Accepts ``plan`` as an input alias for ``graduate`` via :func:`validate_state_name` and
        refuses any unknown state name with :class:`ProfileSchemaError`.
        """

        return self.states.get(validate_state_name(state))

    def to_document(self) -> Dict[str, Any]:
        """Return the canonical JSON document, omitting absent optional parts."""

        doc: Dict[str, Any] = {"schema_version": self.schema_version}
        if self.default_runner is not None:
            doc["default_runner"] = self.default_runner
        defaults: Dict[str, Any] = {}
        if self.default_profiles:
            defaults["profiles"] = dict(self.default_profiles)
        if self.validate is not None:
            defaults["validate"] = self.validate
        if self.verify_with is not None:
            defaults["verify_with"] = self.verify_with
        if defaults:
            doc["defaults"] = defaults
        # OMITTED WHEN EMPTY, not written as `{}`. An absent key is the documented "no role declares
        # a preference" state, so a document with no roles serializes to the bytes it did before this
        # field existed, which is what keeps `config_digest` stable for every existing store.
        if self.roles:
            doc["roles"] = {role: self.roles[role] for role in sorted(self.roles)}
        # Same omission rule for `states`: absent when empty preserves existing digests byte-for-byte.
        if self.states:
            doc["states"] = {state: self.states[state] for state in sorted(self.states)}
        doc["profiles"] = {
            name: self.profiles[name].to_document() for name in sorted(self.profiles)
        }
        return doc

    @property
    def digest(self) -> str:
        """sha256 over the canonical bytes of this configuration.

        Frozen into durable run state by `10kok-jaw79`, so a run can prove WHICH configuration it
        launched from even after the file is later edited.
        """

        return config_digest(self)


class ResolvedLaunch(NamedTuple):
    """One auditable resolved launch: every value plus WHERE it came from.

    ``model``/``variant``/``agent`` may be ``None``, which means "pass no argument and let the
    host use its own default". That is a DELIBERATE absence recorded as such in
    ``provenance``, never a guess.
    """

    runner: str
    model: Optional[str]
    variant: Optional[str]
    agent: Optional[str]
    validate: bool
    requested_profile: Optional[str]
    applied_profile: Optional[str]
    config_source: Optional[str]
    config_present: bool
    config_digest: str
    provenance: Mapping[str, str]
    #: The resolved VERIFIER profile NAME, or ``None`` meaning "the verifier reuses THIS launch"
    #: (`runprofile` Order 06, `82zeg-mic81`). ``None`` is today's behavior and is not an error. A
    #: DEFAULTED field so every existing construction site keeps working unchanged.
    verify_with: Optional[str] = None
    #: The requested EXECUTION PROFILE name, or ``None`` meaning "nothing asked", which the driver
    #: resolves to the unprotected ``default`` exactly as it does today (`hardreach` Order 01,
    #: `36riy-guj55`). ``None`` is not an error and is what every existing store resolves to. A DEFAULTED
    #: field, so every existing construction site keeps working unchanged.
    #:
    #: THIS IS A REQUEST, NOT A GUARANTEE. Whether it can be honored is decided by the HOST's
    #: executed sandbox probe at launch time, which raises rather than degrading when it cannot.
    execution_profile: Optional[str] = None
    #: The resolved reasoning effort token for hosts that support `--effort` (e.g., `kiro`),
    #: preserved verbatim through frozen profile replay (`72zaw-gop28` R-07, `36gad-muc32` OQ-01).
    #: Defaulted so existing construction sites keep working unchanged.
    effort: Optional[str] = None


#: Provenance vocabulary, one value per resolved field. Closed set so a report can render it.
PROVENANCE_EXPLICIT = "explicit"  # the caller passed it (CLI flag)
PROVENANCE_PROFILE = "profile"  # the explicitly named profile supplied it
PROVENANCE_DEFAULT_PROFILE = (
    "default-profile"  # the per-runner default profile supplied it
)
PROVENANCE_DEFAULTS = "defaults"  # the top-level `defaults` object supplied it
PROVENANCE_DEFAULT_RUNNER = "default-runner"  # `default_runner` supplied the runner
PROVENANCE_SHIPPED = "shipped-default"  # the module's shipped default
PROVENANCE_HOST_DEFAULT = "host-default"  # nothing supplied it; pass no argument
#: `verify_with` only: no level named a verifier profile, so the verifier reuses the EXECUTOR's
#: launch. A DISTINCT value from `host-default`, because the two absences mean different things:
#: `host-default` means "pass no argument and let the host choose", while this means "pass the
#: executor's own resolved argument". Rendering them the same would tell an operator the verifier
#: ran on the host default when it actually ran on the executor's model.
PROVENANCE_SAME_AS_EXECUTOR = "same-as-executor"
#: The top-level `roles` map supplied it (`actmodel` Order 01, `20jej-fom75`; DECISION 01-20jej-fom75-D4). A
#: DISTINCT value from `defaults`, because the two are different tiers of the same chain and an
#: operator debugging "why did the verifier run on that model" needs to know WHICH one spoke.
PROVENANCE_ROLE_MAP = "role-map"
#: The `AW_HOST` environment variable supplied the runner (`cliverbs` Order 01, `38xan-quv61`).
PROVENANCE_ENV_HOST = "env-host"
#: The top-level `states` map supplied the runner and/or profile fields (`cliverbs` Order 01, `38xan-quv61`).
PROVENANCE_STATE_PROFILE = "state-profile"
#: Single-host `PATH` auto-detection supplied the runner (`cliverbs` Order 01, `38xan-quv61`).
PROVENANCE_PATH_DETECTED = "path-detected"

PROVENANCE_VALUES: frozenset = frozenset(
    (
        PROVENANCE_EXPLICIT,
        PROVENANCE_PROFILE,
        PROVENANCE_DEFAULT_PROFILE,
        PROVENANCE_DEFAULTS,
        PROVENANCE_DEFAULT_RUNNER,
        PROVENANCE_SHIPPED,
        PROVENANCE_HOST_DEFAULT,
        PROVENANCE_SAME_AS_EXECUTOR,
        PROVENANCE_ROLE_MAP,
        PROVENANCE_ENV_HOST,
        PROVENANCE_STATE_PROFILE,
        PROVENANCE_PATH_DETECTED,
    )
)


# ==================================================================================================
# Validation (E-01)
# ==================================================================================================


def canonical_runner(name: Any) -> str:
    """Canonicalize a runner name, or raise :class:`ProfileSchemaError`.

    Maps each row's aliases to its canonical name (``opencode`` -> ``oc``, ``antigravity`` ->
    ``agy``) and otherwise accepts only a REGISTERED runner. An unregistered runner is refused
    rather than stored optimistically, because a profile naming a host nobody can launch is a
    failure the user should see at write time, not at 3am.

    THAT RATIONALE IS NOW ONLY PARTLY TRUE, and saying so here is more honest than leaving the
    stale absolute. This function is the write-time gate for :func:`parse_profile`,
    :func:`_validate_referential_integrity` and :func:`set_default_runner`, so registering the
    ``agy`` row made ``runner: agy`` and ``default_runner: agy`` STORABLE while
    ``run_dispatch.RUNNER_ADAPTERS`` still has no adapter for that host: a store can hold a
    configuration nothing in this build can run. That is an ACCEPTED consequence of putting the
    host's verification posture in the schema (`hostdefault-01`), bounded because every dispatch
    route refuses it with a clear exit-2 message naming the runners this build can reach, rather
    than misrouting to the wrong driver, and because the profile wizard still writes ``oc`` only.
    """

    if not isinstance(name, str) or not name.strip():
        raise ProfileSchemaError("runner must be a non-empty string")
    lowered = name.strip().lower()
    if lowered in RUNNER_REGISTRY:
        return lowered
    for canonical, spec in RUNNER_REGISTRY.items():
        if lowered in spec.aliases:
            return canonical
    known = ", ".join(sorted(RUNNER_REGISTRY))
    raise ProfileSchemaError(
        f"unknown runner {name!r}; version {SCHEMA_VERSION} registers: {known}"
    )


def validate_profile_name(name: Any) -> str:
    """Validate a profile name against the grammar, or raise :class:`ProfileSchemaError`."""

    if not isinstance(name, str):
        raise ProfileSchemaError(
            f"profile name must be a string, got {type(name).__name__}"
        )
    if name in RESERVED_PROFILE_NAMES:
        reserved = ", ".join(sorted(RESERVED_PROFILE_NAMES))
        raise ProfileSchemaError(
            f"profile name {name!r} is reserved by the 'run as <profile>' grammar "
            f"(reserved: {reserved})"
        )
    if not PROFILE_NAME_RE.match(name):
        raise ProfileSchemaError(
            f"invalid profile name {name!r}: use lowercase letters, digits and hyphens, "
            f"beginning with a letter, at most {MAX_PROFILE_NAME_LEN} characters"
        )
    return name


def validate_role_name(name: Any) -> str:
    """Validate a ROLE name against the CLOSED vocabulary, or raise :class:`ProfileSchemaError`.

    The refusal LISTS the vocabulary, because the failure this prevents is a silent no-op: an
    unvalidated role key (`"write_code"`, `"writecode"`, `"reviewer"`) would sit in the store looking
    effective and route nothing at all, and the operator would only discover it by noticing the wrong
    model in the bill. That is the same class of invisible failure the dangling-reference check
    exists to stop, so it gets the same load-time treatment.
    """

    if not isinstance(name, str):
        raise ProfileSchemaError(
            f"role name must be a string, got {type(name).__name__}"
        )
    if name not in ROLE_NAMES:
        known = ", ".join(ROLE_NAMES)
        raise ProfileSchemaError(
            f"unknown role {name!r}; the vocabulary is CLOSED and registers: {known}. A role is a "
            "KIND OF WORK, not an arbitrary step name: an open key could not be validated, so a "
            "misspelled role would silently route nothing."
        )
    return name


def validate_state_name(name: Any) -> str:
    """Validate and canonicalize a workflow state name, or raise :class:`ProfileSchemaError`.

    Accepts canonical :data:`STATE_NAMES` (``graduate``, ``review``, ``execute``, ``validate``)
    plus the input alias ``plan`` (normalized to ``graduate``). Refuses any other value with a
    message listing the closed vocabulary.
    """

    if not isinstance(name, str):
        raise ProfileSchemaError(
            f"state name must be a string, got {type(name).__name__}"
        )
    if name in STATE_ALIASES:
        return STATE_ALIASES[name]
    if name in STATE_NAMES:
        return name
    known = ", ".join(STATE_NAMES)
    raise ProfileSchemaError(
        f"unknown state {name!r}; valid states are: {known} ('plan' is accepted as an alias for "
        "'graduate')."
    )


def validate_model(value: Any, *, runner: Optional[str] = None) -> str:
    """Validate an EXACT model identifier, or raise :class:`ProfileSchemaError`.

    OpenCode (`oc`, and the default when `runner` is omitted) requires a `provider/model`
    identifier with at least two `/`-separated segments. Antigravity (`agy`), Kiro (`kiro`),
    and Codex (`codex`) use flat model identifiers without a provider prefix (e.g.
    `claude-opus-5-5-medium`, `gpt-5.3-codex`, `o3`), validated with the same narrow
    shell-safe character class (`FLAT_MODEL_RE`).
    """

    if not isinstance(value, str) or not value:
        raise ProfileSchemaError("model is required and must be a non-empty string")
    if len(value) > MAX_MODEL_LEN:
        raise ProfileSchemaError(f"model is longer than {MAX_MODEL_LEN} characters")
    allow_flat = False
    if runner is not None:
        allow_flat = canonical_runner(runner) in ("agy", "kiro", "codex")
    if allow_flat:
        if not FLAT_MODEL_RE.match(value):
            raise ProfileSchemaError(
                f"invalid model {value!r}: expected a model identifier "
                "using letters, digits and . _ + : - (optionally separated by '/')"
            )
    elif not MODEL_RE.match(value):
        raise ProfileSchemaError(
            f"invalid model {value!r}: expected an exact 'provider/model' identifier "
            "using letters, digits and . _ + : - separated by '/'"
        )
    return value


def _validate_field(kind: str, value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ProfileSchemaError(f"{kind} must be a non-empty string when present")
    if not FIELD_RE.match(value):
        raise ProfileSchemaError(
            f"invalid {kind} {value!r}: expected one token of letters, digits and . _ - "
            f"at most {MAX_FIELD_LEN} characters"
        )
    return value


def _validate_variant(value: Any, *, runner: str) -> str:
    """Validate a model variant token, enforcing :data:`AGY_VARIANTS` for ``agy``."""

    token = _validate_field("variant", value)
    canonical = canonical_runner(runner)
    if canonical == "agy" and token not in AGY_VARIANTS:
        allowed = ", ".join(AGY_VARIANTS)
        raise ProfileSchemaError(
            f"invalid variant {token!r} for runner 'agy'; expected one of: {allowed}"
        )
    return token


def validate_execution_profile_name(value: Any) -> str:
    """Validate an execution-profile REQUEST against the closed vocabulary, or raise.

    `hardreach` Order 01 (`36riy-guj55`). The value space is CLOSED
    (:data:`EXECUTION_PROFILE_NAMES`), which is what keeps this field on the safe side of the
    ``permission``/``permissions`` boundary: a path, a root, an argv fragment and a permission
    expression are all refused here by simply not being one of two names, rather than by a
    denylist that a new shape could slip past.

    A non-string is refused with the same reason, so a mapping or a list cannot smuggle structure
    into a field the driver reads as a name.
    """

    if not isinstance(value, str):
        raise ProfileSchemaError(
            f"'execution_profile' must be one of {list(EXECUTION_PROFILE_NAMES)} (a NAME from a "
            f"closed vocabulary), got {type(value).__name__}. It is deliberately not a path, a "
            "root, an argv fragment, or a permission expression: this field REQUESTS an "
            "already-validated sandbox profile, it does not describe one."
        )
    if value not in EXECUTION_PROFILE_NAMES:
        raise ProfileSchemaError(
            f"unknown execution profile {value!r}; expected one of "
            f"{list(EXECUTION_PROFILE_NAMES)}. 'hardened' is enforced by the OPERATING SYSTEM and "
            "is Linux/Landlock only, so a host whose executed probe cannot enforce it REFUSES the "
            "run rather than silently running unsandboxed."
        )
    return value


def _validate_tristate(kind: str, value: Any) -> Optional[bool]:
    """Validate a tri-state boolean. ``None``/absent stays ``None`` (it is NOT ``False``)."""

    if value is None:
        return None
    if not isinstance(value, bool):
        raise ProfileSchemaError(
            f"{kind} must be true or false when present (tri-state: omit the key to leave it "
            f"unspecified), got {type(value).__name__}"
        )
    return value


def _reject_unknown_keys(
    where: str, mapping: Mapping[str, Any], allowed: frozenset
) -> None:
    unknown = sorted(k for k in mapping if k not in allowed)
    if not unknown:
        return
    forbidden = [
        k for k in unknown if str(k).lower().replace("-", "_") in FORBIDDEN_PROFILE_KEYS
    ]
    if forbidden:
        raise ProfileSchemaError(
            f"{where}: field(s) {forbidden} are refused BY DESIGN. A profile stores structured "
            "launch fields only; arbitrary arguments, shell text, environment, executables, "
            "prompts, permissions and credentials are never stored or resolved, because that "
            "would make an alias a command-injection and secret-disclosure surface."
        )
    raise ProfileSchemaError(
        f"{where}: unknown field(s) {unknown}; allowed: {sorted(allowed)}"
    )


def parse_profile(name: str, raw: Any) -> LaunchProfile:
    """Validate one raw profile object into a :class:`LaunchProfile` (fail closed)."""

    validate_profile_name(name)
    if not isinstance(raw, Mapping):
        raise ProfileSchemaError(f"profile {name!r} must be an object")
    _reject_unknown_keys(f"profile {name!r}", raw, ALLOWED_PROFILE_KEYS)
    if "runner" not in raw:
        raise ProfileSchemaError(
            f"profile {name!r} is missing the required 'runner' field"
        )
    if "model" not in raw:
        raise ProfileSchemaError(
            f"profile {name!r} is missing the required 'model' field"
        )
    runner = canonical_runner(raw["runner"])
    spec = RUNNER_REGISTRY[runner]
    model = validate_model(raw["model"], runner=runner)
    variant = raw.get("variant")
    if variant is not None:
        variant = _validate_variant(variant, runner=runner)
        if not spec.supports_variant:
            raise ProfileSchemaError(
                f"profile {name!r}: runner {runner!r} does not support a model variant"
            )
    agent = raw.get("agent")
    if agent is not None:
        agent = _validate_field("agent", agent)
        if not spec.supports_agent:
            raise ProfileSchemaError(
                f"profile {name!r}: runner {runner!r} does not support an agent"
            )
    effort = raw.get("effort")
    if effort is not None:
        effort = _validate_field("effort", effort)
        if not spec.supports_effort:
            raise ProfileSchemaError(
                f"profile {name!r}: runner {runner!r} does not support a reasoning effort"
            )
    validate = _validate_tristate(f"profile {name!r} 'validate'", raw.get("validate"))
    verify_with = raw.get("verify_with")
    if verify_with is not None:
        # A profile NAME, validated by the SAME grammar every other profile name uses, so a
        # reference cannot carry a shape a real profile could never have. Whether it RESOLVES is
        # a document-level question and is answered by `_validate_referential_integrity`, which
        # already owns exactly that question for `defaults.profiles`.
        if not isinstance(verify_with, str):
            raise ProfileSchemaError(
                f"profile {name!r} 'verify_with' must be a profile NAME string (a reference to "
                f"another profile), got {type(verify_with).__name__}. It is deliberately not an "
                "inline model: a reference reuses a whole validated profile."
            )
        verify_with = validate_profile_name(verify_with)
    execution_profile = raw.get("execution_profile")
    if execution_profile is not None:
        # A NAME from the closed vocabulary, validated the same way every other reference in this
        # module is. OPENCODE ONLY by construction: `agy_runipd` reads no profile launch identity at
        # all, so a stored request is INERT there rather than refused. That asymmetry is documented
        # in `docs/runner-profiles.md` rather than papered over, because a user who believes a
        # boundary exists when it does not is the precise harm the refuse-rather-than-degrade rule
        # protects against. It is NOT refused at write time, because a profile is a launch identity a
        # user may legitimately share across hosts, and refusing the key for the whole store would
        # make the opencode request unwritable for anyone who also runs agy.
        execution_profile = validate_execution_profile_name(execution_profile)
    return LaunchProfile(
        runner=runner,
        model=model,
        variant=variant,
        agent=agent,
        validate=validate,
        verify_with=verify_with,
        execution_profile=execution_profile,
        effort=effort,
    )


def parse_roles(raw: Any) -> Dict[str, str]:
    """Validate the top-level ``roles`` map into role NAME -> profile NAME (fail closed).

    Both sides are validated: the KEY against the closed vocabulary
    (:func:`validate_role_name`) and the VALUE against the profile-name grammar every other
    reference in this module uses. Whether the value RESOLVES is a document-level question,
    answered by :func:`_validate_referential_integrity`, which already owns exactly that question
    for ``defaults.profiles`` and ``verify_with``.

    AN OBJECT VALUE IS REFUSED BY NAME, and the message says the pair is an OPEN QUESTION rather
    than an oversight (`20jej-fom75` OQ-05, DECISION 01-20jej-fom75-D5). The maintainer's own fifth example
    ("Writing code fast? Gemini 3.8 Flash, with Opus 5 validation") wants a role to name a PRODUCING
    model plus a VALIDATING one, and that was deliberately recorded as the NEXT step: it crosses
    `validate` (WHETHER a verifier turn runs) and `verify_with` (WHICH profile runs it), which this
    module says must not be conflated, and it would have to say whether it inherits the one-hop rule.
    Refusing it here is what keeps the pair from becoming quietly expressible without a decision.
    """

    if not isinstance(raw, Mapping):
        raise ProfileSchemaError("'roles' must be an object")
    roles: Dict[str, str] = {}
    for role, target in raw.items():
        validate_role_name(role)
        if isinstance(target, Mapping):
            raise ProfileSchemaError(
                f"roles[{role!r}] must be a single profile NAME string, not an object. A role "
                'naming a PRODUCING model plus a VALIDATING one ("write code fast, validated by a '
                'stronger model") is an OPEN DESIGN QUESTION (`20jej-fom75` OQ-05), not an oversight: it '
                "crosses 'validate' (whether a verifier turn runs) and 'verify_with' (which profile "
                "runs it), and it must say whether it inherits the ONE-HOP rule. It is deliberately "
                "not expressible until that is decided."
            )
        if not isinstance(target, str):
            raise ProfileSchemaError(
                f"roles[{role!r}] must be a profile NAME string (a reference to a profile), got "
                f"{type(target).__name__}. It is deliberately not an inline model: a reference "
                "reuses a whole validated profile, including its variant and agent."
            )
        roles[role] = validate_profile_name(target)
    return roles


def _validate_role_reference(
    role: str, target: str, profiles: Mapping[str, Any]
) -> None:
    """A ``roles`` entry must name an EXISTING profile (`20jej-fom75` E-05).

    Same class, same load-time timing, and the same reason as :func:`_validate_verify_reference`: a
    reference resolving to nothing would fall through as though the role had never been set, so the
    operator would believe a chosen model was doing the work when the run's default was. Refusing at
    load makes a typo visible at write time rather than in the bill.
    """

    if target not in profiles:
        known = ", ".join(sorted(profiles)) or "(none)"
        raise ProfileSchemaError(
            f"roles[{role!r}] points at {target!r}, which does not exist (known profiles: "
            f"{known}). Remove the role or create the profile; a dangling role reference would "
            "fall through as if the role were never set, so the work would silently run on a "
            "model nobody chose for it."
        )


def parse_states(raw: Any) -> Dict[str, str]:
    """Validate the top-level ``states`` map into canonical state NAME -> profile NAME.

    Stored documents MUST use canonical state names only: a stored ``plan`` key is refused with a
    message saying to write ``graduate`` instead, so one workflow state can never carry two
    conflicting bindings. Referential integrity against ``profiles`` is verified by
    :func:`_validate_referential_integrity`.
    """

    if not isinstance(raw, Mapping):
        raise ProfileSchemaError("'states' must be an object")
    states: Dict[str, str] = {}
    for state, target in raw.items():
        if not isinstance(state, str):
            raise ProfileSchemaError(
                f"state name must be a string, got {type(state).__name__}"
            )
        if state in STATE_ALIASES:
            canonical = STATE_ALIASES[state]
            raise ProfileSchemaError(
                f"states[{state!r}] is not allowed in runner-profiles.json; write {canonical!r} "
                "instead so one state cannot carry two bindings."
            )
        validate_state_name(state)
        if not isinstance(target, str):
            raise ProfileSchemaError(
                f"states[{state!r}] must be a profile NAME string (a reference to a profile), "
                f"got {type(target).__name__}. It is deliberately not an inline model: a "
                "reference reuses a whole validated profile."
            )
        states[state] = validate_profile_name(target)
    return states


def _validate_state_reference(
    state: str, target: str, profiles: Mapping[str, Any]
) -> None:
    """A ``states`` entry must name an EXISTING profile (`38xan-quv61` E-01).

    A state profile may run on ANY registered runner, because the state binding decides the host.
    """

    if target not in profiles:
        known = ", ".join(sorted(profiles)) or "(none)"
        raise ProfileSchemaError(
            f"states[{state!r}] points at {target!r}, which does not exist (known profiles: "
            f"{known}). Remove the state binding or create the profile; a dangling state binding "
            "would fall through as if no per-state default were configured."
        )


def _validate_verify_reference(
    where: str, target: str, profiles: Mapping[str, Any]
) -> None:
    """A ``verify_with`` reference must name an EXISTING profile (`82zeg-mic81` E-01).

    Refused with the same error class a dangling ``default_runner``/``defaults.profiles`` gets,
    and for the same reason: a reference that resolves to nothing would silently fall back to the
    executor's model, so the operator would believe an independent model verified the work when
    the same model did. That is worse than a dangling default, because the failure is invisible in
    the result rather than visible in the bill.

    The runner is NOT constrained here. A profile binds a runner, but only ONE host reads profiles
    at all today, so a cross-runner reference is refused where it is USED (`oc_runipd` resolves
    with `runner="oc"`), not where it is stored; refusing it here would also make a legitimate
    future cross-host reference a schema change rather than an adapter change.
    """

    if target not in profiles:
        known = ", ".join(sorted(profiles)) or "(none)"
        raise ProfileSchemaError(
            f"{where} points at {target!r}, which does not exist (known profiles: {known}). "
            "Remove the reference or create the profile; a dangling verifier reference would "
            "silently verify with the EXECUTOR's own model, so an operator would believe an "
            "independent model checked the work when the same model did."
        )


def _validate_referential_integrity(
    default_runner: Optional[str],
    default_profiles: Mapping[str, str],
    profiles: Mapping[str, LaunchProfile],
    verify_with: Optional[str] = None,
    roles: Optional[Mapping[str, str]] = None,
    states: Optional[Mapping[str, str]] = None,
) -> None:
    """A default reference must resolve to an existing profile OF THAT RUNNER.

    A dangling default is the failure mode that costs real money: the referenced profile is
    gone, so an unqualified run silently falls back to the host default model instead of the
    one the user chose.

    Every ``verify_with`` reference (each profile's own, plus ``defaults.verify_with``) must
    resolve too; see :func:`_validate_verify_reference`. Every ``roles`` and ``states`` entry must
    resolve, on the same rule and for the same reason; see :func:`_validate_role_reference` and
    :func:`_validate_state_reference`.
    """

    for runner, profile_name in sorted(default_profiles.items()):
        if profile_name not in profiles:
            raise ProfileSchemaError(
                f"defaults.profiles[{runner!r}] points at {profile_name!r}, which does not "
                "exist. Remove the default or create the profile; a dangling default would "
                "silently launch the host default model."
            )
        actual = profiles[profile_name].runner
        if actual != runner:
            raise ProfileSchemaError(
                f"defaults.profiles[{runner!r}] points at profile {profile_name!r}, whose "
                f"runner is {actual!r}"
            )
    if default_runner is not None and default_runner not in RUNNER_REGISTRY:
        raise ProfileSchemaError(
            f"default_runner {default_runner!r} is not a registered runner"
        )
    for profile_name in sorted(profiles):
        target = getattr(profiles[profile_name], "verify_with", None)
        if target is not None:
            _validate_verify_reference(
                f"profile {profile_name!r} 'verify_with'", target, profiles
            )
    if verify_with is not None:
        _validate_verify_reference("defaults.verify_with", verify_with, profiles)
    for role in sorted(roles or {}):
        _validate_role_reference(role, (roles or {})[role], profiles)
    for state in sorted(states or {}):
        _validate_state_reference(state, (states or {})[state], profiles)


def from_document(
    raw: Any, source: Optional[Path] = None, present: bool = True
) -> ProfileConfig:
    """Validate a whole raw document into a :class:`ProfileConfig` (fail closed).

    Raises :class:`ProfileSchemaError` on ANY violation, including an unsupported
    ``schema_version``. Never returns a partially-accepted configuration: half a config is
    indistinguishable from a working one at the call site, and the missing half is exactly the
    part that decides which model gets billed.
    """

    if not isinstance(raw, Mapping):
        raise ProfileSchemaError("runner-profiles document must be a JSON object")
    _reject_unknown_keys("document", raw, ALLOWED_DOCUMENT_KEYS)

    version = raw.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise ProfileSchemaError("schema_version is required and must be an integer")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ProfileSchemaError(
            f"unsupported schema_version {version}; this aw understands "
            f"{sorted(SUPPORTED_SCHEMA_VERSIONS)}. Upgrade aw rather than editing the file: "
            "treating an unknown shape as empty would silently launch the wrong model."
        )

    raw_profiles = raw.get("profiles", {})
    if not isinstance(raw_profiles, Mapping):
        raise ProfileSchemaError("'profiles' must be an object")
    profiles = {
        name: parse_profile(name, value) for name, value in raw_profiles.items()
    }

    default_runner = raw.get("default_runner")
    if default_runner is not None:
        default_runner = canonical_runner(default_runner)

    raw_defaults = raw.get("defaults", {})
    if not isinstance(raw_defaults, Mapping):
        raise ProfileSchemaError("'defaults' must be an object")
    _reject_unknown_keys("defaults", raw_defaults, ALLOWED_DEFAULTS_KEYS)

    raw_default_profiles = raw_defaults.get("profiles", {})
    if not isinstance(raw_default_profiles, Mapping):
        raise ProfileSchemaError("'defaults.profiles' must be an object")
    default_profiles: Dict[str, str] = {}
    for runner, profile_name in raw_default_profiles.items():
        canonical = canonical_runner(runner)
        if not isinstance(profile_name, str):
            raise ProfileSchemaError(
                f"defaults.profiles[{runner!r}] must be a profile name string"
            )
        validate_profile_name(profile_name)
        default_profiles[canonical] = profile_name

    validate = _validate_tristate("defaults.validate", raw_defaults.get("validate"))
    raw_verify_with = raw_defaults.get("verify_with")
    if raw_verify_with is not None:
        if not isinstance(raw_verify_with, str):
            raise ProfileSchemaError(
                "defaults.verify_with must be a profile NAME string (a reference to a profile), "
                f"got {type(raw_verify_with).__name__}"
            )
        raw_verify_with = validate_profile_name(raw_verify_with)
    # `roles` and `states` are read at ANY supported version, deliberately (DECISION 01-20jej-fom75-D2),
    # matching the precedent that a v1 document may carry `verify_with`: the reader is version-agnostic
    # about the FIELD, so a hand-written store is not punished for using it while declaring an older version.
    roles = parse_roles(raw.get("roles", {}))
    states = parse_states(raw.get("states", {}))
    _validate_referential_integrity(
        default_runner,
        default_profiles,
        profiles,
        verify_with=raw_verify_with,
        roles=roles,
        states=states,
    )

    return ProfileConfig(
        schema_version=version,
        default_runner=default_runner,
        default_profiles=default_profiles,
        validate=validate,
        verify_with=raw_verify_with,
        roles=roles,
        states=states,
        profiles=profiles,
        source=source,
        present=present,
    )


def empty_config(source: Optional[Path] = None, present: bool = False) -> ProfileConfig:
    """Return a valid, empty configuration at the current schema version."""

    return ProfileConfig(source=source, present=present)


# ==================================================================================================
# Store (E-02): user-local, XDG-aware, atomic
# ==================================================================================================


def store_dir() -> Path:
    """Return the user-local configuration directory (reuses the ONE XDG convention)."""

    return _config.config_dir()


def store_path() -> Path:
    """Return the full path to ``runner-profiles.json``.

    Deliberately BESIDE ``config.json``, never inside it, and never inside the repository:
    ``config.py`` has a fixed allowlist plus a pending restructuring, and a stored model
    identifier can be institution-specific and must not enter a public tree.
    """

    return store_dir() / STORE_NAME


def dumps(cfg: ProfileConfig) -> str:
    """Return the deterministic bytes (as text) this configuration serializes to."""

    return json.dumps(cfg.to_document(), indent=2, sort_keys=True) + "\n"


def config_digest(cfg: ProfileConfig) -> str:
    """Return the sha256 hex digest of a configuration's canonical bytes."""

    return hashlib.sha256(dumps(cfg).encode("utf-8")).hexdigest()


def load(path: Optional[Path] = None) -> ProfileConfig:
    """Load the configuration.

    ABSENT -> a valid EMPTY config (``present=False``). MALFORMED, unreadable, or
    version-unsupported -> :class:`ProfileSchemaError` / :class:`ProfileStoreError`. It never
    degrades a broken file to "empty": that would silently launch the host default model.
    """

    target = Path(path) if path is not None else store_path()
    if not target.exists():
        return empty_config(source=target, present=False)
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProfileStoreError(f"cannot read {target}: {exc}") from exc
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise ProfileSchemaError(
            f"{target} is not valid JSON: {exc}. Fix or remove the file; it is NOT treated as "
            "empty, because that would silently launch a different model than you configured."
        ) from exc
    return from_document(raw, source=target, present=True)


def _on_disk_version(target: Path) -> Optional[int]:
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(raw, Mapping):
        version = raw.get("schema_version")
        if isinstance(version, int) and not isinstance(version, bool):
            return version
    return None


def save(cfg: ProfileConfig, path: Optional[Path] = None) -> Path:
    """Validate the WHOLE document, then write it atomically. Returns the path written.

    Order matters and is the point: validate first, so an invalid configuration can never
    replace a valid one; then temp file in the SAME directory + ``os.replace``, so an
    interrupted write leaves the previous bytes byte-identical rather than truncated. Refuses
    fail-closed to overwrite a file written by a NEWER aw. Never reads, logs, copies, or
    persists a provider credential: there is no field for one (:data:`FORBIDDEN_PROFILE_KEYS`).
    """

    target = Path(path) if path is not None else store_path()
    # Round-trip through the validator so a hand-built record cannot bypass validation.
    validated = from_document(cfg.to_document(), source=target, present=True)

    if target.is_file():
        existing = _on_disk_version(target)
        if existing is not None and existing not in SUPPORTED_SCHEMA_VERSIONS:
            raise ProfileStoreError(
                f"refusing to overwrite {target}: it declares schema_version {existing}, which "
                f"this aw does not understand (supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)}). "
                "Nothing was changed."
            )

    payload = dumps(validated)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ProfileStoreError(f"cannot create {target.parent}: {exc}") from exc

    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=str(target.parent), prefix=".runner-profiles.", suffix=".tmp"
        )
    except OSError as exc:
        raise ProfileStoreError(
            f"cannot create a temp file beside {target}: {exc}"
        ) from exc
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, str(target))
    except BaseException as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise ProfileStoreError(f"cannot write {target}: {exc}") from exc
        raise
    return target


# ==================================================================================================
# Pure mutations (E-03)
# ==================================================================================================


def _replace(cfg: ProfileConfig, **changes: Any) -> ProfileConfig:
    base: Dict[str, Any] = {
        "schema_version": cfg.schema_version,
        "default_runner": cfg.default_runner,
        "default_profiles": dict(cfg.default_profiles),
        "validate": cfg.validate,
        "verify_with": cfg.verify_with,
        "roles": dict(cfg.roles),
        "states": dict(cfg.states),
        "profiles": dict(cfg.profiles),
        "source": cfg.source,
        "present": cfg.present,
    }
    base.update(changes)
    result = ProfileConfig(**base)
    _validate_referential_integrity(
        result.default_runner,
        result.default_profiles,
        result.profiles,
        verify_with=result.verify_with,
        roles=result.roles,
        states=result.states,
    )
    return result


def add_profile(
    cfg: ProfileConfig, name: str, profile: LaunchProfile, replace: bool = False
) -> ProfileConfig:
    """Return a new config with ``name`` added (or replaced when ``replace``).

    Refuses a silent overwrite: clobbering `gem` because the user forgot it existed is how a
    run ends up on an unintended (and possibly far more expensive) model.
    """

    validate_profile_name(name)
    validated = parse_profile(name, profile.to_document())
    if name in cfg.profiles and not replace:
        raise ProfileExistsError(
            f"profile {name!r} already exists; pass replace=True (CLI: --replace) to overwrite it"
        )
    profiles = dict(cfg.profiles)
    profiles[name] = validated
    return _replace(cfg, profiles=profiles)


def remove_profile(
    cfg: ProfileConfig,
    name: str,
    clear_default: bool = False,
    replacement: Optional[str] = None,
) -> ProfileConfig:
    """Return a new config without ``name``.

    When the profile is REFERENCED as a per-runner default, the caller must make the decision
    EXPLICIT (``clear_default=True`` or ``replacement=<other profile>``). Silently dropping the
    reference would leave the user's unqualified runs quietly using the host default model.
    """

    validate_profile_name(name)
    if name not in cfg.profiles:
        raise ProfileNotFoundError(f"no runner profile named {name!r}")
    if clear_default and replacement is not None:
        raise ProfileResolutionError(
            "choose one: clear_default=True OR replacement=<profile>, not both"
        )

    referencing = sorted(r for r, p in cfg.default_profiles.items() if p == name)
    referencing_states = sorted(s for s, p in cfg.states.items() if p == name)
    default_profiles = dict(cfg.default_profiles)
    states = dict(cfg.states)
    if referencing or referencing_states:
        if replacement is not None:
            if replacement not in cfg.profiles or replacement == name:
                raise ProfileNotFoundError(
                    f"replacement profile {replacement!r} does not exist"
                )
            for runner in referencing:
                if cfg.profiles[replacement].runner != runner:
                    raise ProfileResolutionError(
                        f"replacement profile {replacement!r} runs on "
                        f"{cfg.profiles[replacement].runner!r}, not {runner!r}"
                    )
                default_profiles[runner] = replacement
            for state in referencing_states:
                states[state] = replacement
        elif clear_default:
            for runner in referencing:
                default_profiles.pop(runner, None)
            for state in referencing_states:
                states.pop(state, None)
        else:
            if referencing and referencing_states:
                raise ProfileResolutionError(
                    f"profile {name!r} is the default for {referencing} and is bound to "
                    f"state(s) {referencing_states}. Decide explicitly: clear them "
                    "(clear_default=True) or name a replacement (replacement=<profile>). "
                    "Removing it silently would fall back to the host default model."
                )
            if referencing:
                raise ProfileResolutionError(
                    f"profile {name!r} is the default for {referencing}. Decide explicitly: clear "
                    "the default (clear_default=True) or name a replacement (replacement=<profile>). "
                    "Removing it silently would fall back to the host default model."
                )
            raise ProfileResolutionError(
                f"profile {name!r} is bound to state(s) {referencing_states}. Decide explicitly: "
                "clear the state binding(s) (clear_default=True) or name a replacement "
                "(replacement=<profile>). Removing it silently would drop those per-state defaults."
            )

    profiles = dict(cfg.profiles)
    profiles.pop(name)
    return _replace(
        cfg, profiles=profiles, default_profiles=default_profiles, states=states
    )


def set_default_profile(cfg: ProfileConfig, name: str) -> ProfileConfig:
    """Return a new config whose per-runner default (for that profile's runner) is ``name``."""

    profile = cfg.get(name)
    default_profiles = dict(cfg.default_profiles)
    default_profiles[profile.runner] = name
    return _replace(cfg, default_profiles=default_profiles)


def clear_default_profile(cfg: ProfileConfig, runner: str) -> ProfileConfig:
    """Return a new config with no default profile for ``runner`` (idempotent)."""

    canonical = canonical_runner(runner)
    default_profiles = dict(cfg.default_profiles)
    default_profiles.pop(canonical, None)
    return _replace(cfg, default_profiles=default_profiles)


def set_default_runner(cfg: ProfileConfig, runner: Optional[str]) -> ProfileConfig:
    """Return a new config with ``default_runner`` set (or cleared with ``None``)."""

    canonical = None if runner is None else canonical_runner(runner)
    return _replace(cfg, default_runner=canonical)


def set_validate_default(cfg: ProfileConfig, value: Optional[bool]) -> ProfileConfig:
    """Return a new config whose ``defaults.validate`` is set, or UNSET with ``None``.

    ``None`` is not ``False``: it restores "unspecified", so the shipped default applies.
    """

    return _replace(cfg, validate=_validate_tristate("defaults.validate", value))


def set_verify_with_default(cfg: ProfileConfig, name: Optional[str]) -> ProfileConfig:
    """Return a new config whose ``defaults.verify_with`` is set, or UNSET with ``None``.

    ``None`` restores "unspecified", which means the verifier reuses the executor's own launch.
    A name that does not resolve is refused by :func:`_validate_referential_integrity` through
    :func:`_replace`, so this mutator cannot create a dangling reference.
    """

    target = None if name is None else validate_profile_name(name)
    return _replace(cfg, verify_with=target)


def set_role(cfg: ProfileConfig, role: str, name: Optional[str]) -> ProfileConfig:
    """Return a new config whose ``roles[role]`` is set, or REMOVED with ``None``.

    Both sides are validated before anything changes: the role against the closed vocabulary and the
    target against the profile grammar, with resolution proven by
    :func:`_validate_referential_integrity` through :func:`_replace`, so this mutator can create
    neither an unknown role nor a dangling reference.

    Setting a non-``None`` target bumps ``schema_version`` to :data:`SCHEMA_VERSION` (3) so a loaded
    v1/v2 store carrying ``roles`` is refused with the upgrade message by an older ``aw`` rather
    than an unknown-field error. ``None`` REMOVES the entry rather than storing a null and preserves
    ``cfg.schema_version``, because an absent role is the documented "no preference" state and a
    null would be a third state the schema does not have.
    """

    validate_role_name(role)
    roles = dict(cfg.roles)
    if name is None:
        roles.pop(role, None)
        return _replace(cfg, roles=roles)
    roles[role] = validate_profile_name(name)
    return _replace(cfg, roles=roles, schema_version=SCHEMA_VERSION)


def set_state_profile(
    cfg: ProfileConfig, state: str, profile_name: str
) -> ProfileConfig:
    """Return a new config binding workflow ``state`` to ``profile_name``.

    Accepts ``plan`` as an input alias for ``graduate``, verifies ``profile_name`` exists in
    ``cfg``, and bumps ``schema_version`` to :data:`SCHEMA_VERSION` (3) so a loaded v1/v2 store
    carrying ``states`` is refused with the upgrade message by an older ``aw`` rather than an
    unknown-field error.
    """

    canonical_state = validate_state_name(state)
    cfg.get(profile_name)
    states = dict(cfg.states)
    states[canonical_state] = profile_name
    return _replace(cfg, states=states, schema_version=SCHEMA_VERSION)


def clear_state_profile(cfg: ProfileConfig, state: str) -> ProfileConfig:
    """Return a new config with any per-state binding for ``state`` removed (idempotent)."""

    canonical_state = validate_state_name(state)
    states = dict(cfg.states)
    states.pop(canonical_state, None)
    return _replace(cfg, states=states)


# ==================================================================================================
# Resolution (E-03)
# ==================================================================================================


def resolve(
    cfg: ProfileConfig,
    *,
    runner: Optional[str] = None,
    profile: Optional[str] = None,
    model: Optional[str] = None,
    variant: Optional[str] = None,
    agent: Optional[str] = None,
    effort: Optional[str] = None,
    validate: Optional[bool] = None,
    verify_with: Optional[str] = None,
    generic: bool = False,
) -> ResolvedLaunch:
    """Resolve ONE auditable launch, with per-field provenance.

    Precedence for ``runner``/``model``/``variant``/``agent``, highest first::

        explicit caller field > named profile > per-runner default profile > host default

    Precedence for ``validate``, highest first, with an ABSENT level falling THROUGH::

        explicit flag > profile's `validate` > `defaults.validate` >
        the RESOLVED RUNNER's `validate_default` row value

    Precedence for ``execution_profile``, which has NO EXPLICIT TIER TODAY, highest first
    (`hardreach` Order 01, `36riy-guj55`)::

        [no CLI flag exists] > profile's `execution_profile` > per-runner default profile's >
        ABSENT (None), which the driver resolves to the unprotected "default"

    THE MISSING TIER 1 IS DELIBERATE AND IS SAID RATHER THAN LEFT TO INFERENCE. This module's rule is
    that AN EXPLICIT FLAG ALWAYS WINS, because a stored default overriding a flag "would make the flag
    a lie". No `--hardened` / `--execution-profile` flag exists, so there is nothing for tier 1 to
    carry and this function takes no such argument: adding an unreachable parameter would recreate, in
    this module, exactly the dead request path `36riy-guj55` exists to remove. The reason a flag was NOT
    added is a recorded maintainer decision (`36riy-guj55` OQ-01): a documented flag on a cross-platform
    tool reads as a cross-platform GUARANTEE, while this enforcement is Linux/Landlock only. If a flag
    is ever added, it enters ABOVE the profile field here, and the field must not be re-read anywhere
    else.

    Precedence for ``verify_with``, on the SAME tri-state discipline, highest first::

        explicit --verify-with > profile's `verify_with` > `defaults.verify_with` >
        ABSENT (None), meaning the verifier reuses THIS launch

    ``verify_with`` resolves to a profile NAME, not to a launch: the caller resolves that name to
    its own :class:`ResolvedLaunch` with a second :func:`resolve` call, which is what keeps this
    ONE HOP (DECISION 06-82zeg-mic81-D1) and keeps a cycle unreachable rather than merely detected.

    ``generic=True`` is host-neutral dispatch (`aw run ...`): when no named profile supplies a
    runner, ``default_runner`` is REQUIRED. It never guesses a runner, because guessing would
    route a run to a host the user did not choose. :func:`resolve_for_state` is the one route that
    detects a host from ``PATH``, and only when exactly one host binary exists.
    """

    provenance: Dict[str, str] = {}

    # ---- runner -----------------------------------------------------------------------------
    requested_profile = None
    if profile is not None:
        requested_profile = validate_profile_name(profile)
    named = cfg.get(requested_profile) if requested_profile is not None else None

    if runner is not None:
        resolved_runner = canonical_runner(runner)
        provenance["runner"] = PROVENANCE_EXPLICIT
        if named is not None and named.runner != resolved_runner:
            raise ProfileResolutionError(
                f"profile {requested_profile!r} runs on {named.runner!r}, but "
                f"{resolved_runner!r} was requested"
            )
    elif named is not None:
        resolved_runner = named.runner
        provenance["runner"] = PROVENANCE_PROFILE
    elif generic:
        if cfg.default_runner is None:
            raise ProfileResolutionError(
                "no runner was named and no 'default_runner' is configured. Set one (CLI: "
                "'aw profile default-runner <host>' / 'aw oc profile default ...') or name a "
                "profile with 'as <profile>'; aw does not guess which host to run (only "
                "resolve_for_state detects a host from PATH, and only when exactly one host "
                "binary exists)."
            )
        resolved_runner = cfg.default_runner
        provenance["runner"] = PROVENANCE_DEFAULT_RUNNER
    else:
        raise ProfileResolutionError(
            "resolve() needs a runner: pass runner=<host> for a host command, or generic=True "
            "for host-neutral dispatch"
        )

    # ---- which profile actually applies -----------------------------------------------------
    applied_profile = requested_profile
    applied = named
    applied_provenance = PROVENANCE_PROFILE
    if applied is None:
        default_name = cfg.default_profile_for(resolved_runner)
        if default_name is not None:
            # `_validate_referential_integrity` already proved this resolves; `get` re-proves it
            # here so a hand-built ProfileConfig cannot slip a dangling default past resolution.
            applied = cfg.get(default_name)
            applied_profile = default_name
            applied_provenance = PROVENANCE_DEFAULT_PROFILE

    # ---- an EXPLICIT field the resolved host does not support --------------------------------
    # REFUSE, matching `parse_profile` (`hostdefault-01` E-08). `parse_profile` has always
    # enforced `supports_variant`/`supports_agent` for a STORED profile, but this function
    # consulted neither flag, so an explicit caller argument was carried through with provenance
    # `explicit` even for a host whose argv builder cannot emit it. That path was UNREACHABLE
    # while `oc` was the only row (any other `runner=` raised in `canonical_runner`); registering
    # `agy`, which supports neither field, makes it reachable, so it becomes a decision.
    #
    # WHY REFUSE rather than accept-and-document: the store and the caller must enforce the SAME
    # row contract, or `--variant high` is refused when written to a profile and silently dropped
    # when typed on the command line, which is a difference the operator cannot see. Silently
    # dropping a field the operator explicitly asked for is the same class of lie this module's
    # "an explicit flag always wins" rule exists to prevent: better a typed refusal naming the
    # host than a run that ignores half the command line. The message deliberately mirrors
    # `parse_profile`'s wording so the two refusals read as one rule.
    resolved_spec = RUNNER_REGISTRY[resolved_runner]
    if variant is not None and not resolved_spec.supports_variant:
        raise ProfileSchemaError(
            f"runner {resolved_runner!r} does not support a model variant, so an explicit "
            f"variant cannot be honored; omit it"
        )
    if agent is not None and not resolved_spec.supports_agent:
        raise ProfileSchemaError(
            f"runner {resolved_runner!r} does not support an agent, so an explicit agent "
            f"cannot be honored; omit it"
        )
    if effort is not None and not resolved_spec.supports_effort:
        raise ProfileSchemaError(
            f"runner {resolved_runner!r} does not support a reasoning effort, so an explicit "
            f"effort cannot be honored; omit it"
        )

    # ---- per-field launch values ------------------------------------------------------------
    def pick(
        explicit: Optional[str], from_profile: Optional[str], key: str
    ) -> Optional[str]:
        if explicit is not None:
            provenance[key] = PROVENANCE_EXPLICIT
            return explicit
        if from_profile is not None:
            provenance[key] = applied_provenance
            return from_profile
        provenance[key] = PROVENANCE_HOST_DEFAULT
        return None

    resolved_model = pick(
        validate_model(model, runner=resolved_runner) if model is not None else None,
        applied.model if applied is not None else None,
        "model",
    )
    resolved_variant = pick(
        _validate_variant(variant, runner=resolved_runner)
        if variant is not None
        else None,
        (
            _validate_variant(applied.variant, runner=resolved_runner)
            if applied is not None and applied.variant is not None
            else None
        ),
        "variant",
    )
    resolved_agent = pick(
        _validate_field("agent", agent) if agent is not None else None,
        applied.agent if applied is not None else None,
        "agent",
    )
    validated_effort = _validate_field("effort", effort) if effort is not None else None
    if validated_effort is not None:
        resolved_effort: Optional[str] = validated_effort
        provenance["effort"] = PROVENANCE_EXPLICIT
    elif applied is not None and applied.effort is not None:
        resolved_effort = applied.effort
        provenance["effort"] = applied_provenance
    elif resolved_spec.supports_effort:
        resolved_effort = None
        provenance["effort"] = PROVENANCE_HOST_DEFAULT
    else:
        resolved_effort = None

    # ---- validate: the tri-state chain, explicit flag FIRST ---------------------------------
    explicit_validate = _validate_tristate("validate", validate)
    if explicit_validate is not None:
        resolved_validate = explicit_validate
        provenance["validate"] = PROVENANCE_EXPLICIT
    elif applied is not None and applied.validate is not None:
        resolved_validate = applied.validate
        provenance["validate"] = applied_provenance
    elif cfg.validate is not None:
        resolved_validate = cfg.validate
        provenance["validate"] = PROVENANCE_DEFAULTS
    else:
        # TIER 4 IS PER HOST (`hostdefault-01` E-02). Read the SHIPPED posture off the row of the
        # runner resolved above, not off a module global: `oc` verifies OFF by default and `agy`
        # verifies ON, so one constant would be right for one host by coincidence and wrong for
        # every other. `resolved_runner` is finalized in the `---- runner` block far above and is
        # always a canonical registry key, so this lookup needs no restructuring and cannot miss.
        # The provenance stays `shipped-default` (OQ-01): the tier's MEANING is unchanged
        # ("nothing was configured, so the built-in applies"); only its value is host-specific,
        # and the record's own `runner` field already says which host that was.
        resolved_validate = RUNNER_REGISTRY[resolved_runner].validate_default
        provenance["validate"] = PROVENANCE_SHIPPED

    # ---- verify_with: the SAME tri-state chain, and absent means "same as the executor" -----
    #
    # `82zeg-mic81` E-01. Deliberately NOT `pick()`: `pick`'s absent case is `host-default` ("pass no
    # argument"), which is the WRONG meaning here. An absent verifier reference means "pass the
    # EXECUTOR's own resolved argument", a different fact that gets its own provenance value.
    if verify_with is not None:
        resolved_verify_with = validate_profile_name(verify_with)
        provenance["verify_with"] = PROVENANCE_EXPLICIT
    elif applied is not None and applied.verify_with is not None:
        resolved_verify_with = applied.verify_with
        provenance["verify_with"] = applied_provenance
    elif cfg.verify_with is not None:
        resolved_verify_with = cfg.verify_with
        provenance["verify_with"] = PROVENANCE_DEFAULTS
    elif cfg.roles.get(ROLE_VERIFY) is not None:
        # THE ROLE MAP IS THE NEW BOTTOM TIER, below `defaults.verify_with` and above ABSENT
        # (`actmodel` Order 01, `20jej-fom75`; DECISION 01-20jej-fom75-D4). Position is the whole safety
        # argument: this branch is reached ONLY where the shipped chain had already fallen through to
        # ABSENT, so the role map can ADD an answer where there was none but can never CHANGE one an
        # existing document already produced. That is what makes "every configuration written before
        # this field resolves byte-identically" a structural fact rather than a hope.
        #
        # It is ONE CHAIN, not a second switch: `verify` is an ENTRY in the role map rather than a
        # parallel field, so an operator who has learned how `validate` and `verify_with` resolve does
        # not have to learn a second rule, which is precisely the defect the module docstring names.
        resolved_verify_with = cfg.roles[ROLE_VERIFY]
        provenance["verify_with"] = PROVENANCE_ROLE_MAP
    else:
        resolved_verify_with = None
        provenance["verify_with"] = PROVENANCE_SAME_AS_EXECUTOR
    # A reference is proven to RESOLVE here as well as at load, so a hand-built `ProfileConfig`
    # or an explicit `--verify-with` naming a missing profile cannot slip past resolution. This
    # mirrors what the `default_profile_for` branch above does with `cfg.get`.
    if resolved_verify_with is not None:
        _validate_verify_reference("verify_with", resolved_verify_with, cfg.profiles)

    # ---- execution_profile: the SANDBOX REQUEST, from the applied profile only ----------------
    #
    # `hardreach` Order 01 (`36riy-guj55`). Read off whichever profile APPLIED (named, else the per-runner
    # default), so the field behaves exactly like every other launch field for the tiers that exist.
    # There is no explicit tier because no flag exists (see this function's docstring), and no
    # `defaults`-level tier because a store-wide sandbox default would make every run on that machine
    # request a Linux-only jail, which is the "default changed to hardened" outcome the plan excludes
    # under every branch. ABSENT stays None and the driver resolves it to the unprotected "default",
    # which is what keeps every existing store's resolution byte-identical.
    #
    # THE PROVENANCE ENTRY IS CONDITIONAL, matching `82zeg-mic81`'s treatment of the frozen `verify_*`
    # keys: it appears only when a profile actually requested something. An unconditional entry
    # would change the provenance MAP of every resolution ever performed, including every run
    # already recorded, for a field that said nothing; the shipped tests assert that map's exact
    # key set precisely so such a change cannot happen unnoticed.
    resolved_execution_profile = (
        applied.execution_profile if applied is not None else None
    )
    if resolved_execution_profile is not None:
        # Re-validated here as well as at load, exactly as the verifier reference is, so a
        # hand-built `ProfileConfig` cannot put an unknown name into a resolved launch.
        resolved_execution_profile = validate_execution_profile_name(
            resolved_execution_profile
        )
        provenance["execution_profile"] = applied_provenance

    return ResolvedLaunch(
        runner=resolved_runner,
        model=resolved_model,
        variant=resolved_variant,
        agent=resolved_agent,
        validate=resolved_validate,
        requested_profile=requested_profile,
        applied_profile=applied_profile,
        config_source=str(cfg.source) if cfg.source is not None else None,
        config_present=cfg.present,
        config_digest=cfg.digest,
        provenance=MappingProxyType(dict(provenance)),
        verify_with=resolved_verify_with,
        execution_profile=resolved_execution_profile,
        effort=resolved_effort,
    )


def state_profile_for_action(
    cfg: ProfileConfig,
    runner: str,
    action: Optional[str],
) -> Optional[str]:
    """Return the configured per-state profile for ``action`` if it runs on ``runner``.

    Maps runner action names (``plan``/``graduate``, ``review``, ``execute``, ``validate``)
    onto ``cfg.states`` so direct host invocations such as ``aw agy run --action plan``
    honor a matching same-host state binding identically to ``aw plan --host agy``.
    Returns ``None`` when ``action`` is absent/unmapped, has no state binding, or points
    at a profile owned by a different runner.
    """
    if not action or not cfg.states:
        return None
    raw = str(action).strip().lower()
    canonical_state = STATE_ALIASES.get(raw, raw)
    if canonical_state not in STATE_NAMES:
        return None
    prof_name = cfg.states.get(canonical_state)
    if not prof_name:
        return None
    target_runner = canonical_runner(runner)
    prof = cfg.profiles.get(prof_name)
    if prof is not None and prof.runner == target_runner:
        return prof_name
    return None


def resolve_for_state(
    cfg: ProfileConfig,
    state: str,
    *,
    host: Optional[str] = None,
    profile: Optional[str] = None,
    model: Optional[str] = None,
    variant: Optional[str] = None,
    effort: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
) -> ResolvedLaunch:
    """Resolve runner, profile, and launch fields for a workflow state (spec ``12com-duv52`` R-07).

    Precedence for runner and profile selection, highest first:

    1. Explicit ``profile`` (``--as``): uses that profile's runner; an explicit ``host`` that
       disagrees is refused; ``AW_HOST`` is ignored because the profile fixes its host.
    2. Explicit ``host`` (``--host``), then ``AW_HOST`` from ``env`` (default ``os.environ``;
       empty counts as unset): canonicalized via :func:`canonical_runner`. The state's profile
       applies only when it runs on that host; otherwise ``resolve`` applies that host's
       per-runner default profile.
    3. ``cfg.states[state]``: uses the state profile and its runner.
    4. ``cfg.default_runner``: uses ``default_runner`` and its per-runner default profile, if any.
    5. Single-host ``PATH`` detection via ``which`` (default :func:`shutil.which`) over
       :data:`HOST_BINARIES`: selects the runner only when exactly one binary is found.

    Refuses with :class:`ProfileResolutionError` naming the concrete remediation commands when
    multiple or no host binaries are present on ``PATH`` and no higher tier applied.
    """

    canonical_state = validate_state_name(state)
    effective_env: Mapping[str, str] = os.environ if env is None else env
    effective_which: Callable[[str], Optional[str]] = (
        shutil.which if which is None else which
    )

    chosen_runner: str
    chosen_profile: Optional[str] = None
    runner_provenance: str
    profile_from_state = False

    if profile is not None:
        # Tier 1: explicit --as PROFILE (AW_HOST ignored; explicit --host checked by resolve).
        named = cfg.get(profile)
        chosen_profile = profile
        if host is not None:
            chosen_runner = canonical_runner(host)
            runner_provenance = PROVENANCE_EXPLICIT
        else:
            chosen_runner = named.runner
            runner_provenance = PROVENANCE_PROFILE
    else:
        raw_env_host = effective_env.get("AW_HOST", "")
        env_host = raw_env_host.strip() if isinstance(raw_env_host, str) else ""
        if host is not None:
            # Tier 2a: explicit --host
            chosen_runner = canonical_runner(host)
            runner_provenance = PROVENANCE_EXPLICIT
            state_prof_name = cfg.states.get(canonical_state)
            if state_prof_name is not None:
                state_prof = cfg.get(state_prof_name)
                if state_prof.runner == chosen_runner:
                    chosen_profile = state_prof_name
                    profile_from_state = True
        elif env_host:
            # Tier 2b: AW_HOST environment variable
            try:
                chosen_runner = canonical_runner(env_host)
            except ProfileSchemaError as exc:
                raise ProfileResolutionError(
                    f"invalid AW_HOST={raw_env_host!r}: {exc}"
                ) from exc
            runner_provenance = PROVENANCE_ENV_HOST
            state_prof_name = cfg.states.get(canonical_state)
            if state_prof_name is not None:
                state_prof = cfg.get(state_prof_name)
                if state_prof.runner == chosen_runner:
                    chosen_profile = state_prof_name
                    profile_from_state = True
        elif canonical_state in cfg.states:
            # Tier 3: per-state default profile
            chosen_profile = cfg.states[canonical_state]
            state_prof = cfg.get(chosen_profile)
            chosen_runner = state_prof.runner
            runner_provenance = PROVENANCE_STATE_PROFILE
            profile_from_state = True
        elif cfg.default_runner is not None:
            # Tier 4: configured default_runner
            chosen_runner = canonical_runner(cfg.default_runner)
            runner_provenance = PROVENANCE_DEFAULT_RUNNER
        else:
            # Tier 5: single-host PATH detection
            found = [
                runner
                for runner, binary in HOST_BINARIES.items()
                if effective_which(binary)
            ]
            if len(found) == 1:
                chosen_runner = found[0]
                runner_provenance = PROVENANCE_PATH_DETECTED
            else:
                remediation = (
                    f"Specify a host with '--host <host>' or 'AW_HOST=<host>', set a default "
                    f"runner with 'aw profile default-runner <host>', or bind this state with "
                    f"'aw profile set-state {canonical_state} <profile>'."
                )
                if len(found) > 1:
                    found_desc = ", ".join(
                        f"{HOST_BINARIES[r]} ({r})" for r in sorted(found)
                    )
                    raise ProfileResolutionError(
                        f"ambiguous host for state {canonical_state!r}: multiple host binaries "
                        f"found on PATH ({found_desc}) and no host, profile, state binding, or "
                        f"default_runner is configured. {remediation}"
                    )
                checked_desc = ", ".join(
                    f"{binary} ({runner})"
                    for runner, binary in sorted(HOST_BINARIES.items())
                )
                raise ProfileResolutionError(
                    f"no host available for state {canonical_state!r}: no host binary was "
                    f"found on PATH (checked: {checked_desc}) and no host, profile, state "
                    f"binding, or default_runner is configured. {remediation}"
                )

    base = resolve(
        cfg,
        runner=chosen_runner,
        profile=chosen_profile,
        model=model,
        variant=variant,
        effort=effort,
    )
    updated_prov = dict(base.provenance)
    updated_prov["runner"] = runner_provenance
    if profile_from_state:
        for key, value in list(updated_prov.items()):
            if key != "runner" and value == PROVENANCE_PROFILE:
                updated_prov[key] = PROVENANCE_STATE_PROFILE

    return base._replace(provenance=MappingProxyType(updated_prov))
