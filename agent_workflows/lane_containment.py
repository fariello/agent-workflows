"""The ONE host-neutral home for lane containment rules both host drivers consume.

Spec `50wuq-buw14` R2.6 requires this module to EXIST AND BE DECLARED rather than improvised into one
driver and imported from the other (which would make one host the de-facto shared library, i.e. the
opposite of host-neutral). Plan `10zif-ruz32` is the first plan of Set `lanectn` and therefore CREATES it;
later children of that Set EXTEND it.

WHAT LIVES HERE (and what deliberately does not):

  * R1.1/R1.3 the projection of every WORKER-FACING path into the lane, so an isolated turn's prompt
    names nothing outside its own workspace, while a NON-isolated turn is untouched.
  * R1.2/R1.4 the isolation notice text: cwd is the whole authorized workspace, no exception clause,
    and the ONE missing-input token form so the strictness ships with its escape hatch.
  * R2.1/R2.2/R2.4 collection of the worker's lane-side submissions back to the paths the driver's own
    readers already use, by COPY, tolerating a turn that submitted nothing.
  * R2.3 idempotent merge of the lane's contribution into the RUN-WIDE decisions register.
  * R2.5 the attempt-keyed collection receipt, which is the AUTHORITATIVE answer to "was this lane's
    submission collected?" (child `92vuf-rav62`'s retention classification consumes it).

  * R3 the missing-input REPORT-AND-REFUSE cycle (child `63tes-sec10`): the token emit/parse, the
    coordinator-side classification, the refusal record, and the lane pause.

    UPDATED BY `25zuw-vic93` and `33zec-zus68` (spec R6.1): `format_missing_input_token` /
    `parse_missing_input_token` BELOW are the single definitions, and this module also defines
    the stable ERROR CODE `AW_MISSING_INPUT` from which `MISSING_INPUT_TOKEN_FORM` composes, so
    the error code, the prompt text, and the parser all trace to a single authoritative home.

HONEST LIMIT, stated because spec Goal 5 requires it and because overstating it is the failure mode:
everything here is SIGNAL PURITY plus DRIVER-SIDE BOOKKEEPING, not a boundary. Nothing in this module
prevents a worker with shell access from writing outside its lane; `host_sandbox_profile`'s own
docstring records that prose, hooks, environment variables and Python role checks cannot enforce that.
What this module guarantees is that the instructions no longer ASK the worker to leave the lane, and
that a worker which stays inside it does not lose its work.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple, Optional, Protocol

if TYPE_CHECKING:
    from agent_workflows import runner_shared
else:
    from agent_workflows._lazy import lazy_module as _lazy_module

    runner_shared = _lazy_module("agent_workflows.runner_shared")

#: The STABLE ERROR CODE for a missing-input report (spec R3.1, R6.1; re-homed from wtiso_gate by
#: IPD 33zec-zus68). Single definition: `MISSING_INPUT_TOKEN_FORM` composes around it, and both the worker
#: prompt text and the report parser derive their shape from that constant so all three surfaces
#: provably cannot disagree.
AW_MISSING_INPUT = "AW_MISSING_INPUT"

# ---- where a worker's submissions live, inside the lane -------------------------------------------

#: Lane-relative home for everything an isolated worker submits back to the driver.
#:
#: Under `.aw/state/` ON PURPOSE: that prefix is gitignored (see `.gitignore`), and the lane is a
#: `git worktree` of the same commit, so the ignore rule applies inside the lane too. A submission
#: therefore never shows up as a dirty TRACKED path in the lane and cannot contaminate the
#: integration diff. Contrast `.aw/lane-scratch/` (the hardened profile's channel), which is NOT
#: ignored; that difference is why this does not reuse it.
LANE_SUBMISSION_SUBDIR = ".aw/state/lane-submissions"

#: The literal token form an isolated worker uses to report a genuinely missing input (spec R1.4,
#: R3.1). The PROMPT text and the parser both derive from this one constant, so the instruction a
#: worker reads and the code that reads its output cannot disagree about the shape.
#:
#: THE LEADING CODE IS SINGLE-DEFINED (`25zuw-vic93`, IPD 33zec-zus68, spec R6.1). `AW_MISSING_INPUT` above is
#: the STABLE ERROR CODE, defined directly in this module as its sole consumer; this composes the
#: human-facing form around it. It was previously imported from wtiso_gate, but with that unowned
#: skeleton removed under P15, this module holds the single authoritative definition.
#: `_token_prefix()` reads the prefix back OUT of this string, so all three surfaces - the code,
#: the prompt, the parser - trace to a single definition.
MISSING_INPUT_TOKEN_FORM = (
    AW_MISSING_INPUT + ":<repo-relative-path>:<why it is required>"
)

#: Names of the submission files a worker may write inside its lane, and the driver-side reader each
#: one feeds. Kept as data so the projection, the collection, and the receipt cannot disagree about
#: the set.
DECISIONS_NAME = "decisions-and-questions.md"
REPORT_NAME = "execution-report.md"


class WorkerPaths(NamedTuple):
    """The paths a turn's prompt names, plus the lane-side sources collection reads.

    `prompt_*` fields are what the WORKER is told. For an isolated turn they are LANE-RELATIVE
    (relative to the worker's cwd, which is the lane root), so the emitted prompt contains no
    absolute path outside the lane. For a non-isolated turn they are exactly the absolute driver-side
    paths that shipped before this change, byte for byte (spec R1.3).

    `lane_*` fields are absolute lane-side paths and are `None` for a non-isolated turn. They exist
    so collection reads the same locations the prompt named, from one computation rather than two.
    """

    prompt_run_dir: str
    prompt_run_dir_label: str
    prompt_decisions: str
    prompt_outcome: str
    prompt_report: str
    prompt_report_label: str
    prompt_plan: str
    lane_root: Path | None
    lane_submission_root: Path | None
    lane_decisions: Path | None
    lane_outcome: Path | None
    lane_report: Path | None


def attempt_key(item: dict[str, Any]) -> int:
    """The 1-based attempt number this turn's lane paths are keyed by (spec R2.3).

    Read from the item's own attempt ledger rather than passed in, so the driver's prompt build and
    its later collection derive the SAME key without a second parameter to keep in sync. `execute_item`
    appends the current attempt BEFORE building the lane prompt, so this equals that attempt's number;
    a caller with no ledger (a unit test, a `--prepare-only` inspection) gets 1.
    """
    attempts = item.get("attempts") or []
    return max(len(attempts), 1)


def item_slug(item: dict[str, Any]) -> str:
    """`<NN>-<id6>`, the existing driver-side outcome file stem, reused as the lane key."""
    return f"{int(item['position']):02d}-{item['id6']}"


def lane_submission_root(
    lane_root: Path, run_id: str, item: dict[str, Any], attempt: int | None = None
) -> Path:
    """`<lane>/.aw/state/lane-submissions/<run-id>/<NN>-<id6>/attempt-<N>`.

    KEYED ON ALL THREE of run, item, and attempt (spec R2.3, plan E-01) because all three can
    legitimately collide otherwise: a RESUMED run re-enters with the same item, `requeue_interrupted`
    RETRIES an interrupted item in the same run, and `allocate_worktree` may ADOPT an existing lane
    directory whose previous occupant left submissions behind. A shared directory would let a retry
    read the previous attempt's outcome and report it as this attempt's result.
    """
    n = attempt_key(item) if attempt is None else attempt
    return (
        Path(lane_root)
        / LANE_SUBMISSION_SUBDIR
        / str(run_id)
        / item_slug(item)
        / f"attempt-{n}"
    )


def prepare_lane_submission_dir(paths: WorkerPaths) -> None:
    """Create the submission tree BEFORE the turn, so the worker only has to write files.

    Guarantees the outcome parent directory exists on BOTH execution branches: for an isolated
    turn it creates `paths.lane_outcome.parent` in the lane submission tree, and for a non-isolated
    turn (`paths.lane_root is None`) it creates `Path(paths.prompt_outcome).parent` on the
    driver side.
    """
    if paths.lane_root is None:
        driver_outcome = Path(paths.prompt_outcome)
        if driver_outcome.is_absolute():
            driver_outcome.parent.mkdir(parents=True, exist_ok=True)
        return
    if paths.lane_submission_root is None or paths.lane_outcome is None:
        return
    paths.lane_outcome.parent.mkdir(parents=True, exist_ok=True)


#: Keys of a prior-attempt record that are safe to show an ISOLATED worker: none of them can carry a
#: filesystem path. Everything else is dropped rather than rewritten, because a truncated or
#: relativized path would be a claim about a location the worker cannot reach.
#:
#: THE PRIOR-ATTEMPT ALLOWLIST CONTRACT:
#: 1. WHAT IT GUARANTEES: an isolated turn sees only these keys, because every other attempt key
#:    may carry an absolute driver-side path (spec `50wuq-buw14` R1.1), and dropping is fail-closed.
#: 2. THE CONTRACT FOR A NEW KEY: any key written onto an attempt record is DRIVER-ONLY by default
#:    and will NOT reach an isolated agent.
#: 3. HOW TO DELIVER A FACT TO THE AGENT: either render an explicit prompt notice (the supported
#:    route, for example `runner_shared.build_correction_notice` for `turn_correction`) or add the
#:    key here, and only if its value can never carry a filesystem path.
#: 4. WHY THE FAILURE IS SILENT: a unit test asserting on the attempt dict still passes, so the
#:    author must check the rendered prompt of an ISOLATED turn (as `tests/test_finalize_sendback.py`
#:    does for `finalize_refused`).
#:
#: THE SECOND GATE (RECOVERY-ONLY, NECESSARY BUT NOT SUFFICIENT):
#: Allowlist membership is necessary but NOT sufficient to reach the agent. `runner_shared.build_prompt`
#: populates `prior` only when `recovery` is true (`prior = item.get("attempts", [])[-1] if recovery and item.get("attempts") else None`,
#: and `prior_attempt_summary(None, lane_root)` returns `None`), so a FIRST turn carries NO
#: prior-attempt key at all whether or not it is allowlisted, and only `attempts[-1]` is ever read.
#: A fact needed on a first turn must be rendered as its own notice, because an author who adds a
#: key here and expects it on turn one has walked into the same silent trap one step further on.
#:
# _PRIOR_ATTEMPT_DRIVER_ONLY_EXAMPLES
# Representative driver-only keys written to attempt records but deliberately omitted here:
# - prompt: absolute filesystem path to prompt file
# - worktree: absolute filesystem path to lane worktree
# - verify_log: absolute filesystem path to verification log
# - lane_plan_path: absolute filesystem path to plan in lane
# - session_id: host session handle, driver bookkeeping
# - turn_correction: delivered by its own prompt notice (runner_shared.build_correction_notice)
# - suite_baseline: driver-side gate state
_PRIOR_ATTEMPT_SAFE_KEYS = (
    "number",
    "started_at",
    "ended_at",
    "interrupted_at",
    "interrupt_reason",
    "exit_code",
    "disposition",
    "verification",
    "recovery",
    "action",
    "stall_timeout",
    "starting_head",
    "ending_head",
    "starting_branch",
    "ending_branch",
    "worktree_branch",
    "worktree_lane_id",
    "worktree_base",
    "worktree_disposition",
    "integration_signal",
    "integration_detail",
    "finalize_refused",
    "begin_refused",
    # verification_refused carries only code/reason/remedy/verify_disp text already redacted by record_refusal's rule.
    "verification_refused",
    "cost",
    "tokens",
    "turn_failure_kind",
    # OQ-02: these describe the worker's OWN lane: two commit hashes it can `git show`
    # from inside the lane, and a `git status --short` listing whose paths are lane-relative,
    # so none carries a driver-side absolute path (the property this allowlist enforces).
    "lane_starting_head",
    "lane_ending_head",
    "lane_ending_status",
)


def prior_attempt_summary(
    prior: dict[str, Any] | None, lane_root: Path | None
) -> dict[str, Any] | None:
    """The prior-attempt facts a RECOVERY prompt may state (spec R1.1).

    WHY THIS EXISTS, and it is not cosmetic: the recovery prompt interpolated the WHOLE prior attempt
    record, which carries `prompt`, `log`, and `worktree` as ABSOLUTE driver-side paths. So a resumed
    isolated turn emitted out-of-lane paths through a route the projection above never touches, and a
    check that only looked at the five named path lines would have reported R1.1 satisfied while the
    prompt still named the main checkout several times.

    A non-isolated turn gets the record UNCHANGED (spec R1.3). An isolated turn gets an allow-listed
    projection: timing, exit code, disposition, commit shas, and the lane BRANCH identity, which are
    the facts a resuming worker can actually act on. Path-valued keys are DROPPED, not rewritten.
    See `_PRIOR_ATTEMPT_SAFE_KEYS` above for the documented driver-only contract and both delivery gates.
    """
    if prior is None:
        return None
    if lane_root is None:
        return prior
    return {k: prior[k] for k in _PRIOR_ATTEMPT_SAFE_KEYS if k in prior}


def project_worker_paths(
    *,
    item: dict[str, Any],
    run_id: str,
    run_dir: Path,
    plan_path: Path,
    lane_root: Path | None,
    repo: Path | None = None,
) -> WorkerPaths:
    """Compute every worker-facing path for one turn (spec R1.1, R1.3; plan E-01).

    NON-ISOLATED (`lane_root is None`): returns the absolute driver-side paths unchanged, so the
    emitted prompt is byte-identical to the pre-change output for the same inputs. That branch is
    protected by spec R1.3 and by `V-01`'s digest comparison.

    ISOLATED: returns POSIX-style paths RELATIVE to the lane root. Relative rather than
    lane-absolute for two reasons: it satisfies R1.1 by construction (a relative path cannot BE an
    absolute out-of-lane path), and it reinforces R1.4's statement that the cwd is the whole
    workspace. The plan file is projected too when it lies inside the lane or when it is a
    companion-backed artifact under `project_context.project_records_dir` (staged into
    `lane_root / ".aw" / "records" / <rel>`); if it lies outside both, the absolute path is
    returned rather than a fabricated one, because inventing a lane path for a file that is not
    there would send the worker to a nonexistent file.
    """
    outcomes_rel = f"outcomes/{item_slug(item)}.json"
    if lane_root is None:
        return WorkerPaths(
            prompt_run_dir=str(run_dir),
            prompt_run_dir_label="External run directory",
            prompt_decisions=str(run_dir / DECISIONS_NAME),
            prompt_outcome=str(run_dir / "outcomes" / f"{item_slug(item)}.json"),
            prompt_report=str(run_dir / REPORT_NAME),
            prompt_report_label="Driver report",
            prompt_plan=str(plan_path),
            lane_root=None,
            lane_submission_root=None,
            lane_decisions=None,
            lane_outcome=None,
            lane_report=None,
        )

    lane_root = Path(lane_root)
    sub_root = lane_submission_root(lane_root, run_id, item)
    rel_root = sub_root.relative_to(lane_root).as_posix()
    plan_rel: str
    try:
        plan_rel = Path(plan_path).relative_to(lane_root).as_posix()
    except ValueError:
        try:
            plan_rel = (
                Path(plan_path).resolve().relative_to(lane_root.resolve()).as_posix()
            )
        except ValueError:
            staged = resolve_companion_lane_path(
                lane_root,
                Path(plan_path),
                repo=repo,
                overwrite=False,
            )
            if staged is not None:
                plan_rel = staged.relative_to(lane_root).as_posix()
            else:
                plan_rel = str(plan_path)
    return WorkerPaths(
        prompt_run_dir=rel_root,
        # The label changes with the branch ON PURPOSE. "External run directory" was accurate for a
        # main-checkout turn and is a CONTRADICTION for an isolated one, where the directory is inside
        # the worker's own workspace; leaving the word "External" over a lane-relative path would
        # re-create in the label the confusion R1.1 removes from the value.
        prompt_run_dir_label="Your submission directory (relative to your workspace)",
        prompt_decisions=f"{rel_root}/{DECISIONS_NAME}",
        prompt_outcome=f"{rel_root}/{outcomes_rel}",
        prompt_report=f"{rel_root}/{REPORT_NAME}",
        # Likewise relabelled: the driver's own run-wide report is NOT this path. An isolated
        # worker's report is collected to a per-attempt destination (see `collect_lane_submissions`),
        # because the driver regenerates its report from durable state and a worker copy landing on
        # that path would destroy the run-wide record. Calling this "Driver report" would invite the
        # worker to believe it is writing the driver's file.
        prompt_report_label="Your report for this turn (relative to your workspace)",
        prompt_plan=plan_rel,
        lane_root=lane_root,
        lane_submission_root=sub_root,
        lane_decisions=sub_root / DECISIONS_NAME,
        lane_outcome=sub_root / "outcomes" / f"{item_slug(item)}.json",
        lane_report=sub_root / REPORT_NAME,
    )


# ---- R1.1 verification helper (used by tests AND by the drivers' own self-check) -------------------

#: Matches an absolute POSIX path token (`/foo/bar`) or Windows drive path token (`C:\foo\bar`,
#: `C:/foo/bar`). Deliberately permissive about what a path may contain and deliberately anchored
#: so it is not part of a longer word, because the property under test is "does the emitted TEXT
#: name an absolute path", not "is that path well-formed".
_ABS_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_.~/-])"
    r"(?:"
    r"[A-Za-z]:(?:[\\/][A-Za-z0-9_.~+-]+)+"
    r"|/(?:[A-Za-z0-9_.~+-]+/)*[A-Za-z0-9_.~+-]+"
    r")"
)

_WIN_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:[\\/]")


#: Slash-command verbs emitted at the start of a review or validate prompt line
#: (`runner_shared.build_review_prompt`, `runner_shared.build_validate_prompt`). These are host
#: slash-command invocations, not filesystem paths. The `/aw-<verb>` forms are current
#: (DECISIONS.md D178); the bare forms stay exempt for prompts built before that switch.
_REVIEW_SLASH_COMMAND_TOKENS = frozenset(
    {
        "/aw-plan-review",
        "/aw-spec-review",
        "/aw-verify-execution",
        "/plan-review",
        "/spec-review",
        "/verify-execution",
    }
)


def _normalize_lane_cmp(path_str: str, *, case_insensitive: bool) -> str:
    norm = path_str.replace("\\", "/").rstrip("/")
    return norm.lower() if case_insensitive else norm


def absolute_paths_outside_lane(text: str, lane_root: Path | str) -> list[str]:
    """Every absolute path token in `text` that is not the lane root or under it (spec R1.1, A1).

    A PROPERTY CHECK OVER THE EMITTED TEXT, which is what the spec requires and what a wording
    assertion cannot give: a reworded violation, a newly added line, or a future path interpolation
    all fail it, because it never mentions any specific sentence. Returned in first-appearance order
    with duplicates removed so a caller can report the offenders rather than only a boolean.
    """
    raw_root = str(Path(lane_root))
    case_insensitive = os.name == "nt" or bool(_WIN_DRIVE_PREFIX_RE.match(raw_root))
    root_variants: list[str] = [
        _normalize_lane_cmp(raw_root, case_insensitive=case_insensitive)
    ]
    try:
        resolved_root = _normalize_lane_cmp(
            str(Path(lane_root).resolve()), case_insensitive=case_insensitive
        )
        if resolved_root not in root_variants:
            root_variants.append(resolved_root)
    except OSError:
        pass

    def _is_within_lane(candidate: str) -> bool:
        tok_ci = case_insensitive or bool(_WIN_DRIVE_PREFIX_RE.match(candidate))
        norm_tok = _normalize_lane_cmp(candidate, case_insensitive=tok_ci)
        for root_cmp in root_variants:
            cmp_root = root_cmp.lower() if tok_ci and not case_insensitive else root_cmp
            if norm_tok == cmp_root or norm_tok.startswith(cmp_root + "/"):
                return True
        if os.name == "nt" and _WIN_DRIVE_PREFIX_RE.match(candidate):
            try:
                resolved_tok = _normalize_lane_cmp(
                    os.path.realpath(candidate), case_insensitive=True
                )
                for root_cmp in root_variants:
                    if resolved_tok == root_cmp or resolved_tok.startswith(
                        root_cmp + "/"
                    ):
                        return True
            except OSError:
                pass
        return False

    found: list[str] = []
    for match in _ABS_PATH_RE.finditer(text):
        token = match.group(0)
        if token in _REVIEW_SLASH_COMMAND_TOKENS:
            start, end = match.start(), match.end()
            if (start == 0 or text[start - 1] == "\n") and (
                end == len(text) or text[end].isspace()
            ):
                continue
        if _is_within_lane(token):
            continue
        if token not in found:
            found.append(token)
    return found


def scrub_out_of_lane_paths(text: str, lane_root: Path | str) -> str:
    """Replace absolute out-of-lane path tokens in ONE narrow input with a plain-language marker.

    SCOPE IS DELIBERATELY NARROW AND MUST STAY THAT WAY. This is applied ONLY to the recovery lane
    notice, which legitimately describes a PREVIOUS attempt's lane. That lane may be a DIFFERENT
    directory (`allocate_worktree` returns an attempt-scoped lane when the original holds work), so
    its absolute path is out-of-lane for this turn and would violate R1.1 while telling the worker
    about a tree it must not touch anyway. The branch name is kept, because that is the part a human
    or a later turn needs.

    DO NOT APPLY THIS TO THE WHOLE PROMPT. A global scrub would make R1.1 hold trivially and would
    defeat the sabotage check the plan's `V-01` requires: a re-introduced absolute path would be
    silently rewritten instead of failing, so the test would stop being able to fail. The projection
    in `project_worker_paths` is the real mechanism; this is a targeted fix for one inherited string.
    """
    marker = "(a lane outside this workspace; not reachable from this turn)"
    result = text
    for token in sorted(
        absolute_paths_outside_lane(text, lane_root), key=len, reverse=True
    ):
        result = result.replace(f"`{token}`", marker).replace(token, marker)
    return result


# ---- R1.2 / R1.4: the isolation notice ------------------------------------------------------------


def isolation_notice(lane_root: Path | None) -> str:
    """The WORK HERE block for an isolated turn, or "" for a main-checkout turn.

    HISTORY, because the block itself is not the defect. It was added for a MEASURED escape
    (run-20260831T153226Z-3424176, plan 22pik-raj19): the driver allocated a lane, launched with
    `--dir <lane>`, and the agent still read `../../../DECISIONS.md` and committed 18 files into MAIN
    while the lane branch stayed at zero commits. `--dir` alone does not convey isolation.

    WHAT CHANGED HERE (spec R1.2, plan E-02): the block used to end with an EXCEPTION CLAUSE naming
    the driver-owned control paths as "the only exceptions ... you write them exactly as given". That
    sentence re-introduced the contradiction it sat nine lines below, and it is DELETED rather than
    reworded. It is now unnecessary as well as non-conforming: `project_worker_paths` gives the worker
    lane-relative paths, so there is no out-of-lane path left to except.

    WHAT REPLACED IT (spec R1.4): a plain statement that the cwd is the COMPLETE authorized
    workspace, plus the ONE token form for reporting a genuinely missing input. R1.1 without R1.4 is
    a strictness increase with no escape hatch, which turns a recoverable situation into a failure.

    HONEST LIMIT: this is the cheap layer. `host_sandbox_profile`'s own docstring records that a
    same-user agent with shell access "cannot be cryptographically or filesystem-enforced from
    prompts, hooks, environment variables, or Python role checks alone". So it stops a FORGETFUL
    agent, not a determined one; the enforcing layer is the opt-in hardened profile.
    """
    if lane_root is None:
        return ""
    return f"""

## Work here

You are running in an ISOLATED GIT WORKTREE (a "lane"), not the main checkout:

    {lane_root}

That directory is your COMPLETE authorized workspace and it is your working directory. It is a
full checkout of this repository on its own branch, so the whole tree you need is already there.
Do EVERY edit, test run, and commit inside it, and write every path this prompt gives you exactly
as given: they are relative to that directory.

Do NOT read or write the main checkout, and do NOT climb out with a relative path such as
`../../../<file>`. If you need a repository file, use the copy inside your workspace.

If you genuinely need an input that is NOT present in your workspace, do not go looking for it
outside. Report it on its own line in exactly this form, then continue with every independent part
of your task:

    {MISSING_INPUT_TOKEN_FORM}

The driver integrates your lane back into the main checkout after this turn, and collects
everything you write under the submission directory named below. Leaving work outside your
workspace defeats that integration and can corrupt another agent's tree."""


# ---- R2: collection -------------------------------------------------------------------------------


class CollectedSubmission(NamedTuple):
    """One submission's collection outcome, as recorded in the receipt (spec R2.5)."""

    name: str
    source: str
    destination: str
    result: str  # "collected" | "absent" | "failed"
    source_sha256: str | None = None
    reason: str | None = None


#: Receipt status values. `in-progress` is written BEFORE any copy, so a crash mid-collection is
#: distinguishable from a lane that submitted nothing (which has NO receipt at all) and from a
#: completed collection (spec R2.5, A5b).
RECEIPT_IN_PROGRESS = "in-progress"
RECEIPT_COMPLETE = "complete"


def collection_receipt_path(run_dir: Path, item: dict[str, Any], attempt: int) -> Path:
    """`<run_dir>/collections/<NN>-<id6>-attempt-<N>.json`, the attempt-keyed receipt (R2.5).

    ATTEMPT-KEYED, not item-keyed: a retry must not overwrite the record of what the previous attempt
    did or did not submit, or the retention classification in child `92vuf-rav62` would read one attempt's
    outcome as another's.
    """
    return run_dir / "collections" / f"{item_slug(item)}-attempt-{attempt}.json"


def read_collection_receipt(
    run_dir: Path, item: dict[str, Any], attempt: int
) -> dict[str, Any] | None:
    """The receipt for one attempt, or `None` meaning NOT COLLECTED (spec R2.5).

    ABSENCE MEANS NOT COLLECTED and must never be inferred from a file existing somewhere: a
    submission can be present at the driver-side path because a PREVIOUS attempt put it there, and a
    collection can have FAILED after the destination directory was created. The receipt is the only
    authoritative source.
    """
    path = collection_receipt_path(run_dir, item, attempt)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_text(path: Path, text: str) -> None:
    """Replace `path` atomically, so a crash never leaves a half-written register or receipt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _copy_file(source: Path, destination: Path) -> None:
    """COPY (spec R2.2), never move: the lane keeps its own evidence for the R5 retention rules."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_bytes(destination, source.read_bytes())


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


# ---- Companion-mode writable lane staging (companion-bugs Order 03 `34fez-wij12` E-01) ------------------

#: Lane-relative baseline manifest recording pre-turn SHA-256 digests of companion artifacts staged
#: into `lane_root / ".aw" / "records"`. Lives under gitignored `.aw/state/` so companion record
#: routing can distinguish agent-modified or agent-deleted lane copies from untouched staged copies.
COMPANION_STAGED_BASELINE_REL = ".aw/state/companion-staged-baseline.json"


def _parse_companion_staged_baseline_strict(
    lane_root: Path,
) -> tuple[dict[str, str] | None, str | None]:
    """Strictly parse `.aw/state/companion-staged-baseline.json`, failing closed on corruption or symlinks.

    Returns ``(entries_map, None)`` when the baseline is a regular non-symlink JSON object whose
    ``entries`` value is a dict of non-empty string keys and non-empty string values; otherwise
    returns ``(None, error_reason)``.
    """
    root = Path(lane_root)
    baseline_path = root / COMPANION_STAGED_BASELINE_REL
    if baseline_path.is_symlink():
        return None, "baseline manifest is a symlink"
    try:
        root_res = root.resolve()
        _assert_no_symlink_components(root_res, Path(COMPANION_STAGED_BASELINE_REL))
        baseline_path.resolve().relative_to(root_res)
    except (OSError, ValueError):
        return None, "baseline manifest escapes lane or traverses a symlink"
    if not baseline_path.is_file():
        return None, "baseline manifest is not a regular file"
    try:
        raw = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "baseline manifest is unreadable or malformed JSON"
    if not isinstance(raw, dict):
        return None, "baseline manifest is not a JSON object"
    entries = raw.get("entries")
    if not isinstance(entries, dict):
        return None, "baseline manifest lacks a valid entries object"
    parsed: dict[str, str] = {}
    for key, value in entries.items():
        if (
            not isinstance(key, str)
            or not isinstance(value, str)
            or not key.strip()
            or not value.strip()
        ):
            return None, "baseline manifest contains an invalid entry"
        parsed[key] = value
    return parsed, None


def _is_valid_companion_baseline_rel(rel_posix: str) -> str | None:
    """Return normalized relative POSIX path under `.aw/records/`, or None if invalid/escaping."""
    raw_key = rel_posix.replace("\\", "/")
    if not raw_key or not raw_key.strip() or raw_key.startswith("/"):
        return None
    rel_path = Path(raw_key)
    if rel_path.is_absolute() or ".." in rel_path.parts or not rel_path.parts:
        return None
    return rel_path.as_posix()


def read_companion_staged_baseline(lane_root: Path) -> dict[str, str]:
    """Return `{rel_under_records: sha256}` recorded when companion artifacts were staged."""
    path = Path(lane_root) / COMPANION_STAGED_BASELINE_REL
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    entries = raw.get("entries") if isinstance(raw.get("entries"), dict) else raw
    if not isinstance(entries, dict):
        return {}
    return {
        str(k).replace("\\", "/").lstrip("/"): str(v)
        for k, v in entries.items()
        if isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip()
    }


def write_companion_staged_baseline(
    lane_root: Path, entries: Mapping[str, str]
) -> Path:
    """Atomically persist `{rel_under_records: sha256}` under gitignored `.aw/state/`."""
    path = Path(lane_root) / COMPANION_STAGED_BASELINE_REL
    payload = {
        "schema_version": 1,
        "entries": {
            str(k).replace("\\", "/").lstrip("/"): str(v)
            for k, v in sorted(entries.items())
            if str(k).strip() and str(v).strip()
        },
    }
    _atomic_write_text(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def is_external_records_backend(ctx: Any | None) -> bool:
    """Return True when ``ctx`` uses external records storage (``companion`` or stored ``home``).

    Distinguishes a genuinely configured ``home`` / ``clean-delta`` project (matching
    ``project_context.has_stored_records_placement``) from an unconfigured bare repository whose
    ``resolve_project_context`` merely fell through to the built-in ``home`` default while storing
    tracked records in-tree under ``.aw/records/``.
    """
    if ctx is None:
        return False
    backend = getattr(ctx, "records_backend", None)
    if backend == "companion":
        return True
    git_policies = getattr(ctx, "git_policies", None) or {}
    if git_policies.get("records") == "companion-git":
        return True
    if backend == "home":
        if getattr(ctx, "delivery_mode", None) == "clean-delta":
            return True
        provenance = getattr(ctx, "provenance", None)
        if isinstance(provenance, Mapping) and "records_backend" in provenance:
            rec_prov = provenance["records_backend"]
            src = (
                rec_prov.get("source")
                if isinstance(rec_prov, Mapping)
                else getattr(rec_prov, "source", None)
            )
            return src in (
                "explicit_flags",
                "machine_local_binding",
                "project_durable_config",
            )
        return True
    return False


def companion_staged_records_root(lane_root: Path) -> Path | None:
    """Return ``lane_root / ".aw" / "records"`` when ``lane_root`` is an active external-records staged lane.

    Requires all of:
    1. ``.aw/state/companion-staged-baseline.json`` exists in ``lane_root`` (distinguishing an
       active isolated external-records lane from a primary checkout with stale leftover `.aw/records/`),
    2. ``lane_root / ".aw" / "records"`` is a real directory (not a symlink), and
    3. ``lane_root`` resolves to an external records backend (``companion`` or ``home``) whose
       canonical records root is distinct from ``lane_root / ".aw" / "records"``.
    """
    try:
        root = Path(lane_root)
        if not (root / COMPANION_STAGED_BASELINE_REL).is_file():
            return None
        wt_records = root / ".aw" / "records"
        if not wt_records.is_dir() or wt_records.is_symlink():
            return None
        from agent_workflows import project_context

        ctx = project_context.resolve_project_context(target_repo=str(root))
        if not is_external_records_backend(ctx):
            return None
        records_raw = (ctx.logical_roots or {}).get("records")
        if not records_raw:
            return None
        if Path(records_raw).resolve() == wt_records.resolve():
            return None
        return wt_records
    except Exception:
        return None


def _assert_no_symlink_components(base_dir: Path, rel: Path) -> None:
    """Reject any symlink along existing components from `base_dir` through `base_dir / rel`."""
    cur = base_dir
    if cur.is_symlink():
        raise ValueError(f"staging root is a symlink: {cur}")
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"symlink component in lane staging path: {cur}")


def stage_companion_lane_artifact(
    lane_root: Path,
    source_path: Path,
    records_root: Path,
) -> Path:
    """Stage a writable, link-independent copy of a companion artifact inside `lane_root`.

    Copies `source_path` (verified to live strictly under `records_root`, rejecting `..` segments
    and symlink escapes) to `lane_root / ".aw" / "records" / <rel_under_records>` via atomic bytes
    with mode `0644` (never symlink, never hardlink). Leaves `materialize_lane_inputs` untouched as
    the sealed `0444` R5.1a/R5.2 audit snapshot in `.aw/state/lane-inputs/rev-N/`.
    """
    lane_root_path = Path(lane_root)
    source_raw = Path(source_path)
    records_raw = Path(records_root)

    if ".." in source_raw.parts:
        raise ValueError(f"refusing path traversal in source_path: {source_path}")

    records_root_res = records_raw.resolve()
    source_res = source_raw.resolve()
    try:
        rel = source_res.relative_to(records_root_res)
    except ValueError as exc:
        raise ValueError(
            f"source_path {source_path} is outside companion records root {records_root}"
        ) from exc

    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise ValueError(f"invalid companion relative path: {rel}")
    if not source_res.is_file():
        raise FileNotFoundError(
            f"companion source artifact does not exist: {source_path}"
        )

    lane_root_res = lane_root_path.resolve()
    _assert_no_symlink_components(lane_root_res, Path(".aw") / "records" / rel)

    dest_records_root = lane_root_res / ".aw" / "records"
    dest_res_target = dest_records_root / rel
    try:
        dest_res_target.resolve().relative_to(dest_records_root.resolve())
    except ValueError as exc:
        raise ValueError(
            f"staged destination escapes lane records root: {dest_res_target}"
        ) from exc

    payload = source_res.read_bytes()
    dest_res_target.parent.mkdir(parents=True, exist_ok=True)
    if dest_res_target.is_symlink():
        raise ValueError(f"refusing to overwrite symlink in lane: {dest_res_target}")
    _atomic_write_bytes(dest_res_target, payload)
    os.chmod(dest_res_target, 0o644)

    baseline = read_companion_staged_baseline(lane_root_res)
    baseline[rel.as_posix()] = _sha256_file(dest_res_target)

    # Stage companion `meta/<id6>.jsonl` alongside v2 mirror artifacts so in-lane lint,
    # status transitions, and finalize operate on the lane copy without mutating the live
    # companion repo prior to integration.
    meta_id6: str | None = None
    try:
        from agent_workflows import artifact_meta as _am

        meta_id6 = _am.read_mirror_id6(payload.decode("utf-8", errors="replace"))
    except Exception:
        meta_id6 = None
    if not meta_id6:
        try:
            from agent_workflows import artifact_naming as _an

            parts = _an.identity_parts(source_res.name)
            if parts:
                meta_id6 = parts[3]
        except Exception:
            meta_id6 = None
    if meta_id6:
        meta_rel = Path("meta") / f"{meta_id6}.jsonl"
        meta_src = records_root_res / meta_rel
        if meta_src.is_file() and not meta_src.is_symlink():
            try:
                meta_src_res = meta_src.resolve()
                meta_src_res.relative_to(records_root_res)
            except (OSError, ValueError):
                meta_src_res = None
            if meta_src_res is not None and meta_src_res.is_file():
                _assert_no_symlink_components(
                    lane_root_res, Path(".aw") / "records" / meta_rel
                )
                meta_dest = dest_records_root / meta_rel
                meta_dest.parent.mkdir(parents=True, exist_ok=True)
                if not meta_dest.is_symlink():
                    _atomic_write_bytes(meta_dest, meta_src_res.read_bytes())
                    os.chmod(meta_dest, 0o644)
                    baseline[meta_rel.as_posix()] = _sha256_file(meta_dest)

    write_companion_staged_baseline(lane_root_res, baseline)

    return lane_root_path / ".aw" / "records" / rel


def resolve_companion_lane_path(
    lane_root: Path,
    source_path: Path,
    *,
    repo: Path | None = None,
    overwrite: bool = False,
) -> Path | None:
    """Return a lane-local path for a companion-backed artifact, staging it when needed.

    Returns `None` if `source_path` is not under a companion records root. When `overwrite=False`
    and the staged file already exists inside `lane_root / ".aw" / "records" / <rel>`, preserves
    the existing lane copy (so post-turn calls like `collect_lane_submissions` never clobber
    agent edits).
    """
    lane_root_path = Path(lane_root)
    source_raw = Path(source_path)
    if ".." in source_raw.parts:
        return None

    lane_root_res = lane_root_path.resolve()
    source_res = source_raw.resolve()
    try:
        in_lane_rel = source_res.relative_to(lane_root_res)
        return lane_root_path / in_lane_rel
    except ValueError:
        pass

    from agent_workflows import project_context

    candidates: list[Path] = []
    if repo is not None:
        candidates.append(Path(repo))
    candidates.append(lane_root_path)

    seen: set[str] = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        try:
            ctx = project_context.resolve_project_context(target_repo=str(cand))
        except Exception:
            continue
        if not is_external_records_backend(ctx):
            continue
        records_raw = (ctx.logical_roots or {}).get("records")
        if not records_raw:
            try:
                records_root = project_context.project_records_dir(cand)
            except Exception:
                continue
        else:
            records_root = Path(records_raw)
        records_root_res = records_root.resolve()
        try:
            rel = source_res.relative_to(records_root_res)
        except ValueError:
            continue
        if rel.is_absolute() or ".." in rel.parts or not rel.parts:
            continue
        lane_dest = lane_root_path / ".aw" / "records" / rel
        if overwrite:
            return stage_companion_lane_artifact(
                lane_root_path, source_raw, records_root
            )
        if not lane_dest.exists() and source_res.is_file():
            # Never resurrect a companion artifact that was already staged in this lane and then
            # moved or deleted during the turn (e.g. pending/ -> executed/, open/ -> graduated/).
            baseline = read_companion_staged_baseline(lane_root_res)
            if rel.as_posix() not in baseline:
                return stage_companion_lane_artifact(
                    lane_root_path, source_raw, records_root
                )
        _assert_no_symlink_components(lane_root_res, Path(".aw") / "records" / rel)
        return lane_dest
    return None


def _has_symlink_component(base_dir: Path, rel: Path) -> bool:
    """Return True if `base_dir` or any component of `base_dir / rel` is a symlink."""
    if base_dir.is_symlink():
        return True
    cur = base_dir
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return True
    return False


def _walk_external_records_files(
    walk_root: Path,
    records_root_res: Path,
    *,
    allow_top_level_runs: bool,
) -> list[tuple[Path, Path]]:
    """Collect `(resolved_file, rel_under_records_root)` for non-symlink regular files.

    Prunes `.git` at every depth, symlinked directories, directories escaping
    `records_root_res`, and top-level `runs` (only where `dirpath` resolves to
    `records_root_res`) unless `allow_top_level_runs` is True.
    """
    collected: list[tuple[Path, Path]] = []
    for dirpath, dirnames, filenames in os.walk(walk_root, followlinks=False):
        dir_p = Path(dirpath)
        try:
            dir_res = dir_p.resolve()
            dir_res.relative_to(records_root_res)
        except (OSError, ValueError):
            dirnames[:] = []
            continue
        at_records_root = dir_res == records_root_res
        kept_dirs: list[str] = []
        for dirname in sorted(dirnames):
            if dirname == ".git":
                continue
            if at_records_root and dirname == "runs" and not allow_top_level_runs:
                continue
            sub = dir_p / dirname
            if sub.is_symlink():
                continue
            try:
                sub.resolve().relative_to(records_root_res)
            except (OSError, ValueError):
                continue
            kept_dirs.append(dirname)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            fpath = dir_p / fname
            if fpath.is_symlink():
                continue
            try:
                fres = fpath.resolve()
                frel = fres.relative_to(records_root_res)
            except (OSError, ValueError):
                continue
            if not fres.is_file():
                continue
            collected.append((fres, frel))
    return collected


def _make_records_meta_ctx(records_dir: Path, state_dir: Path) -> Any:
    """Build a minimal synthetic context pointing `artifact_meta` at `records_dir`."""
    return type(
        "_ScopeStageMetaCtx",
        (),
        {
            "logical_roots": {
                "records": str(records_dir),
                "state": str(state_dir),
            }
        },
    )()


def _load_plan_scope_paths_raw(
    lane_root: Path,
    plan_path: Path,
    records_root: Path,
    state_root: Path,
    *,
    plan_id: str | None,
) -> Any:
    """Read a plan's declared `scope_paths` from its v2 metadata log or inline text."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import artifact_naming as _an

    plan_text: str | None = None
    if plan_path.is_file():
        try:
            plan_text = plan_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            plan_text = None

    resolved_id6 = (
        plan_id.strip() if isinstance(plan_id, str) and plan_id.strip() else None
    )
    if not resolved_id6 and plan_text is not None:
        try:
            resolved_id6 = _am.read_mirror_id6(plan_text)
        except Exception:
            resolved_id6 = None
    if not resolved_id6:
        try:
            parts = _an.identity_parts(plan_path.name)
            if parts:
                resolved_id6 = parts[3]
        except Exception:
            resolved_id6 = None

    if resolved_id6:
        meta_contexts: list[Any] = []
        staged_root = companion_staged_records_root(lane_root)
        plan_under_staged = False
        if staged_root is not None:
            try:
                plan_path.resolve().relative_to(staged_root.resolve())
                plan_under_staged = True
            except (OSError, ValueError):
                plan_under_staged = False
        if (
            plan_under_staged
            and staged_root is not None
            and (staged_root / "meta" / f"{resolved_id6}.jsonl").is_file()
        ):
            meta_contexts.append(
                _make_records_meta_ctx(staged_root, lane_root / ".aw" / "state")
            )
        meta_contexts.append(_make_records_meta_ctx(records_root, state_root))

        for meta_ctx in meta_contexts:
            try:
                with _am.ephemeral_if_uninitialized(), _am.force_in_memory_cache():
                    st = _am.read(resolved_id6, project_context=meta_ctx)
            except Exception:
                continue
            raw_val = st.fields.get("scope_paths")
            if raw_val is not None and raw_val != "" and raw_val != []:
                return raw_val
            break

    if plan_text is not None:
        try:
            text_state = _am.read_text(plan_text, record_type="ipd")
            return text_state.fields.get("scope_paths")
        except Exception:
            return None
    return None


def _normalize_scope_paths_entries(raw_scope: Any) -> list[str]:
    """Normalize raw `scope_paths` metadata into candidate entry strings.

    Checks `ipd_schema.is_todo_scope_placeholder`, converts non-string sequences to a
    comma-separated string for `ipd_schema.parse_scope_paths`, and returns the parsed
    entries without aborting valid sibling entries when `parse_scope_paths` reports
    per-entry errors.
    """
    from agent_workflows import ipd_schema as _ipd_schema

    if raw_scope is None:
        return []
    if _ipd_schema.is_todo_scope_placeholder(raw_scope):
        return []
    if isinstance(raw_scope, str):
        raw_str = raw_scope
    elif isinstance(raw_scope, Sequence):
        raw_str = ", ".join(
            elem.strip() for elem in raw_scope if isinstance(elem, str) and elem.strip()
        )
    else:
        return []
    if not raw_str.strip():
        return []
    paths, is_grandfathered, _errors = _ipd_schema.parse_scope_paths(raw_str)
    if is_grandfathered or not paths:
        return []
    return list(paths)


def stage_companion_scope_paths(
    lane_root: Path,
    plan_path: Path,
    *,
    repo: Path | None = None,
    plan_id: str | None = None,
    scope_paths: Sequence[str] | None = None,
) -> tuple[Path, ...]:
    """Stage external-records `.aw/records/...` entries from a plan's `Scope-Paths`.

    Resolves logical `.aw/records/...` exact paths, directories, and globs against the
    external records root (`companion` or configured `home` / `clean-delta`) and stages
    each existing non-symlink regular file into `lane_root / ".aw" / "records" / ...`
    via `resolve_companion_lane_path(..., overwrite=False)`.

    Skips non-record entries, `.git` directories at any depth, top-level `runs` (unless
    explicitly targeted), unmatched globs, nonexistent literal paths, `..` traversal
    paths, and source-side symlinks without crashing or escaping containment. Lane-side
    containment `ValueError` exceptions from `resolve_companion_lane_path` propagate
    fail-closed. Returns a deterministic sorted tuple of staged lane files currently
    present (`staged.is_file()`), or `()` for non-external backends.
    """
    from agent_workflows import ipd_lifecycle as _ipd_lifecycle
    from agent_workflows import project_context

    lane_root_path = Path(lane_root)
    plan_path_obj = Path(plan_path)

    candidates: list[Path] = []
    if repo is not None:
        candidates.append(Path(repo))
    candidates.append(lane_root_path)

    records_root: Path | None = None
    state_root: Path | None = None
    seen: set[str] = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        try:
            ctx = project_context.resolve_project_context(target_repo=str(cand))
        except Exception:
            continue
        if not is_external_records_backend(ctx):
            continue
        records_raw = (ctx.logical_roots or {}).get("records")
        if not records_raw:
            try:
                records_root = project_context.project_records_dir(cand)
            except Exception:
                continue
        else:
            records_root = Path(records_raw)
        state_raw = (ctx.logical_roots or {}).get("state")
        state_root = Path(state_raw) if state_raw else records_root.parent / "state"
        break

    if records_root is None:
        return ()
    if records_root.is_symlink() or not records_root.is_dir():
        return ()
    try:
        records_root_res = records_root.resolve()
        lane_root_res = lane_root_path.resolve()
    except OSError:
        return ()

    lane_aw_dir = lane_root_res / ".aw"
    lane_records_dir = lane_aw_dir / "records"
    if not lane_aw_dir.is_symlink() and not lane_records_dir.is_symlink():
        try:
            if records_root_res == lane_records_dir.resolve():
                return ()
        except OSError:
            return ()

    raw_scope: Any = (
        scope_paths
        if scope_paths is not None
        else _load_plan_scope_paths_raw(
            lane_root_path,
            plan_path_obj,
            records_root_res,
            state_root or (records_root_res.parent / "state"),
            plan_id=plan_id,
        )
    )
    entries = _normalize_scope_paths_entries(raw_scope)
    if not entries:
        return ()

    matched: dict[str, Path] = {}
    for raw_entry in entries:
        norm = raw_entry.strip().replace("\\", "/")
        while norm.startswith("./"):
            norm = norm[2:]
        if not norm or "\x00" in norm:
            continue
        if (
            norm.startswith("/")
            or bool(_WIN_DRIVE_PREFIX_RE.match(norm))
            or (len(norm) >= 2 and norm[1] == ":")
        ):
            continue
        if any(seg == ".." for seg in norm.split("/")):
            continue

        if norm in (".aw/records", ".aw/records/"):
            rel_pattern = ""
        elif norm.startswith(".aw/records/"):
            rel_pattern = norm[len(".aw/records/") :]
        else:
            continue

        if any(seg == ".git" for seg in rel_pattern.split("/")):
            continue

        rel_stripped = rel_pattern.lstrip("/")
        explicitly_targets_runs = rel_stripped == "runs" or rel_stripped.startswith(
            "runs/"
        )
        is_glob = any(ch in rel_pattern for ch in ("*", "?", "["))

        if not is_glob:
            rel_clean = rel_pattern.strip("/")
            if not rel_clean:
                for fres, frel in _walk_external_records_files(
                    records_root_res,
                    records_root_res,
                    allow_top_level_runs=explicitly_targets_runs,
                ):
                    matched[frel.as_posix()] = fres
                continue

            rel_parts = tuple(seg for seg in rel_clean.split("/") if seg and seg != ".")
            if not rel_parts or any(seg in ("..", ".git") for seg in rel_parts):
                continue
            rel_obj = Path(*rel_parts)
            if _has_symlink_component(records_root_res, rel_obj):
                continue
            candidate = records_root_res / rel_obj
            try:
                cand_res = candidate.resolve()
                cand_rel = cand_res.relative_to(records_root_res)
            except (OSError, ValueError):
                continue
            if candidate.is_file() and not candidate.is_symlink():
                matched[cand_rel.as_posix()] = cand_res
            elif candidate.is_dir() and not candidate.is_symlink():
                for fres, frel in _walk_external_records_files(
                    cand_res,
                    records_root_res,
                    allow_top_level_runs=explicitly_targets_runs,
                ):
                    matched[frel.as_posix()] = fres
            continue

        raw_parts = [seg for seg in rel_pattern.split("/") if seg and seg != "."]
        if not raw_parts or any(seg in ("..", ".git") for seg in raw_parts):
            continue
        prefix_parts: list[str] = []
        for seg in raw_parts:
            if any(ch in seg for ch in ("*", "?", "[")):
                break
            prefix_parts.append(seg)
        if prefix_parts:
            prefix_rel = Path(*prefix_parts)
            if _has_symlink_component(records_root_res, prefix_rel):
                continue
            walk_root = records_root_res / prefix_rel
        else:
            walk_root = records_root_res
        if walk_root.is_symlink() or not walk_root.is_dir():
            continue
        try:
            walk_root_res = walk_root.resolve()
            walk_root_res.relative_to(records_root_res)
        except (OSError, ValueError):
            continue

        norm_for_match = f".aw/records/{'/'.join(raw_parts)}"
        if rel_pattern.endswith("/"):
            norm_for_match += "/"
        for fres, frel in _walk_external_records_files(
            walk_root_res,
            records_root_res,
            allow_top_level_runs=explicitly_targets_runs,
        ):
            logical_path = f".aw/records/{frel.as_posix()}"
            if _ipd_lifecycle._scope_match(logical_path, norm_for_match):
                matched[frel.as_posix()] = fres

    staged_paths: list[Path] = []
    for rel_key in sorted(matched):
        staged = resolve_companion_lane_path(
            lane_root_path,
            matched[rel_key],
            repo=repo,
            overwrite=False,
        )
        if staged is not None and staged.is_file():
            staged_paths.append(staged)
    return tuple(staged_paths)


# ---- Gitignored main-checkout local_inputs lane staging (fixisolrunner Order 02 `32gob-zos43` E-01) ---

#: Lane-relative manifest recording SHA-256 digests of gitignored main-checkout files declared in
#: `local_inputs` and copied into the lane before worker launch. Lives under gitignored `.aw/state/`
#: so `driver_written_lane_paths` can account for untouched staged copies while preserving any
#: worker-modified file during `inventory_lane` teardown.
LOCAL_INPUTS_MANIFEST_REL = ".aw/state/local-inputs-staged.json"


class LocalInputsStagingResult(NamedTuple):
    """Outcome of staging declared `local_inputs` from the main checkout into a lane worktree."""

    staged: tuple[str, ...]
    missing: tuple[str, ...]
    invalid: tuple[str, ...]
    manifest_path: Path | None
    digests: dict[str, str]


def _normalize_local_input_rel(raw: str) -> str:
    norm = raw.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def read_local_inputs_manifest(lane_root: Path | str) -> dict[str, str]:
    """Return `{repo_rel: sha256}` from `.aw/state/local-inputs-staged.json`, or `{}` if absent/invalid."""
    from agent_workflows import ipd_schema as _ipd_schema

    root = Path(lane_root)
    path = root / LOCAL_INPUTS_MANIFEST_REL
    if not path.is_file() or path.is_symlink():
        return {}
    try:
        root_res = root.resolve()
        _assert_no_symlink_components(root_res, Path(LOCAL_INPUTS_MANIFEST_REL))
        path.resolve().relative_to(root_res)
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    inputs = raw.get("inputs")
    if not isinstance(inputs, dict):
        return {}
    result: dict[str, str] = {}
    for k, v in inputs.items():
        if not isinstance(k, str) or not isinstance(v, str):
            continue
        digest = v.strip()
        if not digest:
            continue
        if _ipd_schema.validate_local_input_path(k) is not None:
            continue
        rel = _normalize_local_input_rel(k)
        if rel:
            result[rel] = digest
    return result


def validate_local_inputs_sources(
    repo: Path, local_inputs: Sequence[str]
) -> tuple[list[str], list[str], list[str]]:
    """Validate `local_inputs` declarations against `repo` without modifying any files.

    Returns ``(valid_rels, missing_rels, invalid_rels)``. Each entry is checked with
    ``ipd_schema.validate_local_input_path``, no-symlink traversal under ``repo``, resolved
    containment inside ``repo``, and existence as a non-symlink regular file.
    """
    from agent_workflows import ipd_schema as _ipd_schema

    repo_res = Path(repo).resolve()
    valid_rels: list[str] = []
    missing_rels: list[str] = []
    invalid_rels: list[str] = []
    seen: set[str] = set()

    for raw in local_inputs:
        if not isinstance(raw, str):
            invalid_rels.append(str(raw))
            continue
        if _ipd_schema.validate_local_input_path(raw) is not None:
            invalid_rels.append(raw)
            continue
        rel = _normalize_local_input_rel(raw)
        if rel in seen:
            continue
        seen.add(rel)
        rel_path = Path(rel)
        try:
            _assert_no_symlink_components(repo_res, rel_path)
        except (OSError, ValueError):
            invalid_rels.append(rel)
            continue
        src = repo_res / rel_path
        try:
            src_res = src.resolve()
            src_res.relative_to(repo_res)
        except (OSError, ValueError):
            invalid_rels.append(rel)
            continue
        if src.is_symlink():
            invalid_rels.append(rel)
            continue
        if not src.exists():
            missing_rels.append(rel)
            continue
        if not src.is_file():
            invalid_rels.append(rel)
            continue
        valid_rels.append(rel)

    return valid_rels, missing_rels, invalid_rels


def stage_local_inputs(
    lane_root: Path, repo: Path, local_inputs: Sequence[str]
) -> LocalInputsStagingResult:
    """Copy declared `local_inputs` from `repo` into `lane_root` in two strict phases.

    Phase 1 validates every source and destination path before writing anything so partial
    failures leave zero files written in `lane_root`. Refuses any path that is git-tracked in
    `lane_root` or pre-exists outside the staging manifest, while preserving any previously staged
    file whose SHA-256 differs from the manifest (worker-modified).

    Phase 2 copies every non-preserved file atomically (never hardlink or symlink, mode `0444`)
    and atomically writes `.aw/state/local-inputs-staged.json` with SHA-256 digests.
    """
    if not local_inputs:
        return LocalInputsStagingResult(
            staged=(),
            missing=(),
            invalid=(),
            manifest_path=None,
            digests={},
        )

    lane_path = Path(lane_root)
    repo_path = Path(repo)
    valid_rels, missing_rels, invalid_rels = validate_local_inputs_sources(
        repo_path, local_inputs
    )

    if lane_path.is_symlink() or not lane_path.is_dir():
        invalid_rels.extend(r for r in valid_rels if r not in invalid_rels)
        return LocalInputsStagingResult(
            staged=(),
            missing=tuple(missing_rels),
            invalid=tuple(invalid_rels),
            manifest_path=None,
            digests={},
        )

    lane_res = lane_path.resolve()
    try:
        _assert_no_symlink_components(lane_res, Path(LOCAL_INPUTS_MANIFEST_REL))
        (lane_res / LOCAL_INPUTS_MANIFEST_REL).resolve().relative_to(lane_res)
    except (OSError, ValueError):
        invalid_rels.append(LOCAL_INPUTS_MANIFEST_REL)

    existing_manifest = read_local_inputs_manifest(lane_res)

    tracked_set: set[str] = set()
    if valid_rels:
        rc_tr, out_tr, _err_tr = runner_shared._run_git(
            lane_res, ["ls-files", "-z", "--", *valid_rels]
        )
        if rc_tr == 0 and out_tr:
            tracked_set = {
                tok.replace("\\", "/") for tok in out_tr.split("\x00") if tok
            }

    preserve_modified: dict[str, str] = {}
    stageable_rels: list[str] = []

    for rel in valid_rels:
        if rel == LOCAL_INPUTS_MANIFEST_REL:
            invalid_rels.append(rel)
            continue
        rel_path = Path(rel)
        try:
            _assert_no_symlink_components(lane_res, rel_path)
            dst = lane_res / rel_path
            dst.resolve().relative_to(lane_res)
        except (OSError, ValueError):
            invalid_rels.append(rel)
            continue
        if rel in tracked_set:
            invalid_rels.append(rel)
            continue
        if dst.is_symlink():
            invalid_rels.append(rel)
            continue
        if dst.exists():
            if not dst.is_file():
                invalid_rels.append(rel)
                continue
            if rel not in existing_manifest:
                invalid_rels.append(rel)
                continue
            try:
                cur_sha = _sha256_file(dst)
            except OSError:
                invalid_rels.append(rel)
                continue
            if cur_sha != existing_manifest[rel]:
                preserve_modified[rel] = existing_manifest[rel]
        stageable_rels.append(rel)

    if missing_rels or invalid_rels:
        return LocalInputsStagingResult(
            staged=(),
            missing=tuple(missing_rels),
            invalid=tuple(invalid_rels),
            manifest_path=None,
            digests={},
        )

    # Phase 2: all entries verified; copy atomically and write manifest.
    repo_res = repo_path.resolve()
    digests: dict[str, str] = dict(existing_manifest)
    staged_rels: list[str] = []

    for rel in stageable_rels:
        if rel in preserve_modified:
            digests[rel] = preserve_modified[rel]
            staged_rels.append(rel)
            continue
        src = repo_res / rel
        dst = lane_res / rel
        payload = src.read_bytes()
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            with contextlib.suppress(OSError):
                os.chmod(dst, 0o600)
        _atomic_write_bytes(dst, payload)
        os.chmod(dst, SEALED_FILE_MODE)
        digests[rel] = _sha256_file(dst)
        staged_rels.append(rel)

    manifest_path = lane_res / LOCAL_INPUTS_MANIFEST_REL
    manifest_payload = {
        "schema_version": 1,
        "inputs": dict(sorted(digests.items())),
    }
    _atomic_write_text(
        manifest_path, json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n"
    )
    return LocalInputsStagingResult(
        staged=tuple(staged_rels),
        missing=(),
        invalid=(),
        manifest_path=manifest_path,
        digests=dict(digests),
    )


# ---- Set-shared baselines staging & promotion (planfambls Order 01 `65raf-qok76` E-01) -------------

#: Subdirectory name under repository control state for Set-shared baselines.
SET_BASELINES_DIR_NAME = "set-baselines"

#: Lane-relative prefix where Set-shared baselines are staged and written.
SET_BASELINES_REL_PREFIX = ".aw/state/set-baselines"

#: Lane-relative manifest recording SHA-256 digests of pre-staged Set baselines.
SET_BASELINES_MANIFEST_REL = ".aw/state/set-baselines-staged.json"

#: Lane-relative manifest recording promoted Set baselines, conflicts, and invalid paths.
SET_BASELINES_PROMOTED_MANIFEST_REL = ".aw/state/set-baselines-promoted.json"

_SET_BASELINE_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class SetBaselinesStagingResult(NamedTuple):
    """Outcome of staging Set-shared baselines into an isolated lane worktree."""

    set_id: str
    staged: tuple[str, ...]
    invalid: tuple[str, ...]
    manifest_path: Path | None
    digests: dict[str, str]


class SetBaselinesPromotionResult(NamedTuple):
    """Outcome of promoting newly written Set baselines from an integrated lane."""

    set_id: str
    promoted: tuple[str, ...]
    skipped_unchanged: tuple[str, ...]
    conflicts: tuple[str, ...]
    invalid: tuple[str, ...]
    manifest_path: Path | None
    digests: dict[str, str]


def validate_set_baseline_id(set_id: str | None) -> str | None:
    """Validate and normalize a single-segment Set identifier for baseline storage.

    Strips surrounding whitespace and rejects empty strings, NUL or control characters,
    path separators (`/` or `\\`), `.` and `..`, Windows drive prefixes, and `.git`
    (case-insensitive). Returns the normalized single-segment `set_id` or `None`.
    """
    if not isinstance(set_id, str):
        return None
    cleaned = set_id.strip()
    if not cleaned:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        return None
    if "/" in cleaned or "\\" in cleaned:
        return None
    if cleaned in (".", ".."):
        return None
    if _SET_BASELINE_DRIVE_RE.match(cleaned):
        return None
    if cleaned.lower() == ".git":
        return None
    return cleaned


def set_baselines_shared_dir(repo: Path | str, set_id: str) -> Path:
    """Return the shared Set baselines directory routed via `ipd_lifecycle.control_state_dir`."""
    valid_set_id = validate_set_baseline_id(set_id)
    if valid_set_id is None:
        raise ValueError(f"invalid set baseline id: {set_id!r}")
    from agent_workflows import ipd_lifecycle as _ipd_lifecycle

    return _ipd_lifecycle.control_state_dir(repo, SET_BASELINES_DIR_NAME, valid_set_id)


def set_baselines_lane_rel(set_id: str) -> str:
    """Return the lane-relative POSIX directory path `.aw/state/set-baselines/<set_id>`."""
    valid_set_id = validate_set_baseline_id(set_id)
    if valid_set_id is None:
        raise ValueError(f"invalid set baseline id: {set_id!r}")
    return f"{SET_BASELINES_REL_PREFIX}/{valid_set_id}"


def _normalize_set_baseline_lane_rel(raw: str, valid_set_id: str) -> str | None:
    """Validate and normalize a lane-relative POSIX key strictly under `.aw/state/set-baselines/<set_id>/`."""
    if not isinstance(raw, str):
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.startswith("/") or s.startswith("\\"):
        return None
    if _SET_BASELINE_DRIVE_RE.match(s):
        return None
    norm = s.replace("\\", "/")
    if norm.startswith("/"):
        return None
    parts = norm.split("/")
    for part in parts:
        if not part or part in (".", "..") or part.lower() == ".git":
            return None
    rejoined = "/".join(parts)
    prefix = f"{SET_BASELINES_REL_PREFIX}/{valid_set_id}/"
    if not rejoined.startswith(prefix) or len(rejoined) <= len(prefix):
        return None
    return rejoined


def _assert_shared_dir_no_symlinks(
    repo: Path | str, valid_set_id: str, shared_root: Path
) -> None:
    """Reject any symlink component from the control-state anchor down through `shared_root`."""
    from agent_workflows import ipd_lifecycle as _ipd_lifecycle

    repo_path = Path(repo)
    home_root = _ipd_lifecycle.home_state_project_root(repo_path)
    if home_root is not None:
        anchor = home_root
        rel = Path("state") / SET_BASELINES_DIR_NAME / valid_set_id
    else:
        anchor = repo_path
        rel = Path(".aw") / "state" / SET_BASELINES_DIR_NAME / valid_set_id

    if anchor.is_symlink():
        raise ValueError(f"shared baseline anchor is a symlink: {anchor}")
    if anchor.exists():
        anchor_res = anchor.resolve()
        _assert_no_symlink_components(anchor_res, rel)
    else:
        cur = anchor
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f"symlink component in shared baseline path: {cur}")
    if shared_root.is_symlink():
        raise ValueError(f"shared baseline directory is a symlink: {shared_root}")


def _read_set_baselines_manifest_raw(
    lane_root: Path | str, manifest_rel: str
) -> tuple[str, dict[str, Any]] | None:
    """Read and validate a Set baselines manifest JSON file inside `lane_root`."""
    root = Path(lane_root)
    path = root / manifest_rel
    if not path.is_file() or path.is_symlink():
        return None
    try:
        root_res = root.resolve()
        _assert_no_symlink_components(root_res, Path(manifest_rel))
        path.resolve().relative_to(root_res)
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    valid_set_id = validate_set_baseline_id(raw.get("set_id"))
    if valid_set_id is None:
        return None
    return valid_set_id, raw


def read_set_baselines_manifest_set_id(lane_root: Path | str) -> str | None:
    """Return the validated `set_id` from `.aw/state/set-baselines-staged.json`, or `None`."""
    parsed = _read_set_baselines_manifest_raw(lane_root, SET_BASELINES_MANIFEST_REL)
    if parsed is None:
        return None
    return parsed[0]


def read_set_baselines_manifest(lane_root: Path | str) -> dict[str, str]:
    """Return `{lane_rel: sha256}` from `.aw/state/set-baselines-staged.json`, or `{}` if absent/invalid."""
    parsed = _read_set_baselines_manifest_raw(lane_root, SET_BASELINES_MANIFEST_REL)
    if parsed is None:
        return {}
    valid_set_id, raw = parsed
    files = raw.get("files")
    if not isinstance(files, dict):
        return {}
    result: dict[str, str] = {}
    for k, v in files.items():
        if not isinstance(k, str) or not isinstance(v, str):
            continue
        digest = v.strip()
        if not digest:
            continue
        norm = _normalize_set_baseline_lane_rel(k, valid_set_id)
        if norm is not None:
            result[norm] = digest
    return result


def read_set_baselines_promoted_manifest(
    lane_root: Path | str,
) -> tuple[dict[str, str], tuple[str, ...]]:
    """Return `(promoted_digests, conflict_and_invalid_paths)` from `.aw/state/set-baselines-promoted.json`."""
    parsed = _read_set_baselines_manifest_raw(
        lane_root, SET_BASELINES_PROMOTED_MANIFEST_REL
    )
    if parsed is None:
        return {}, ()
    valid_set_id, raw = parsed
    promoted_raw = raw.get("promoted")
    promoted: dict[str, str] = {}
    if isinstance(promoted_raw, dict):
        for k, v in promoted_raw.items():
            if not isinstance(k, str) or not isinstance(v, str):
                continue
            digest = v.strip()
            if not digest:
                continue
            norm = _normalize_set_baseline_lane_rel(k, valid_set_id)
            if norm is not None:
                promoted[norm] = digest

    flagged: set[str] = set()
    for field_name in ("conflicts", "invalid"):
        entries = raw.get(field_name)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, str):
                continue
            norm = _normalize_set_baseline_lane_rel(entry, valid_set_id)
            if norm is not None:
                flagged.add(norm)
    return promoted, tuple(sorted(flagged))


def _walk_regular_baseline_files(
    root_dir: Path, valid_set_id: str
) -> tuple[list[tuple[Path, str, str]], list[str]]:
    """Deterministically walk `root_dir`, returning `(regular_entries, invalid_lane_rels)`.

    Refuses symlinks (files and directories), non-regular files, `.git` segments, and resolved
    paths outside `root_dir.resolve()`.
    """
    root_res = root_dir.resolve()
    entries: list[tuple[Path, str, str]] = []
    invalid: list[str] = []

    def _walk(cur_dir: Path) -> None:
        try:
            children = sorted(cur_dir.iterdir(), key=lambda p: p.name)
        except OSError:
            rel_d = cur_dir.relative_to(root_dir).as_posix()
            bad_rel = (
                f"{SET_BASELINES_REL_PREFIX}/{valid_set_id}/{rel_d}"
                if rel_d != "."
                else set_baselines_lane_rel(valid_set_id)
            )
            invalid.append(bad_rel)
            return
        for child in children:
            rel_posix = child.relative_to(root_dir).as_posix()
            lane_rel = f"{SET_BASELINES_REL_PREFIX}/{valid_set_id}/{rel_posix}"
            if (
                child.name.lower() == ".git"
                or _normalize_set_baseline_lane_rel(lane_rel, valid_set_id) is None
            ):
                invalid.append(lane_rel)
                continue
            if child.is_symlink():
                invalid.append(lane_rel)
                continue
            try:
                child.resolve().relative_to(root_res)
                st = child.lstat()
            except (OSError, ValueError):
                invalid.append(lane_rel)
                continue
            if stat.S_ISDIR(st.st_mode):
                _walk(child)
            elif stat.S_ISREG(st.st_mode):
                entries.append((child, rel_posix, lane_rel))
            else:
                invalid.append(lane_rel)

    _walk(root_dir)
    return entries, invalid


@contextlib.contextmanager
def _set_baselines_lock(
    repo: Path | str, valid_set_id: str, *, timeout: float = 30.0
) -> Iterator[None]:
    """Acquire a per-Set advisory lock via `platform_lock` polling, degrading gracefully on failure."""
    from agent_workflows import ipd_lifecycle as _ipd_lifecycle
    from agent_workflows import platform_lock as _platform_lock

    lock_path = _ipd_lifecycle.control_state_dir(
        repo, "locks", f"set-baselines-{valid_set_id}.lock"
    )
    handle: Any = None
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + float(timeout)
        poll_interval = 0.01
        while True:
            try:
                handle = _platform_lock.acquire(lock_path)
                break
            except _platform_lock.LockBusy:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(poll_interval, remaining))
                poll_interval = min(poll_interval * 1.5, 0.05)
    except OSError:
        handle = None

    try:
        yield
    finally:
        if handle is not None:
            with contextlib.suppress(Exception):
                handle.release()


def stage_set_baselines(
    lane_root: Path, repo: Path, set_id: str
) -> SetBaselinesStagingResult:
    """Stage Set-shared baselines from `set_baselines_shared_dir(repo, set_id)` into `lane_root`.

    Operates in two strict phases:
    - Phase 1 validates `set_id`, `lane_root`, `.aw/state/set-baselines-staged.json`, the shared
      store, every source entry, and every lane destination before writing anything. Refuses
      symlinks, non-regular files, path escapes, and git-tracked destinations with zero writes.
    - Phase 2 copies regular files atomically as link-independent read-only (`0444`) files and
      atomically writes `.aw/state/set-baselines-staged.json`. On retry, preserves both
      worker-modified pre-staged files (retaining the prior manifest digest) and worker-created
      files absent from the prior manifest (omitting them from both the staged manifest and
      `result.staged`).
    """
    valid_set_id = validate_set_baseline_id(set_id)
    if valid_set_id is None:
        return SetBaselinesStagingResult(
            set_id=str(set_id),
            staged=(),
            invalid=(str(set_id),),
            manifest_path=None,
            digests={},
        )

    lane_base_rel = set_baselines_lane_rel(valid_set_id)
    lane_path = Path(lane_root)
    if lane_path.is_symlink() or not lane_path.is_dir():
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    lane_res = lane_path.resolve()
    try:
        _assert_no_symlink_components(lane_res, Path(SET_BASELINES_MANIFEST_REL))
        (lane_res / SET_BASELINES_MANIFEST_REL).resolve().relative_to(lane_res)
    except (OSError, ValueError):
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(SET_BASELINES_MANIFEST_REL,),
            manifest_path=None,
            digests={},
        )

    shared_root = set_baselines_shared_dir(repo, valid_set_id)
    try:
        _assert_shared_dir_no_symlinks(repo, valid_set_id, shared_root)
    except (OSError, ValueError):
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    if not shared_root.exists():
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(),
            manifest_path=None,
            digests={},
        )
    if not shared_root.is_dir():
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    # Phase 1: validate all source and destination paths before writing anything.
    source_entries, invalid_rels = _walk_regular_baseline_files(
        shared_root, valid_set_id
    )

    try:
        _assert_no_symlink_components(lane_res, Path(lane_base_rel))
        (lane_res / lane_base_rel).resolve().relative_to(lane_res)
    except (OSError, ValueError):
        invalid_rels.append(lane_base_rel)

    tracked_set: set[str] = set()
    if source_entries:
        rc_tr, out_tr, _err_tr = runner_shared._run_git(
            lane_res,
            ["ls-files", "-z", "--", *[lr for _src, _rp, lr in source_entries]],
        )
        if rc_tr == 0 and out_tr:
            tracked_set = {
                tok.replace("\\", "/") for tok in out_tr.split("\x00") if tok
            }

    existing_manifest = read_set_baselines_manifest(lane_res)
    preserve_modified: dict[str, str] = {}
    preserve_untracked: set[str] = set()
    stageable: list[tuple[Path, str]] = []

    for src, _rel_posix, lane_rel in source_entries:
        rel_path = Path(lane_rel)
        try:
            _assert_no_symlink_components(lane_res, rel_path)
            dst = lane_res / rel_path
            dst.resolve().relative_to(lane_res)
        except (OSError, ValueError):
            invalid_rels.append(lane_rel)
            continue
        if lane_rel in tracked_set:
            invalid_rels.append(lane_rel)
            continue
        if dst.is_symlink():
            invalid_rels.append(lane_rel)
            continue
        if dst.exists():
            try:
                dst_st = dst.lstat()
            except OSError:
                invalid_rels.append(lane_rel)
                continue
            if not stat.S_ISREG(dst_st.st_mode):
                invalid_rels.append(lane_rel)
                continue
            if lane_rel in existing_manifest:
                try:
                    cur_sha = _sha256_file(dst)
                except OSError:
                    invalid_rels.append(lane_rel)
                    continue
                if cur_sha != existing_manifest[lane_rel]:
                    preserve_modified[lane_rel] = existing_manifest[lane_rel]
            else:
                preserve_untracked.add(lane_rel)
        stageable.append((src, lane_rel))

    if invalid_rels:
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=tuple(dict.fromkeys(invalid_rels)),
            manifest_path=None,
            digests={},
        )

    if not stageable:
        return SetBaselinesStagingResult(
            set_id=valid_set_id,
            staged=(),
            invalid=(),
            manifest_path=None,
            digests={},
        )

    # Phase 2: copy regular files atomically as read-only (0444) and write manifest.
    digests: dict[str, str] = dict(existing_manifest)
    staged_rels: list[str] = []

    for src, lane_rel in stageable:
        if lane_rel in preserve_untracked:
            # Case (b): worker-created file absent from prior manifest; preserve untouched
            # and omit from both staged manifest and `result.staged`.
            continue
        if lane_rel in preserve_modified:
            # Case (a): worker-modified pre-staged file; skip overwrite and retain prior digest.
            digests[lane_rel] = preserve_modified[lane_rel]
            staged_rels.append(lane_rel)
            continue
        dst = lane_res / lane_rel
        payload = src.read_bytes()
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            with contextlib.suppress(OSError):
                os.chmod(dst, 0o600)
        _atomic_write_bytes(dst, payload)
        os.chmod(dst, SEALED_FILE_MODE)
        digests[lane_rel] = _sha256_file(dst)
        staged_rels.append(lane_rel)

    manifest_path: Path | None = None
    if digests:
        manifest_path = lane_res / SET_BASELINES_MANIFEST_REL
        manifest_payload = {
            "schema_version": 1,
            "set_id": valid_set_id,
            "files": dict(sorted(digests.items())),
        }
        _atomic_write_text(
            manifest_path,
            json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n",
        )

    return SetBaselinesStagingResult(
        set_id=valid_set_id,
        staged=tuple(staged_rels),
        invalid=(),
        manifest_path=manifest_path,
        digests=dict(digests),
    )


def promote_set_baselines(
    lane_root: Path, repo: Path, set_id: str
) -> SetBaselinesPromotionResult:
    """Promote newly created regular files under `.aw/state/set-baselines/<set_id>/` to the Set store.

    Write-once semantics under a per-Set advisory lock:
    - Unchanged pre-staged files are skipped (`skipped_unchanged`).
    - Modified pre-staged files are recorded in `conflicts` without overwriting the shared store.
    - Newly created regular files copy atomically (`0644`) into `set_baselines_shared_dir`.
    - Existing destination with identical SHA-256 succeeds idempotently (`promoted`); different
      SHA-256 is recorded in `conflicts` without mutating the shared file.
    - Symlinks, non-regular files, path escapes, and git-tracked paths are recorded in `invalid`.
    - Writes `.aw/state/set-baselines-promoted.json` atomically whenever any file was promoted,
      conflicted, or marked invalid.
    """
    valid_set_id = validate_set_baseline_id(set_id)
    if valid_set_id is None:
        return SetBaselinesPromotionResult(
            set_id=str(set_id),
            promoted=(),
            skipped_unchanged=(),
            conflicts=(),
            invalid=(str(set_id),),
            manifest_path=None,
            digests={},
        )

    lane_base_rel = set_baselines_lane_rel(valid_set_id)
    lane_path = Path(lane_root)
    if lane_path.is_symlink() or not lane_path.is_dir():
        return SetBaselinesPromotionResult(
            set_id=valid_set_id,
            promoted=(),
            skipped_unchanged=(),
            conflicts=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    lane_res = lane_path.resolve()
    try:
        _assert_no_symlink_components(lane_res, Path(lane_base_rel))
        lane_dir = lane_res / lane_base_rel
        lane_dir.resolve().relative_to(lane_res)
    except (OSError, ValueError):
        return SetBaselinesPromotionResult(
            set_id=valid_set_id,
            promoted=(),
            skipped_unchanged=(),
            conflicts=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    if not lane_dir.exists():
        return SetBaselinesPromotionResult(
            set_id=valid_set_id,
            promoted=(),
            skipped_unchanged=(),
            conflicts=(),
            invalid=(),
            manifest_path=None,
            digests={},
        )
    if not lane_dir.is_dir():
        return SetBaselinesPromotionResult(
            set_id=valid_set_id,
            promoted=(),
            skipped_unchanged=(),
            conflicts=(),
            invalid=(lane_base_rel,),
            manifest_path=None,
            digests={},
        )

    promoted: list[str] = []
    skipped_unchanged: list[str] = []
    conflicts: list[str] = []
    invalid: list[str] = []
    digests: dict[str, str] = {}

    with _set_baselines_lock(repo, valid_set_id):
        shared_root = set_baselines_shared_dir(repo, valid_set_id)
        shared_root_valid = True
        try:
            _assert_shared_dir_no_symlinks(repo, valid_set_id, shared_root)
            if shared_root.exists() and not shared_root.is_dir():
                shared_root_valid = False
        except (OSError, ValueError):
            shared_root_valid = False

        staged_manifest = read_set_baselines_manifest(lane_res)
        lane_entries, walk_invalid = _walk_regular_baseline_files(
            lane_dir, valid_set_id
        )
        invalid.extend(walk_invalid)

        tracked_set: set[str] = set()
        if lane_entries:
            rc_tr, out_tr, _err_tr = runner_shared._run_git(
                lane_res,
                ["ls-files", "-z", "--", *[lr for _src, _rp, lr in lane_entries]],
            )
            if rc_tr == 0 and out_tr:
                tracked_set = {
                    tok.replace("\\", "/") for tok in out_tr.split("\x00") if tok
                }

        for src, rel_posix, lane_rel in lane_entries:
            if lane_rel in tracked_set:
                invalid.append(lane_rel)
                continue
            try:
                src_sha = _sha256_file(src)
            except OSError:
                invalid.append(lane_rel)
                continue

            if lane_rel in staged_manifest:
                if src_sha == staged_manifest[lane_rel]:
                    skipped_unchanged.append(lane_rel)
                else:
                    conflicts.append(lane_rel)
                continue

            if not shared_root_valid:
                invalid.append(lane_rel)
                continue

            dst = shared_root / rel_posix
            try:
                if shared_root.exists():
                    shared_res = shared_root.resolve()
                    _assert_no_symlink_components(shared_res, Path(rel_posix))
                    dst.resolve().relative_to(shared_res)
                else:
                    cur = shared_root
                    for part in Path(rel_posix).parts:
                        cur = cur / part
                        if cur.is_symlink():
                            raise ValueError(f"symlink component in destination: {cur}")
            except (OSError, ValueError):
                invalid.append(lane_rel)
                continue

            if dst.is_symlink():
                invalid.append(lane_rel)
                continue
            if dst.exists():
                try:
                    dst_st = dst.lstat()
                except OSError:
                    invalid.append(lane_rel)
                    continue
                if not stat.S_ISREG(dst_st.st_mode):
                    invalid.append(lane_rel)
                    continue
                try:
                    dst_sha = _sha256_file(dst)
                except OSError:
                    invalid.append(lane_rel)
                    continue
                if dst_sha == src_sha:
                    promoted.append(lane_rel)
                    digests[lane_rel] = src_sha
                else:
                    conflicts.append(lane_rel)
            else:
                try:
                    payload = src.read_bytes()
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    _assert_shared_dir_no_symlinks(repo, valid_set_id, shared_root)
                    shared_res = shared_root.resolve()
                    _assert_no_symlink_components(shared_res, Path(rel_posix))
                    dst.resolve().relative_to(shared_res)
                    _atomic_write_bytes(dst, payload)
                    os.chmod(dst, 0o644)
                    if _sha256_file(dst) != src_sha:
                        invalid.append(lane_rel)
                        continue
                except (OSError, ValueError):
                    invalid.append(lane_rel)
                    continue
                promoted.append(lane_rel)
                digests[lane_rel] = src_sha

    manifest_path: Path | None = None
    dedup_conflicts = sorted(set(conflicts))
    dedup_invalid = sorted(set(invalid))
    if promoted or dedup_conflicts or dedup_invalid:
        try:
            _assert_no_symlink_components(
                lane_res, Path(SET_BASELINES_PROMOTED_MANIFEST_REL)
            )
            (lane_res / SET_BASELINES_PROMOTED_MANIFEST_REL).resolve().relative_to(
                lane_res
            )
            manifest_path = lane_res / SET_BASELINES_PROMOTED_MANIFEST_REL
            manifest_payload = {
                "schema_version": 1,
                "set_id": valid_set_id,
                "promoted": dict(sorted(digests.items())),
                "conflicts": dedup_conflicts,
                "invalid": dedup_invalid,
            }
            _atomic_write_text(
                manifest_path,
                json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n",
            )
        except (OSError, ValueError):
            manifest_path = None
            if SET_BASELINES_PROMOTED_MANIFEST_REL not in dedup_invalid:
                dedup_invalid = sorted(
                    set(dedup_invalid) | {SET_BASELINES_PROMOTED_MANIFEST_REL}
                )

    return SetBaselinesPromotionResult(
        set_id=valid_set_id,
        promoted=tuple(promoted),
        skipped_unchanged=tuple(skipped_unchanged),
        conflicts=tuple(dedup_conflicts),
        invalid=tuple(dedup_invalid),
        manifest_path=manifest_path,
        digests=dict(digests),
    )


# ---- R2.3: the run-wide decisions register ---------------------------------------------------------

_BLOCK_OPEN = "<!-- aw:lane-decisions {key} -->"
_BLOCK_CLOSE = "<!-- /aw:lane-decisions {key} -->"


def decisions_block_key(item: dict[str, Any], attempt: int) -> str:
    """The attempt-scoped key that makes a re-run of collection idempotent (spec R2.3)."""
    return f"{item_slug(item)}-attempt-{attempt}"


def merge_decisions_block(register_text: str, key: str, contribution: str) -> str:
    """Insert or REPLACE one lane's delimited block in the run-wide register text (spec R2.3).

    MECHANISM CHOSEN: ATTEMPT-KEYED DEDUP by HTML-comment delimiters, not deterministic per-lane
    files concatenated on read. Recorded here because plan `10zif-ruz32` OQ-01 leaves the choice to the
    executor and requires the choice be stated where a later reader will find it. Two reasons it won:
    the register is an EXISTING single file that humans and `aw oc run status` already read, so
    switching to a fan-in directory would change a read surface this plan is not chartered to change;
    and the delimiters make the idempotency observable in the artifact itself rather than implied by
    the writer's behavior.

    The invariant is exactly the one spec A4 tests: re-running the SAME attempt's collection leaves
    that attempt's contribution present EXACTLY ONCE, and never disturbs a sibling lane's block or
    any hand-written prose outside the blocks.
    """
    open_marker = _BLOCK_OPEN.format(key=key)
    close_marker = _BLOCK_CLOSE.format(key=key)
    body = contribution.strip("\n")
    block = f"{open_marker}\n{body}\n{close_marker}\n"
    start = register_text.find(open_marker)
    if start != -1:
        end = register_text.find(close_marker, start)
        if end != -1:
            end += len(close_marker)
            # Absorb a single trailing newline so repeated merges cannot grow blank lines.
            if register_text[end : end + 1] == "\n":
                end += 1
            return register_text[:start] + block + register_text[end:]
    prefix = register_text
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"
    return prefix + block


def collect_lane_submissions(
    *,
    run_dir: Path,
    item: dict[str, Any],
    run_id: str,
    lane_root: Path | str | None,
    plan_path: Path,
    attempt: int | None = None,
) -> dict[str, Any] | None:
    """Copy an isolated turn's lane-side submissions to the driver's own read locations.

    THIS IS THE OTHER HALF OF R1 AND MUST SHIP WITH IT (spec R2.1, and the reason the plan forbids
    splitting): a lane-relative instruction whose output nobody collects fails INVISIBLY. The worker
    writes its outcome inside the lane, `reconcile_disposition` reads `<run_dir>/outcomes/...`, finds
    nothing, and scores the turn from the empty-outcome fallback; that disposition is outside the set
    that gates verification and self-finalize, so a fully successful turn silently never finalizes.

    CALLED IMMEDIATELY BEFORE `reconcile_disposition`, which is the whole point of its placement.

    Behavior:
      * returns `None` for a NON-isolated turn (nothing to collect, no receipt written);
      * writes an `in-progress` receipt BEFORE the first copy, so an interruption mid-collection is
        distinguishable from a lane that submitted nothing (R2.5);
      * COPIES, never moves (R2.2);
      * records an ABSENT submission as `absent` and a FAILED one as `failed` with its reason, rather
        than omitting either, because a silent omission is indistinguishable from a lane that wrote
        nothing (R2.5);
      * merges the decisions contribution idempotently (R2.3); and
      * never raises for a turn that submitted nothing (R2.4).

    The driver's OWN `execution-report.md` is never overwritten. A worker-written report is collected
    to `<run_dir>/lane-reports/<NN>-<id6>-attempt-<N>-execution-report.md` instead, because the
    driver regenerates its report from durable state on every save and a worker copy landing on that
    path would destroy the run-wide record. The receipt names the real destination, so nothing about
    this is implicit.
    """
    if lane_root is None:
        return None
    n = attempt_key(item) if attempt is None else attempt
    paths = project_worker_paths(
        item=item,
        run_id=run_id,
        run_dir=run_dir,
        plan_path=plan_path,
        lane_root=Path(lane_root),
    )
    receipt_path = collection_receipt_path(run_dir, item, n)
    previous = read_collection_receipt(run_dir, item, n)
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "run_id": str(run_id),
        "position": int(item["position"]),
        "id6": item["id6"],
        "attempt": n,
        "lane_root": str(paths.lane_root),
        "lane_submission_root": str(paths.lane_submission_root),
        "status": RECEIPT_IN_PROGRESS,
        "collection_runs": int((previous or {}).get("collection_runs", 0)) + 1,
        "submissions": [],
    }
    _atomic_write_text(
        receipt_path, json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    )

    results: list[CollectedSubmission] = []

    # 1. The outcome JSON: the submission `reconcile_disposition` actually reads.
    assert paths.lane_outcome is not None  # narrowed by the lane_root branch above
    results.append(
        _collect_one(
            name="outcome",
            source=paths.lane_outcome,
            destination=run_dir / "outcomes" / f"{item_slug(item)}.json",
        )
    )

    # 2. The worker's report copy, to its OWN destination (never the driver's report).
    assert paths.lane_report is not None
    results.append(
        _collect_one(
            name="report",
            source=paths.lane_report,
            destination=run_dir
            / "lane-reports"
            / f"{item_slug(item)}-attempt-{n}-{REPORT_NAME}",
        )
    )

    # 3. The decisions contribution, merged idempotently into the RUN-WIDE register (R2.3).
    assert paths.lane_decisions is not None
    results.append(
        _collect_decisions(
            source=paths.lane_decisions,
            register=run_dir / DECISIONS_NAME,
            key=decisions_block_key(item, n),
        )
    )

    receipt["submissions"] = [dict(r._asdict()) for r in results]
    receipt["status"] = RECEIPT_COMPLETE
    receipt["collected"] = [r.name for r in results if r.result == "collected"]
    receipt["failed"] = [r.name for r in results if r.result == "failed"]
    _atomic_write_text(
        receipt_path, json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    )
    return receipt


def _collect_one(*, name: str, source: Path, destination: Path) -> CollectedSubmission:
    if not source.is_file():
        return CollectedSubmission(
            name=name,
            source=str(source),
            destination=str(destination),
            result="absent",
            reason="the lane holds no such submission",
        )
    try:
        digest = _sha256_file(source)
        _copy_file(source, destination)
    except OSError as exc:
        return CollectedSubmission(
            name=name,
            source=str(source),
            destination=str(destination),
            result="failed",
            reason=f"{type(exc).__name__}: {exc}",
        )
    return CollectedSubmission(
        name=name,
        source=str(source),
        destination=str(destination),
        result="collected",
        source_sha256=digest,
    )


def _collect_decisions(
    *, source: Path, register: Path, key: str
) -> CollectedSubmission:
    if not source.is_file():
        return CollectedSubmission(
            name="decisions",
            source=str(source),
            destination=str(register),
            result="absent",
            reason="the lane recorded no decisions or deferred questions",
        )
    try:
        digest = _sha256_file(source)
        contribution = source.read_text(encoding="utf-8")
        try:
            existing = register.read_text(encoding="utf-8")
        except OSError:
            existing = ""
        _atomic_write_text(register, merge_decisions_block(existing, key, contribution))
    except OSError as exc:
        return CollectedSubmission(
            name="decisions",
            source=str(source),
            destination=str(register),
            result="failed",
            reason=f"{type(exc).__name__}: {exc}",
        )
    return CollectedSubmission(
        name="decisions",
        source=str(source),
        destination=str(register),
        result="collected",
        source_sha256=digest,
    )


# ==================================================================================================
# lanectn Order 03 (`39ror-suw71`): HOST PERMISSION POSTURE AND DRIVER-SIDE TURN BOUNDS (spec R4)
# ==================================================================================================
#
# WHY THIS LIVES HERE AND NOT IN A DRIVER. Spec R2.6 requires one definition for every rule both
# drivers consume, and plan `39ror-suw71`'s review (finding PR-001) established that the agy side is NOT a
# mechanical mirror of the oc side: that host has NO denial posture by design (R4.1), so a
# "mirror this into the twin" instruction would have hidden an omitted seam. The bounds, the honest
# per-host reporting, and the safe-failure recording are therefore HOST-NEUTRAL functions here, and
# each driver keeps only a thin adapter for its own event shapes and its own argv.
#
# WHAT IS NOT UNIFORM, stated so no reader infers parity that does not exist (R4.1a):
#
#   OPENCODE     a real denial. For isolated turns, `permission.external_directory` and
#                `permission.question` are set to `deny` through the runner-supplied runtime
#                config, so the host itself refuses. A non-isolated turn gets the question-only
#                denial, leaving external-directory access open for ordinary main-checkout work.
#   ANTIGRAVITY  NO denial posture exists, permanently and by design (R4.1, R4.1c). Auto-approve is
#                the REQUIRED setting there, because the only alternative needs interactive
#                permissions an unattended turn cannot answer and was measured to deadlock. On that
#                host the host layer contributes NOTHING, and containment rests entirely on R1
#                (the prompt names nothing outside the lane) and on the bounds below.

#: OpenCode's runtime-config environment variable. Chosen over `OPENCODE_CONFIG` (a FILE path)
#: because R4.1 forbids supplying the posture by editing repository configuration: inline content is
#: owned by the runner process and vanishes with it, whereas a file would be a durable artifact
#: somebody could later mistake for project config.
OPENCODE_RUNTIME_CONFIG_ENV = "OPENCODE_CONFIG_CONTENT"

#: The two permission classes R4.1 names for the opencode case, and the action requested for each.
#:
#: `external_directory` is the ask that produced the measured deadlock (a non-interactive
#: `opencode run` with a nested-subagent external-directory ask has no answerer). `question` is the
#: interactive-question class, equally unanswerable in an unattended turn. DENY rather than a broad
#: allow, deliberately: an unexpected out-of-lane path is normally a lane-containment DEFECT, and a
#: denial produces a repairable tool failure where a blanket allow could mutate the main checkout or
#: a sibling lane.
LANE_PERMISSION_POLICY: dict[str, str] = {
    "external_directory": "deny",
    "question": "deny",
}

#: The permission policy requested for non-isolated unattended opencode turns (spec R4.1d).
#:
#: `question` is denied: every driver child is `opencode run` with stdout piped and no TTY, so an
#: interactive question has no answerer in ANY mode, and the driver prompt already tells the agent
#: "do not invoke an interactive question tool or wait for human input" (`runner_shared.build_prompt`).
#:
#: `external_directory` is NOT denied: a non-isolated turn legitimately works in the main checkout
#: and outside it, so denying it would refuse ordinary work.
#:
#: Measured by research `45siz-sav74` Finding 5 and backlog `76cug-nuw70`.
NON_ISOLATED_PERMISSION_POLICY: dict[str, str] = {
    "question": "deny",
}


def lane_permission_policy(
    add_dirs: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return the OpenCode permission policy for an isolated lane, honoring optional ``add_dirs``.

    Without ``add_dirs``, returns a copy of :data:`LANE_PERMISSION_POLICY`
    (``{"external_directory": "deny", "question": "deny"}``).
    With non-empty ``add_dirs``, constructs a nested path-glob map for
    ``external_directory`` that keeps wildcard denial (``"*": "deny"``) while
    explicitly allowing each resolved directory and its descendants
    (``"<dir>": "allow"``, ``"<dir>/*": "allow"``), preserving ``"question": "deny"``.
    """
    dirs = [str(d).rstrip("/") or "/" for d in (add_dirs or ()) if str(d).strip()]
    if not dirs:
        return dict(LANE_PERMISSION_POLICY)
    ext_map: dict[str, str] = {"*": "deny"}
    for d in dirs:
        ext_map[d] = "allow"
        if d == "/":
            ext_map["/*"] = "allow"
        else:
            ext_map[f"{d}/*"] = "allow"
    return {
        "external_directory": ext_map,
        "question": "deny",
    }


#: How an operator-supplied value for `OPENCODE_CONFIG_CONTENT` was handled (R4.3). Recorded on the
#: attempt so the choice is never silent.
POLICY_SOURCE_RUNNER = "runner"  # no operator value was present
POLICY_SOURCE_MERGED = "merged-with-operator"  # operator JSON parsed and merged
POLICY_SOURCE_OVERRIDE = (
    "override-unparseable-operator"  # operator value could not be honored
)


class PermissionPolicyRequest(NamedTuple):
    """The policy the runner asked the host for, and HOW an operator value was handled.

    `env_value` is what belongs in the child environment. `source` records which of the three R4.3
    dispositions applied, and `operator_value` preserves the original so a loud override is
    auditable rather than a silent discard.
    """

    env_value: str
    source: str
    policy: dict[str, Any]
    operator_value: str | None = None
    note: str = ""


def build_permission_policy_env(
    operator_value: str | None,
    policy: Mapping[str, Any] | None = None,
) -> PermissionPolicyRequest:
    """The runtime-config value requesting `policy`, PRESERVING any operator-supplied value (R4.3).

    R4.3 forbids a BLIND OVERWRITE, and the risk is real rather than hypothetical: the child
    environment is built from a copy of the process environment, so assigning this key
    unconditionally would silently discard whatever an operator had exported. Three dispositions,
    each recorded on the returned request so the attempt record can carry it:

    1. NO operator value  -> the runner's policy alone (`POLICY_SOURCE_RUNNER`).
    2. Operator value that PARSES as a JSON object -> DEEP-ENOUGH MERGE
       (`POLICY_SOURCE_MERGED`): every operator key survives, and the operator's own
       `permission` entries survive too EXCEPT the two classes R4.1 requires be denied. The
       runner's two keys win on conflict, because they are the requirement, and the conflict is
       recorded in `note` so the override is visible.
    3. Operator value that does NOT parse as a JSON object -> EXPLICIT LOUD OVERRIDE
       (`POLICY_SOURCE_OVERRIDE`). It cannot be merged, and honoring it would hand the host a
       broken config; the original is preserved on the request and the reason is in `note`.

    Note what is deliberately NOT done: the operator value is never dropped without a record, and
    the function never raises. An unusable operator value must not abort a turn (the same reasoning
    as the R4.2 probe: the bounds below hold regardless of what the host decided).
    """

    requested: dict[str, Any] = {
        k: (dict(v) if isinstance(v, Mapping) else v)
        for k, v in (
            policy.items() if policy is not None else LANE_PERMISSION_POLICY.items()
        )
    }
    if not operator_value or not operator_value.strip():
        return PermissionPolicyRequest(
            env_value=json.dumps({"permission": requested}, sort_keys=True),
            source=POLICY_SOURCE_RUNNER,
            policy=requested,
            operator_value=None,
            note="no operator value present; runner policy supplied alone",
        )

    try:
        parsed = json.loads(operator_value)
    except (ValueError, TypeError) as exc:
        return PermissionPolicyRequest(
            env_value=json.dumps({"permission": requested}, sort_keys=True),
            source=POLICY_SOURCE_OVERRIDE,
            policy=requested,
            operator_value=operator_value,
            note=(
                "operator value OVERRIDDEN (not silently dropped): it is not parseable JSON "
                f"({type(exc).__name__}: {exc}); the original is preserved in this record"
            ),
        )
    if not isinstance(parsed, dict):
        return PermissionPolicyRequest(
            env_value=json.dumps({"permission": requested}, sort_keys=True),
            source=POLICY_SOURCE_OVERRIDE,
            policy=requested,
            operator_value=operator_value,
            note=(
                "operator value OVERRIDDEN (not silently dropped): it parses as "
                f"{type(parsed).__name__}, not a JSON object; the original is preserved here"
            ),
        )

    merged = dict(parsed)
    operator_permission = merged.get("permission")
    permission: dict[str, Any] = (
        dict(operator_permission) if isinstance(operator_permission, dict) else {}
    )
    clobbered = sorted(
        key
        for key, value in permission.items()
        if key in requested and value != requested[key]
    )
    permission.update(requested)
    merged["permission"] = permission
    note = "operator value MERGED; every operator key preserved"
    if clobbered:
        note += (
            "; the runner's required denials won on these operator keys "
            f"(spec R4.1): {', '.join(clobbered)}"
        )
    if not isinstance(operator_permission, dict) and operator_permission is not None:
        note += (
            "; the operator's `permission` value was not an object "
            f"({type(operator_permission).__name__}) and could not be merged into"
        )
    return PermissionPolicyRequest(
        env_value=json.dumps(merged, sort_keys=True),
        source=POLICY_SOURCE_MERGED,
        policy=requested,
        operator_value=operator_value,
        note=note,
    )


#: The three capability tiers R4.1a distinguishes. `DENIED` is the only one that may be described as
#: a denial; the other two must name the layers that DO apply instead.
HOST_POSTURE_DENIED = "denied"
HOST_POSTURE_PARTIAL = "partial-denial"
HOST_POSTURE_NONE = "no-denial-posture"

#: The layers carrying containment when the HOST layer contributes nothing (R4.1a). Named as data so
#: the record and any rendered summary read from ONE list and cannot drift.
CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL = (
    "R1 prompt purity: the emitted prompt names no path outside the lane",
    "R4.4 driver-side bound: MAX_TURN_TIMEOUT "
    "terminates the turn regardless of the host's permission decision",
)


class HostPostureRecord(NamedTuple):
    """The per-host capability statement R4.1a requires on every attempt.

    An artifact MUST NOT describe a host without a denial posture as "denied"; it must say
    `no-denial-posture` and name the layers that do apply. `as_dict` is what goes on the attempt.
    """

    host: str
    posture: str
    reason: str
    layers: tuple[str, ...]
    requested: dict[str, Any] | None = None
    policy_source: str | None = None
    policy_note: str = ""

    def as_dict(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "host": self.host,
            "posture": self.posture,
            "reason": self.reason,
            "containment_layers": list(self.layers),
        }
        if self.requested is not None:
            record["requested_policy"] = {
                k: (dict(v) if isinstance(v, Mapping) else v)
                for k, v in self.requested.items()
            }
        if self.policy_source is not None:
            record["policy_source"] = self.policy_source
        if self.policy_note:
            record["policy_note"] = self.policy_note
        return record


def opencode_posture_record(request: PermissionPolicyRequest) -> HostPostureRecord:
    """The R4.1a capability statement for OPENCODE, which HAS a real denial posture."""

    return HostPostureRecord(
        host="opencode",
        posture=HOST_POSTURE_DENIED,
        reason=(
            "the runner supplied `permission.external_directory=deny` and "
            "`permission.question=deny` through the host's runtime config, so the host itself "
            "refuses both request classes"
        ),
        layers=(
            "R4.1 host denial: external-directory and interactive-question asks are denied",
        )
        + CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL,
        requested={
            k: (dict(v) if isinstance(v, Mapping) else v)
            for k, v in request.policy.items()
        },
        policy_source=request.source,
        policy_note=request.note,
    )


def opencode_non_isolated_posture_record(
    request: PermissionPolicyRequest,
) -> HostPostureRecord:
    """The R4.1a capability statement for OPENCODE on non-isolated turns (partial denial)."""

    denied = ", ".join(
        f"`permission.{k}={v}`" for k, v in sorted(request.policy.items())
    )
    return HostPostureRecord(
        host="opencode",
        posture=HOST_POSTURE_PARTIAL,
        reason=(
            f"the runner supplied {denied} through the host's runtime config; "
            "`external_directory` is not denied on a non-isolated turn and is left to `--auto`"
        ),
        layers=("R4.1 host denial: interactive-question asks are denied",)
        + CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL,
        requested=dict(request.policy),
        policy_source=request.source,
        policy_note=request.note,
    )


def antigravity_posture_record() -> HostPostureRecord:
    """The R4.1a capability statement for ANTIGRAVITY, which has NO denial posture.

    This is NOT an unclosed gap awaiting work (R4.1b, spec Non-goal 7): auto-approve is the REQUIRED
    setting on that host, because running without `--dangerously-skip-permissions` needs interactive
    permissions an unattended turn has no answerer for and was measured to fail or deadlock
    repeatedly. So the honest record says `no-denial-posture` and names the layers that carry the
    whole guarantee there.
    """

    return HostPostureRecord(
        host="antigravity",
        posture=HOST_POSTURE_NONE,
        reason=(
            "no denial posture exists on this host, by design and permanently (spec R4.1, R4.1c): "
            "auto-approve is the required setting because the only alternative requires "
            "interactive permissions an unattended turn cannot answer, and was measured to "
            "deadlock. The host layer therefore contributes nothing to containment here"
        ),
        layers=CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL,
    )


#: R4.2 observation outcomes. `unverified` is a first-class result, not an error: an unobservable
#: policy is RECORDED as unverified and the turn CONTINUES, because the bounds below hold regardless.
POLICY_OBSERVED = "observed"
POLICY_UNVERIFIED = "unverified"


class PolicyObservation(NamedTuple):
    """What the host says its EFFECTIVE policy is, or an explicit unverified marker (R4.2).

    Recording nothing is what R4.2 forbids: host configuration precedence can place a managed source
    ABOVE the runner's request, so a run that only SET the policy can believe it is protected when it
    is not. Either the observed values or a marker naming the reason must reach the attempt.
    """

    result: str
    effective: dict[str, Any] | None = None
    host_version: str | None = None
    reason: str = ""
    conforms: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        record: dict[str, Any] = {"result": self.result}
        if self.effective is not None:
            record["effective_policy"] = dict(self.effective)
        if self.host_version is not None:
            record["host_version"] = self.host_version
        if self.reason:
            record["reason"] = self.reason
        if self.conforms is not None:
            record["conforms_to_request"] = self.conforms
        return record


def evaluate_policy_observation(
    raw_config: str | None,
    requested: Mapping[str, Any],
    host_version: str | None = None,
    failure_reason: str = "",
) -> PolicyObservation:
    """Decide R4.2's outcome from the host's OWN resolved configuration.

    Pure, so the probe's I/O (which host, which subprocess, which flag) stays in the driver adapter
    while the DECISION stays host-neutral and unit-testable. `raw_config` is the host's resolved
    configuration as JSON text; `None` or unparseable text yields an `unverified` marker with the
    reason rather than raising, because R4.2's observation is a DIAGNOSTIC and OQ-01 resolved that a
    probe failure must never abort a turn.

    `conforms` is the load-bearing field: it is False when the host reports an effective value that
    DISAGREES with what the runner asked for, which is exactly the higher-precedence-override case
    that motivates R4.2 at all.
    """

    if raw_config is None:
        return PolicyObservation(
            result=POLICY_UNVERIFIED,
            host_version=host_version,
            reason=failure_reason
            or "the host's resolved configuration could not be read",
        )
    try:
        parsed = json.loads(raw_config)
    except (ValueError, TypeError) as exc:
        return PolicyObservation(
            result=POLICY_UNVERIFIED,
            host_version=host_version,
            reason=(
                failure_reason
                or f"the host's resolved configuration is not parseable JSON ({type(exc).__name__}: {exc})"
            ),
        )
    if not isinstance(parsed, dict):
        return PolicyObservation(
            result=POLICY_UNVERIFIED,
            host_version=host_version,
            reason=f"the host's resolved configuration is a {type(parsed).__name__}, not an object",
        )
    permission = parsed.get("permission")
    if not isinstance(permission, dict):
        return PolicyObservation(
            result=POLICY_UNVERIFIED,
            host_version=host_version,
            reason="the host's resolved configuration carries no `permission` object",
        )
    effective = {key: permission.get(key) for key in requested}
    return PolicyObservation(
        result=POLICY_OBSERVED,
        effective=effective,
        host_version=host_version,
        conforms=all(effective.get(key) == value for key, value in requested.items()),
        reason=""
        if all(effective.get(key) == value for key, value in requested.items())
        else (
            "the host's EFFECTIVE policy disagrees with the runner's request, so a "
            "higher-precedence configuration source overrode it"
        ),
    )


# ---- R4.4: the driver-side bound that does not trust the host ------------------------------------
#
# ARMED FOR EVERY UNATTENDED TURN, isolated or not (R4.4a, maintainer ruling). That uniformity is a
# deliberate exception to the conservatism asked for elsewhere, and it is safe because this is
# driver-side SUPERVISION and changes no instruction an agent ever reads: R1.3 protects the
# NON-ISOLATED PROMPT TEXT, which stays byte-identical.
#
# NO CONFIG ENTRY AND NO CLI FLAG (R4.4c, maintainer KISS ruling). It is an in-code constant that
# accepts `0` to disable. Evidence behind the ruling: across 87 recorded runs `--stall-timeout`
# appears with exactly ONE distinct value (its default) and `--timeout` in none, so no timeout has
# ever been overridden in practice, while the parser already fails
# `test_command_surface_declarations::test_zero_undeclared_parser_leaves` with undeclared leaves.

#: Seconds from child-process start after which the turn is terminated no matter what.
#:
#: MEASURED FROM: child process start, ONCE.
#: RESET BY: NOTHING. That is its entire reason for existing alongside the no-progress watchdog: a
#: chatty-but-wedged turn keeps resetting a no-progress window forever and cannot reset this.
#:
#: DEFAULT 8 HOURS (raised from 4 hours in commit `48321755b`, 2026-10-12). When the original 4-hour
#: default was chosen, the longest of 263 recorded turns was 2.46 hours. Accepts `0` to disable.
#:
#: SCOPE IS ONE TURN, NOT ONE RUN. Each queue item gets its own fresh budget, so a 22-item run has no
#: run-wide ceiling and could legitimately span days; a run-wide ceiling does not exist in this design
#: and is explicitly not required (spec Non-goal 8). Expiry terminates the CHILD, not the driver: the
#: driver records the safe-failure disposition and proceeds to the next item.
#:
#: ANTIGRAVITY OVERLAP, stated rather than discovered (R4.4d). That host ALREADY enforces a per-turn
#: ceiling of `480m` via `--print-timeout`, numerically the same 8 hours, so two timers with different
#: owners would fire at the same nominal instant. RESOLUTION: the driver bound is deliberately OFFSET
#: to fire FIRST on that host (see `driver_bound_for_host`), so a termination is attributable to the
#: driver, which records WHICH bound fired, rather than to an opaque host timeout. OpenCode has no
#: host-enforced equivalent, so here the bound is genuinely new.
#:
#: CONSEQUENCE, stated plainly: `MAX_TURN_TIMEOUT` is the ONLY driver-side bound covering a permission
#: deadlock.
#:
#: RESIDUAL LIMITS: a non-isolated opencode turn can still be asked an `external_directory`
#: permission, which `--auto` approves, but it can no longer be asked an interactive question
#: (plan `40sos-xik51`, carrier `76cug-nuw70`); and antigravity has NO denial posture at all, permanently
#: and by design (R4.1, R4.1c), so there `MAX_TURN_TIMEOUT` is the whole of the bound half.
#:
#: HISTORICAL NOTE: a resettable permission bound existed from `8a491d4c1` (2026-09-05), was never
#: armed because a permission ask never reaches stdout (research `45siz-sav74`), and was removed on 2026-10-12
#: on the maintainer's DELETE ruling (plan `84fog-pif47`, backlog `86zox-zak48`).
MAX_TURN_TIMEOUT: float = 8 * 60 * 60.0

#: Seconds by which the driver's own ceiling is pulled in AHEAD of a host-enforced one, so the two
#: cannot fire at the same nominal instant and a post-mortem can attribute the kill (R4.4d).
HOST_CEILING_OFFSET_SECONDS: float = 5 * 60.0

#: Which bound fired, recorded on the safe-failure disposition so a post-mortem can tell an
#: over-long turn from a silent stall (R4.4).
BOUND_MAX_TURN = "max-turn-timeout"

#: The disposition an expiry records. `failed-safely` is an EXISTING terminal state in both drivers'
#: vocabulary, so a bound expiry stays visible to the reconcile/report machinery without new states.
BOUND_EXPIRY_DISPOSITION = "failed-safely"


def driver_bound_for_host(host_ceiling_seconds: float | None) -> float:
    """`MAX_TURN_TIMEOUT`, pulled in ahead of a HOST-ENFORCED ceiling when one exists (R4.4d).

    Returns the driver's own ceiling in seconds, or `0.0` when disabled. When the host enforces its
    own per-turn ceiling at nominally the same instant (antigravity's `480m` `--print-timeout` versus
    this bound's 8 hours), the driver's fires FIRST by `HOST_CEILING_OFFSET_SECONDS`, so the
    termination is attributable to the driver, which names the bound, rather than to an opaque host
    timeout. WHICH IS EXPECTED TO WIN: the driver's, by construction. The host timer remains the
    backstop for the case where the driver's own supervision thread dies.
    """

    if MAX_TURN_TIMEOUT <= 0:
        return 0.0
    if not host_ceiling_seconds or host_ceiling_seconds <= 0:
        return MAX_TURN_TIMEOUT
    offset = max(0.0, host_ceiling_seconds - HOST_CEILING_OFFSET_SECONDS)
    if offset <= 0:
        return min(MAX_TURN_TIMEOUT, host_ceiling_seconds)
    return min(MAX_TURN_TIMEOUT, offset)


def bound_expiry_record(bound: str, timeout: float, at: str) -> dict[str, Any]:
    """The safe-failure record for an expired bound, NAMING WHICH ONE FIRED (R4.4).

    Naming the bound is the requirement, not a nicety: without it a post-mortem cannot distinguish
    an over-long turn from a silent stall, and both arrive as the same terminated child.
    """

    return {
        "bound": bound,
        "timeout_seconds": timeout,
        "disposition": BOUND_EXPIRY_DISPOSITION,
        "at": at,
        "scope": "one turn (not one run)",
        "detail": (
            f"the driver's {bound} bound expired after {timeout:.0f}s and terminated the child "
            "through the one shared reaper; the driver continues with the next item"
        ),
    }


class _ReapCallable(Protocol):
    """Protocol pinning the shared reaper call contract for bound expiry.

    `run_dir` is passed by keyword because the shared reaper `runner_shutdown.clean_shutdown`
    takes four optional leading parameters (`process, lock, run_dir, repo`), so a positional
    call would bind `run_dir` into `lock`.

    The first parameter `process` is positional-only (`/`) so an injected test double may name
    it freely without raising a parameter name mismatch, per the test-only injection seam.

    The keyword call is exercised by `tests/test_lane_reaper_callshape.py`.
    """

    def __call__(self, process: Any, /, *, run_dir: Path) -> Any: ...


def bound_expiry_reaper(
    process: Any,
    run_dir: Path,
    item: dict[str, Any],
    *,
    reap: Optional[_ReapCallable] = None,
) -> Callable[[str, float], None]:
    """The `TurnBoundWatch` reap callback: RECORD WHICH BOUND FIRED, then reap. HOST-NEUTRAL.

    Both drivers call THIS, rather than each keeping an identical adapter, because spec R2.6 requires
    one definition for every rule both drivers consume and there is nothing host-specific in it: the
    child process, the run directory, and the item are the same three things on either host.

    ORDER IS LOAD-BEARING, not incidental. Reaping closes the child's stdout, which unblocks the
    driver's read loop and lets the turn unwind; recording AFTER the reap could race that unwind and a
    post-mortem would then see a terminated child with no reason attached, which is exactly the
    "cannot say which timer killed it" outcome R4.4d exists to prevent. So the record is written first
    and its failure is suppressed, because a bookkeeping error must not stop the child being reaped.

    THE REAP IS THE ONE SHARED REAPER. `runner_shutdown.clean_shutdown` is the single reaper and the
    single process-group escalation (spec `62zek-fof27` R5 forbids a second): NOT a bare kill, NOT a local
    `terminate_process`, and NOT a per-host copy. It is injectable ONLY so a test can observe the call
    without spawning a real process; the default is the shared routine, and a caller that passes
    something else is introducing the second reaper the spec forbids.
    """

    from agent_workflows import runner_shutdown

    reaper = reap if reap is not None else runner_shutdown.clean_shutdown

    def _expire(bound: str, timeout: float) -> None:
        with contextlib.suppress(Exception):
            record = bound_expiry_record(bound, timeout, runner_shared.utc_now())
            item["turn_bound_expiry"] = record
            runner_shared.append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": record["at"],
                    "event": "turn-bound-expired",
                    "id6": item.get("id6", ""),
                    **record,
                },
            )
        report = reaper(process, run_dir=run_dir)
        render = getattr(report, "render", None)
        if render is not None and not getattr(report, "all_satisfied", True):
            print(render(), file=sys.stderr)

    return _expire


class TurnBoundWatch:
    """Out-of-band supervisor enforcing `MAX_TURN_TIMEOUT`.

    HOST-NEUTRAL BY CONSTRUCTION. It is handed a `reap` callable and an `is_alive` callable rather
    than a process, so the ONE shared reaper (`runner_shutdown.clean_shutdown`, which spec `62zek-fof27`
    R5 makes the only reaper) stays in the driver adapter and this class introduces no second
    termination path. Both drivers construct it identically; neither owns a private copy.

    WHY A THREAD AND NOT AN IN-LOOP CHECK, which is the same measured reason every other watch in
    this codebase is out of band: the driver's read loop blocks in `for line in process.stdout`, so a
    ceiling on a SILENT child could never be noticed from the main thread. A wedged turn is exactly
    the case this bound exists for.

    RESET SEMANTICS: `MAX_TURN_TIMEOUT` is measured from `__enter__` (child start) ONCE and NOTHING
    resets it.

    HONEST LIMIT: this bounds the turn, it does not contain the worker. A terminated child may
    already have written outside its lane. Containment is R1 (the prompt names nothing outside the
    lane) plus, on a host that has one, the R4.1 denial.
    """

    def __init__(
        self,
        *,
        reap: Callable[[str, float], None],
        is_alive: Callable[[], bool] | None = None,
        max_turn_timeout: float | None = None,
        check_interval: float = 1.0,
    ) -> None:
        self.max_turn_timeout = (
            MAX_TURN_TIMEOUT if max_turn_timeout is None else float(max_turn_timeout)
        )
        if self.max_turn_timeout < 0:
            self.max_turn_timeout = 0.0
        self._reap = reap
        self._is_alive = is_alive
        # Never sleep past the bound, or a short injected timeout (as tests use) would be
        # reported late. Mirrors `StallWatchdog`'s own timeout/4 clamp.
        self.check_interval = (
            max(0.005, min(check_interval, self.max_turn_timeout / 4.0))
            if self.max_turn_timeout > 0
            else check_interval
        )
        self._started: float | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.fired: str | None = None
        self.fired_timeout: float = 0.0

    @property
    def enabled(self) -> bool:
        """True when the bound is armed. `0` disables the bound (R4.4c)."""

        return self.max_turn_timeout > 0

    def _expired(self, now: float) -> tuple[str, float] | None:
        if self._started is not None and self.max_turn_timeout > 0:
            if now - self._started >= self.max_turn_timeout:
                return BOUND_MAX_TURN, self.max_turn_timeout
        return None

    def _run(self) -> None:
        from agent_workflows import runner_stop

        runner_stop.block_stop_signals_in_worker_thread()
        while not self._stop.wait(self.check_interval):
            if self._is_alive is not None and not self._is_alive():
                return
            expiry = self._expired(time.monotonic())
            if expiry is None:
                continue
            self.fired, self.fired_timeout = expiry
            # Through the caller-supplied reaper, which is the ONE shared `clean_shutdown` (spec
            # `62zek-fof27` R5): never a bare kill, never a second reaper.
            try:
                self._reap(self.fired, self.fired_timeout)
            except (
                Exception
            ):  # pragma: no cover - a reaper failure must not kill the thread
                pass
            return

    def __enter__(self) -> "TurnBoundWatch":
        self._started = time.monotonic()
        if self.enabled:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)


def record_host_posture(
    run_dir: Path,
    item: dict[str, Any],
    attempt_no: int,
    posture: HostPostureRecord,
    observation: PolicyObservation | None = None,
) -> dict[str, Any]:
    """Write the per-host capability statement and the policy observation ONTO THE ATTEMPT (R4.1a).

    HOST-NEUTRAL, and that is a requirement rather than tidiness (spec R2.6, plan finding PR-001).
    Both drivers call THIS function with their own `posture`, so the record SHAPE cannot drift between
    hosts and an artifact reader is never misled by a per-host layout. The posture VALUE itself comes
    from `opencode_posture_record` / `antigravity_posture_record` rather than being assembled at each
    call site, because R4.1a forbids describing a host without a denial posture as "denied" and a call
    site can get that wording wrong where a shared constructor cannot.

    `observation` is OPTIONAL on purpose: a host with no denial posture has no policy to observe, so
    passing `None` there is correct rather than a missing field. On a host that DOES deny, R4.2
    requires either the observed values or an explicit unverified marker, and omitting it would leave
    a run silently believing it is protected.

    Recorded on the ATTEMPT (falling back to the item when the attempt is not yet present) AND emitted
    as an event, so the statement survives in durable state and in the chronological log.
    """

    record = posture.as_dict()
    if observation is not None:
        record["policy_observation"] = observation.as_dict()
    for attempt in item.get("attempts") or []:
        if attempt.get("number") == attempt_no:
            attempt["host_posture"] = record
            break
    else:
        item["host_posture"] = record
    with contextlib.suppress(Exception):
        runner_shared.append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": runner_shared.utc_now(),
                "event": "host-permission-posture",
                "id6": item.get("id6", ""),
                "attempt": attempt_no,
                **record,
            },
        )
    return record


#: Suffix multipliers for a host-enforced duration string. Antigravity's `--print-timeout` is written
#: as `"240m"`, so a bare-seconds parse would read it as 240 SECONDS and pull the driver's ceiling in
#: to nothing, killing every turn after four minutes. Parsing it correctly is what makes R4.4d's
#: deliberate offset land at the intended instant.
_DURATION_SUFFIXES = {"s": 1.0, "m": 60.0, "h": 3600.0}


def parse_host_ceiling_seconds(value: Any) -> float | None:
    """Seconds from a host ceiling written as `"240m"` / `"90s"` / `"4h"` / a bare number.

    Returns `None` for anything unrecognized, and NEVER raises: an unparseable host ceiling must not
    abort a turn, it must simply mean "no known host ceiling", which leaves the driver bound at its
    own default rather than at some value derived from a misread string. Fail-safe in the direction of
    the LONGER bound, deliberately: guessing short would kill healthy turns.
    """

    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if value > 0 else None
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if not text:
        return None
    multiplier = 1.0
    if text[-1] in _DURATION_SUFFIXES:
        multiplier = _DURATION_SUFFIXES[text[-1]]
        text = text[:-1]
    try:
        seconds = float(text) * multiplier
    except ValueError:
        return None
    return seconds if seconds > 0 else None


# ==================================================================================================
# lanectn Order 04 (`63tes-sec10`): THE MISSING-INPUT REPORT-AND-REFUSE CYCLE (spec R3)
# ==================================================================================================
#
# WHAT THIS IS, in one sentence: a worker that genuinely lacks a file has a deterministic, auditable
# way to SAY SO, and the driver answers with a precise REFUSAL RECORD rather than a copy.
#
# READ THE AMENDMENT FIRST, because the obvious reading of "repair" is now WRONG. Spec `R3.3a`
# (maintainer decision, 2026-09-01) WITHDREW the permit-and-copy branch and the secret vocabulary
# that gated it. Three reasons, the third decisive:
#
#   (a) Policing secrets invites blame for a miss, while `gitleaks` (commit hook) and `aw sanitize`
#       already cover them where it matters.
#   (b) The research (`87xez-fut48`) said do-not-COPY, not adjudicate-requests; building a
#       secret-detection vocabulary was an over-extension at authoring time.
#   (c) DECISIVELY, THE BRANCH WAS INERT. A lane is a `git worktree` at a commit, so it ALREADY
#       contains every TRACKED file (measured 2026-09-01: 0 of 1470 absent), and `R3.3b` permitted
#       ONLY tracked files - so the copy branch could only ever copy a file the lane already had.
#       The inputs the research actually worries about (`.venv`, `node_modules`, generated schemas)
#       are IGNORED or UNTRACKED, which is exactly the category it REFUSED.
#
# SO NOTHING HERE COPIES ANYTHING INTO A LANE, and there is no permitted path to test. A test
# asserting a successful copy would assert behavior the spec now FORBIDS. What is PRESERVED is the
# escape hatch that makes R1.1's strictness survivable: the worker still reports (R3.1) and the
# driver still preserves and pauses the lane rather than prompting (R3.2). Only the ANSWER changed.
#
# HONEST CONSEQUENCE, recorded rather than hidden (spec R3.3a): a turn genuinely blocked on a missing
# IGNORED input now fails with a precise record instead of self-repairing. That is the intended
# trade. The conforming fix, if it ever proves an operational problem, is UP-FRONT lane assembly
# under an explicit policy - not a request-time copy.
#
# HOST-NEUTRAL BY CONSTRUCTION (spec R2.6). The token parse, the classification, the refusal record,
# and the pause all live HERE; each driver contributes only a per-line call and its own event shape,
# so neither host is the de-facto shared library and the rule cannot fork (R6.1, CID-2/CID-3).


#: The two channels a refusal can arrive through, recorded on the decision so an artifact reader can
#: tell them apart WITHOUT changing the verdict. R3.7's whole point is that both reach the SAME
#: classification path, so this field is provenance only and is never an input to the rule.
MISSING_INPUT_SOURCE_TOKEN = "worker-token"  # the worker emitted `AW_MISSING_INPUT:...`
MISSING_INPUT_SOURCE_PERMISSION = (
    "denied-permission-event"  # the host denied an ask (R3.7)
)

#: THE ONLY VERDICT THIS CYCLE HAS (spec R3.3a as amended, R3.6).
#:
#: There is deliberately NO `GRANTED`/`PERMITTED` sibling constant, and adding one is how R3.6's
#: guarantee would die: the requirement is that the decision TYPE cannot represent a live grant, not
#: that a boolean happens to be False. `tests/test_missing_input_repair.py` (deleted in `19313eed`;
#: no live guard currently asserts this) enumerated this module's `MISSING_INPUT_VERDICT_*` names and
#: `MissingInputDecision._fields`, so introducing either a second verdict or a grant-shaped field
#: would have failed the suite rather than silently widening the rule.
MISSING_INPUT_VERDICT_REFUSED = "refused"

#: Why a request was refused. EVERY request is refused (R3.3a), so these distinguish the RULE that
#: fired, which is what makes the record "precise" in R3.5's sense rather than a bare failure.
#:
#: `withdrawn-repair-path` is the one that fires for a path with nothing wrong with it: it exists,
#: it is inside the checkout, it is a regular file, and it is STILL refused, because no permitted
#: path exists any more. Naming it explicitly (rather than reusing a shape rejection) is what keeps
#: the artifact honest about WHY - a reader must not conclude the path was malformed.
REJECT_ABSOLUTE = "absolute-path"
REJECT_ESCAPES_CHECKOUT = "escapes-checkout"
REJECT_COORDINATOR_SURFACE = "coordinator-owned-surface"
REJECT_SIBLING_LANE = "sibling-lane-or-worktrees-root"
REJECT_MACHINE_STATE = "machine-local-state"
REJECT_GIT_ADMIN = "git-administration-directory"
REJECT_DIRECTORY = "directory-not-a-file"
REJECT_ABSENT = "path-does-not-exist"
REJECT_WITHDRAWN_REPAIR = "withdrawn-repair-path"
REJECT_MALFORMED_TOKEN = "malformed-report"

#: Machine-local state R3.3 names as its own reject class. Derived from the ONE existing spelling of
#: the run/state prefixes where one exists, so a rename cannot leave this list behind.
#:
#: NOT a secret vocabulary, and it must never become one: R3.3a WITHDREW that, and adding
#: credentials families here would ship the liability the maintainer explicitly declined. These are
#: MACHINE-LOCAL paths (a lane's own scratch, a driver's durable run state, per-lane worktree owner
#: records), which are refused because they are not repository content at all.
MACHINE_LOCAL_PREFIXES: tuple[str, ...] = (
    ".aw/state/",
    LANE_SUBMISSION_SUBDIR + "/",
    ".aw/lane-scratch/",
)


class MissingInputDecision(NamedTuple):
    """The coordinator's answer to a missing-input report: ALWAYS a refusal (spec R3.3a, R3.5, R3.6).

    STRUCTURALLY INCAPABLE OF GRANTING ACCESS, which R3.6 requires to be a property of the TYPE and
    not a convention. Concretely, and each absence is deliberate:

      * there is NO `granted`/`permitted`/`allowed` field, so no call site can flip one;
      * there is NO field naming a location OUTSIDE the lane (no source path, no absolute path, no
        original-checkout path), so even a careless `as_dict()` cannot leak one into an artifact;
      * `verdict` has exactly ONE legal value, `MISSING_INPUT_VERDICT_REFUSED`, because the module
        defines no other verdict constant.

    `rule` names WHICH reject class fired and `detail` carries the worker's own stated reason, so the
    record is precise (R3.5) rather than a bare failure. `source` is provenance only: a worker token
    and a denied permission event produce the SAME verdict through the SAME path (R3.7).

    HONEST LIMIT, stated because spec Goal 5 requires it: Python has no sealed types, so this is an
    ACCIDENT GUARD plus a test that fails on a grant-shaped field, not a proof that no future edit
    could add one. What it does guarantee is that such an edit cannot be silent.
    """

    path: str
    reason: str
    rule: str
    source: str = MISSING_INPUT_SOURCE_TOKEN
    detail: str = ""
    verdict: str = MISSING_INPUT_VERDICT_REFUSED

    def as_dict(self) -> dict[str, Any]:
        """The refusal exactly as it is recorded on the attempt and in the event log (R3.5)."""

        record: dict[str, Any] = {
            "path": self.path,
            "verdict": self.verdict,
            "rule": self.rule,
            "reason": self.reason,
            "source": self.source,
            # Stated on EVERY record, not merely implied by the absence of a copy: an auditor reading
            # one refusal must be able to see that no materialization happened without cross-checking
            # the filesystem (spec R3.3a, R3.6).
            "copied_into_lane": False,
            "granted_original_checkout_access": False,
        }
        if self.detail:
            record["worker_stated_reason"] = self.detail
        return record


def format_missing_input_token(path: str, why: str) -> str:
    """Render the ONE report token form (spec R3.1), the same shape the prompt names.

    Paired with `parse_missing_input_token` so emit and parse cannot drift, and BOTH derive their
    separator and prefix from `MISSING_INPUT_TOKEN_FORM` - the constant `10zif-ruz32` already publishes
    into the prompt (R1.4) - rather than hardcoding a second spelling of the shape. That constant in
    turn composes around `AW_MISSING_INPUT`, so the stable error code, the prompt text, and
    this emitter all trace to ONE definition (`25zuw-vic93`, `33zec-zus68`, R6.1).

    THIS IS THE SINGLE DEFINITION. Do not "simplify" into a local render.
    """

    return "{0}:{1}:{2}".format(_token_prefix(), path, why)


def _token_prefix() -> str:
    """The token's leading code, READ OUT OF `MISSING_INPUT_TOKEN_FORM` rather than duplicated.

    Deriving it is the point: the prompt text and the parser are then provably the same shape, so a
    change to the published form cannot leave the parser matching the old one.
    """

    return MISSING_INPUT_TOKEN_FORM.split(":", 1)[0]


def parse_missing_input_token(line: str) -> "tuple[str, str] | None":
    """Parse one `AW_MISSING_INPUT:<repo-relative-path>:<why>` line into `(path, why)`, else `None`.

    Returns `None` for any line that is not a report, because this is called on EVERY line of a
    child's stdout: a driver must not raise on ordinary output. A line that IS a report but carries
    an empty path or no reason is a MALFORMED report, and the caller
    (`classify_missing_input_report`) refuses it with `REJECT_MALFORMED_TOKEN` rather than ignoring
    it - silently dropping a malformed report is how a worker's genuine need disappears.

    THE REASON MAY CONTAIN COLONS (`split` with `maxsplit=2`), because a worker writes prose there.
    """

    prefix = _token_prefix()
    text = line.strip()
    if not text.startswith(prefix + ":"):
        return None
    parts = text.split(":", 2)
    if len(parts) < 3:
        return "", ""
    return parts[1].strip(), parts[2].strip()


def _relative_to_checkout(path: str, checkout: Path) -> "Path | None":
    """Resolve a repo-relative request against the checkout, or `None` if it escapes it.

    Uses `os.path.normpath` on the RELATIVE text before joining, so `a/../../etc/passwd` is caught by
    the escape rule rather than by whatever the filesystem happens to contain. Symlinks are resolved
    afterwards, so a link inside the checkout that points out of it is an escape too.
    """

    normalized = os.path.normpath(path)
    if normalized.startswith("..") or os.path.isabs(normalized):
        return None
    candidate = (checkout / normalized).resolve()
    try:
        checkout_resolved = checkout.resolve()
    except OSError:
        checkout_resolved = checkout
    if candidate != checkout_resolved and checkout_resolved not in candidate.parents:
        return None
    return candidate


def classify_missing_input_report(
    path: str,
    why: str = "",
    *,
    checkout: Path | str,
    source: str = MISSING_INPUT_SOURCE_TOKEN,
) -> MissingInputDecision:
    """THE ONE classification path for a missing-input report (spec R3.3, R3.5, R3.6, R3.7).

    COORDINATOR-SIDE ONLY, which is R3.3's first clause: this runs in the driver process, never in
    the lane, so resolving the request never hands the worker a path it could not already see.

    ALWAYS REFUSES (R3.3a as amended). The reject SHAPES still matter, because R3.5 requires the
    record to name WHY, and an auditor must be able to tell "you asked for something malformed" from
    "your request was well-formed but no permitted path exists". The eight R3.3 shapes are checked
    first, in the order the spec lists them, and a well-formed survivor is refused with
    `REJECT_WITHDRAWN_REPAIR`.

    THE COORDINATOR-SURFACE CLASS COMES FROM THE SHARED PREDICATE, by CALL (spec R3.3's last clause,
    CID-2). `worktree_lease.path_is_worker_forbidden` owns the question "is this a coordinator-owned
    surface?" and is consulted for it rather than having its five hints copied here, so the two
    cannot drift. The OTHER classes are properties of a requested PATH (absolute, escaping, a
    directory, absent) rather than a list of protected surfaces, so they are checked beside it; they
    are deliberately NOT pushed into that predicate, because it is also consulted by
    `assert_worker_scope` to validate a lane's declared WRITES and widening it would change a
    sibling's rule (see the walkthrough's note for `25zuw-vic93`, which owns R6 consolidation).

    NEVER RAISES on a bad request. Every failure mode is a refusal RECORD, because this is called
    from a driver's stdout loop where an exception would kill a healthy turn.
    """

    from agent_workflows import worktree_lease

    root = Path(checkout)
    requested = (path or "").strip()
    detail = (why or "").strip()

    if not requested:
        return MissingInputDecision(
            path=requested,
            rule=REJECT_MALFORMED_TOKEN,
            reason=(
                "the report named no path, so there is nothing to resolve; the required form is "
                + MISSING_INPUT_TOKEN_FORM
            ),
            source=source,
            detail=detail,
        )
    normalized = requested.replace("\\", "/")

    if os.path.isabs(requested) or _looks_absolute(normalized):
        return MissingInputDecision(
            path=requested,
            rule=REJECT_ABSOLUTE,
            reason=(
                "an absolute path is refused: a report must name a REPO-RELATIVE path, and honoring "
                "an absolute one would describe a location outside the lane"
            ),
            source=source,
            detail=detail,
        )

    # ORDER MATTERS from here. The surface/lane/state/git classes are decided from the PATH TEXT, so
    # they are reported even for a path that does not exist - which is the honest answer: "you may
    # not ask for that" is more precise than "that is missing".
    if worktree_lease.path_is_worker_forbidden(normalized):
        return MissingInputDecision(
            path=requested,
            rule=REJECT_COORDINATOR_SURFACE,
            reason=(
                "the path is a COORDINATOR-OWNED surface (refused by the shared "
                "`worktree_lease.path_is_worker_forbidden` predicate), which the driver owns and a "
                "worker never reads or writes"
            ),
            source=source,
            detail=detail,
        )
    if normalized == worktree_lease.WORKTREES_SUBDIR or normalized.startswith(
        worktree_lease.WORKTREES_SUBDIR + "/"
    ):
        return MissingInputDecision(
            path=requested,
            rule=REJECT_SIBLING_LANE,
            reason=(
                "the path is inside the per-lane worktrees root, so it names either a SIBLING LANE's "
                "workspace or the root itself; a lane is isolated from every other lane"
            ),
            source=source,
            detail=detail,
        )
    if any(normalized.startswith(prefix) for prefix in MACHINE_LOCAL_PREFIXES):
        return MissingInputDecision(
            path=requested,
            rule=REJECT_MACHINE_STATE,
            reason=(
                "the path is MACHINE-LOCAL state (driver run state, lane submissions, or lane "
                "scratch) rather than repository content, so it is not a lane input at all"
            ),
            source=source,
            detail=detail,
        )
    if normalized == ".git" or normalized.startswith(".git/"):
        return MissingInputDecision(
            path=requested,
            rule=REJECT_GIT_ADMIN,
            reason=(
                "the path is the GIT ADMINISTRATION directory; the driver performs every git "
                "mutation after the worker exits, so a worker never needs it"
            ),
            source=source,
            detail=detail,
        )

    resolved = _relative_to_checkout(requested, root)
    if resolved is None:
        return MissingInputDecision(
            path=requested,
            rule=REJECT_ESCAPES_CHECKOUT,
            reason=(
                "the path ESCAPES the checkout once normalized, so it names a location outside the "
                "repository the lane is a worktree of"
            ),
            source=source,
            detail=detail,
        )
    if resolved.is_dir():
        return MissingInputDecision(
            path=requested,
            rule=REJECT_DIRECTORY,
            reason=(
                "the path names a DIRECTORY rather than a file; a report must name one specific "
                "required file so the need is unambiguous"
            ),
            source=source,
            detail=detail,
        )
    if not resolved.exists():
        return MissingInputDecision(
            path=requested,
            rule=REJECT_ABSENT,
            reason=(
                "the path DOES NOT EXIST in the checkout, so no input could satisfy the report even "
                "if a permitted path existed"
            ),
            source=source,
            detail=detail,
        )

    # WELL-FORMED AND STILL REFUSED, and this is the branch the amendment created. Nothing is wrong
    # with the path; there is simply no permitted path any more (spec R3.3a). Saying so precisely is
    # what R3.5 requires: an auditor must not read this as a malformed request.
    return MissingInputDecision(
        path=requested,
        rule=REJECT_WITHDRAWN_REPAIR,
        reason=(
            "the request is well-formed, but NOTHING is materialized into a lane on request: spec "
            "50wuq-buw14 R3.3a withdrew the permit-and-copy branch, so the driver RECORDS the need for a "
            "human or a follow-up instead of satisfying it inline. If this input is genuinely "
            "required, the conforming fix is UP-FRONT lane assembly under an explicit policy, not a "
            "request-time copy"
        ),
        source=source,
        detail=detail,
    )


def _looks_absolute(normalized: str) -> bool:
    """True for a POSIX or Windows-style absolute path, checked on the SLASH-NORMALIZED text.

    `os.path.isabs` is platform-dependent (`C:/x` is not absolute on POSIX), and a report is
    classified by the COORDINATOR, which may run on a different platform than the text was written
    on. Refusing both spellings everywhere is the fail-closed direction.
    """

    if normalized.startswith("/"):
        return True
    return len(normalized) >= 3 and normalized[1] == ":" and normalized[2] == "/"


def classify_denied_permission_path(
    path: str,
    why: str = "",
    *,
    checkout: Path | str,
) -> MissingInputDecision:
    """R3.7: route a DENIED host permission event through the SAME path, so there is ONE rule.

    This is deliberately a thin call to `classify_missing_input_report` with a different `source`,
    and NOT a second classifier. The requirement is that a denied event pointing into the original
    checkout produces the SAME decision as the equivalent worker token for that path (criterion A19),
    so the only difference the record may carry is PROVENANCE.

    WHY IT MATTERS THAT THIS IS ONE LINE: child `39ror-suw71` produces the denial (the opencode host is
    configured with `permission.external_directory=deny`), and this plan classifies what that catches.
    Two classifiers would let the driver refuse an ask one way and a report another, which is exactly
    the "hook rule differs from driver" hazard the shared-predicate rule exists to prevent.
    """

    return classify_missing_input_report(
        path,
        why,
        checkout=checkout,
        source=MISSING_INPUT_SOURCE_PERMISSION,
    )


class MissingInputObserver:
    """The per-turn, host-neutral observer both drivers feed their child's stdout to (spec R3).

    ONE PER TURN, constructed by the driver adapter with the turn's own `checkout`. `observe_line` is
    called for EVERY line, and returns the
    decision it recorded (or `None` for an ordinary line) so a caller can react without re-parsing.

    IT DOES NOT BLOCK THE WORKER, which is R3.1's explicit requirement: observing a report records a
    refusal and marks the lane paused; it never waits for an answer, and it never opens an
    interactive prompt (R3.2 - there is no answerer in an unattended turn, which is the measured
    deadlock this whole Set exists to prevent).

    `paused` is the PRESERVE-AND-PAUSE signal (R3.2). It is advisory state the driver reads AFTER the
    turn to keep the lane rather than reclaim it; nothing here tears a lane down, and nothing here
    copies a file into one.
    """

    def __init__(self, checkout: Path | str) -> None:
        self.checkout = Path(checkout)
        self.decisions: list[MissingInputDecision] = []
        self.paused = False
        self.pause_reason = ""

    def observe_line(self, line: str) -> "MissingInputDecision | None":
        """Classify one line of worker output; record and pause if it is a report."""

        parsed = parse_missing_input_token(line)
        if parsed is None:
            return None
        path, why = parsed
        return self.record(
            classify_missing_input_report(
                path, why, checkout=self.checkout, source=MISSING_INPUT_SOURCE_TOKEN
            )
        )

    def note_line(
        self,
        line: str,
        run_dir: Path,
        item: dict[str, Any],
        attempt_no: int,
    ) -> "MissingInputDecision | None":
        """Observe one line AND record any refusal: the whole per-line duty in ONE call.

        THE REASON THIS EXISTS rather than leaving each driver to do both steps: with `observe_line`
        and `record_missing_input_refusal` called separately, every driver carried a four-line
        `if`-block, and two hand-written copies of a two-step sequence is precisely the drift CID-3
        warns about (one host could observe while the other also recorded). Collapsing it here leaves
        each driver with a SINGLE call, so the twins cannot diverge on the STEPS - only on the fact of
        being wired at all, which `TwinParityTests` checks directly.

        Returns the recorded decision, or `None` for an ordinary line.
        """

        decision = self.observe_line(line)
        if decision is not None:
            record_missing_input_refusal(run_dir, item, attempt_no, decision)
        return decision

    def observe_denied_permission(
        self, path: str, why: str = ""
    ) -> MissingInputDecision:
        """R3.7's entry point: a denied host permission event for `path`, same rule as a token."""

        return self.record(
            classify_denied_permission_path(path, why, checkout=self.checkout)
        )

    def record(self, decision: MissingInputDecision) -> MissingInputDecision:
        """Record a refusal and PRESERVE-AND-PAUSE the lane (R3.2), without blocking the worker."""

        self.decisions.append(decision)
        self.paused = True
        self.pause_reason = "missing-input refused: {0} ({1})".format(
            decision.path or "<no path>", decision.rule
        )
        return decision

    def as_record(self) -> dict[str, Any]:
        """The attempt-level summary: every refusal, plus the pause state (R3.2, R3.5)."""

        return {
            "paused": self.paused,
            "pause_reason": self.pause_reason,
            "refusals": [d.as_dict() for d in self.decisions],
        }


def record_missing_input_refusal(
    run_dir: Path,
    item: dict[str, Any],
    attempt_no: int,
    decision: MissingInputDecision,
) -> dict[str, Any]:
    """Write ONE refusal onto the attempt AND to the event log (spec R3.5).

    HOST-NEUTRAL for the same reason `record_host_posture` is (R2.6): both drivers call THIS, so the
    record SHAPE cannot drift between hosts and an artifact reader is never misled by a per-host
    layout. The event is best-effort (`suppress`) because a logging failure must never escalate into
    killing a turn that is otherwise making progress - but the ATTEMPT record is written first, so
    the refusal survives even when the event write fails.
    """

    record = decision.as_dict()
    for attempt in item.get("attempts") or []:
        if attempt.get("number") == attempt_no:
            attempt.setdefault("missing_input_refusals", []).append(record)
            attempt["lane_paused_for_missing_input"] = True
            break
    else:
        item.setdefault("missing_input_refusals", []).append(record)
        item["lane_paused_for_missing_input"] = True
    with contextlib.suppress(Exception):
        runner_shared.append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": runner_shared.utc_now(),
                "event": "missing-input-refused",
                "id6": item.get("id6", ""),
                "attempt": attempt_no,
                **record,
            },
        )
    return record


def lane_preserved_for_missing_input(item: dict[str, Any]) -> bool:
    """True when a refused missing-input report means this lane MUST NOT be torn down (spec R3.2).

    THIS IS WHAT MAKES "PRESERVE AND PAUSE" REAL RATHER THAN A LOG LINE, and it is the half that is
    easy to omit: recording a refusal while the success path still force-removes the lane would
    destroy the very evidence the refusal points at. `teardown_worktree(force=True)` deletes the lane
    BRANCH and its uncommitted files unrecoverably (measured, see that function's own warning), so a
    lane holding a refusal is exactly the "classify first, tear down only a provably-empty lane" case.

    HOST-NEUTRAL and read from the ITEM (not from a live observer), so it answers correctly on a
    RESUMED run whose observer object is long gone: the flag is durable state written by
    `record_missing_input_refusal`, which is why that function writes the attempt record BEFORE the
    best-effort event.

    Checked at BOTH levels because `record_missing_input_refusal` writes at whichever exists: the
    attempt when the run has one, otherwise the item.
    """

    if item.get("lane_paused_for_missing_input"):
        return True
    for attempt in item.get("attempts") or []:
        if attempt.get("lane_paused_for_missing_input"):
            return True
    return False


# ---- THE HOST'S OWN TRUNCATION ADMISSION (`16dat-zez82`) ------------------------------------------------
#
# WHAT THIS IS FOR. The agy host converts a FOREGROUND command into a background task, waits a few
# seconds for it, TERMINATES it, and then closes the turn `{"status":"SUCCESS"}` with process exit 0.
# Measured twice on 2026-09-18: the agent issued a plain `run_command {"CommandLine":"python3 -m
# pytest"}` with no background parameter, the host backgrounded it anyway, and the driver accepted a
# 47-second turn whose work had been killed as a normal, complete exit. No driver bound fired and none
# could have (`--print-timeout` 240m, driver bound 14100s, stall budget 600s, turn 47s), so the ONLY
# evidence that the turn was cut is the host's own diagnostic lines on the stream the driver already
# reads. THE AGENT WAS NOT AT FAULT: the shared execute prompt's FOREGROUND instruction (`75yuz-gig48`) was
# present verbatim and was obeyed.
#
# THIS PRODUCES A SIGNAL AND NOTHING ELSE. Recording the truncation is `16dat-zez82`'s whole scope; DECIDING
# what to do about it (a retry) is `86cun-tej34`'s, which consumes `attempt["host_truncation"]`. Nothing
# here changes an exit code, a disposition, or an item's status.
#
# FAIL-SILENT, STATED RATHER THAN HIDDEN (`16dat-zez82` OQ-01). Detection is SUBSTRING matching on host log
# lines, because the host communicates this on stdout and NOWHERE else: there is no exit code, no
# structured event, and its own `result.status` says `SUCCESS`. If the host rewords a line, detection
# STOPS and behavior reverts to exactly today's - a degradation to the status quo, NOT a false
# positive, which would be the dangerous direction. Hence a stable substring CORE rather than the whole
# sentence (the task count is a host detail that may change). The alternative detector (infer
# truncation from a short duration plus a missing outcome) was REJECTED: it cannot distinguish a host
# truncation from a legitimately brief turn and would fire on healthy work.
#
# THAT CLAIM WAS ONCE FALSE, AND THE CORRECTION IS THE REASON THE BOUND IS PARSED. The original
# detector treated the bare phrase `waiting up to` as a truncation admission, which is NOT fail-silent:
# it fired on a healthy turn in production (2026-09-24), the exact dangerous direction this note
# promises to avoid. So the `5s` bound is NO LONGER "a host detail that may change" to be ignored - its
# MAGNITUDE is load-bearing, and it is read. What remains fail-silent is the phrasing around it: reword
# `waiting up to` or `terminating ... on exit` and detection stops, which is still the safe direction.
# An unparseable bound is likewise treated as "no verdict from this line", never as a truncation.

# The host's verdicts, named so a caller never compares against a bare string.
HOST_TURN_TRUNCATING = "truncating"
HOST_TURN_WAITING = "waiting"

# THE THREE DISCRIMINATORS, measured against the real captured line forms. `root agent idle` matches
# BOTH the truncating and the waiting line and therefore CANNOT discriminate; these three can.
#
#   truncating: `root agent idle; waiting up to 5s for 2 background task(s)`
#   truncating: `terminating 2 background task(s) on exit`
#   waiting:    `root agent idle; waiting for 1 background task(s) (bounded by --print-timeout)`
#   waiting:    `root agent idle; waiting up to 4h0m0s for 1 background task(s)`
#
# Measured across the captured agy sessions: 3 sessions emit the first WAITING form and wait for the
# work (healthy); 8 emit the bounded-wait form and then cut. That ratio is a RECORDED HISTORICAL
# MEASUREMENT: `.aw/records/runs/` is gitignored and absent from a lane worktree and a fresh clone, so
# it is not reproducible, and the WAITING branch must NOT be weakened on the grounds that no example
# can be found today.
#
# THE FOURTH FORM IS WHY THE BOUND'S MAGNITUDE IS NOW READ (2026-09-24, measured in production on
# `run-20260924T010059Z-999731` item `24xap-tar18`). `waiting up to` ALONE was treated as a truncation
# admission, and the host emitted `waiting up to 4h0m0s` - its FULL `--print-timeout` ceiling, i.e.
# maximal patience - then waited the whole 306s the agent's foreground `python3 -m pytest` needed, let
# it finish (`9098 passed ... in 304.62s` is in that session log), and carried on. The turn was NOT
# cut, and it was recorded `host_truncation` twice anyway. THAT IS A FALSE POSITIVE, the exact
# direction this detector's own FAIL-SILENT note calls "the dangerous direction", so the phrase alone
# cannot be the trigger.
#
# WHAT ACTUALLY DISCRIMINATES: the SIZE of the bound the host names. A bound of seconds is a TOKEN
# wait the host has no intention of honoring for real work; a bound of hours IS the turn ceiling and
# means the host is waiting properly. Reading the number is therefore not a cosmetic refinement, it is
# the only thing separating the two, and it is exactly what the earlier `waiting up to` substring
# threw away.
_HOST_WAITING_CORE = "bounded by --print-timeout"
_HOST_TRUNCATING_BOUNDED_WAIT_CORE = "waiting up to"
_HOST_TRUNCATING_TERMINATE_CORE = "background task(s) on exit"

#: A `waiting up to <bound>` at or below this many seconds is a TOKEN wait, so the line is read as the
#: host admitting it is about to cut. Above it, the host is waiting properly and the line is HEALTHY.
#:
#: WHY 60s, and why the exact value is not load-bearing. The two measured bounds are `5s` (the host
#: then cut, twice, 2026-09-18) and `4h0m0s` (the host then waited out a 306s test run, 2026-09-24),
#: so any threshold between them separates every case anybody has actually observed. 60s is chosen
#: because this repository's own execute prompt tells the agent the validation suite "takes minutes":
#: a host allowing under a minute cannot be waiting for the work a turn is actually asked to do.
#: DO NOT tune this to chase a new observation without adding that observation to the two above; the
#: point of naming it is that a future edit argues with a recorded measurement, not with a magic
#: number.
HOST_TOKEN_WAIT_CEILING_SECONDS = 60.0

# `terminating 2 background task(s) on exit` -> 2, and the bounded-wait form's count too. Best effort:
# the verdict NEVER depends on parsing a number.
_HOST_TASK_COUNT_RE = re.compile(r"(\d+)\s+background task\(s\)")

# The bound the host names right after `waiting up to`, e.g. `5s` or `4h0m0s`.
_HOST_WAIT_BOUND_RE = re.compile(r"waiting up to\s+(\S+)")

# The host writes a Go duration (`4h0m0s`, `5s`, `1m30s`, `500ms`), so a single-unit parser such as
# `parse_host_ceiling_seconds` cannot read it: that one is for a CONFIGURED ceiling like `"240m"` and
# would reject `4h0m0s` outright. Hence a second, compound reader rather than a widening of the first,
# which is consumed by the driver-bound arithmetic and must not start accepting new shapes.
_GO_DURATION_UNIT_SECONDS = {
    "ns": 1e-9,
    "us": 1e-6,
    "\u00b5s": 1e-6,
    "ms": 1e-3,
    "s": 1.0,
    "m": 60.0,
    "h": 3600.0,
}
# Longest units FIRST in the alternation, so `500ms` reads as milliseconds and never as `m` + `s`.
_GO_DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)(ns|us|\u00b5s|ms|s|m|h)")


def parse_go_duration_seconds(value: Any) -> float | None:
    """Seconds from a Go-style compound duration such as `4h0m0s`, `5s`, `1m30s` or `500ms`.

    Returns `None` for anything unrecognized and NEVER raises. This is the shape the agy host prints in
    its own diagnostics; `parse_host_ceiling_seconds` reads the DIFFERENT, single-unit shape a
    CONFIGURED ceiling is written in (`"240m"`), and the two are kept apart deliberately so that
    teaching this parser a new host phrasing can never move a driver's own timeout arithmetic.

    FAIL-SAFE DIRECTION, and it is the opposite of the other parser's. There, an unreadable value means
    "no known ceiling" and yields the LONGER bound, because guessing short would kill healthy turns.
    Here, an unreadable value means the caller cannot tell how patient the host was being, and the
    caller must then decline to call the line a truncation - see `classify_host_turn_line`. Both
    choices land on "do not harm a healthy turn".
    """

    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if value > 0 else None
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if not text:
        return None
    # A bare number is NOT accepted here: the host always writes a unit, and silently reading `5` as
    # five seconds would invent a precision the line does not carry.
    parts = _GO_DURATION_PART_RE.findall(text)
    if not parts:
        return None
    # Every character must belong to a matched part, so `4h0m0sZZ` or `later up to 5s maybe` is
    # refused rather than partially read.
    if "".join(number + unit for number, unit in parts) != text:
        return None
    total = 0.0
    for number, unit in parts:
        try:
            total += float(number) * _GO_DURATION_UNIT_SECONDS[unit]
        except (ValueError, KeyError):  # pragma: no cover - the regex guarantees both
            return None
    return total if total > 0 else None


def host_wait_bound_seconds(line: str) -> float | None:
    """Seconds in the bound the host named on a `waiting up to <bound>` line, or `None`.

    `None` means "this line does not state a readable bound", which the classifier treats as
    "cannot conclude a truncation" rather than as a small bound.
    """

    match = _HOST_WAIT_BOUND_RE.search(line or "")
    if match is None:
        return None
    # The bound is followed by ` for N background task(s)`, so strip trailing punctuation the host may
    # attach without letting a stray token through the strict parser above.
    return parse_go_duration_seconds(match.group(1).strip(",;:"))


def classify_host_turn_line(line: str) -> str | None:
    """Classify ONE raw line of agy child output as the host's truncation or wait admission.

    Returns `HOST_TURN_TRUNCATING` (the host cut the turn's work), `HOST_TURN_WAITING` (the host is
    waiting for it, which is HEALTHY and must NOT be reported as truncation), or `None` for an
    ordinary line. PURE: no I/O, no state, no side effect.

    A `waiting up to <bound>` LINE IS JUDGED ON ITS BOUND, NOT ON ITS PHRASING (fixed 2026-09-24 after
    a measured false positive; see `HOST_TOKEN_WAIT_CEILING_SECONDS` and the discriminator block for
    the two observations). A token bound of seconds is the host about to cut; a bound of hours is the
    host waiting properly, and is HEALTHY. An UNREADABLE bound yields `None`, NOT a truncation: the
    only honest verdict for a line whose patience cannot be measured is "this line does not say", and
    the `terminating ... on exit` branch below still catches the kill itself, since across every
    measured truncation the host printed that line too.

    HOST-NEUTRAL AND HERE RATHER THAN IN THE DRIVER because spec `50wuq-buw14` R2.6 requires the single
    definition of a driver-consumed containment rule to live in a declared shared module, and R6.1
    forbids the fork where one host becomes the other's de-facto library. Only the agy stdout loop
    FEEDS it today (opencode emits nothing resembling these lines), and that asymmetry is deliberate.

    A JSON-PARSEABLE LINE IS REFUSED, AND THAT GUARD IS THE ONE THING STOPPING A FALSE POSITIVE. The
    stream this reads is the agy CLI's MERGED stdout+stderr (`popen_kwargs` sets
    `stderr=subprocess.STDOUT`), so it carries the host's bare-text diagnostics AND every JSONL event
    envelope - whose payloads contain the AGENT's own assistant text and tool output. An agent that
    merely QUOTES these strings would otherwise be classified as a host truncation, and that is a LIVE
    hazard rather than a theoretical one: sibling plans in this very Set reproduce the host's lines
    verbatim in text an executing agent reads and may echo. The host's own diagnostics are BARE TEXT
    and do not parse as JSON, while every agent echo arrives inside an envelope, so requiring
    `json.loads` to FAIL separates them exactly. The driver already reads the stream this way
    (`render_agy_event` parses and falls through on `JSONDecodeError`).
    """

    text = (line or "").strip()
    if not text:
        return None

    # Refuse anything the host did not say in bare text. `json.loads` accepts bare scalars too
    # (`"1"`, `"null"`), which is fine: those are not host diagnostics either.
    try:
        json.loads(text)
    except Exception:
        pass
    else:
        return None

    lowered = text.lower()
    # WAITING IS TESTED FIRST, deliberately: it is the healthy form, and `waiting up to` must never
    # be allowed to claim a line the `--print-timeout` bound already explains.
    if _HOST_WAITING_CORE in lowered:
        return HOST_TURN_WAITING
    if _HOST_TRUNCATING_BOUNDED_WAIT_CORE in lowered and "background task" in lowered:
        bound = host_wait_bound_seconds(lowered)
        if bound is None:
            # The host said it would wait but not for how long, so nothing here establishes either
            # verdict. Fall through rather than guessing, and let a `terminating` line settle it.
            return None
        if bound <= HOST_TOKEN_WAIT_CEILING_SECONDS:
            return HOST_TURN_TRUNCATING
        # A bound this large IS the turn ceiling: the host is waiting properly. Reporting this as a
        # truncation is the measured 2026-09-24 false positive.
        return HOST_TURN_WAITING
    if _HOST_TRUNCATING_TERMINATE_CORE in lowered and "terminating" in lowered:
        return HOST_TURN_TRUNCATING
    return None


def host_turn_task_count(line: str) -> int | None:
    """The background-task count the host NAMED on `line`, or `None`. Best effort by construction."""

    match = _HOST_TASK_COUNT_RE.search(line or "")
    if match is None:
        return None
    try:
        return int(match.group(1))
    except ValueError:  # pragma: no cover - the regex already guarantees digits
        return None


class HostTruncationObserver:
    """The per-turn observer that answers "did this turn's HOST cut its work?" (`16dat-zez82`).

    ONE PER TURN, constructed by the driver adapter and fed EVERY raw line, exactly as
    `MissingInputObserver` already is and at the same seam. Modeled on it deliberately rather than
    invented: that class is the established precedent for a host-neutral per-turn line observer here.

    IT DOES NOT BLOCK, RAISE, OR TERMINATE ANYTHING. Observing is RECORDING. A malformed or unexpected
    line is IGNORED rather than propagated, for the same reason `MissingInputObserver` never kills a
    turn: a bookkeeping failure must not end work that is otherwise fine. `note_line` therefore
    swallows every exception and returns `None`.

    `truncated` is the turn's verdict, and it is DELIBERATELY NOT cleared by a later WAITING line. The
    two are not alternatives in a single turn: a host that waits for one task may still cut another,
    and the measured sessions show the bounded-wait line FOLLOWED by the terminate line. So a truncation
    once admitted stands, and `waiting_lines` is kept separately for the reader.
    """

    def __init__(self) -> None:
        self.truncating_lines: list[str] = []
        self.waiting_lines: list[str] = []
        self.task_count: int | None = None

    @property
    def truncated(self) -> bool:
        """True when the host admitted, on at least one line, that it cut this turn's work."""

        return bool(self.truncating_lines)

    def note_line(self, line: str) -> str | None:
        """Observe one raw line; record and return its verdict, or `None` for an ordinary line."""

        try:
            verdict = classify_host_turn_line(line)
            if verdict is None:
                return None
            text = (line or "").strip()
            if verdict == HOST_TURN_WAITING:
                self.waiting_lines.append(text)
                return verdict
            self.truncating_lines.append(text)
            count = host_turn_task_count(text)
            if count is not None and self.task_count is None:
                self.task_count = count
            return verdict
        except Exception:
            # Observing must never cost a turn. See the class docstring.
            return None

    def as_record(self) -> dict[str, Any]:
        """The attempt-level summary: the verdict, the lines that produced it, and the task count."""

        return {
            "verdict": HOST_TURN_TRUNCATING,
            "background_tasks": self.task_count,
            "truncating_lines": list(self.truncating_lines),
            "waiting_lines": list(self.waiting_lines),
        }

    def describe(self) -> str:
        """One short operator-facing sentence naming what the host did."""

        count = self.task_count
        tasks = (
            f"{count} background task(s)" if count is not None else "background task(s)"
        )
        return (
            f"the host ended this turn early and terminated {tasks} it had detached "
            f"from the agent's foreground command"
        )


def record_host_truncation(
    run_dir: Path,
    item: dict[str, Any],
    attempt_no: int,
    observer: HostTruncationObserver,
) -> dict[str, Any] | None:
    """Write the host's truncation onto the attempt AND to the event log; return the record.

    HOST-NEUTRAL for the same reason `record_missing_input_refusal` is (spec R2.6): the record SHAPE
    is defined once, so an artifact reader is never misled by a per-host layout, even though only the
    agy driver can currently reach this.

    IT CHANGES NO FATE, AND THAT IS LOAD-BEARING. It writes `attempt["host_truncation"]` and appends a
    `host-truncated-turn` event, and it does NOT touch `exit_code`, `disposition`, or `item["status"]`.
    `16dat-zez82` produces the signal; `86cun-tej34` decides what to do with it. Rewriting a disposition here
    would put two plans in a fight over one field.

    The ATTEMPT record is written FIRST and the event is best-effort, exactly as
    `record_missing_input_refusal` orders them, so the truncation survives a failed event write.
    """

    if not observer.truncated:
        return None
    record = observer.as_record()
    for attempt in item.get("attempts") or []:
        if attempt.get("number") == attempt_no:
            attempt["host_truncation"] = record
            break
    else:
        item["host_truncation"] = record
    with contextlib.suppress(Exception):
        runner_shared.append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": runner_shared.utc_now(),
                "event": "host-truncated-turn",
                "id6": item.get("id6", ""),
                "attempt": attempt_no,
                **record,
            },
        )
    return record


# ---- R5.1 / R5.1a / R5.2: lane input materialization -----------------------------------------------
#
# WHY A MATERIALIZER EXISTS AT ALL, since a lane is already a `git worktree` at a commit and therefore
# already holds every TRACKED file. The inputs a turn needs are not all tracked. The driver RUNBOOK is
# the measured case: `runipd start` accepts `--runbook <path>` pointing anywhere on the operator's
# disk, and when none is given it SYNTHESIZES one into the run directory (`<run_dir>/runbook.md`),
# which lives under the coordinator's `.aw/records/runs/` and is NOT in the lane at any commit. So the
# one input every execute turn is handed was, before this, guaranteed NOT to be in the lane.
#
# THE MODE IS COPY, AND ONLY COPY (spec R5.1). A symlink would resolve back into the coordinator's
# tree, which reintroduces exactly the coupling the lane exists to remove; a HARD link would pass both
# a symlink check and a digest comparison while still sharing an inode with the original, so a later
# in-place write through either name would mutate the other (spec R5.2, plan F-1). `materialize_lane_inputs`
# therefore writes fresh bytes and `verify_link_independence` establishes INODE IDENTITY, not merely
# `not islink`.

#: Lane-relative home for materialized inputs and their manifest.
#:
#: Under `.aw/state/` for the same reason `LANE_SUBMISSION_SUBDIR` is: that prefix is gitignored, and
#: the lane is a worktree of the same commit, so a materialized input never appears as a dirty TRACKED
#: path in the lane and cannot contaminate the integration diff. This matters MORE here than for
#: submissions, because a materialized input is a COPY OF A TRACKED FILE in some cases (the plan
#: snapshot), and landing one at its natural tracked path would look like the worker edited it.
LANE_INPUT_SUBDIR = ".aw/state/lane-inputs"

#: The manifest filename inside `LANE_INPUT_SUBDIR/<revision>/`.
LANE_INPUT_MANIFEST_NAME = "manifest.json"

#: The ONLY materialization mode this module writes (spec R5.1). Present as a recorded FIELD rather
#: than implied by the manifest's existence, so a future mode cannot be introduced without the
#: manifest saying so and `verify_lane_input_manifest` refusing what it does not recognize.
MATERIALIZATION_MODE_COPY = "copy"

#: Input CLASSES a manifest entry may carry. The class is what lets a reader answer "was the runbook
#: materialized?" without pattern-matching a filename.
INPUT_CLASS_PLAN = "plan"
INPUT_CLASS_RUNBOOK = "runbook"
_INPUT_CLASSES = (INPUT_CLASS_PLAN, INPUT_CLASS_RUNBOOK)

#: Permission bits a sealed file carries: owner/group/other READ, no write bit anywhere (spec R5.1a
#: parts (i) and (ii)).
#:
#: HONEST LIMIT, and it must be stated wherever this is used (spec R5.1a, plan E-03 / V-03): this is
#: an ACCIDENT GUARD, NOT IMMUTABILITY and NOT a boundary. The owning user can restore the write bit
#: with one `chmod`, and the worker RUNS AS the owning user. What it buys is that an accidental
#: in-lane write - a stray editor save, a script that rewrites what it meant to read - FAILS LOUDLY
#: instead of silently rewriting the record of what was authorized. Under the threat model in spec 0.2
#: (an honest worker that can be confused, not an adversary) that is the whole intent. Any artifact
#: describing this as immutability is WRONG and spec R5.1a forbids it.
SEALED_FILE_MODE = 0o444


class MaterializedInput(NamedTuple):
    """One manifest entry (spec R5.1): what was copied, from where, and how.

    `path` is LANE-RELATIVE and POSIX-style, so the manifest names nothing outside the lane and is
    the same on any host (spec R1.1's discipline applied to the manifest itself). `source_path` is the
    repo-relative path the bytes CAME from when that is knowable, and `None` for a coordinator-owned
    input (a synthesized runbook under the run directory) which has no repo-relative location; it is
    never an absolute coordinator path, for the same containment reason.
    """

    path: str
    input_class: str
    source_sha256: str
    mode: str
    bytes: int
    source_path: str | None = None


class LaneInputManifest(NamedTuple):
    """The result of materializing one lane's inputs."""

    revision: int
    manifest_path: Path
    root: Path
    entries: tuple[MaterializedInput, ...]

    def entry(self, input_class: str) -> MaterializedInput | None:
        """The single entry of `input_class`, or `None`. Convenience for a caller that needs the
        lane-local path of a specific input (E-04's attachment localization uses this)."""
        for item in self.entries:
            if item.input_class == input_class:
                return item
        return None


def lane_input_root(lane_root: Path, revision: int) -> Path:
    """`<lane>/.aw/state/lane-inputs/rev-<N>`, the home of ONE revision's inputs and manifest.

    REVISION-SCOPED DIRECTORY, which is what makes spec R5.1a part (iii) mechanical rather than
    aspirational: because a revision's inputs live in their own directory, adding an input CANNOT
    require editing an existing entry - the new revision is a new directory with a new manifest, and
    the old one stays exactly as it was written. See `revise_lane_inputs`.
    """
    return Path(lane_root) / LANE_INPUT_SUBDIR / f"rev-{int(revision)}"


def lane_input_manifest_path(lane_root: Path, revision: int) -> Path:
    return lane_input_root(lane_root, revision) / LANE_INPUT_MANIFEST_NAME


def latest_lane_input_revision(lane_root: Path) -> int | None:
    """The highest revision materialized into this lane, or `None` if none has been.

    Read from the DIRECTORY NAMES rather than from a pointer file, so there is no second piece of
    state that can disagree with what is actually on disk.
    """
    base = Path(lane_root) / LANE_INPUT_SUBDIR
    revisions: list[int] = []
    try:
        children = list(base.iterdir())
    except OSError:
        return None
    for child in children:
        if not child.is_dir() or not child.name.startswith("rev-"):
            continue
        try:
            revisions.append(int(child.name[4:]))
        except ValueError:
            continue
    return max(revisions) if revisions else None


def _seal_file(path: Path) -> None:
    """Drop every write bit on `path` (spec R5.1a (i)/(ii)). An accident guard, NOT immutability."""
    os.chmod(path, SEALED_FILE_MODE)


def _unseal_for_write(path: Path) -> None:
    """Restore the owner write bit so the DRIVER can replace a file it owns.

    Needed because sealing is applied per revision and a caller may legitimately rewrite within the
    revision it is currently building (an interrupted materialization re-run over the same directory).
    That the driver can do this is not a hole in the seal: it is the same capability spec R5.1a
    concedes the owning user has, which is precisely why the seal is documented as an accident guard.
    """
    with contextlib.suppress(OSError):
        os.chmod(path, 0o644)


def materialize_lane_inputs(
    *,
    lane_root: Path,
    plan_path: Path | None = None,
    runbook_path: Path | None = None,
    repo: Path | None = None,
    revision: int = 1,
) -> LaneInputManifest:
    """COPY the turn's required inputs into the lane and write a SEALED manifest (spec R5.1, R5.1a, R5.2).

    Host-neutral by construction (spec R2.6, plan CID-2/CID-3): both drivers call THIS, and neither
    reimplements any part of it. A rule implemented once per host is a forked rule even while the
    copies agree.

    WHAT IS COPIED. Each of `plan_path` and `runbook_path` when supplied and readable. A source that
    does not exist is SKIPPED rather than fabricated, because writing an entry for a file whose bytes
    we never read would make the manifest a claim we cannot support - and the manifest is consumed as
    evidence of what the worker was authorized to use.

    HOW IT IS COPIED. Fresh bytes through `_atomic_write_bytes`, never `os.link`, never `os.symlink`,
    and never `shutil.copy2` (which would carry the source's mode across and fight the seal below).
    The digest recorded is computed from the bytes ACTUALLY WRITTEN, not from the source, so a
    truncated or partially-written copy cannot be recorded as a faithful one.

    THE SEAL. Every copied input, and then the manifest itself, is left mode `0444` (R5.1a (i)/(ii)),
    with the manifest sealed LAST so an interrupted run leaves an unsealed manifest rather than a
    sealed one describing files that were never finished.

    Returns the manifest. Idempotent for a given revision: re-running over an existing revision
    directory replaces its contents, which is what recovery of an interrupted materialization needs.
    """
    lane_root = Path(lane_root)
    root = lane_input_root(lane_root, revision)
    root.mkdir(parents=True, exist_ok=True)

    requested: list[tuple[str, Path]] = []
    if plan_path is not None:
        requested.append((INPUT_CLASS_PLAN, Path(plan_path)))
    if runbook_path is not None:
        requested.append((INPUT_CLASS_RUNBOOK, Path(runbook_path)))

    entries: list[MaterializedInput] = []
    for input_class, source in requested:
        try:
            payload = source.read_bytes()
        except OSError:
            # Absent or unreadable: record NOTHING. The missing-input cycle (spec R3, child `63tes-sec10`)
            # owns reporting a genuinely required input that is not there; inventing a manifest entry
            # here would hide it behind a record that looks satisfied.
            continue
        destination = root / f"{input_class}-{source.name}"
        if destination.exists():
            _unseal_for_write(destination)
        _atomic_write_bytes(destination, payload)
        # Digest the BYTES ON DISK, not `payload`: this is what makes the entry evidence about the
        # lane's file rather than about a variable in this process.
        written_digest = _sha256_file(destination)
        source_rel: str | None = None
        if repo is not None:
            with contextlib.suppress(ValueError):
                source_rel = (
                    Path(source).resolve().relative_to(Path(repo).resolve()).as_posix()
                )
        entries.append(
            MaterializedInput(
                path=destination.relative_to(lane_root).as_posix(),
                input_class=input_class,
                source_sha256=written_digest,
                mode=MATERIALIZATION_MODE_COPY,
                bytes=len(payload),
                source_path=source_rel,
            )
        )
        _seal_file(destination)

    manifest_path = root / LANE_INPUT_MANIFEST_NAME
    document = {
        "schema_version": 1,
        "revision": int(revision),
        "sealed": True,
        # Stated IN the artifact because spec R5.1a requires the honest limit to travel with the
        # claim, not only in this module's source.
        "seal_note": (
            "Read-only is an ACCIDENT GUARD, not immutability and not a boundary: the owning user "
            "can restore the write bit. A legitimate change to the input set is a NEW REVISION, "
            "never an in-place edit of an existing entry."
        ),
        "inputs": [entry._asdict() for entry in entries],
    }
    if manifest_path.exists():
        _unseal_for_write(manifest_path)
    _atomic_write_text(
        manifest_path, json.dumps(document, indent=2, sort_keys=True) + "\n"
    )
    # Sealed LAST, deliberately: see the docstring. An interrupt before this line leaves a writable
    # manifest, which is recoverable; the reverse would leave a sealed record of unfinished work.
    _seal_file(manifest_path)

    return LaneInputManifest(
        revision=int(revision),
        manifest_path=manifest_path,
        root=root,
        entries=tuple(entries),
    )


def read_lane_input_manifest(
    lane_root: Path, revision: int | None = None
) -> dict[str, Any] | None:
    """One revision's manifest document, or `None`. `revision=None` reads the LATEST.

    `revision=None` is only correct for a single-owner lane; on a shared lane pass the turn's recorded `lane_input_revision`.
    """
    if revision is None:
        revision = latest_lane_input_revision(lane_root)
        if revision is None:
            return None
    try:
        return json.loads(
            lane_input_manifest_path(lane_root, revision).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return None


def revise_lane_inputs(
    *,
    lane_root: Path,
    plan_path: Path | None = None,
    runbook_path: Path | None = None,
    repo: Path | None = None,
) -> LaneInputManifest:
    """Materialize a NEW REVISION rather than editing an existing entry (spec R5.1a part (iii)).

    NO PRODUCT CALLER, AND THAT IS STATED RATHER THAN IMPLIED, because spec R3.4 requires it. R3.4
    ("copy on request") was WITHDRAWN by R3.3a: the repair cycle is now report-and-refuse only, so
    nothing is ever materialized into a lane in response to a worker request and no caller needs to
    revise a manifest today. R3.4 explicitly permits the MECHANISM to be built by the plan that owns
    the manifest - this plan - on the condition that it "MUST state that it has no consumer rather
    than implying one". This is that statement. The mechanism exists so R5.1a part (iii) is testable
    and so a future lane-assembly change (the conforming fix R3.3a points at) has one correct way to
    add an input; it is NOT evidence that a request-time copy path exists.

    Mechanically it is just "next revision, new directory", which is what makes part (iii) hold: an
    existing revision's manifest and inputs are never reopened, so there is no in-place edit to
    forbid.
    """
    current = latest_lane_input_revision(lane_root)
    return materialize_lane_inputs(
        lane_root=lane_root,
        plan_path=plan_path,
        runbook_path=runbook_path,
        repo=repo,
        revision=1 if current is None else current + 1,
    )


class LinkIndependenceResult(NamedTuple):
    """Whether every manifest-listed lane file has storage independent of its source (spec R5.2)."""

    independent: bool
    violations: tuple[str, ...]

    @property
    def reason(self) -> str:
        if self.independent:
            return "every manifest-listed lane path is an independent copy"
        return "; ".join(self.violations)


def verify_link_independence(
    lane_root: Path, revision: int | None = None
) -> LinkIndependenceResult:
    """Establish LINK INDEPENDENCE for every manifest-listed lane file (spec R5.2, criterion A12).

    `revision=None` reads the latest revision, which is only correct for a single-owner lane; on a
    shared lane pass the turn's recorded `lane_input_revision`.

    WHY THIS IS NOT `not islink`, which is the whole point of R5.2 and of plan finding F-1. A HARD
    LINK is not a symlink and its bytes are identical to the source, so a check asserting
    `not os.path.islink(p)` AND `sha256(p) == sha256(src)` PASSES while `p` and the source share one
    inode - meaning a later write through EITHER name mutates the other, which is exactly the coupling
    the lane exists to remove. Digest equality is therefore evidence of FIDELITY and says nothing
    whatsoever about INDEPENDENCE.

    WHAT IS CHECKED, per entry, and all three are required:

      1. the lane path is not a symlink (the easy case, still necessary);
      2. its `st_nlink` is 1, so no OTHER name anywhere refers to this inode; and
      3. when the entry records a `source_path` that still exists in the surrounding checkout, its
         `(st_dev, st_ino)` differs from that source's, which catches the hard link DIRECTLY rather
         than inferring it from a link count.

    Check 2 is what makes this hold even when the source is GONE or unknown (a synthesized runbook
    under the coordinator's run directory has no repo-relative source at all): a link count of 1 is
    sufficient on its own to prove no second name shares the storage, whoever that second name might
    have been. Check 3 is kept because it names the actual counterparty in the failure message, which
    is what a human debugging a violation needs.
    """
    document = read_lane_input_manifest(lane_root, revision)
    if document is None:
        return LinkIndependenceResult(
            independent=False, violations=("no lane input manifest to verify",)
        )
    lane_root = Path(lane_root)
    violations: list[str] = []
    entries = document.get("inputs") or []
    if not entries:
        return LinkIndependenceResult(
            independent=False, violations=("manifest lists no inputs",)
        )
    for entry in entries:
        rel = entry.get("path") or ""
        target = lane_root / rel
        if target.is_symlink():
            violations.append(f"{rel}: is a symlink")
            continue
        try:
            stat_result = os.stat(target, follow_symlinks=False)
        except OSError as exc:
            violations.append(f"{rel}: cannot stat ({exc})")
            continue
        if stat_result.st_nlink != 1:
            violations.append(
                f"{rel}: st_nlink={stat_result.st_nlink} (expected 1); another name shares this "
                "inode, so it is a hard link and not an independent copy"
            )
        source_rel = entry.get("source_path")
        if source_rel:
            source = lane_root / source_rel
            try:
                source_stat = os.stat(source, follow_symlinks=False)
            except OSError:
                source_stat = None
            if source_stat is not None and (
                (stat_result.st_dev, stat_result.st_ino)
                == (source_stat.st_dev, source_stat.st_ino)
            ):
                violations.append(
                    f"{rel}: shares inode {stat_result.st_ino} with {source_rel}"
                )
    return LinkIndependenceResult(
        independent=not violations, violations=tuple(violations)
    )


class SealResult(NamedTuple):
    """Whether a revision satisfies all three parts of the seal definition (spec R5.1a)."""

    sealed: bool
    violations: tuple[str, ...]

    @property
    def reason(self) -> str:
        if self.sealed:
            return "manifest and every listed input carry no write bit"
        return "; ".join(self.violations)


def verify_lane_input_seal(lane_root: Path, revision: int | None = None) -> SealResult:
    """Check seal parts (i) and (ii): no write bit on the manifest or on any listed input (R5.1a).

    `revision=None` reads the latest revision, which is only correct for a single-owner lane; on a
    shared lane pass the turn's recorded `lane_input_revision`.

    Part (iii) (a change arrives as a NEW REVISION, never an in-place edit) is STRUCTURAL and is not
    checked here because it cannot be read off a single revision's permissions: it is established by
    `revise_lane_inputs` writing a new `rev-<N>` directory and by `latest_lane_input_revision`
    reporting it, which is what the test exercises.

    NO WRITE BIT FOR ANYONE, not merely for the owner. R5.1a says "no write bit for the owning user",
    which is the part that matters since the worker RUNS AS the owner; group/other are dropped too
    because leaving them would make the mode misleading to a reader without weakening or strengthening
    the actual guard.

    STILL AN ACCIDENT GUARD. A passing result means an accidental write FAILS; it does not mean the
    bytes cannot be changed, because the owner can `chmod` first. Do not describe a passing result as
    immutability (R5.1a).
    """
    document = read_lane_input_manifest(lane_root, revision)
    if document is None:
        return SealResult(
            sealed=False, violations=("no lane input manifest to verify",)
        )
    if revision is None:
        revision = int(document.get("revision", 0))
    lane_root = Path(lane_root)
    violations: list[str] = []

    manifest_path = lane_input_manifest_path(lane_root, revision)
    try:
        manifest_mode = os.stat(manifest_path).st_mode & 0o777
    except OSError as exc:
        return SealResult(sealed=False, violations=(f"cannot stat manifest ({exc})",))
    if manifest_mode & 0o222:
        violations.append(
            f"{LANE_INPUT_MANIFEST_NAME}: mode {manifest_mode:04o} carries a write bit"
        )

    for entry in document.get("inputs") or []:
        rel = entry.get("path") or ""
        try:
            mode = os.stat(lane_root / rel).st_mode & 0o777
        except OSError as exc:
            violations.append(f"{rel}: cannot stat ({exc})")
            continue
        if mode & 0o222:
            violations.append(f"{rel}: mode {mode:04o} carries a write bit")

    return SealResult(sealed=not violations, violations=tuple(violations))


class ManifestVerification(NamedTuple):
    """The composed R5.1/R5.1a/R5.2 verdict for one revision."""

    conforming: bool
    violations: tuple[str, ...]

    @property
    def reason(self) -> str:
        if self.conforming:
            return "manifest conforms: every entry a digested copy, sealed, link-independent"
        return "; ".join(self.violations)


def verify_lane_input_manifest(
    lane_root: Path, revision: int | None = None
) -> ManifestVerification:
    """The whole R5 input contract for one revision, in ONE predicate (spec R6.1).

    `revision=None` reads the latest revision, which is only correct for a single-owner lane; on a
    shared lane pass the turn's recorded `lane_input_revision`.

    Composed rather than duplicated: the drivers, the tests, and any later retention reader all call
    THIS, so "is this lane's input set conforming?" has one answer. It checks that every entry records
    mode `copy` with a non-empty digest that matches the bytes on disk (R5.1), that the seal holds
    (R5.1a i/ii), and that storage is independent (R5.2).
    """
    document = read_lane_input_manifest(lane_root, revision)
    if document is None:
        return ManifestVerification(
            conforming=False, violations=("no lane input manifest",)
        )
    lane_root = Path(lane_root)
    violations: list[str] = []
    entries = document.get("inputs") or []
    if not entries:
        violations.append("manifest lists no inputs")
    for entry in entries:
        rel = entry.get("path") or "<unnamed>"
        if entry.get("mode") != MATERIALIZATION_MODE_COPY:
            violations.append(
                f"{rel}: mode {entry.get('mode')!r} is not {MATERIALIZATION_MODE_COPY!r}"
            )
        if entry.get("input_class") not in _INPUT_CLASSES:
            violations.append(f"{rel}: unrecognized class {entry.get('input_class')!r}")
        digest = entry.get("source_sha256") or ""
        if not digest:
            violations.append(f"{rel}: records no source digest")
            continue
        target = lane_root / rel
        try:
            actual = _sha256_file(target)
        except OSError as exc:
            violations.append(f"{rel}: cannot read to digest ({exc})")
            continue
        if actual != digest:
            violations.append(
                f"{rel}: recorded digest {digest[:12]} does not match on-disk {actual[:12]}"
            )
    seal = verify_lane_input_seal(lane_root, revision)
    if not seal.sealed:
        violations.extend(seal.violations)
    links = verify_link_independence(lane_root, revision)
    if not links.independent:
        violations.extend(links.violations)
    return ManifestVerification(conforming=not violations, violations=tuple(violations))


# ---- R5.4: the clean-base guard ---------------------------------------------------------------------


def parse_porcelain_entries(porcelain: str) -> list[tuple[str, str]]:
    """Every `(status, path)` pair named by `git status --short`/`--porcelain` output.

    THE ONE PORCELAIN PARSER (spec R6.1), and the ONLY place the porcelain FORMAT is decoded. It was
    previously written TWICE, inline and identically, in `oc_runipd.dirty_tree_overlap` and
    `agy_runipd.dirty_tree_overlap`; both delegate to `parse_porcelain_paths` below, which delegates
    here. Forking a rule is non-conforming even while the copies agree (R6.1).

    THE STATUS IS RETURNED, not discarded, because the retention inventory (spec R5.5, plan `92vuf-rav62`)
    must distinguish a dirty TRACKED file from an UNTRACKED one from an IGNORED one, and those three
    differ only in these two columns (` M`, `??`, `!!`). Adding a second parser that kept the columns
    would have been the fork R6.1 forbids, so the existing path-only parser became a projection of
    this one rather than its sibling.

    Format: `XY<space><path>`, where a rename or copy renders as `orig -> dest`. BOTH endpoints of a
    rename are returned under the same status, because a rename dirties the origin and the destination
    and a caller asking "is this path dirty?" must get `True` for either.
    """
    entries: list[tuple[str, str]] = []
    for line in porcelain.splitlines():
        if not line.strip():
            continue
        # Strip the two status columns and the following space: entries are `XY path` (min 3 chars).
        status = line[:2] if len(line) > 3 else ""
        entry = line[3:] if len(line) > 3 else line.strip()
        endpoints = (
            [part.strip() for part in entry.split(" -> ", 1)]
            if " -> " in entry
            else [entry.strip()]
        )
        for path in endpoints:
            if path:
                entries.append((status, path))
    return entries


def parse_porcelain_paths(porcelain: str) -> set[str]:
    """Every path named by `git status --short`/`--porcelain` output.

    A PROJECTION of `parse_porcelain_entries` (spec R6.1), kept because the clean-base guard and both
    drivers' `dirty_tree_overlap` want only the paths and the call sites read better without a
    discarded status. It holds no format knowledge of its own.
    """
    return {path for _status, path in parse_porcelain_entries(porcelain)}


def _normalize_repo_rel(path: str) -> str:
    """Normalize a repo-relative POSIX path for overlap matching."""
    norm = str(path).strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.rstrip("/")


class CleanBaseResult(NamedTuple):
    """Whether a checkout is a valid base for an unattended turn (spec R5.4).

    `shared_tree` SELECTS WHICH SENTENCE IS TRUE, and it exists because the original wording was FALSE
    on the other path (dirtybase `28wun-bip93` E-03, finding F-9). The lane message says "unattended
    ISOLATED turn" and blames a lane "created from HEAD" for silently omitting the dirty paths;
    neither clause is true of a `--no-isolate-worktree` run, which is not isolated and omits nothing.
    Emitting a refusal whose stated reason is wrong is worse than the silence it replaces.

    THE TWO PATHS DIFFER IN CONSEQUENCE AS WELL AS IN WORDING (dirtygates Order 01 `37god-baq45`
    E-03, narrowed by `39teh-xoj62` E-01, spec R5.4 as amended):

    * SHARED TREE (`shared_tree=True`): any dirty tracked path REFUSES, because a turn writing
      directly into a polluted tree cannot tell its own changes from the uncommitted work already
      there at commit or finalize time.
    * ISOLATED WITH OVERLAPPING DIRTY PATHS (`shared_tree=False`, `overlapping_paths` non-empty):
      REFUSES, because the dirty tracked path overlaps the queued artifact, its metadata log,
      declared `Scope-Paths`, or known carrier targets. Branching a lane from `HEAD` omits those
      uncommitted edits and predictably hits `fail-merge` at integration or runs on stale state.
    * ISOLATED WITH DISJOINT DIRTY PATHS (`shared_tree=False`, `overlapping_paths` empty):
      REPORTS without refusing, because disjoint edits do not overlap the queued work and the
      merge-and-revalidate gate surfaces any genuine stale base against the combined result.

    DEFAULTED (`shared_tree=False`, `overlapping_paths=()`), so this stays additive: every
    pre-existing construction, call, and assertion keeps its exact meaning.
    """

    clean: bool
    dirty_paths: tuple[str, ...]
    shared_tree: bool = False
    overlapping_paths: tuple[str, ...] = ()

    @property
    def refuses(self) -> bool:
        """Whether this result's CONSEQUENCE is a refusal rather than a report (R5.4 as amended).

        THE VERDICT IS THE RULE'S, NOT EACH CALLER'S, which is why it is a property here rather than
        an `if isolate` in driver bodies: `runner_shared.clean_base_launch_decision` reads this to
        decide `refuse` versus `warn`, so no driver re-decides it.

        NOT THE SAME QUESTION AS `clean`. A dirty ISOLATED base with only DISJOINT dirty tracked
        paths is NOT clean (`clean=False`, `dirty_paths` populated) yet does not refuse. A dirty
        ISOLATED base whose dirty paths overlap the queued work (`overlapping_paths` non-empty)
        refuses, just as a dirty shared tree does.
        """
        return not self.clean and (self.shared_tree or bool(self.overlapping_paths))

    @property
    def reason(self) -> str:
        if self.clean:
            return "target checkout has no dirty tracked paths"
        paths = ", ".join(self.dirty_paths)
        if self.shared_tree:
            # THE SHARED-TREE REASON, and it is still a REFUSAL. The turn will execute IN this tree,
            # so the hazard is not an omission: it is that the turn's OWN changes cannot be
            # distinguished from the uncommitted work already here when it commits or finalizes.
            #
            # THE REMEDY NAMED IS ONE THE OPERATOR MAY ACTUALLY APPLY, and it deliberately does not
            # ask anyone to touch work that may not be theirs (the discipline `38pot-jir54` established
            # for the begin-time gate): dropping `--no-isolate-worktree` gives the turn a clean
            # frozen base of its own, which resolves this without disturbing the dirty tree at all.
            return (
                "refusing to launch an unattended turn that SHARES this checkout: the target "
                f"checkout has {len(self.dirty_paths)} dirty TRACKED path(s), so the turn's own "
                "changes could not be told apart from the uncommitted work already here at commit "
                f"or finalize time: {paths}. Re-run WITHOUT --no-isolate-worktree, so the turn "
                "executes in its own worktree against a clean frozen base. If those changes belong "
                "to another agent or human sharing this checkout, do NOT touch their work; if they "
                "are yours, land them or set them aside first"
            )
        if self.overlapping_paths:
            # THE ISOLATED-OVERLAP REASON, and it is a REFUSAL (`39teh-xoj62` E-01, spec R5.4).
            # An isolated lane branches from HEAD without these uncommitted edits, so overlapping
            # dirty paths produce stale worktrees and predictable `fail-merge` at integration.
            # Keeps the same shared-checkout discipline: never advise touching un-owned work.
            overlap_str = ", ".join(self.overlapping_paths)
            return (
                "refusing to launch an unattended isolated turn over overlapping dirty TRACKED "
                f"path(s): {len(self.overlapping_paths)} dirty path(s) in the target checkout "
                "overlap the queued artifact, its metadata log, declared Scope-Paths, or carrier "
                f"targets: {overlap_str}. Because an isolated lane branches from HEAD, it would "
                "run on a stale worktree missing those uncommitted edits and predictably hit "
                "fail-merge at integration. If those changes belong to another agent or human "
                "sharing this checkout, do NOT touch their work; if they are yours, commit them "
                "before launching, or pass --allow-dirty-base to proceed with the risk acknowledged"
            )
        # THE ISOLATED DISJOINT REASON, and it is a REPORT (dirtygates `37god-baq45`). It still
        # NAMES the paths, because the operator's signal is the whole value that survives removing
        # the refusal, and it states WHERE a genuine stale base will actually surface rather than
        # implying none can.
        #
        # NO REMEDY THAT TOUCHES UN-OWNED WORK IS SUGGESTED, the same discipline the shared-tree
        # sentence and the untracked report both keep: this says what is there and where it would
        # bite, and whose it is stays the human's call.
        return (
            "proceeding with an unattended isolated turn over an incomplete base: the target "
            f"checkout has {len(self.dirty_paths)} dirty TRACKED path(s), which this turn's lane "
            "(created from HEAD) does NOT carry: "
            + paths
            + ". This no longer refuses the turn, because a lane cut from a commit fails in exactly "
            "the same way whether or not it was refused first; if the missing change matters, the "
            "merge-and-revalidate gate re-runs validation against the combined result and will "
            "surface it there with real evidence"
        )


def evaluate_clean_base(
    porcelain: str,
    *,
    shared_tree: bool = False,
    overlapping_paths: Sequence[str] = (),
) -> CleanBaseResult:
    """Classify `git status --porcelain --untracked-files=no` output for the R5.4 guard.

    PURE, taking the text rather than running git, so both drivers share the RULE while each supplies
    its own runner (the two modules deliberately keep separate git wrappers), and so a test can drive
    every case without a repository.

    `shared_tree` and `overlapping_paths` CHANGE THE MESSAGE AND THE CONSEQUENCE, BUT NOT THE
    CLASSIFICATION (`clean` / `dirty_paths`). The tracked/untracked SCOPE is identical on both
    paths - untracked content is reported once per run by
    `runner_shared.report_untracked_dirt_at_run_start` and refuses on NEITHER path - and `clean` /
    `dirty_paths` are computed identically for both, which is asserted in
    `tests/test_clean_base_tracked_scope.py::test_clean_base_tracked_scope_identical_on_both_paths`.
    What DOES differ is what the caller then does, and `CleanBaseResult.refuses` is where that
    lives: a dirty SHARED tree REFUSES on any dirty tracked path, a dirty ISOLATED base REFUSES
    when normalized `overlapping_paths` intersects `dirty_paths`, and a dirty ISOLATED base with
    only disjoint dirty tracked paths is REPORTED and proceeds.
    """
    dirty = sorted(parse_porcelain_paths(porcelain))
    dirty_set = set(dirty)
    norm_overlap = {
        norm for raw in overlapping_paths if (norm := _normalize_repo_rel(raw))
    }
    matched_overlap = tuple(sorted(dirty_set & norm_overlap))
    return CleanBaseResult(
        clean=not dirty,
        dirty_paths=tuple(dirty),
        shared_tree=bool(shared_tree),
        overlapping_paths=matched_overlap,
    )


# ---- R5.3: attachment localization ------------------------------------------------------------------


def localize_attachment(
    *,
    lane_root: Path | None,
    fallback: Path | str,
    input_class: str,
    revision: int | None = None,
) -> str:
    """The path an isolated turn's `--file` attachment must use (spec R5.3).

    Returns the MATERIALIZED lane-local copy of `input_class` when this is an isolated turn and the
    manifest lists one; otherwise returns `fallback` unchanged. So a NON-isolated turn is byte-for-byte
    untouched (the same discipline spec R1.3 imposes on the prompt), and an isolated turn attaches only
    what is provably inside its lane.

    `revision=None` reads the LATEST revision, which is the turn's own only in a single-owner lane;
    a shared lane (the review sweep) holds one revision per turn, so its caller MUST pass the turn's
    recorded `lane_input_revision`. A revision the lane does NOT hold falls through to `fallback`,
    which for a review is the main-checkout plan and therefore an out-of-lane attachment, so a caller
    passing a revision must pass one it materialized.

    FALLBACK IS DELIBERATE AND IS NOT A HOLE IN R5.3. If materialization did not record this class, the
    honest options are to attach the out-of-lane original or to attach nothing. Attaching nothing would
    silently drop an input the turn was designed to have, so the caller keeps the original and the
    R5.3 assertion FAILS LOUDLY in test rather than a missing attachment failing mysteriously at
    runtime. In the product path the materializer runs immediately before this, so the fallback is
    reached only when the source itself was absent - which is the missing-input cycle's business
    (spec R3), not this function's.
    """
    if lane_root is None:
        return str(fallback)
    document = read_lane_input_manifest(lane_root, revision)
    if document is None:
        return str(fallback)
    for entry in document.get("inputs") or []:
        if entry.get("input_class") == input_class:
            return str(Path(lane_root) / entry["path"])
    return str(fallback)


def attachment_values(argv: Sequence[str]) -> list[str]:
    """Every `--file` value in a constructed argv, in order.

    Exists so the R5.3 check reads the ARGV THE CHILD ACTUALLY RECEIVES rather than re-deriving what
    it should have been, and so it covers ALL attachments instead of the one a test happened to think
    of (spec A13 requires the assertion over every value, with at least two present).
    """
    values: list[str] = []
    for index, token in enumerate(argv):
        if token == "--file" and index + 1 < len(argv):
            values.append(argv[index + 1])
    return values


def attachments_outside_lane(argv: Sequence[str], lane_root: Path) -> list[str]:
    """The `--file` values that do NOT resolve inside `lane_root` (spec R5.3, criterion A13).

    Resolved with `os.path.realpath` on BOTH sides before comparing, so a symlinked lane path or a
    `..` segment cannot make an out-of-lane target look contained. A value that resolves to the lane
    root itself is not an attachment to a file and counts as outside.
    """
    lane_real = Path(os.path.realpath(str(lane_root)))
    outside: list[str] = []
    for value in attachment_values(argv):
        target = Path(os.path.realpath(value))
        if target == lane_real or lane_real not in target.parents:
            outside.append(value)
    return outside


# ---- R5.5 / R5.6 / R5.6a: retention -----------------------------------------------------------------
#
# WHY AN INVENTORY EXISTS AT ALL, since a driver could simply tear a lane down after a successful
# integration. `teardown_isolation_worktree` calls `worktree_lease.teardown_worktree(force=True)`,
# which deletes the lane BRANCH and force-removes the worktree, so uncommitted and untracked lane
# files go unrecoverably (that function's own docstring records this). The measured failure this
# guards is not hypothetical: treating IGNORED content as disposable is what destroyed lane content
# silently before, which is why spec R5.5 names ignored files EXPLICITLY rather than leaving them to
# an enumeration default.
#
# THE ASYMMETRY IS DELIBERATE (spec R5.5, plan `92vuf-rav62` F-3). A wrongly destroyed lane can lose a
# whole turn's work and cannot be undone; a wrongly preserved lane costs disk and a later cleanup. So
# every ambiguous case, INCLUDING a failure of the inventory itself, resolves to PRESERVE.
#
# TWO DIFFERENT SOURCES ANSWER TWO DIFFERENT QUESTIONS, and conflating them was a real defect caught
# in review (plan `92vuf-rav62` PR-001):
#   * "did the DRIVER write this?" is answered by the SEALED INPUT MANIFEST (`43qeb-fip42`, spec R5.1),
#     never by a hardcoded path list, so the two definitions of driver-written content cannot drift;
#   * "was the worker's SUBMISSION collected?" is answered by the ATTEMPT-KEYED COLLECTION RECEIPT
#     (`10zif-ruz32`, spec R2.5), because the input manifest records INPUTS and collection is OUTPUT.
# Guessing either from path presence is what the spec forbids: it would preserve every successful lane
# forever, or delete output whose collection FAILED.
#
# HONEST LIMIT, stated because spec Goal 5 requires it. This is a DRIVER-SIDE REFUSAL, not a boundary.
# It stops the driver from destroying a lane it cannot account for; it does not stop a human or another
# process from running `git worktree remove --force` on the same lane. What it guarantees is that no
# code path in this toolkit force-removes a lane whose contents are unexplained.

#: Enumeration flags for the retention inventory, kept as one named constant because the containment
#: property depends on ALL THREE and dropping any one silently narrows the guarantee:
#:
#:   * `--porcelain` for the machine format `parse_porcelain_entries` decodes;
#:   * `--untracked-files=all` so a file nested inside an untracked DIRECTORY is reported individually
#:     rather than collapsed to the directory, which is what makes per-file classification possible;
#:   * `--ignored=traditional` so IGNORED files are seen AT ALL, and seen per FILE.
#:
#: `traditional` RATHER THAN `matching`, measured rather than assumed: with `--ignored=matching` git
#: reports the ignored DIRECTORY (`!! .aw/state/`) instead of the files inside it, so a lane holding
#: an unexplained file under an ignored directory that ALSO holds driver-written content would be
#: classified by that directory alone. `traditional` reports `!! .aw/state/deep/nested/f.txt`, which is
#: the granularity the manifest and receipt comparison needs.
LANE_INVENTORY_STATUS_ARGS = (
    "status",
    "--porcelain",
    "--untracked-files=all",
    "--ignored=traditional",
)

#: Porcelain status columns for untracked and ignored entries. Everything else in a porcelain line is
#: a TRACKED path with an index or worktree modification, i.e. dirty tracked content.
#:
#: PUBLIC (they lost their leading underscore in dirtybase `28wun-bip93`) because they are the VOCABULARY
#: of the format this module is the single decoder of, and a second consumer arrived: the once-per-run
#: untracked report in `runner_shared` must select `??` entries and reject tracked ones. The
#: alternatives were both worse than exporting the name - re-spelling `"??"` in the other module makes
#: two places that know the format, and reaching for a private name across a module boundary is the
#: same coupling with less honesty.
PORCELAIN_UNTRACKED = "??"
PORCELAIN_IGNORED = "!!"

#: The reason codes a refusal names, plus the inventory-failure one. Reason codes rather than prose,
#: because spec R5.6 requires the event to name WHICH condition held and a caller (or a test) must be
#: able to assert the condition rather than match a sentence.
RETENTION_DIRTY_TRACKED = "dirty-tracked-file"
RETENTION_UNKNOWN_UNTRACKED = "unknown-untracked-file"
RETENTION_UNCOLLECTED_SUBMISSION = "uncollected-submission"
RETENTION_INVENTORY_FAILED = "inventory-failed"
#: Added 2026-09-30 by 18kuc-wux30 Order 01 (`97guk-cox12`, spec R5.7): teardown is refused while the lane's
#: commits have not reached the integration target or when the landing question is unanswerable.
RETENTION_UNLANDED_LANE_COMMITS = "unlanded-lane-commits"

#: Added 2026-10-07 by 81cop-gid51 E-01: review turn failure retention codes.
RETENTION_REVIEW_ORCHESTRATOR_FAILED = "review-orchestrator-failed"
RETENTION_REVIEW_HOST_ERROR = "review-host-error"
RETENTION_REVIEW_TURN_EXITED = "review-turn-exited"
RETENTION_REVIEW_TURN_FAILED = "review-turn-failed"

REVIEW_ORCHESTRATOR_FAILED = RETENTION_REVIEW_ORCHESTRATOR_FAILED
REVIEW_HOST_ERROR = RETENTION_REVIEW_HOST_ERROR
REVIEW_TURN_EXITED = RETENTION_REVIEW_TURN_EXITED
REVIEW_TURN_FAILED = RETENTION_REVIEW_TURN_FAILED

#: Added 2026-10-17 by qchan-02 (57xaf-ruv70) E-02: question parking retention code.
RETENTION_AWAITING_HUMAN = "awaiting-human"


#: RETIRED AS A REFUSAL REASON by the 2026-09-18 amendment to spec R5.5 (`laneign` `78vig-nof54`), and kept
#: DEFINED rather than deleted for two reasons: historical run records already carry the literal in
#: their `retention_reasons`, so a reader decoding them needs the name to stay meaningful, and removing
#: a public module constant would break an importer for no gain.
#:
#: NEVER EMITTED BY `reason_codes` NOW, deliberately. R5.6 makes a reason code the record of a REFUSAL,
#: and a gitignored file no longer refuses anything, so emitting it would assert a refusal that did not
#: happen - and would break the invariant that a classified lane has NO reason codes. The paths
#: themselves are still enumerated and still recorded in `as_dict()["unknown_ignored"]`, so the
#: diagnostic evidence survives without a false refusal claim attached to it.
RETENTION_UNKNOWN_IGNORED = "unknown-ignored-file"

#: How many offending paths the human-facing `reason` sentence names before summarizing the rest.
#:
#: A CAP IS NECESSARY AND IS NOT A LOSS OF EVIDENCE. Measured while building this: a real lane whose
#: `__pycache__` trees are ignored inventoried 4134 unknown ignored files, and inlining all of them
#: would produce a "reason" no human reads and a summary section that buries every other lane. The
#: EXACT COUNT is always stated, the full lists always survive in `as_dict()` (so the event carries
#: every path), and only the SENTENCE is truncated. Truncating the recorded evidence instead would be
#: the dishonest choice.
RETENTION_REASON_PATH_LIMIT = 10


def _name_paths(paths: Sequence[str]) -> str:
    """`a, b, c` for a short list; `a, b, c, ... and N more` past `RETENTION_REASON_PATH_LIMIT`."""
    shown = list(paths[:RETENTION_REASON_PATH_LIMIT])
    rest = len(paths) - len(shown)
    text = ", ".join(shown)
    if rest > 0:
        text += ", ... and {0} more".format(rest)
    return text


class LaneInventory(NamedTuple):
    """What a lane holds, classified for the retention decision (spec R5.5, R5.7).

    `readable` is `False` when the enumeration itself could not run. That is NOT the same as an empty
    inventory and must never be treated as one: an inventory that could not run knows nothing, so
    `classified` is `False` and the lane is preserved (spec R5.5's fail-toward-preservation rule).
    """

    lane_root: str
    readable: bool
    dirty_tracked: tuple[str, ...] = ()
    unknown_untracked: tuple[str, ...] = ()
    unknown_ignored: tuple[str, ...] = ()
    discardable: tuple[str, ...] = ()
    uncollected_submission: bool = False
    failure: str | None = None
    submission_detail: str | None = None
    unlanded_commits: bool = False
    superseded_verified: bool = False
    promoted_verified: bool = False
    item_retention_reasons: tuple[str, ...] = ()
    item_retention_detail: str | None = None

    @property
    def unknown(self) -> tuple[str, ...]:
        """Every path that BLOCKS teardown, in one tuple, sorted.

        `unknown_ignored` IS DELIBERATELY EXCLUDED as of the 2026-09-18 amendment to spec R5.5. This
        property feeds `classified`, so a gitignored path appearing here is exactly what made every
        clean lane unretirable; the ignored paths remain available as their own field for diagnostics.
        """
        return tuple(sorted(self.dirty_tracked + self.unknown_untracked))

    @property
    def classified(self) -> bool:
        """True only when EVERY condition in R5.5 / R5.7 is answered and none of them holds.

        R5.5 AS AMENDED 2026-09-18 (`laneign` `78vig-nof54`) and 2026-09-30 (`97guk-cox12`): the blocking
        conditions are an unreadable inventory, a dirty TRACKED file, an unknown UNTRACKED file, an
        uncollected submission, unlanded lane commits (spec R5.7), and any participating item that
        preserved this lane (`item_retention_reasons`). Gitignored files are disposable upon lane
        destruction and do not block teardown.
        """
        return (
            self.readable
            and not self.unknown
            and not self.uncollected_submission
            and not self.unlanded_commits
            and not self.item_retention_reasons
        )

    @property
    def reason_codes(self) -> tuple[str, ...]:
        """WHICH conditions held, as stable codes (spec R5.6, R5.7). Empty for a classified lane."""
        codes: list[str] = []
        if not self.readable:
            codes.append(RETENTION_INVENTORY_FAILED)
        if self.dirty_tracked:
            codes.append(RETENTION_DIRTY_TRACKED)
        if self.unknown_untracked:
            codes.append(RETENTION_UNKNOWN_UNTRACKED)
        # NO CODE FOR `unknown_ignored`: it is not a refusal reason under amended R5.5, and R5.6 makes a
        # reason code the record of a refusal. See `RETENTION_UNKNOWN_IGNORED`.
        if self.uncollected_submission:
            codes.append(RETENTION_UNCOLLECTED_SUBMISSION)
        if self.unlanded_commits:
            codes.append(RETENTION_UNLANDED_LANE_COMMITS)
        for code in self.item_retention_reasons:
            cleaned = str(code).strip()
            if cleaned and cleaned not in codes:
                codes.append(cleaned)
        return tuple(codes)

    @property
    def reason(self) -> str:
        """One human sentence naming the specific conditions and the paths behind them.

        NAMES THE CONDITION AND ITS EVIDENCE, deliberately, because spec R5.6 forbids a generic
        message: "preserved" with no reason is what forced a hand inspection of five lanes to find the
        one that mattered.
        """
        if self.classified:
            return "every path in the lane is accounted for; teardown is authorized"
        parts: list[str] = []
        if not self.readable:
            parts.append(
                "the lane inventory could not run ({0}), so nothing about this lane is known".format(
                    self.failure or "reason unavailable"
                )
            )
        if self.dirty_tracked:
            parts.append(
                "{0} dirty TRACKED file(s): {1}".format(
                    len(self.dirty_tracked), _name_paths(self.dirty_tracked)
                )
            )
        if self.unknown_untracked:
            parts.append(
                "{0} unknown UNTRACKED file(s): {1}".format(
                    len(self.unknown_untracked), _name_paths(self.unknown_untracked)
                )
            )
        # `unknown_ignored` IS NOT NAMED HERE. This sentence explains a REFUSAL, and under amended R5.5
        # a gitignored file never causes one, so listing it would name a cause that is not a cause -
        # and on a real lane the 4170 bytecode paths would bury the one dirty file that IS the cause.
        if self.uncollected_submission:
            parts.append(
                "an uncollected submission ({0})".format(
                    self.submission_detail or "no attempt-keyed collection receipt"
                )
            )
        if self.unlanded_commits:
            parts.append(
                "unlanded lane commits (commits on the lane branch have not reached the integration target)"
            )
        if self.item_retention_reasons:
            parts.append(
                "participating item(s) preserved this lane ({0})".format(
                    self.item_retention_detail or ", ".join(self.item_retention_reasons)
                )
            )
        return "the lane holds content the driver cannot account for: " + "; ".join(
            parts
        )

    def as_dict(self) -> dict[str, Any]:
        """The inventory as event/state fields, so a record carries the evidence, not a summary."""
        return {
            "lane_root": self.lane_root,
            "inventory_readable": self.readable,
            "inventory_failure": self.failure,
            "dirty_tracked": list(self.dirty_tracked),
            "unknown_untracked": list(self.unknown_untracked),
            "unknown_ignored": list(self.unknown_ignored),
            "discardable": list(self.discardable),
            "uncollected_submission": self.uncollected_submission,
            "submission_detail": self.submission_detail,
            "unlanded_commits": self.unlanded_commits,
            "superseded_verified": self.superseded_verified,
            "promoted_verified": self.promoted_verified,
            "item_retention_reasons": list(self.item_retention_reasons),
            "item_retention_detail": self.item_retention_detail,
            "retention_reasons": list(self.reason_codes),
        }


def _is_artifact_meta_lock(path: str) -> bool:
    """Is ``path`` an `artifact_meta` per-record write lock (see `artifact_meta.is_meta_lock_relpath`)?"""
    from agent_workflows import artifact_meta as _am

    return _am.is_meta_lock_relpath(path)


def _is_driver_written_history_sidecar(path: str) -> bool:
    """Is ``path`` (lane-relative, porcelain-style) the GLOBAL history sidecar?

    dirtygates-03 (`79yuh-rod24`). Split out as its own named predicate rather than inlined so the
    inventory's classification loop keeps reading as a list of named rules, and so the path comes from
    `record_history.SIDECAR_RELPATH` (the one definition of where the sidecar lives) instead of a
    second hardcoded literal that could drift from it.

    Deliberately an EXACT match on that one relative path: nothing else under the records tree, and no
    other `.jsonl`, is treated as driver-written by this rule.

    NOTE THE `./` PREFIX IS REMOVED WITH `removeprefix`, NOT `lstrip`. `lstrip("./")` strips a CHARACTER
    SET, so it eats the leading dot of `.aw/...` and yields `aw/records/history.jsonl`, which matches
    nothing. That was written here first and measured failing, so it is recorded rather than silently
    corrected: every path this predicate cares about begins with a dot.
    """
    from agent_workflows import record_history as _rh

    candidate = path.strip().strip('"')
    return candidate.removeprefix("./") == _rh.SIDECAR_RELPATH


def driver_written_lane_paths(lane_root: Path | str) -> set[str]:
    """The lane-relative paths the DRIVER itself materialized, read from the SEALED MANIFEST (R5.5).

    FROM THE MANIFEST, NEVER A HARDCODED PATH LIST (plan `92vuf-rav62` F-4, spec R6.1): the manifest child
    `43qeb-fip42` writes is the single record of what the driver put in the lane, so deriving this from it
    means the two cannot drift the first time the control layout changes. A hardcoded list would agree
    today and be wrong silently after the next layout change.

    Returns the LISTED INPUTS of every revision present, plus each revision's manifest FILE. The
    manifest does not list itself - it cannot, since its own digest is not knowable while it is being
    written - so its path is DERIVED from the manifest module's own `lane_input_manifest_path` rather
    than spelled out here, which keeps one definition of the layout (R6.1).

    THE REVISION DIRECTORY IS DELIBERATELY *NOT* RETURNED, and that choice is the difference between
    manifest-sourced and path-sourced classification. Returning the directory would make ANY file a
    worker dropped inside it discardable, so an unexplained file would be destroyed because of WHERE it
    sits rather than because a record accounts for it - which is the hardcoded-path-list behavior spec
    R5.5 forbids and the wrong direction for the fail-toward-preservation rule. So an unexpected file
    under a revision directory stays UNKNOWN and preserves the lane.

    An unreadable or absent manifest yields the EMPTY set, not a guess. That is the same fail-closed
    direction: with no record of what the driver wrote, everything in the lane is unknown and the lane
    is preserved.
    """
    root = Path(lane_root)
    paths: set[str] = set()
    latest = latest_lane_input_revision(root)
    if latest is not None:
        for revision in range(1, latest + 1):
            document = read_lane_input_manifest(root, revision)
            if document is None:
                continue
            # The manifest FILE, derived from the owning module's own layout function so this holds no
            # second copy of the path grammar.
            with contextlib.suppress(ValueError):
                paths.add(
                    lane_input_manifest_path(root, revision)
                    .relative_to(root)
                    .as_posix()
                )
            for entry in document.get("inputs") or []:
                declared = entry.get("path")
                if isinstance(declared, str) and declared:
                    paths.add(declared)

    # Account for external-records (companion and home) baseline manifest and digest-verified
    # staged copies independently of whether a lane-input manifest revision exists. Only regular
    # non-symlink files strictly inside `lane_root / ".aw" / "records"` whose current SHA-256
    # matches the recorded baseline digest are added; any modified-but-unrouted or newly-created
    # unrouted file remains unknown so spec 50wuq-buw14 R5.5 fail-toward-preservation holds.
    baseline_file = root / COMPANION_STAGED_BASELINE_REL
    if baseline_file.is_file() and not baseline_file.is_symlink():
        strict_entries, strict_err = _parse_companion_staged_baseline_strict(root)
        if strict_err is None and strict_entries is not None:
            all_keys_valid = all(
                _is_valid_companion_baseline_rel(k) is not None for k in strict_entries
            )
            try:
                root_res = root.resolve()
            except OSError:
                root_res = None
            if root_res is not None and all_keys_valid:
                paths.add(COMPANION_STAGED_BASELINE_REL)
            if root_res is not None:
                records_root = root / ".aw" / "records"
                if (
                    strict_entries
                    and records_root.is_dir()
                    and not records_root.is_symlink()
                ):
                    try:
                        records_root_res = records_root.resolve()
                        records_root_res.relative_to(root_res)
                    except (OSError, ValueError):
                        records_root_res = None
                    if records_root_res is not None:
                        for rel_posix, expected_sha in strict_entries.items():
                            norm_rel = _is_valid_companion_baseline_rel(rel_posix)
                            if norm_rel is None:
                                continue
                            rel_path = Path(norm_rel)
                            try:
                                _assert_no_symlink_components(
                                    root_res, Path(".aw") / "records" / rel_path
                                )
                                candidate = records_root / rel_path
                                if not candidate.is_file() or candidate.is_symlink():
                                    continue
                                candidate_res = candidate.resolve()
                                candidate_res.relative_to(records_root_res)
                                if _sha256_file(candidate_res) == expected_sha:
                                    paths.add(f".aw/records/{norm_rel}")
                            except (OSError, ValueError):
                                continue

    # Account for staged local_inputs manifest and digest-verified untouched staged copies so
    # clean lanes tear down while any worker-modified staged file remains unknown and preserved.
    local_manifest_file = root / LOCAL_INPUTS_MANIFEST_REL
    if local_manifest_file.is_file() and not local_manifest_file.is_symlink():
        try:
            local_root_res: Path | None = root.resolve()
            _assert_no_symlink_components(
                local_root_res, Path(LOCAL_INPUTS_MANIFEST_REL)
            )
            local_manifest_file.resolve().relative_to(local_root_res)
            paths.add(LOCAL_INPUTS_MANIFEST_REL)
        except (OSError, ValueError):
            local_root_res = None

        if local_root_res is not None:
            from agent_workflows import ipd_schema as _ipd_schema

            for rel_posix, expected_sha in read_local_inputs_manifest(root).items():
                if _ipd_schema.validate_local_input_path(rel_posix) is not None:
                    continue
                norm_rel = _normalize_local_input_rel(rel_posix)
                rel_path = Path(norm_rel)
                try:
                    _assert_no_symlink_components(local_root_res, rel_path)
                    candidate = local_root_res / rel_path
                    if not candidate.is_file() or candidate.is_symlink():
                        continue
                    candidate_res = candidate.resolve()
                    candidate_res.relative_to(local_root_res)
                    if _sha256_file(candidate_res) == expected_sha:
                        paths.add(norm_rel)
                except (OSError, ValueError):
                    continue

    # Account for Set-shared baselines staged and promoted manifests plus digest-verified
    # regular non-symlink files strictly under `.aw/state/set-baselines/` so clean lanes tear
    # down after staging/promotion while unpromoted, modified, or conflicting files stay unknown.
    sb_staged_file = root / SET_BASELINES_MANIFEST_REL
    if sb_staged_file.is_file() and not sb_staged_file.is_symlink():
        try:
            sb_root_res: Path | None = root.resolve()
            _assert_no_symlink_components(sb_root_res, Path(SET_BASELINES_MANIFEST_REL))
            sb_staged_file.resolve().relative_to(sb_root_res)
            paths.add(SET_BASELINES_MANIFEST_REL)
        except (OSError, ValueError):
            sb_root_res = None

        if sb_root_res is not None:
            for rel_posix, expected_sha in read_set_baselines_manifest(root).items():
                if not rel_posix.startswith(SET_BASELINES_REL_PREFIX + "/"):
                    continue
                rel_path = Path(rel_posix)
                try:
                    _assert_no_symlink_components(sb_root_res, rel_path)
                    candidate = sb_root_res / rel_path
                    if not candidate.is_file() or candidate.is_symlink():
                        continue
                    candidate_res = candidate.resolve()
                    candidate_res.relative_to(sb_root_res)
                    if _sha256_file(candidate_res) == expected_sha:
                        paths.add(rel_posix)
                except (OSError, ValueError):
                    continue

    sb_promoted_file = root / SET_BASELINES_PROMOTED_MANIFEST_REL
    if sb_promoted_file.is_file() and not sb_promoted_file.is_symlink():
        try:
            sb_prom_root_res: Path | None = root.resolve()
            _assert_no_symlink_components(
                sb_prom_root_res, Path(SET_BASELINES_PROMOTED_MANIFEST_REL)
            )
            sb_promoted_file.resolve().relative_to(sb_prom_root_res)
            paths.add(SET_BASELINES_PROMOTED_MANIFEST_REL)
        except (OSError, ValueError):
            sb_prom_root_res = None

        if sb_prom_root_res is not None:
            promoted_map, _conflict_keys = read_set_baselines_promoted_manifest(root)
            for rel_posix, expected_sha in promoted_map.items():
                if not rel_posix.startswith(SET_BASELINES_REL_PREFIX + "/"):
                    continue
                rel_path = Path(rel_posix)
                try:
                    _assert_no_symlink_components(sb_prom_root_res, rel_path)
                    candidate = sb_prom_root_res / rel_path
                    if not candidate.is_file() or candidate.is_symlink():
                        continue
                    candidate_res = candidate.resolve()
                    candidate_res.relative_to(sb_prom_root_res)
                    if _sha256_file(candidate_res) == expected_sha:
                        paths.add(rel_posix)
                except (OSError, ValueError):
                    continue
    return paths


class SubmissionRetention(NamedTuple):
    """Whether a lane's submissions are accounted for, and which lane paths that authorizes (R2.5)."""

    uncollected: bool
    detail: str | None
    collected_paths: tuple[str, ...]


def submission_retention(
    *,
    run_dir: Path | None,
    item: dict[str, Any] | None,
    lane_root: Path | str,
    attempt: int | None = None,
) -> SubmissionRetention:
    """Answer "is a submission still uncollected?" from the COLLECTION RECEIPT (spec R2.5, R5.5).

    THE RECEIPT IS THE ONLY AUTHORITY, and this is the half a reviewer caught being wrong (plan
    `92vuf-rav62` OQ-02): the sealed INPUT manifest records what was materialized IN, while collection is
    OUT, so the manifest cannot answer this. Nor may path presence answer it - a submission can sit at
    the driver-side destination because a PREVIOUS attempt put it there, and a collection can have
    FAILED after creating the destination directory. So:

      * NO receipt            -> UNCOLLECTED. Absence means not collected (R2.5), never "nothing to
                                collect", because a driver that crashed before collecting leaves
                                exactly this state and its lane holds the only copy.
      * receipt `in-progress` -> UNCOLLECTED. The collection was interrupted part-way.
      * any submission `failed` -> UNCOLLECTED, naming it. A failure recorded as failed is precisely
                                what R2.5 requires so it is distinguishable from a lane that wrote
                                nothing.
      * complete, every submission `collected` or `absent` -> accounted for.

    `collected_paths` is the lane-relative source of each submission the receipt says was COLLECTED,
    which is what authorizes discarding that file: the driver provably holds its own copy (R2.2 keeps
    the lane's copy too, and this is where that copy is finally spent). A submission recorded `absent`
    authorizes NOTHING, so a file that appears under the submission tree anyway stays unknown.
    """
    if run_dir is None or item is None:
        return SubmissionRetention(
            uncollected=True,
            detail="no run directory or item was supplied, so no collection receipt can be read",
            collected_paths=(),
        )
    n = attempt_key(item) if attempt is None else attempt
    receipt = read_collection_receipt(run_dir, item, n)
    if receipt is None:
        try:
            lane = Path(lane_root).resolve(strict=True)
            sub_tree = lane_submission_root(lane, run_dir.name, item).parent
            has_files = False
            if sub_tree.exists():

                def _walk_err(err: OSError) -> None:
                    raise err

                for _root, _dirs, filenames in os.walk(sub_tree, onerror=_walk_err):
                    if filenames:
                        has_files = True
                        break
            if not has_files:
                return SubmissionRetention(
                    uncollected=False,
                    detail="the lane's submission tree holds no file for this run, so there is nothing to collect",
                    collected_paths=(),
                )
        except Exception as exc:
            return SubmissionRetention(
                uncollected=True,
                detail="submission tree enumeration failed: {0}".format(exc),
                collected_paths=(),
            )
        return SubmissionRetention(
            uncollected=True,
            detail=(
                "no attempt-keyed collection receipt at {0}; absence means NOT collected "
                "(spec R2.5)".format(collection_receipt_path(run_dir, item, n).name)
            ),
            collected_paths=(),
        )
    if receipt.get("status") != RECEIPT_COMPLETE:
        return SubmissionRetention(
            uncollected=True,
            detail="collection receipt status is {0!r}, not {1!r}".format(
                receipt.get("status"), RECEIPT_COMPLETE
            ),
            collected_paths=(),
        )
    lane = Path(lane_root)
    collected: list[str] = []
    failed: list[str] = []
    for record in receipt.get("submissions") or []:
        result = record.get("result")
        if result == "failed":
            failed.append(str(record.get("name")))
            continue
        if result != "collected":
            continue
        source = record.get("source")
        if not isinstance(source, str) or not source:
            continue
        with contextlib.suppress(ValueError):
            collected.append(Path(source).relative_to(lane).as_posix())
    if failed:
        return SubmissionRetention(
            uncollected=True,
            detail="collection FAILED for: {0}".format(", ".join(sorted(failed))),
            collected_paths=tuple(sorted(collected)),
        )
    return SubmissionRetention(
        uncollected=False,
        detail="collection receipt is complete and records no failure",
        collected_paths=tuple(sorted(collected)),
    )


def _is_within(candidate: str, prefixes: Sequence[str]) -> bool:
    """True when the POSIX-style `candidate` IS one of `prefixes` or lies underneath one.

    Segment-aware on purpose: a plain `startswith` would let `.aw/state/lane-inputs-scratch/x` be
    absorbed by the prefix `.aw/state/lane-inputs`, which would classify an unknown file as
    driver-written - the exact direction this whole function must never fail in.
    """
    for prefix in prefixes:
        if not prefix:
            continue
        clean = prefix.rstrip("/")
        if candidate == clean or candidate.startswith(clean + "/"):
            return True
    return False


def _resolve_repo_root_from_lane(lane: Path) -> Path | None:
    """Resolve the main repository working root from a lane path, or None if unresolvable."""
    from agent_workflows import ipd_lifecycle

    common_dir = ipd_lifecycle.checkout_git_common_dir(lane)
    if common_dir is None:
        return None
    if common_dir.name == ".git" and common_dir.parent.is_dir():
        return common_dir.parent
    rc, out, _err = runner_shared._run_git(lane, ["worktree", "list", "--porcelain"])
    if rc == 0:
        for line in out.splitlines():
            if line.startswith("worktree "):
                candidate = Path(line[len("worktree ") :].strip())
                if candidate.is_dir():
                    return candidate
                break
    return None


def _verify_superseded_lane(
    *,
    lane: Path,
    branch: str,
    repo: Path | None,
    item: dict[str, Any] | None,
    target: str | None,
    ignore_self_owner: bool,
) -> bool:
    """Fail-closed check authorizing teardown of a verified LANE_SUPERSEDED lane."""
    try:
        from agent_workflows import worktree_lease

        effective_repo = (
            Path(repo) if repo is not None else _resolve_repo_root_from_lane(lane)
        )
        if effective_repo is None:
            return False
        lane_id = worktree_lease.lane_id_from_branch(branch)
        if lane_id is None:
            return False
        safe, _reason = worktree_lease.lane_is_safe_to_adopt(effective_repo, lane_id)
        if not safe:
            return False
        if not ignore_self_owner:
            st = worktree_lease.inspect_lane(effective_repo, lane_id)
            if st.owner_live is True:
                return False
        lane_dict: dict[str, Any] = {
            "branch": branch,
            "lane_id": lane_id,
            "worktree": str(lane),
            "id6": str((item or {}).get("id6") or ""),
            "configured_file": str((item or {}).get("configured_file") or ""),
        }
        effective_target = target or runner_shared.LANE_INTEGRATION_TARGET_FALLBACK
        classif = runner_shared.classify_lane_integration(
            effective_repo,
            lane_dict,
            target=effective_target,
            ignore_self_owner=ignore_self_owner,
        )
        if classif.get("lane_state") != runner_shared.LANE_SUPERSEDED:
            return False
        return (
            runner_shared.lane_plan_is_executed_on_target(
                effective_repo, lane_dict, target=effective_target
            )
            is True
        )
    except Exception:
        return False


def _verify_promoted_only_lane(
    *,
    lane: Path,
    branch: str,
    repo: Path | None,
    base_commit: str | None,
    promoted_paths: Sequence[str] | None,
    promoted_commit: str | None,
    target: str | None,
) -> bool:
    """Fail-closed check authorizing teardown when lane commits are covered by promoted paths."""
    try:
        effective_repo = (
            Path(repo) if repo is not None else _resolve_repo_root_from_lane(lane)
        )
        if effective_repo is None:
            return False
        if not branch or not base_commit or not promoted_paths or not promoted_commit:
            return False
        effective_target = target or runner_shared.LANE_INTEGRATION_TARGET_FALLBACK
        return runner_shared.lane_commits_covered_by_promoted_paths(
            effective_repo,
            branch,
            base_commit=str(base_commit),
            promoted_paths=promoted_paths,
            promoted_commit=str(promoted_commit),
            target=effective_target,
        )
    except Exception:
        return False


def inventory_lane(
    *,
    lane_root: Path | str,
    run_dir: Path | None = None,
    item: dict[str, Any] | None = None,
    attempt: int | None = None,
    git_runner: Callable[[Path, list[str]], tuple[int, str, str]] | None = None,
    branch: str | None = None,
    repo: Path | None = None,
    attempts: Sequence[int] | None = None,
    allow_superseded: bool = False,
    target: str | None = None,
    ignore_self_owner: bool = False,
    promoted_paths: Sequence[str] | None = None,
    promoted_base_commit: str | None = None,
    promoted_commit: str | None = None,
    allow_no_run_if_no_submissions: bool = False,
) -> LaneInventory:
    """Classify everything a lane holds BEFORE any teardown decision (spec R5.5, R5.7, criterion A15, A21).

    HOST-NEUTRAL (spec R2.6): both drivers call THIS, and neither reimplements any part of it, so the
    rule cannot be present on one host and absent on the other (orchestrator CID-2/CID-3).

    Enumerates with `LANE_INVENTORY_STATUS_ARGS`, which SEES IGNORED FILES. That is the specific
    hazard this function exists for (plan `92vuf-rav62` F-1): enumerating only untracked content would
    leave ignored content invisible, and "ignored means disposable" is exactly the reasoning that
    destroyed lane content silently before.

    Then each entry is classified:
      * a DIRTY TRACKED path is always UNKNOWN. The driver never writes tracked content into a lane as
        control data (everything it materializes lands under the gitignored `.aw/state/` prefix), so a
        tracked modification is by construction the worker's work;
      * an untracked or ignored path is DISCARDABLE when the SEALED MANIFEST says the driver wrote it,
        or when the COLLECTION RECEIPT says that submission was collected;
      * unlanded commits on the lane branch refuse teardown (spec R5.7);
      * everything else is UNKNOWN, bucketed by whether git called it untracked or ignored so the
        refusal can name WHICH condition held (R5.6).

    FAILS TOWARD PRESERVATION. A non-zero git exit, an unreadable lane, or any exception yields
    `readable=False`, which makes `classified` False. An unanswerable landing question (missing or
    unresolvable branch) likewise fails toward preservation. `git_runner` is injectable for tests only;
    it defaults to the shared `runner_shared._run_git` so no second git wrapper is introduced (R6.1).
    """
    lane = Path(lane_root)
    runner = git_runner or runner_shared._run_git
    try:
        rc, out, err = runner(lane, list(LANE_INVENTORY_STATUS_ARGS))
    except Exception as exc:  # pragma: no cover - defensive; any failure must preserve
        return LaneInventory(
            lane_root=str(lane),
            readable=False,
            failure="{0}: {1}".format(type(exc).__name__, exc),
        )
    if rc != 0:
        return LaneInventory(
            lane_root=str(lane),
            readable=False,
            failure="git {0} exited {1}: {2}".format(
                " ".join(LANE_INVENTORY_STATUS_ARGS), rc, (err or out).strip()
            ),
        )

    if attempts:
        uncollected_any = False
        collected_union: set[str] = set()
        failing_details: list[str] = []
        last_detail: str | None = None
        for att_no in attempts:
            res = submission_retention(
                run_dir=run_dir, item=item, lane_root=lane, attempt=att_no
            )
            collected_union.update(res.collected_paths)
            if res.detail:
                last_detail = res.detail
            if res.uncollected:
                uncollected_any = True
                if res.detail:
                    failing_details.append(f"attempt {att_no}: {res.detail}")
        if uncollected_any:
            agg_detail: str | None = (
                "; ".join(failing_details) if failing_details else last_detail
            )
        else:
            agg_detail = last_detail
        submissions = SubmissionRetention(
            uncollected=uncollected_any,
            detail=agg_detail,
            collected_paths=tuple(sorted(collected_union)),
        )
    elif allow_no_run_if_no_submissions and run_dir is None and item is None:
        try:
            sub_empty = _lane_submission_root_is_empty(lane / LANE_SUBMISSION_SUBDIR)
        except OSError as exc:
            submissions = SubmissionRetention(
                uncollected=True,
                detail=f"submission tree enumeration failed: {exc}",
                collected_paths=(),
            )
        else:
            if sub_empty:
                submissions = SubmissionRetention(
                    uncollected=False,
                    detail="interactive worktree has no run submission files",
                    collected_paths=(),
                )
            else:
                submissions = SubmissionRetention(
                    uncollected=True,
                    detail="worktree holds uncollected files under lane submission directory",
                    collected_paths=(),
                )
    else:
        submissions = submission_retention(
            run_dir=run_dir, item=item, lane_root=lane, attempt=attempt
        )
    accounted = sorted(
        driver_written_lane_paths(lane) | set(submissions.collected_paths)
    )
    local_inputs_manifest_keys = set(read_local_inputs_manifest(lane))
    set_baselines_manifest_keys = set(read_set_baselines_manifest(lane))
    _sb_promoted_map, _sb_conflict_tuple = read_set_baselines_promoted_manifest(lane)
    set_baselines_conflict_keys = set(_sb_conflict_tuple)

    baseline_path = lane / COMPANION_STAGED_BASELINE_REL
    baseline_is_symlink = baseline_path.is_symlink()
    has_companion_baseline = baseline_path.is_file() and not baseline_is_symlink
    wt_records = lane / ".aw" / "records"
    has_companion_staged = (
        has_companion_baseline
        or baseline_is_symlink
        or companion_staged_records_root(lane) is not None
    )
    if not has_companion_staged and (wt_records.exists() or wt_records.is_symlink()):
        try:
            from agent_workflows import project_context

            ctx = None
            for probe_repo in (repo, lane) if repo is not None else (lane,):
                try:
                    ctx = project_context.resolve_project_context(
                        target_repo=str(probe_repo)
                    )
                    break
                except Exception:
                    continue
            if is_external_records_backend(ctx):
                if wt_records.is_symlink():
                    has_companion_staged = True
                else:
                    records_raw = (getattr(ctx, "logical_roots", None) or {}).get(
                        "records"
                    )
                    if (
                        records_raw
                        and Path(records_raw).resolve() != wt_records.resolve()
                    ):
                        has_companion_staged = True
        except Exception:
            pass

    effective_target = target or runner_shared.LANE_INTEGRATION_TARGET_FALLBACK
    superseded_verified = False
    promoted_verified = False
    if not branch:
        unlanded = True
    else:
        landed = runner_shared.lane_work_has_landed(
            lane, str(branch), target=effective_target
        )
        unlanded = landed is not True
        if unlanded and allow_superseded:
            if _verify_superseded_lane(
                lane=lane,
                branch=str(branch),
                repo=repo,
                item=item,
                target=effective_target,
                ignore_self_owner=ignore_self_owner,
            ):
                unlanded = False
                superseded_verified = True
        if unlanded and promoted_paths:
            if _verify_promoted_only_lane(
                lane=lane,
                branch=str(branch),
                repo=repo,
                base_commit=promoted_base_commit,
                promoted_paths=promoted_paths,
                promoted_commit=promoted_commit,
                target=effective_target,
            ):
                unlanded = False
                promoted_verified = True

    dirty_tracked: list[str] = []
    unknown_untracked: list[str] = []
    unknown_ignored: list[str] = []
    discardable: list[str] = []
    for status, path in parse_porcelain_entries(out):
        if status not in (PORCELAIN_UNTRACKED, PORCELAIN_IGNORED):
            dirty_tracked.append(path)
            continue
        norm_path = path.strip().strip('"').removeprefix("./")
        if _is_within(path, accounted) or runner_shared.generated_manifest_paths(
            [path]
        ):
            # RETIRED GENERATED INDEX MANIFESTS were driver-written prior to spec `45xew-rij49` 4.5, and this
            # was MEASURED rather than anticipated: `aw ipd finalize` - which the DRIVER runs, inside
            # the lane - used to regenerate them on every success, so EVERY successfully finalized lane
            # held them. Finalize no longer writes them (plan `85bek-qan38`, spec `45xew-rij49` 4.5), and
            # `generated_manifest_paths` now returns an empty list while keeping the shared predicate
            # call site intact.
            #
            # THE PREDICATE IS THE EXISTING SHARED ONE (`generated_manifest_paths`, spec R6.1), not a
            # second name list: the repository already has ONE definition of "this file is a generated
            # manifest, so a difference in it is not substantive and is fixed by regenerating rather
            # than by editing", and the integration layer already consumes it for exactly that reason.
            #
            # WHY WIDENING DISCARDABILITY IS SAFE *HERE* SPECIFICALLY, since widening is the dangerous
            # direction: these two files are byte-deterministically regenerated from the artifact files
            # by `aw index plans`, are gitignored in an installed repository, and are deliberately
            # excluded from every `aw` verb's commit set. So losing one costs a mechanical regeneration,
            # never work. Matched by BASENAME rather than by ignore status on purpose, because a fresh
            # test repo has no installed ignore file and reports them UNTRACKED while this repository
            # reports them IGNORED - and the rule must hold in both.
            discardable.append(path)
        elif _is_artifact_meta_lock(path):
            # An `artifact_meta` write lock (`.aw/state/locks/meta-<key>.lock`). Since 24nef-poc55 every
            # setter in a lane writes through `artifact_meta`, which takes this per-record lock, so a
            # lane that changed a status holds one. It is an empty coordination file, never work, so
            # it is discardable; matched on exactly that shape, owned by `artifact_meta`.
            discardable.append(path)
        elif (
            _is_driver_written_history_sidecar(path)
            and norm_path not in local_inputs_manifest_keys
        ):
            # THE GLOBAL HISTORY SIDECAR is driver-written too, for the same MEASURED reason the index
            # manifests above are, and it became reachable in a lane only when dirtygates-03 (`79yuh-rod24`)
            # moved the BACKLOG CLOSE inside the lane: `aw backlog set` appends one record to
            # `.aw/records/history.jsonl` (`backlog.run_set` -> `record_history.append`), so every lane
            # that closes a backlog item now holds it. MEASURED before this clause existed: such a lane
            # was PRESERVED with "1 unknown IGNORED file(s): .aw/records/history.jsonl" on every run,
            # which is the same "refusing always" failure the index clause was added to prevent. Plans
            # are deliberately EXCLUDED from the sidecar, which is why a finalize-only lane never hit
            # this and the file had never appeared in a lane before.
            #
            # WHY DISCARDING IS SAFE HERE, since widening discardability is the dangerous direction and
            # this is the one judgement in this change that deserves stating plainly: the sidecar is
            # explicitly NON-AUTHORITATIVE by its own contract -- "no aw command's correctness depends
            # on it (deleting the sidecar changes only what an audit query can report)" -- it is
            # APPEND-ONLY so line order is irrelevant and nothing is overwritten, and it is gitignored
            # (`.aw/.gitignore`), so it is never committed and never reaches main from either tree. The
            # authoritative record of the same transition is the item file's own `## Workflow history`
            # block, which DOES ride the merge. So the cost of dropping the lane's copy is one missing
            # audit line, while the cost of NOT dropping it is a preserved lane on every close.
            #
            # SCOPED NARROWLY AND ON PURPOSE: exactly this one relative path, taken from
            # `record_history.SIDECAR_RELPATH` rather than pattern-matched, so no other `.jsonl` and no
            # other file under the records tree is swept in by accident.
            #
            # The metadata cutover (spec `45xew-rij49` 5.2 step 2, plan `37fac-dib97`) retired every sidecar
            # writer, so no lane writes this file any more; the rule stays so a lane that still holds
            # a leftover copy is not preserved for it.
            discardable.append(path)
        elif (
            status == PORCELAIN_UNTRACKED
            or norm_path in local_inputs_manifest_keys
            or norm_path == SET_BASELINES_REL_PREFIX
            or norm_path.startswith(SET_BASELINES_REL_PREFIX + "/")
            or norm_path in set_baselines_manifest_keys
            or norm_path in set_baselines_conflict_keys
            or (
                has_companion_staged
                and (
                    norm_path.rstrip("/") == ".aw/records"
                    or norm_path.startswith(".aw/records/")
                )
            )
        ):
            # A staged `local_inputs` file, any Set baseline file, or any unaccounted companion-staged
            # record under `.aw/records/` (unrouted edit, newly created record, or symlink) is
            # preserved like an unknown untracked file even when its path is gitignored, while
            # leaving unrelated gitignored residue under `unknown_ignored`.
            unknown_untracked.append(path)
        else:
            unknown_ignored.append(path)

    if has_companion_staged and wt_records.is_symlink():
        unknown_untracked.append(".aw/records")

    if has_companion_baseline or baseline_is_symlink:
        strict_entries, strict_err = _parse_companion_staged_baseline_strict(lane)
        if strict_err is not None or strict_entries is None:
            unknown_untracked.append(COMPANION_STAGED_BASELINE_REL)
        else:
            try:
                lane_res: Path | None = lane.resolve()
            except OSError:
                lane_res = None
            wt_records_res: Path | None = None
            if (
                lane_res is not None
                and wt_records.is_dir()
                and not wt_records.is_symlink()
                and not _has_symlink_component(lane_res, Path(".aw") / "records")
            ):
                try:
                    cand_rec_res = wt_records.resolve()
                    cand_rec_res.relative_to(lane_res)
                    wt_records_res = cand_rec_res
                except (OSError, ValueError):
                    wt_records_res = None
            for rel_posix in strict_entries:
                norm_rel = _is_valid_companion_baseline_rel(rel_posix)
                if norm_rel is None:
                    raw_key = rel_posix.replace("\\", "/")
                    unknown_untracked.append(
                        f".aw/records/{raw_key}"
                        if raw_key
                        else COMPANION_STAGED_BASELINE_REL
                    )
                    continue
                if lane_res is None or wt_records_res is None:
                    unknown_untracked.append(f".aw/records/{norm_rel}")
                    continue
                try:
                    rel_p = Path(norm_rel)
                    _assert_no_symlink_components(
                        lane_res, Path(".aw") / "records" / rel_p
                    )
                    cand = wt_records / rel_p
                    if not cand.is_file() or cand.is_symlink():
                        unknown_untracked.append(f".aw/records/{norm_rel}")
                        continue
                    cand.resolve().relative_to(wt_records_res)
                except (OSError, ValueError):
                    unknown_untracked.append(f".aw/records/{norm_rel}")

    return LaneInventory(
        lane_root=str(lane),
        readable=True,
        dirty_tracked=tuple(sorted(set(dirty_tracked))),
        unknown_untracked=tuple(sorted(set(unknown_untracked))),
        unknown_ignored=tuple(sorted(set(unknown_ignored))),
        discardable=tuple(sorted(set(discardable))),
        uncollected_submission=submissions.uncollected,
        submission_detail=submissions.detail,
        unlanded_commits=unlanded,
        superseded_verified=superseded_verified,
        promoted_verified=promoted_verified,
    )


class LaneTeardownDecision(NamedTuple):
    """Whether a lane was torn down, and if not, exactly why (spec R5.5, R5.6)."""

    torn_down: bool
    inventory: LaneInventory
    error: str | None = None

    @property
    def preserved(self) -> bool:
        return not self.torn_down

    @property
    def reason(self) -> str:
        if self.error is not None:
            return "teardown was authorized but failed: {0}".format(self.error)
        return self.inventory.reason

    @property
    def reason_codes(self) -> tuple[str, ...]:
        return self.inventory.reason_codes


def teardown_lane_if_classified(
    *,
    repo: Path,
    handle: Any,
    run_dir: Path | None = None,
    item: dict[str, Any] | None = None,
    attempt: int | None = None,
    attempts: Sequence[int] | None = None,
    allow_superseded: bool = False,
    target: str | None = None,
    ignore_self_owner: bool = False,
    teardown: Callable[[Path, Any], None] | None = None,
    git_runner: Callable[[Path, list[str]], tuple[int, str, str]] | None = None,
    promoted_paths: Sequence[str] | None = None,
    promoted_base_commit: str | None = None,
    promoted_commit: str | None = None,
    allow_no_run_if_no_submissions: bool = False,
) -> LaneTeardownDecision:
    """THE teardown gate (spec R5.5). Tear a lane down ONLY when the inventory accounts for all of it.

    ONE DEFINITION, called by both drivers (spec R6.1, R2.6, orchestrator CID-2/CID-3). A driver may
    not call `teardown_isolation_worktree` for a lane on its own: that function force-removes the
    worktree AND deletes the branch, so reaching it without this gate is what destroys unexplained
    content.

    Returns a decision rather than raising, because the caller must RECORD the refusal (R5.6) and a
    preservation is a normal outcome, not an error. A teardown that was authorized but then FAILED is
    reported with its error and counts as preserved, since the lane is still there.

    FAIL TOWARD PRESERVATION, including a lane whose inventory could not run at all: see
    `inventory_lane`. `teardown`/`git_runner` are injectable for tests; the defaults are the shared
    implementations so no second teardown path and no second git wrapper exist.
    """
    inventory = inventory_lane(
        lane_root=getattr(handle, "path", ""),
        run_dir=run_dir,
        item=item,
        attempt=attempt,
        attempts=attempts,
        git_runner=git_runner,
        branch=getattr(handle, "branch", None),
        repo=repo,
        allow_superseded=allow_superseded,
        target=target,
        ignore_self_owner=ignore_self_owner,
        promoted_paths=promoted_paths,
        promoted_base_commit=promoted_base_commit,
        promoted_commit=promoted_commit,
        allow_no_run_if_no_submissions=allow_no_run_if_no_submissions,
    )
    if not inventory.classified:
        return LaneTeardownDecision(torn_down=False, inventory=inventory)
    remove = teardown or runner_shared.teardown_isolation_worktree
    try:
        remove(repo, handle)
    except Exception as exc:
        return LaneTeardownDecision(
            torn_down=False,
            inventory=inventory,
            error="{0}: {1}".format(type(exc).__name__, exc),
        )
    return LaneTeardownDecision(torn_down=True, inventory=inventory)


def item_recorded_attempt_in_lane(item: Mapping[str, Any], handle: Any) -> bool:
    """True if any attempt in `item` names `handle`'s lane id, worktree path, or branch (E-01)."""
    lane_id = getattr(handle, "lane_id", None)
    lane_path = str(getattr(handle, "path", ""))
    lane_branch = getattr(handle, "branch", None)
    for attempt in item.get("attempts") or []:
        if not isinstance(attempt, Mapping):
            continue
        w_id = attempt.get("worktree_lane_id")
        w_path = attempt.get("worktree")
        w_branch = attempt.get("worktree_branch")
        if lane_id and w_id == lane_id:
            return True
        if lane_path and w_path:
            if str(w_path) == lane_path:
                return True
            try:
                if Path(w_path).resolve() == Path(lane_path).resolve():
                    return True
            except Exception:
                pass
        if lane_branch and w_branch == lane_branch:
            return True
    return False


def item_lane_attempt_numbers(
    item: Mapping[str, Any] | None, handle: Any
) -> tuple[int, ...]:
    """Return every positive 1-based attempt number in ``item`` matching ``handle``."""
    if not isinstance(item, Mapping):
        return ()
    lane_id = getattr(handle, "lane_id", None)
    lane_path = str(getattr(handle, "path", ""))
    lane_branch = getattr(handle, "branch", None)
    matched: list[int] = []
    for idx, attempt in enumerate(item.get("attempts") or [], start=1):
        if not isinstance(attempt, Mapping):
            continue
        w_id = attempt.get("worktree_lane_id")
        w_path = attempt.get("worktree")
        w_branch = attempt.get("worktree_branch")
        is_match = False
        if lane_id and w_id == lane_id:
            is_match = True
        if not is_match and lane_path and w_path:
            if str(w_path) == lane_path:
                is_match = True
            else:
                try:
                    if Path(w_path).resolve() == Path(lane_path).resolve():
                        is_match = True
                except Exception:
                    pass
        if not is_match and lane_branch and w_branch == lane_branch:
            is_match = True
        if not is_match:
            continue
        num: int | None = None
        for key in ("number", "attempt"):
            val = attempt.get(key)
            if isinstance(val, bool) or val is None:
                continue
            try:
                parsed = int(val)
            except (TypeError, ValueError):
                continue
            if parsed > 0:
                num = parsed
                break
        if num is None:
            num = idx
        if num not in matched:
            matched.append(num)
    return tuple(matched)


def _lane_submission_root_is_empty(sub_root: Path | None) -> bool:
    """True if `sub_root` does not exist or contains no regular files (E-01)."""
    if sub_root is None or not sub_root.exists():
        return True
    if not sub_root.is_dir():
        return False
    for _root, _dirs, filenames in os.walk(sub_root):
        if filenames:
            return False
    return True


def _item_parked_off_sweep_lane(item: Mapping[str, Any], handle: Any) -> bool:
    """True when `item` parked its preserved work onto a branch/lane distinct from `handle`."""
    if str(item.get("review_parked_off_sweep_lane") or "").strip():
        return True
    p_branch = str(item.get("preserved_branch") or "").strip()
    h_branch = str(getattr(handle, "branch", "") or "").strip()
    if p_branch and p_branch != h_branch:
        return True
    p_lane_id = str(item.get("preserved_lane_id") or "").strip()
    h_lane_id = str(getattr(handle, "lane_id", "") or "").strip()
    if p_lane_id and p_lane_id != h_lane_id:
        return True
    return False


def _item_preserves_handle(item: Mapping[str, Any], handle: Any) -> bool:
    """True when `item`'s `preserved_*` fields target `handle` itself (not a parked branch/other lane)."""
    if _item_parked_off_sweep_lane(item, handle):
        return False
    h_lane_id = str(getattr(handle, "lane_id", "") or "").strip()
    p_lane_id = str(item.get("preserved_lane_id") or "").strip()
    if h_lane_id and p_lane_id and p_lane_id == h_lane_id:
        return True
    h_branch = str(getattr(handle, "branch", "") or "").strip()
    p_branch = str(item.get("preserved_branch") or "").strip()
    if h_branch and p_branch and p_branch == h_branch:
        return True
    h_path = str(getattr(handle, "path", "") or "").strip()
    p_path = str(item.get("preserved_worktree") or "").strip()
    if h_path and p_path:
        if p_path == h_path:
            return True
        try:
            if Path(p_path).resolve() == Path(h_path).resolve():
                return True
        except Exception:
            pass
    return False


def teardown_review_sweep_lane(
    *,
    repo: Path,
    handle: Any,
    run_dir: Path | None = None,
    items: Sequence[dict[str, Any]] | None = None,
    teardown: Callable[[Path, Any], None] | None = None,
    git_runner: Callable[[Path, list[str]], tuple[int, str, str]] | None = None,
) -> LaneTeardownDecision:
    """Retire the REVIEW SWEEP LANE at the end of a sweep, classifying before destroying anything.

    dirtygates Order 05 (`51dec-bug42`) E-11. THE PROBLEM THIS SOLVES, AST-verified at review round 2: the
    per-item teardown call site is reachable only through `if fin_rc == 0:` where `fin_rc` is
    `driver_finalize`'s return code, and a review MUST NEVER call `driver_finalize`. So a review lane had
    NO reachable teardown at any nesting, and no split of the enclosing integration guard could supply
    one. This is that teardown, and it is COORDINATOR-OWNED and runs ONCE, matching the sweep lane's
    single allocation: putting it on the per-item path would destroy the lane the NEXT review needs.

    IT IS NOT UNCONDITIONAL, which is the load-bearing half. `runner_shared.teardown_isolation_worktree`
    force-removes the worktree AND deletes the branch, and its own docstring states it "must only ever be
    called on a lane that holds NO work". A sweep that ends with an UNMERGED review - a stranded conflict,
    or an interrupted run - has a lane that DOES hold work. So this delegates to the EXISTING
    `teardown_lane_if_classified` gate (spec R5.5), which inventories the lane first (including ignored
    files) and REFUSES while it holds a dirty tracked file, unknown content, or an uncollected
    submission. No second classifier is written and no second teardown path exists.

    `items` IS EVERY ITEM THAT USED THE LANE, and it exists because the retention question is per ITEM
    while the lane is SHARED. MEASURED while writing this plan's regression: with no item at all,
    `submission_retention` answers "uncollected" by design ("absence means NOT collected", spec R2.5),
    which is the correct fail-toward-preservation answer for one item but makes a SHARED lane
    permanently unretirable no matter how clean it is. Passing ONE arbitrary item would be worse than
    either, since it would answer a question about that item's submissions and silently call it the
    lane's verdict.

    SO EVERY ITEM MUST BE ACCOUNTED FOR, and the gate is run once per item with the SAME lane: the lane
    is authorized for teardown only when NO item leaves an unexplained path or an uncollected
    submission, and each item's own collected paths are what authorize discarding its own files. That
    keeps R5.5's meaning ("the inventory accounts for ALL of it") true for a lane with many owners
    instead of quietly weakening it to "accounts for one owner's part of it".

    `items=None` still refuses on the submission question, which is the honest answer for a caller that
    cannot say who used the lane: it does not know, so it preserves.
    """
    if not items:
        return teardown_lane_if_classified(
            repo=repo,
            handle=handle,
            run_dir=run_dir,
            item=None,
            teardown=teardown,
            git_runner=git_runner,
        )

    # Pre-pass: collect item-level preservation reasons targeting `handle` itself so early-return
    # refusals inside the probe loop never drop them, while excluding items parked off onto a
    # separate `aw/parked/...` branch or another lane.
    preserved_item_codes: list[str] = []
    preserved_item_entries: list[str] = []
    item_preserves_this_lane: list[bool] = []
    for item in items:
        raw_reasons = item.get("preserved_retention_reasons") or ()
        item_reasons = [
            str(r).strip() for r in raw_reasons if isinstance(r, str) and r.strip()
        ]
        preserves_this = (
            bool(item_reasons)
            and not _item_parked_off_sweep_lane(item, handle)
            and (
                item_recorded_attempt_in_lane(item, handle)
                or _item_preserves_handle(item, handle)
            )
        )
        item_preserves_this_lane.append(preserves_this)
        if preserves_this:
            for code in item_reasons:
                if code not in preserved_item_codes:
                    preserved_item_codes.append(code)
            preserved_item_entries.append(
                f"{item.get('id6') or '<unknown>'} ({', '.join(item_reasons)})"
            )

    item_retention_reasons_tuple = tuple(preserved_item_codes)
    item_retention_detail = (
        "; ".join(preserved_item_entries) if preserved_item_entries else None
    )

    def _attach_item_retention(inv: LaneInventory) -> LaneInventory:
        if not item_retention_reasons_tuple:
            return inv
        return inv._replace(
            item_retention_reasons=item_retention_reasons_tuple,
            item_retention_detail=item_retention_detail,
        )

    # PROBE FIRST, DESTROY LAST. Every item's inventory must classify before anything is removed, so a
    # lane is never half-torn-down because item 3 turned out to hold something.
    lane_path = Path(getattr(handle, "path", ""))
    worst: LaneInventory | None = None
    accounted: set[str] = set()
    participating_items: list[dict[str, Any]] = []
    for item, preserves_this in zip(items, item_preserves_this_lane):
        recorded_attempt = item_recorded_attempt_in_lane(item, handle)
        sub_root = (
            lane_submission_root(lane_path, run_dir.name, item, 1)
            if run_dir and lane_path
            else None
        )
        if not recorded_attempt and not preserves_this:
            if _lane_submission_root_is_empty(sub_root):
                # Exempt (spec 50wuq-buw14 R2.5 amended): recorded no attempt in the sweep lane
                # and has no submission under its lane submission root -> nothing to collect.
                continue
            # Zero-attempt item with files under submission root: fail closed.
            probe = inventory_lane(
                lane_root=lane_path,
                run_dir=run_dir,
                item=item,
                git_runner=git_runner,
                branch=getattr(handle, "branch", None),
                repo=repo,
            )
            if not probe.uncollected_submission:
                probe = probe._replace(
                    uncollected_submission=True,
                    submission_detail=(
                        f"zero-attempt item {item.get('id6')} has uncollected files under submission root"
                    ),
                )
            return LaneTeardownDecision(
                torn_down=False, inventory=_attach_item_retention(probe)
            )

        probe = inventory_lane(
            lane_root=lane_path,
            run_dir=run_dir,
            item=item,
            git_runner=git_runner,
            branch=getattr(handle, "branch", None),
            repo=repo,
        )
        if not probe.readable or probe.uncollected_submission or probe.unlanded_commits:
            # An unreadable lane, an uncollected submission, or unlanded commits is a REFUSAL for the whole lane:
            # none is something another item's receipt can explain away.
            return LaneTeardownDecision(
                torn_down=False, inventory=_attach_item_retention(probe)
            )
        accounted.update(probe.discardable)
        worst = probe if worst is None else worst
        participating_items.append(item)

    # NOW the union: a path one item's receipt accounts for is accounted for, full stop. The final
    # verdict is computed from the LAST probe's unknown set minus everything any item explained.
    final_item = participating_items[-1] if participating_items else items[-1]
    final = inventory_lane(
        lane_root=lane_path,
        run_dir=run_dir,
        item=final_item,
        git_runner=git_runner,
        branch=getattr(handle, "branch", None),
        repo=repo,
    )
    if not participating_items:
        final = final._replace(
            uncollected_submission=False,
            submission_detail="all items had zero attempts in lane with no submissions",
        )
    remaining_untracked = tuple(
        p for p in final.unknown_untracked if p not in accounted
    )
    remaining_ignored = tuple(p for p in final.unknown_ignored if p not in accounted)
    remaining_tracked = tuple(p for p in final.dirty_tracked if p not in accounted)
    resolved = _attach_item_retention(
        final._replace(
            dirty_tracked=remaining_tracked,
            unknown_untracked=remaining_untracked,
            unknown_ignored=remaining_ignored,
        )
    )
    if not resolved.classified:
        return LaneTeardownDecision(torn_down=False, inventory=resolved)
    remove = teardown or runner_shared.teardown_isolation_worktree
    try:
        remove(repo, handle)
    except Exception as exc:
        return LaneTeardownDecision(
            torn_down=False,
            inventory=resolved,
            error="{0}: {1}".format(type(exc).__name__, exc),
        )
    return LaneTeardownDecision(torn_down=True, inventory=resolved)


#: The ONE preservation event name (spec R5.6, orchestrator CID-2). The driver ALREADY emitted this
#: event when a non-executed item's lane survived; `record_lane_preserved` below is now its single
#: emitter, and the retention refusal reuses it rather than introducing a second preservation event
#: that a reader would have to know to look for.
LANE_PRESERVED_EVENT = "worktree-preserved"


def record_preserved_lane_state(
    *,
    item: dict[str, Any],
    handle: Any,
    reason: str,
    reason_codes: Sequence[str] = (),
) -> None:
    """Write the durable `preserved_*` fields for a lane that survived, WITHOUT emitting an event.

    THE STATE WRITE IS NOT OPTIONAL BOOKKEEPING, it is what makes R5.6a possible: a driver's summary
    is regenerated from `state.json` on every save, so a preservation that exists only as an event can
    never appear in the summary a human reads. `format_preserved_lanes` renders exactly these fields.

    SEPARATE FROM THE EVENT ON PURPOSE, and this is the R5.6a-versus-CID-2 seam. A lane preserved for a
    REFUSED MISSING INPUT (spec R3.2, child `63tes-sec10`) already has its own dedicated event, so calling
    the full `record_lane_preserved` there would emit a SECOND event for one preservation, which CID-2
    forbids. That path therefore records only the state, and the summary still names it - which is what
    R5.6a actually requires ("name each preserved lane and the reason"), independent of which rule
    preserved it.
    """
    item["preserved_worktree"] = str(getattr(handle, "path", ""))
    item["preserved_branch"] = getattr(handle, "branch", None)
    # laneorphan-01 (`72voq-qan62`) E-04: carry the real lane identity and base too, so the reclamation
    # classifier can read them back instead of reconstructing a name that attempt-scoping may have
    # changed.
    item["preserved_lane_id"] = getattr(handle, "lane_id", None)
    item["preserved_base"] = getattr(handle, "base_commit", None)
    item["preserved_disposition"] = getattr(handle, "disposition", "created")
    item["preserved_reason"] = reason
    item["preserved_retention_reasons"] = list(reason_codes)


def clear_preserved_lane_state(item: dict[str, Any]) -> None:
    """Clear durable `preserved_*` fields written by record_preserved_lane_state (52van-qoq53 E-09)."""
    for key in (
        "preserved_worktree",
        "preserved_branch",
        "preserved_lane_id",
        "preserved_base",
        "preserved_disposition",
        "preserved_reason",
        "preserved_retention_reasons",
    ):
        item.pop(key, None)


def record_lane_preserved(
    *,
    run_dir: Path,
    item: dict[str, Any],
    handle: Any,
    reason: str,
    reason_codes: Sequence[str] = (),
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a preserved lane in DURABLE STATE and as the ONE preservation event (R5.6, R5.6a).

    ONE EMITTER FOR ONE EVENT (spec R6.1, CID-2). Both drivers previously carried an inline copy of
    this block; both now call this, so the event's shape and the `preserved_*` field set have a single
    definition. The `reason`/`retention_reasons` fields are the R5.6 addition: the event existed but
    said only THAT a lane survived, never WHY, which is why a reader could not distinguish an
    unintegrated lane from one holding unexplained content. The retention refusal EXTENDS this event
    rather than adding a second preservation event a reader would have to know to look for.
    """
    record_preserved_lane_state(
        item=item, handle=handle, reason=reason, reason_codes=reason_codes
    )
    event: dict[str, Any] = {
        "at": runner_shared.utc_now(),
        "event": LANE_PRESERVED_EVENT,
        "id6": item.get("id6"),
        "worktree": item["preserved_worktree"],
        "branch": item["preserved_branch"],
        "lane_id": item["preserved_lane_id"],
        "base_commit": item["preserved_base"],
        "status": item.get("status"),
        "reason": reason,
        "retention_reasons": list(reason_codes),
    }
    if detail:
        event.update(detail)
    runner_shared.append_jsonl(run_dir / "events.jsonl", event)
    return event


def format_preserved_lanes(state: dict[str, Any]) -> list[str]:
    """The summary section naming every preserved lane AND WHY (spec R5.6a, criterion A15b).

    WHY THIS IS A REQUIREMENT AND NOT A NICETY, measured: run `run-20260901T042331Z-118022` preserved
    TWO lanes and mentioned it ZERO times in the summary a human reads, five preserved lanes were on
    disk at the time, and the maintainer learned work had been stranded by ASKING rather than from the
    run's output. An event nobody reads is close to no record at all, and a summary reporting success
    while the log records preservation reproduces the silent stranding this whole effort exists to
    remove.

    ONE RENDERER, called by BOTH drivers' `write_report` (spec R6.1): the two reports diverge in
    format, but "which lanes survived and why" must not diverge in CONTENT. Returns `[]` when nothing
    was preserved, so an unaffected run's report is byte-identical to before. A non-mapping queue entry
    cannot carry `preserved_worktree` and is skipped as having preserved nothing.
    """
    lines: list[str] = []
    for item in state.get("queue", []) or []:
        if not isinstance(item, Mapping):
            continue
        if not item.get("preserved_worktree"):
            continue
        lines.append(
            "- `{0}` (position {1}) lane `{2}`".format(
                item.get("id6"), item.get("position"), item.get("preserved_branch")
            )
        )
        lines.append("  - Worktree: `{0}`".format(item.get("preserved_worktree")))
        reason = item.get("preserved_reason")
        if reason:
            lines.append("  - Why preserved: {0}".format(reason))
        codes = item.get("preserved_retention_reasons") or []
        if codes:
            lines.append(
                "  - Retention conditions: {0}".format(
                    ", ".join("`{0}`".format(code) for code in codes)
                )
            )
    if not lines:
        return []
    return [
        "",
        "## Preserved lanes (NOT torn down)",
        "",
        "Each lane below still exists on disk and still holds its branch. It was preserved rather "
        "than destroyed because the driver could not account for its contents, or because its work "
        "was never integrated (spec `50wuq-buw14` R5.5, R5.6a).",
        "",
        *lines,
    ]
