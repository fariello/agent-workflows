#!/usr/bin/env python3
"""Restartable non-interactive OpenCode driver for reviewing and executing IPDs (runipd).

This driver manages execution and review queues for IPDs, Sets, and plan files:
- For plans with status 'to-review', it invokes OpenCode with `/plan-review <path>`
  sharing the same session across all reviews.
- For plans with status 'approved', it executes them step-by-step using the durable
  driver runbook and records outcome state.
- Stores durable run records under the repository's `.aw/records/runs/` directory.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import select
import subprocess
import sys
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Callable

# The interactive streaming render layer (Palette/render_event/Heartbeat and the
# coupled ANSI/status helpers) lives in the shared ``render_stream`` module so it is
# defined once and reusable across drivers (runnernorm child dg28i9). It is re-exported
# here (see ``__all__`` below) so existing ``oc_runipd`` call sites and tests keep
# referencing these names. ``should_color`` (the TTY color decision) stays local to the
# caller per OQ-01.
from agent_workflows import (
    runner_shared,
    runner_shutdown,
    stall_progress,
    suite_cache,
)

# runnoop Order 02 (`m85gxh`): the pure PER-ARTIFACT DISPOSITION renderer, whose wording and reason
# vocabulary live in `run_selection_policy` and must never be forked into a driver.
#
# SAFE AT MODULE LEVEL, measured rather than assumed: an AST walk of MODULE-LEVEL imports reachable
# from `run_selection_policy` reaches 16 modules and NONE of them is `oc_runipd`, `agy_runipd`,
# `runner_shared` or `render_stream`, so this edge closes no cycle. (A walk that also follows
# function-local imports does reach all four, which is why the distinction is stated here: those are
# deferred imports and cannot participate in an import-time cycle.)
#
# THE `as <same-name>` FORM IS DELIBERATE, and it is this repository's documented idiom for a shared
# symbol a runner must expose: it keeps `ruff` from stripping the binding as unused (which it has done
# to six such re-exports before, caught only by a symmetry test) and it makes the attribute reachable
# for object-identity checks (`tests/test_runner_refork_guard.py` was deleted in `19313eed`, so no live
# guard currently asserts this property). BOTH hosts import this from the owning module DIRECTLY;
# neither imports it from the other.
from agent_workflows.run_selection_policy import (
    render_queue_dispositions as render_queue_dispositions,
)

# runnoop Order 03 (`bsc457`) E-03: the END-OF-RUN DISPOSITION SUMMARY, imported from the SAME owning
# module and on the same terms as the line renderer above. Not added to `oc_runipd` for the other host
# to import: both hosts read `run_selection_policy` directly, so the one-way oc-to-agy import count is
# unchanged.
from agent_workflows.run_selection_policy import (
    render_disposition_summary as render_disposition_summary,
)

# terseout `ntf6sx` E-04: the ONE concise-reporting contract, embedded in FULL in this driver's
# execution and verifier prompts. A fresh worker session must not depend only on ambient host
# instructions, which is why the drivers already embed their other critical safeguards.

# runprofile Order 01 (`f2mrsw`): the named-runner-profile schema, store, and RESOLVER. Imported as a
# module (not symbol-by-symbol) so this driver cannot fork profile parsing or precedence, which
# runprofile-03 (`3cm15q`) execution contract item 2 forbids: "Use their resolver; do not fork profile
# parsing/storage inside oc_runipd.py". Module-level import also lets a test monkeypatch
# `runner_profiles.store_path` and have this driver see it.
from agent_workflows import opencode_cli, runner_profiles

# wtiso-07 (1o4eif): the OPTIONAL hardened OS-sandbox profile. Imported for the dispatch
# seam in `run_opencode` only; when no `execution_profile` is requested the default launch
# is byte-for-byte unchanged and nothing in this module is invoked.
from agent_workflows.host_sandbox_profile import (
    HostSandboxCapabilities,
    SandboxProfileError,
    build_sandbox_plan,
    detect_host_capabilities,
    enter_sandbox,
    select_execution_profile,
)

# fullauto Order 01 (97df1z): the `--full-auto` auto-approve gate lives in ONE shared module, so the
# two drivers cannot drift (the previous per-driver copies already had, silently). Re-exported below
# for existing external callers. Do NOT reintroduce a local copy of either function.
from agent_workflows.plan_readiness import (
    extract_newest_history_entry,
    is_plan_review_approved,
)
from agent_workflows.render_stream import (
    activity_for_item,
    dispatchable_work_total,
    resolve_item_lifecycle,
    _ANSI_CODES,
    _ANSI_RESET,
    _ANSI_STRIP_RE,
    Heartbeat,
    Palette,
    # orchprobe (r2i1b1) E-01/E-02: the ONE refusal record, carrying a reason AND a remedy, defined in
    # `render_stream` because that module imports no first-party module and `runner_shared` already
    # imports IT (so the reverse edge the renderer needs cannot exist). Record a refusal through
    # `record_refusal`, never by assigning the key, so the writer cannot drift from the reader.
    REFUSAL_KEY as REFUSAL_KEY,
    Refusal as Refusal,
    record_integration_refusal as record_integration_refusal,
    record_refusal as record_refusal,
    refusal_of_item as refusal_of_item,
    Statusline,
    StreamTracker,
    get_active_statusline,
    item_statusline,
    open_or_reuse_statusline,
    _one_line,
    _strip_ansi,
    completed_work_count,
    format_compact_tokens,
    format_progress_bar,
    format_stall_countdown,
    format_statusline,
    format_statusline_lines,
    format_tokens,
    print_final_statusline,
    render_event,
    render_run_summary_table,
    install_exit_signal_handler,
    statusline_action_for_item,
    statusline_artifact_kind_for_item,
    # RE-EXPORTED IN THE `as <same-name>` FORM BECAUSE THIS MODULE NO LONGER CALLS IT, and that is a
    # measured `ruff` deletion rather than a precaution (runnerlayer Order 02 `1f7xno`). This entry was
    # a PLAIN import while `announce_run_order` was defined here and called it; the moment that
    # function moved to `runner_shared`, the name became unused in this file and `ruff --fix` DELETED
    # it on the batch's first commit (`tests/test_run_order_announcement.py` was deleted in `19313eed`;
    # no live guard currently asserts this property). The redundant alias is what marks the import
    # as an intentional re-export and is the only form the formatter leaves alone.
    format_run_order_announcement as format_run_order_announcement,
)
from agent_workflows.worktree_lease import worktrees_root

# rununify 02 (`818uru`): the symbols below were defined in THIS module AND in `agy_runipd` with
# bodies PROVEN AST-identical, so each had two definitions and a fix to one silently missed the other.
# They now have exactly ONE definition, in `runner_shared`, and are re-exported here so every call
# site and test in this module keeps working unchanged. `runner_shared` imports NEITHER runner, so
# there is no cycle. Do NOT reintroduce a local copy of any of them; `tests/test_runner_shared.py`
# fails if you do, in both directions.
#
# `DriverError` is the reason this seam went first: it was defined as two DISTINCT classes, so an
# error raised here could NOT be caught by `except DriverError` in `agy_runipd`, which carried a
# hand-written wrapper whose only job was to translate one into the other. There is now ONE class,
# and `StallTimeout`/`ToolIdentityError` below still subclass it, so every `except DriverError` in
# either driver catches either driver's stall.
#
# The `as <same-name>` form marks these as an intentional RE-EXPORT so an autoformatter cannot strip
# the ones this module does not itself call. That is not cosmetic: `ruff` removed 6 such re-exports
# from `agy_runipd` on a previous change's first attempt and only a symmetry test caught it.
# orchretire-03 (`pgq326`) E-04 EXTENDS this seam with the ACTION DECISION and the ORCHESTRATOR
# DISPATCH OUTCOME. `determine_action`/`action_for` were defined HERE, and agy had its own
# `determine_action` and NO `action_for` at all, so measured at HEAD `844d195c`:
# `agy.determine_action('approved')` returned `'execute'` where
# `oc.action_for('orchestrator','approved')` returned `'orchestrate'` -- `aw agy run` would have spent
# an agent turn AUTHORING against an approved orchestrator whose coordination role the runner has
# already superseded. Spec `77tr3o` R-10 requires the decision be shared CODE, so both hosts now bind
# these SAME objects and `tests/test_orchestrator_retirement.py` asserts that by object identity.
# `decide_orchestrator_dispatch`/`dispatch_orchestrator_item` come with them, because deciding the
# action is not enough: a host that decides `orchestrate` and has no branch READING it spends the turn
# anyway (E-07).
from agent_workflows.runner_shared import (
    ORCH_DISPATCH_RECONSIDER as ORCH_DISPATCH_RECONSIDER,
)
from agent_workflows.runner_shared import (
    ORCH_DISPATCH_RETIRE as ORCH_DISPATCH_RETIRE,
)
from agent_workflows.runner_shared import (
    ORCH_DISPATCH_TERMINATE as ORCH_DISPATCH_TERMINATE,
)
from agent_workflows.runner_shared import (
    ORCH_REASON_FINALIZE_REFUSED as ORCH_REASON_FINALIZE_REFUSED,
)
from agent_workflows.runner_shared import (
    OrchestratorDispatch as OrchestratorDispatch,
)
from agent_workflows.runner_shared import (
    action_for as action_for,
)
from agent_workflows.runner_shared import (
    decide_orchestrator_dispatch as decide_orchestrator_dispatch,
)
from agent_workflows.runner_shared import (
    determine_action as determine_action,
)
from agent_workflows.runner_shared import (
    dispatch_orchestrator_item as dispatch_orchestrator_item,
)

# runverdict (`1bfppy`) E-01/E-02: the ONE fail-closed VERIFIER VERDICT MAPPING, bound here as a
# re-export so BOTH hosts see the SAME object (`tests/test_runner_refork_guard.py` was deleted in
# `19313eed`, so no live guard currently asserts this object-identity property). Imported from
# `runner_shared` and NEVER defined here: a verdict test written in a driver is precisely the
# re-fork that let `CORRECTION_REQUIRED` be recorded as `verified` in two byte-identical copies.
from agent_workflows.runner_shared import (
    map_verdict as map_verdict,
)
from agent_workflows.runner_shared import (
    normalize_verdict as normalize_verdict,
)
from agent_workflows.runner_shared import (
    verdict_refusal_text as verdict_refusal_text,
)
from agent_workflows.runner_shared import (
    VerdictMapping as VerdictMapping,
)
from agent_workflows.runner_shared import (
    VERDICT_REFUSAL_CODE_DECLINED as VERDICT_REFUSAL_CODE_DECLINED,
)
from agent_workflows.runner_shared import (
    VERDICT_REFUSAL_CODE_UNREADABLE as VERDICT_REFUSAL_CODE_UNREADABLE,
)

# runverdict-06 (`fzxfph`): WHY there was no verdict to map, which is a different question from what
# the verdict said. Bound from `runner_shared` and NEVER defined here, for the identical reason the
# verdict table above is: the three facts were previously collapsed into one `unverified` token in two
# byte-identical per-host copies, and a reason code spelled twice is the producer/reader drift this
# module has already paid for.
from agent_workflows.runner_shared import (
    verify_absence_text as verify_absence_text,
)
from agent_workflows.runner_shared import (
    VERIFY_ABSENCE_CODES as VERIFY_ABSENCE_CODES,
)
from agent_workflows.runner_shared import (
    VERIFY_ABSENCE_NO_OUTCOME_FILE as VERIFY_ABSENCE_NO_OUTCOME_FILE,
)
from agent_workflows.runner_shared import (
    VERIFY_ABSENCE_PLAN_UNRESOLVABLE as VERIFY_ABSENCE_PLAN_UNRESOLVABLE,
)
from agent_workflows.runner_shared import (
    VERIFY_ABSENCE_TURN_INTERRUPTED as VERIFY_ABSENCE_TURN_INTERRUPTED,
)
from agent_workflows.runner_shared import (
    VERIFY_ABSENCE_VERDICT_UNREADABLE as VERIFY_ABSENCE_VERDICT_UNREADABLE,
)

# runverdict-05 (`bxx9af`): verifier test evidence predicate, extractors and refusal text.
# Bound from `runner_shared` and NEVER defined here.
from agent_workflows.runner_shared import (
    extract_verifier_corrections as extract_verifier_corrections,
)
from agent_workflows.runner_shared import (
    extract_verifier_test_commands as extract_verifier_test_commands,
)
from agent_workflows.runner_shared import (
    format_verifier_evidence_section as format_verifier_evidence_section,
)
from agent_workflows.runner_shared import (
    has_verifier_test_evidence as has_verifier_test_evidence,
)
from agent_workflows.runner_shared import (
    verifier_evidence_refusal_text as verifier_evidence_refusal_text,
)
from agent_workflows.runner_shared import (
    VERIFY_COMMAND_PREFIXES as VERIFY_COMMAND_PREFIXES,
)
from agent_workflows.runner_shared import (
    VERIFY_REFUSAL_CODE_UNEVIDENCED as VERIFY_REFUSAL_CODE_UNEVIDENCED,
)
from agent_workflows.runner_shared import (
    VERIFY_REFUSAL_CODE_TRANSPORT_ERROR as VERIFY_REFUSAL_CODE_TRANSPORT_ERROR,
)
from agent_workflows.runner_shared import (
    verifier_transport_refusal_text as verifier_transport_refusal_text,
)

# depblock 01 (`akzy45`) E-04: the DRAIN-TIME classification, bound HERE rather than reached through
# `runner_shared.` at the call site, because the cross-driver symmetry guard
# (`tests/test_runner_item_dependencies.py::CrossDriverSymmetryTests` was deleted in `19313eed`; no live
# guard currently asserts this) required each driver to CARRY the attribute and asserted it was the
# SAME OBJECT on both. That guard is what caught agy running its own copy of `dependency_status_detailed`
# for months, so a new shared dependency rule joins it by name.
from agent_workflows.runner_shared import (
    classify_drain_block as classify_drain_block,
)
from agent_workflows.runner_shared import (
    record_transient_dependency_wait as record_transient_dependency_wait,
)
from agent_workflows.runner_shared import (
    ID6_RE as ID6_RE,
)
from agent_workflows.runner_shared import (
    spec_impacts_for_queue as spec_impacts_for_queue,
)
from agent_workflows.runner_shared import (
    declared_spec_paths as declared_spec_paths,
)
from agent_workflows.runner_shared import (
    conflicted_paths as conflicted_paths,
)

# runnerlayer Order 02 (`1f7xno`), backlog `cnwy8g`: the RE-HOMED host-neutral names. Each of these
# used to be DEFINED here and imported BY `agy_runipd`, which made this module a library for the
# other host driver; they now have ONE definition in `runner_shared` and BOTH drivers bind it. The
# moves are PURE (byte-identical bodies; the AST-fingerprint check in
# `tests/test_runner_shared.py::ReHomedHostNeutralNameTests` was a one-time move-time check deleted in
# `19313eed7`), so no call site in this module changed.
#
# THE `as <same-name>` FORM IS LOAD-BEARING HERE, not cosmetic. `ruff --fix` is a pre-commit hook in
# this repository and DELETES a plain unused import while LEAVING a redundant alias; it removed six
# of exactly these re-exports on one previous commit attempt, caught only by a cross-driver symmetry
# test. Do NOT "clean up" a name this module does not itself call.
from agent_workflows.runner_shared import (
    SPEC_NOT_FINALIZED as SPEC_NOT_FINALIZED,
)
from agent_workflows.runner_shared import (
    SPEC_RECONCILED as SPEC_RECONCILED,
)
from agent_workflows.runner_shared import (
    SPEC_RECONCILE_REFUSED as SPEC_RECONCILE_REFUSED,
)
from agent_workflows.runner_shared import (
    queue_plan_path as queue_plan_path,
)
from agent_workflows.runner_shared import (
    queue_entry_type as queue_entry_type,
)
from agent_workflows.runner_shared import (
    queue_artifact_path as queue_artifact_path,
)
from agent_workflows.runner_shared import (
    queue_plan_path_for as queue_plan_path_for,
)
from agent_workflows.runner_shared import (
    refuse_undispatchable_typed_entry as refuse_undispatchable_typed_entry,
)
from agent_workflows.runner_shared import (
    queue_with_plan_paths as queue_with_plan_paths,
)
from agent_workflows.runner_shared import (
    report_driver_committed_reviews as report_driver_committed_reviews,
)
from agent_workflows.runner_shared import (
    report_discarded_user_config as report_discarded_user_config,
    report_discarded_aw_home as report_discarded_aw_home,
    report_red_ci_warning as report_red_ci_warning,
)
from agent_workflows.runner_shared import (
    report_run_spec_edits as report_run_spec_edits,
)
from agent_workflows.runner_shared import (
    record_item_spec_edits as record_item_spec_edits,
)
from agent_workflows.runner_shared import (
    spec_edit_summary as spec_edit_summary,
)
from agent_workflows.runner_shared import (
    announce_run_order as announce_run_order,
)
from agent_workflows.runner_shared import (
    run_order_rationale as run_order_rationale,
)
from agent_workflows.runner_shared import (
    simulate_dispatch_order as simulate_dispatch_order,
)
from agent_workflows.runner_shared import (
    update_execution_order as update_execution_order,
)
from agent_workflows.runner_shared import (
    dependency_depth as dependency_depth,
)
from agent_workflows.runner_shared import (
    dependency_target_id6 as dependency_target_id6,
)
from agent_workflows.runner_shared import (
    parse_dependency_token as parse_dependency_token,
)
from agent_workflows.runner_shared import (
    queue_sort_key as queue_sort_key,
)

from agent_workflows.runner_shared import (
    enforce_dependency_preflight as enforce_dependency_preflight,
)

# runnerlayer Order 02 (`1f7xno`), backlog `cnwy8g`: THE NESTED-`aw` TOOL-IDENTITY PIN, consolidated
# rather than moved, and the distinction matters. `runner_shared` ALREADY held a definition of each of
# these, byte-identical to this module's (verified by docstring-stripped AST comparison of all nine
# before deleting anything), so there were TWO live definitions and the hosts did not agree on which
# they held: measured before this change, `oc.ToolIdentityError is runner_shared.ToolIdentityError` was
# FALSE.
#
# THAT DIVERGENCE WAS A REAL DEFECT AND IS FILED AS `232wcg`. `runner_shared.assert_child_tool_identity`
# raises `runner_shared.ToolIdentityError`, which is NOT the class either host's `except
# ToolIdentityError` names, so a tool-identity mismatch raised through the shared path was
# caught only by the broader `except DriverError` which both hosts handle as generic `failed-safely`.
# The dedicated arm exists to label the item `fail-gate` with a named refusal rather than the generic
# `failed-safely` (spec 25kzda 4.1, tb6lw3 OQ-02 Option B, backlog 03y5g6). This is exactly the
# two-distinct-classes defect `818uru` fixed for `DriverError`, reintroduced one subclass down; deleting
# this module's copy is what makes the two agree.
#
# THE PRIVATE NAMES COME TOO, and not for tidiness: `assert_child_tool_identity` closes over
# `_AW_PIN_PROBE` and `_TOOL_IDENTITY_VERIFIED` (its memo), `pinned_child_env` over
# `runner_package_root`, and `pinned_module_argv` over `_AW_PIN_BOOTSTRAP`. Leaving a duplicate memo
# behind would have given the two paths SEPARATE caches, so the probe could pass in one and never run
# in the other.
from agent_workflows.runner_shared import (
    ToolIdentityError as ToolIdentityError,
)
from agent_workflows.runner_shared import (
    _AW_PIN_BOOTSTRAP as _AW_PIN_BOOTSTRAP,
)
from agent_workflows.runner_shared import (
    _AW_PIN_PROBE as _AW_PIN_PROBE,
)
from agent_workflows.runner_shared import (
    _AW_PIN_STRIP as _AW_PIN_STRIP,
)
from agent_workflows.runner_shared import (
    _TOOL_IDENTITY_VERIFIED as _TOOL_IDENTITY_VERIFIED,
)
from agent_workflows.runner_shared import (
    assert_child_tool_identity as assert_child_tool_identity,
)
from agent_workflows.runner_shared import (
    pinned_child_env as pinned_child_env,
)
from agent_workflows.runner_shared import (
    pinned_module_argv as pinned_module_argv,
)
from agent_workflows.runner_shared import (
    runner_package_root as runner_package_root,
)
from agent_workflows.runner_shared import (
    IntegrationVerdict as IntegrationVerdict,
)
from agent_workflows.runner_shared import (
    SUITE_CHECK_ARGV as SUITE_CHECK_ARGV,
)
from agent_workflows.runner_shared import (
    SUITE_CHECK_TIMEOUT_SECONDS as SUITE_CHECK_TIMEOUT_SECONDS,
)
from agent_workflows.runner_shared import (
    SUITE_FAILURE_LINE_LIMIT as SUITE_FAILURE_LINE_LIMIT,
)
from agent_workflows.runner_shared import (
    SuiteCheckResult as SuiteCheckResult,
)
from agent_workflows.runner_shared import (
    _SUITE_FAILURE_LINE_RE as _SUITE_FAILURE_LINE_RE,
)
from agent_workflows.runner_shared import (
    _SUITE_SUMMARY_RE as _SUITE_SUMMARY_RE,
)
from agent_workflows.runner_shared import (
    extract_suite_failures as extract_suite_failures,
)
from agent_workflows.runner_shared import (
    integration_is_earned as integration_is_earned,
)
from agent_workflows.runner_shared import (
    parse_suite_summary as parse_suite_summary,
)
from agent_workflows.runner_shared import (
    run_suite_check as run_suite_check,
)
from agent_workflows.runner_shared import (
    DEPENDENCY_FATAL_RULES as DEPENDENCY_FATAL_RULES,
)
from agent_workflows.runner_shared import (
    _artifact_owners as _artifact_owners,
)
from agent_workflows.runner_shared import (
    _consuming_actions_for as _consuming_actions_for,
)
from agent_workflows.runner_shared import (
    cascade_dependency_blocked as cascade_dependency_blocked,
)
from agent_workflows.runner_shared import (
    dependency_reasons as dependency_reasons,
)
from agent_workflows.runner_shared import (
    dependency_status as dependency_status,
)
from agent_workflows.runner_shared import (
    dependency_status_detailed as dependency_status_detailed,
)
from agent_workflows.runner_shared import (
    edge_satisfied as edge_satisfied,
)
from agent_workflows.runner_shared import (
    preflight_dependency_findings as preflight_dependency_findings,
)
from agent_workflows.runner_shared import (
    BacklogCloseVerdict as BacklogCloseVerdict,
)
from agent_workflows.runner_shared import (
    CARRIER_KIND_IPD as CARRIER_KIND_IPD,
)
from agent_workflows.runner_shared import (
    CARRIER_KIND_OTHER as CARRIER_KIND_OTHER,
)
from agent_workflows.runner_shared import (
    _SIGNAL_REPORT_DONE as _SIGNAL_REPORT_DONE,
)
from agent_workflows.runner_shared import (
    _SIGNAL_REPORT_STATE as _SIGNAL_REPORT_STATE,
)
from agent_workflows.runner_shared import (
    _carrier_kind as _carrier_kind,
)
from agent_workflows.runner_shared import (
    emit_shutdown_report as emit_shutdown_report,
)
from agent_workflows.runner_shared import (
    evaluate_backlog_close as evaluate_backlog_close,
)
from agent_workflows.runner_shared import (
    record_unclosed_backlog_items as record_unclosed_backlog_items,
)
from agent_workflows.runner_shared import (
    register_signal_report as register_signal_report,
)
from agent_workflows.runner_shared import (
    render_runs_pointer as render_runs_pointer,
)
from agent_workflows.runner_shared import (
    render_unclosed_report as render_unclosed_report,
)
from agent_workflows.runner_shared import (
    resolve_backlog_item as resolve_backlog_item,
)
from agent_workflows.runner_shared import (
    run_earned_paths as run_earned_paths,
)
from agent_workflows.runner_shared import (
    signal_report_callback as signal_report_callback,
)
from agent_workflows.runner_shared import (
    unclosed_backlog_items as unclosed_backlog_items,
)

# runnoop zz5yxq (E-02/E-04): the ACTION-AWARE SUCCESS BAR. ONE definition in `runner_shared`, bound
# here with the `as <same-name>` form and formerly pinned by object identity in
# `tests/test_runner_refork_guard.py`'s `REFORK_TABLE` (deleted in `19313eed`; no live guard currently
# asserts this object identity or fails on a second copy).
# The form is load-bearing, not cosmetic: `ruff` stripped 6 such re-exports on one commit attempt in
# this package and only a cross-driver symmetry test caught it.
from agent_workflows.runner_shared import (
    success_states_for_action as success_states_for_action,
)
from agent_workflows.runner_shared import (
    item_reached_success as item_reached_success,
)
from agent_workflows.runner_shared import (
    item_needs_approval as item_needs_approval,
)
from agent_workflows.runner_shared import (
    exit_code_statuses as exit_code_statuses,
)
from agent_workflows.runner_shared import (
    aggregated_run_items as aggregated_run_items,
)
from agent_workflows.runner_shared import (
    run_exit_code as run_exit_code,
)
from agent_workflows.runner_shared import (
    EXIT_SUCCESS_TOKEN as EXIT_SUCCESS_TOKEN,
)
from agent_workflows.runner_shared import (
    NEEDS_INPUT_TOKEN as NEEDS_INPUT_TOKEN,
)
from agent_workflows.runner_shared import (
    NEEDS_INPUT_KEY as NEEDS_INPUT_KEY,
)
from agent_workflows.runner_shared import (
    enforce_no_active_runner_conflict as enforce_no_active_runner_conflict,
)
from agent_workflows.runner_shared import (
    format_slated_artifacts_table as format_slated_artifacts_table,
)

# runconcur-01 (`vddpml`) E-01/E-02/E-05: the REPOSITORY-scoped concurrency layer. Bound in the
# `as <same-name>` re-export form, so these ARE the shared objects (object identity holds, and
# `tests/test_concurrent_driver_guard.py` asserts it) rather than per-host wrappers. A one-sided guard
# would leave `aw agy run` able to race `aw oc run`, which is precisely the failure being fixed.
from agent_workflows.runner_shared import (
    peer_drivers as peer_drivers,
)
from agent_workflows.runner_shared import (
    format_peer_driver_report as format_peer_driver_report,
)
from agent_workflows.runner_shared import (
    integration_lock as integration_lock,
)
from agent_workflows.runner_shared import (
    integration_lock_path as integration_lock_path,
)
from agent_workflows.runner_shared import (
    integrate_under_repository_lock as integrate_under_repository_lock,
)
from agent_workflows.runner_shared import (
    runs_repo_root as runs_repo_root,
)

# retrywire (`xipfy1`) E-07: the TURN-FAILURE CORRECTION layer, bound in the same `as <same-name>`
# form and formerly pinned by OBJECT IDENTITY in `tests/test_runner_refork_guard.py`'s `REFORK_TABLE`
# (deleted in `19313eed`; no live guard currently asserts this object identity). Bound here rather than
# reached as `runner_shared.<name>` at the call site because that table's identity half asserted each
# driver CARRIES the attribute and that both carry the SAME object - the guard that caught agy running
# its own copy of `dependency_status_detailed` for months. The decision, the performer and the
# classification table are all registered: a host that re-forked only the TABLE would agree about the
# mechanism and disagree about which failures are retryable, which is the more dangerous half (it decides
# what the run spends paid model turns on).
from agent_workflows.runner_shared import (
    TURN_RETRYABLE_DISPOSITIONS as TURN_RETRYABLE_DISPOSITIONS,
)
from agent_workflows.runner_shared import (
    TURN_RETRY_CLASSIFICATION as TURN_RETRY_CLASSIFICATION,
)
from agent_workflows.runner_shared import (
    turn_failure_is_retryable as turn_failure_is_retryable,
)
from agent_workflows.runner_shared import (
    turn_retry_decision as turn_retry_decision,
)
from agent_workflows.runner_shared import (
    turn_retry_budget_remaining as turn_retry_budget_remaining,
)
from agent_workflows.runner_shared import (
    handle_turn_failure_retry as handle_turn_failure_retry,
)


# integpath-02 (`6sb3yu`): a PURE move, so it is bound by re-export rather than wrapped (unlike its
# two neighbours, which need this host's `run_checked`/`host_label`). The `as <same-name>` FORM is
# load-bearing and not cosmetic: `ruff` removed 6 such re-exports on a first commit attempt in this
# package and only a cross-driver symmetry test caught it, so an unmarked import of a symbol this
# module does not itself call is at risk of being "cleaned up".
from agent_workflows.runner_shared import (
    dirty_tree_overlap as dirty_tree_overlap,
)
from agent_workflows.runner_shared import (
    format_merge_conflict_reason as format_merge_conflict_reason,
)
from agent_workflows.runner_shared import (
    generated_manifest_paths as generated_manifest_paths,
)
from agent_workflows.runner_shared import (
    SCHEMA_VERSION as SCHEMA_VERSION,
)
from agent_workflows.runner_shared import (
    DriverError as DriverError,
)

# fixfirst-02 (tha7a6) E-03: Proposal channel re-exports
from agent_workflows.runner_shared import (
    PROPOSAL_KEY as PROPOSAL_KEY,
    PROPOSAL_KINDS as PROPOSAL_KINDS,
    PROPOSAL_SIZES as PROPOSAL_SIZES,
    PROPOSAL_VERDICTS as PROPOSAL_VERDICTS,
    ProposalVerdict as ProposalVerdict,
    validate_proposal as validate_proposal,
    sanitize_front_matter_text as sanitize_front_matter_text,
    perform_coordinator_proposal_file as perform_coordinator_proposal_file,
    proposal_schema_literal as proposal_schema_literal,
)

# qchan-01 (0jooqz) E-01, E-02: Question carrier re-exports
from agent_workflows.runner_shared import (
    QUESTIONS_KEY as QUESTIONS_KEY,
    QUESTIONS_VERDICTS as QUESTIONS_VERDICTS,
    QUESTIONS_VERDICT_ABSENT as QUESTIONS_VERDICT_ABSENT,
    QUESTIONS_VERDICT_VALID as QUESTIONS_VERDICT_VALID,
    QUESTIONS_VERDICT_MALFORMED as QUESTIONS_VERDICT_MALFORMED,
    QuestionsVerdict as QuestionsVerdict,
    validate_questions as validate_questions,
    question_fingerprint as question_fingerprint,
    questions_schema_literal as questions_schema_literal,
    AWAITING_HUMAN_STATUS as AWAITING_HUMAN_STATUS,
    waits_on_awaiting_human as waits_on_awaiting_human,
    find_awaiting_human_upstream as find_awaiting_human_upstream,
    update_awaiting_upstream as update_awaiting_upstream,
    report_parked_drain_summary as report_parked_drain_summary,
)
from agent_workflows.runner_shared import (
    new_run_id as new_run_id,
)
from agent_workflows.runner_shared import (
    resolve_run_dir as resolve_run_dir,
)
from agent_workflows.runner_shared import (
    should_color as should_color,
)
from agent_workflows.term import (
    should_unicode as should_unicode,
)
from agent_workflows.runner_shared import (
    state_root as state_root,
)
from agent_workflows.runner_shared import (
    utc_now as utc_now,
)
from agent_workflows.runner_shared import (
    _read_order as _read_order,
)
from agent_workflows.runner_shared import (
    _read_set as _read_set,
)
from agent_workflows.runner_shared import (
    describe_unresolved_plan_selector as describe_unresolved_plan_selector,
)
from agent_workflows.runner_shared import (
    lane_executed_carrier_override as lane_executed_carrier_override,
)
from agent_workflows.runner_shared import (
    plan_bucket as plan_bucket,
)
from agent_workflows.runner_shared import (
    resolve_plan_path as resolve_plan_path,
)
from agent_workflows.runner_shared import (
    _lane_records_from_state as _lane_records_from_state,
)
from agent_workflows.runner_shared import (
    allocate_isolation_worktree as allocate_isolation_worktree,
)
from agent_workflows.runner_shared import (
    build_recovery_lane_notice as build_recovery_lane_notice,
)
from agent_workflows.runner_shared import (
    describe_lane as describe_lane,
)
from agent_workflows.runner_shared import (
    format_lane_report as format_lane_report,
)
from agent_workflows.runner_shared import (
    print_lane_interrupt_report as print_lane_interrupt_report,
)
from agent_workflows.runner_shared import (
    teardown_isolation_worktree as teardown_isolation_worktree,
)
from agent_workflows.runner_shared import (
    append_jsonl as append_jsonl,
    backlog_item_paths_for_id as backlog_item_paths_for_id,
)
from agent_workflows.runner_shared import (
    atomic_write_json as atomic_write_json,
)
from agent_workflows.runner_shared import (
    load_json as load_json,
)
from agent_workflows.runner_shared import (
    load_state as load_state,
)
from agent_workflows.runner_shared import (
    sha256_file as sha256_file,
)
from agent_workflows.runner_shared import (
    _run_git as _run_git,
)
from agent_workflows.runner_shared import (
    git_branch as git_branch,
)

# rununify 03 (`i3d6ml`) E-02: the two `DriverError` subclasses. Both runners defined these, with
# identical (empty) bodies and differently-worded docstrings, so there were TWO `StallTimeout` classes
# and TWO `EmptyStatusSelection` classes. Binding the shared ones here means a stall raised through
# either driver's code path is caught by `except StallTimeout` in either driver, which is the same
# defect class `DriverError` itself was moved to end.
from agent_workflows.runner_shared import (
    CorruptRunStateError as CorruptRunStateError,
)
from agent_workflows.runner_shared import (
    EmptyStatusSelection as EmptyStatusSelection,
)
from agent_workflows.runner_shared import (
    StallTimeout as StallTimeout,
)

# rununify 03 (`i3d6ml`) E-02: host-neutral helpers whose two definitions carried no behavioral
# disagreement. `_findings_block_reason` delegates entirely to `review_findings.subject_gating_blocks`
# and `make_integration_validation_runner` returns a constant-True validator, so neither had anything
# host-shaped to preserve.
from agent_workflows.runner_shared import (
    _findings_block_reason as _findings_block_reason,
)
from agent_workflows.runner_shared import (
    make_integration_validation_runner as make_integration_validation_runner,
)

# rununify 03 (`i3d6ml`) E-02/E-03: `build_review_prompt` (the `/plan-review` command plus the isolation
# statement) and the four symbols whose hosts' OBSERVABLE OUTPUT differed. See each shared definition's
# docstring for what changed on which host; `attempt_log_path` in particular now produces oc's filename
# shape on BOTH hosts, which is what `run_analytics_statistics._VERIFY_LOG_RE` matches.
from agent_workflows.runner_shared import (
    attempt_log_path as attempt_log_path,
)
from agent_workflows.runner_shared import (
    build_review_prompt as build_review_prompt,
    review_handler_for as review_handler_for,
    SPEC_REVIEW_REFUSAL_CODE as SPEC_REVIEW_REFUSAL_CODE,
)
from agent_workflows.runner_shared import (
    resolve_prior_lane as resolve_prior_lane,
)
from agent_workflows.runner_shared import (
    sync_receipt_into_worktree as sync_receipt_into_worktree,
)
from agent_workflows.runner_shared import (
    write_prompt as write_prompt,
)

# rununify 05 (`ct4w0a`) E-02/E-04: the two symbols whose host definitions genuinely DISAGREED about
# behavior. `extract_session_id` is the UNION of both readers (all four keys, flat AND nested), because
# `conversation_id` is agy's own wire format and adopting oc's reader outright left agy unable to find
# its own session id. `_SESSION_ID_KEYS` comes with it: it was defined TWICE with DIFFERENT contents
# (three keys here, four in agy), so a reader finding either copy first would re-fork the disagreement.
# `begin_baseline_env` moves as `driver_begin`'s dependency; `driver_begin` itself keeps a one-line
# wrapper below because its pin helpers are defined HERE and cannot move (see that wrapper's note).
from agent_workflows.runner_shared import (
    _SESSION_ID_KEYS as _SESSION_ID_KEYS,
)
from agent_workflows.runner_shared import (
    begin_baseline_env as begin_baseline_env,
)
from agent_workflows.runner_shared import (
    extract_session_id as extract_session_id,
)

# rununify 06 (`sy7uwh`) E-02/E-03: the ONE plan record, its ONE reader, and the readers/constants that
# reader closes over. All of these used to be DEFINED in this module (with `agy_runipd` importing three
# of them FROM here and carrying its own divergent record and parser); there is now one of each, so the
# two hosts cannot come to disagree about what a plan record IS. The full rationale sits at each removed
# definition's old site further down this file. `plan_kind_from_file`/`resolve_manifest_kind` are the
# legacy-manifest `kind` fallback this host previously LACKED (`sy7uwh` OQ-03).
from agent_workflows.runner_shared import (
    PlanRecord as PlanRecord,
    _read_from_backlog as _read_from_backlog,
    _read_item_dependencies as _read_item_dependencies,
    _read_kind as _read_kind,
    build_dynamic_manifest as build_dynamic_manifest,
    discover_plans as discover_plans,
    parse_plan_file as parse_plan_file,
    plan_kind_from_file as plan_kind_from_file,
    resolve_manifest_kind as resolve_manifest_kind,
)

# recovone (`cdxcbh`): single-source recovery routing and reconcile symbols onto runner_shared.
from agent_workflows.runner_shared import (
    DISPOSITION_FRESH_EXECUTION as DISPOSITION_FRESH_EXECUTION,
    DISPOSITION_UNDETERMINED as DISPOSITION_UNDETERMINED,
    DISPOSITION_VERIFY_AND_CONTINUE as DISPOSITION_VERIFY_AND_CONTINUE,
    RECOVERY_DISPOSITIONS as RECOVERY_DISPOSITIONS,
    RecoveryDisposition as RecoveryDisposition,
    _lane_commit_subjects as _lane_commit_subjects,
    build_verify_and_continue_notice as build_verify_and_continue_notice,
    classify_recovery_disposition as classify_recovery_disposition,
    reconcile_disposition as reconcile_disposition,
)

# rununify 01 (`2r306y`): `_read_id`/`_read_status` were defined in THIS module AND in
# `agy_runipd`, both AST-identical to `selectors`' own readers, so one owner had three copies.
# `_read_id` is now `artifact_meta.read_loose_id` (metastore `8ysz6b`, spec `4sd62s` C5: the one
# metadata reader), bound to this module's historical private name. `artifact_meta` imports no
# runner, so there is no cycle. NOTE the alias is deliberately the PERMISSIVE reader: this module's
# copy tolerated any whitespace after the `-` while `selectors`' internal readers require
# exactly one space, and that strictness is a documented `aw find` matching contract.
#
# `_read_id` F401 handling is re-homed onto __all__ (s4jctz: h0zk2g / sznlsf). Once
# `parse_plan_file` moved to `runner_shared`, this module stopped calling `_read_id` itself.
# Historical note (rununify 06 `sy7uwh`): `ruff --fix` previously deleted the import as unused,
# and an earlier comment noted `as <same-name>` was not enough under the ruff of its time
# (though modern and hook-pinned ruff v0.4.4 both recognize `as <same-name>` as an intentional export).
# Because this module defines `__all__` containing leading-underscore names, `_read_id` is now
# declared in `__all__`, providing an export mechanism that ruff honors without a noqa directive.
# In contrast, `agy_runipd` has no `__all__` and binds `_read_id` by module-level assignment instead (DECISIONS.md D168).
# Consumer asymmetry: `agy_runipd._read_id` has a live caller via `tools/ipdrunner/runagy.py`
# consumed in `tests/test_ipdrunner_runagy_shim.py::AgyParserAndDiscoveryTests::test_read_deps_and_set`; `oc_runipd._read_id` has no local caller, but is
# retained for cross-host symmetry and guarded by `tests/test_runner_shared.py::CrossHostReadIdReExportTests`.
# Sznlsf E-01's execution census measured these callers at HEAD, and E-02's conditional gate confirmed retention.
# (Note: `_read_status` is exposed on neither host; status reading is done via `artifact_meta`.)
from agent_workflows.artifact_meta import read_loose_id as _read_id

# The durable stop-request record and the cooperative-checkpoint poll (spec `c4gd2h` R7-R9/R11)
# live in the shared ``runner_stop`` module so both drivers consult ONE mechanism.
from agent_workflows import runner_stop

# lanectn `cqx5v7` (spec `7ckptx` R2.6): the host-neutral home for lane containment rules. Both
# drivers call THESE functions; neither carries a second copy of the path projection, the collection,
# or the idempotency (CID-2).
from agent_workflows import lane_containment

# Where a hardened lane's scratch/submission channel lives, relative to the lane worktree
# root. Lane-local so it is writable by construction and torn down with the lane.
LANE_SCRATCH_SUBDIR = ".aw/lane-scratch"

# Re-exported from render_stream for backward-compatible access via ``oc_runipd``.
__all__ = [
    "_ANSI_CODES",
    "_read_id",
    "_ANSI_RESET",
    "_ANSI_STRIP_RE",
    "activity_for_item",
    "resolve_item_lifecycle",
    "Heartbeat",
    "Palette",
    "Statusline",
    "StreamTracker",
    "_one_line",
    "_strip_ansi",
    "format_compact_tokens",
    "format_progress_bar",
    "format_stall_countdown",
    "format_statusline",
    "format_statusline_lines",
    "format_tokens",
    "render_event",
    "should_color",
    "statusline_action_for_item",
    # fullauto 97df1z: re-exported from `plan_readiness` so external callers that imported these
    # from the driver keep working after the local duplicates were deleted.
    "extract_newest_history_entry",
    "is_plan_review_approved",
    "observe_host_model",
    "CorruptRunStateError",
]


TERMINAL_STATES = runner_shared.TERMINAL_STATES
TERMINAL_STATES_CANONICAL = runner_shared.TERMINAL_STATES_CANONICAL
TERMINAL_STATUS_ALIASES = runner_shared.TERMINAL_STATUS_ALIASES
canonical_terminal_status = runner_shared.canonical_terminal_status
# rununify 04 (`tx6q0h`): relocated to `runner_shared` (byte-identical in both hosts);
# re-exported so this module's other call sites are untouched.
SUCCESS_STATES = runner_shared.SUCCESS_STATES
# runnerlayer Order 02 (`1f7xno`), backlog `cnwy8g`: ONE object, not a second set literal.
# Each host used to declare its own, so the two were EQUAL BUT NOT IDENTICAL and a one-sided
# edit was silent. `tests/test_runner_shared.py::CrossHostSuccessBarEqualityTests` named this
# unification as `cnwy8g`'s work; see the constant's own note in `runner_shared`.
EXECUTION_SUCCESS_STATES = runner_shared.EXECUTION_SUCCESS_STATES
# laneorphan-01 (`zwnjp3`) E-10: how long an OPTIONAL lane prompt waits before falling through to the
# automatic content-based decision. Deliberately short: an unattended run must never block on shutdown.
# Read from `runner_shared` (kz4j7o / s2ewh8 E-04).
LANE_PROMPT_TIMEOUT = runner_shared.LANE_PROMPT_TIMEOUT

# `_PLAN_FILENAME_RE` is IMPORTED from `runner_shared` (rununify 06 `sy7uwh` E-03), not defined here.
# It MOVED with `parse_plan_file`, the only thing that closes over it: it was byte-identical in both
# runners, so leaving a duplicate CONSTANT behind would reproduce the same defect one layer down - a fix
# to the pattern would still not reach the runner carrying its own copy, which is exactly how
# `render_stream`'s ANSI constants came to be re-forked. The oc-only `_KIND_RE` that moved with it was
# deleted by metastore `k6nukd`; `_read_kind` reads `- Kind:` through `artifact_meta`.
#
# NOTE (lanetruth-03 / 8guhs0 E-01): there is deliberately NO dependency regex here. The runner
# used to carry a private `_DEPS_RE` matching a LEGACY `Dependencies:`/`Depends-on:` field that no
# plan in the tree uses, so the canonical `- Item-Dependencies:` statement was invisible and every
# queue item froze with `dependencies: []`. The canonical field NAME comes from
# `ipd_schema.META_ITEM_DEPENDENCIES` and its GRAMMAR from `ipd_schema.parse_item_dependencies`
# (see `_read_item_dependencies`). Spec 25kzda 2.10: "All surfaces call this evaluator; none
# reimplement the rules." Re-adding a dependency regex here was guarded by
# `tests/test_runner_item_dependencies.py` (deleted in `19313eed`; no live guard currently asserts this).


# `StallTimeout` and `EmptyStatusSelection` are IMPORTED from `runner_shared` (rununify 03 `i3d6ml`
# E-02), not defined here. They are bound at the top of this module with the rest of the shared
# re-exports, so every `except StallTimeout` / `except EmptyStatusSelection` below is unchanged and now
# names the SAME class the antigravity driver names. `main`'s handler ORDER still matters and is
# untouched: the `EmptyStatusSelection` clause must precede the generic `except DriverError`, or the
# generic one absorbs it and an empty status selection exits 2 instead of 0.


# --- lanetruth Order 01 (af7i6p): pin nested `aw` to the RUNNER's OWN tooling -----------------
#
# THE DEFECT. Under worktree isolation the runner invokes a nested `aw` with `cwd` set to the
# LANE worktree (`driver_finalize` receives the lane as its `repo` argument; see the
# `finalize_repo` computation in `execute_item`). Python seeds `sys.path[0]` from the cwd for
# both `-m` and `-c`, so a bare `[sys.executable, "-m", "agent_workflows", ...]` resolves the
# package to the LANE BRANCH's checked-out copy. A lane that legitimately edits
# `agent_workflows/` therefore had the runner execute that unreviewed, possibly mid-edit code
# to perform the very transition meant to gate it, and two lanes in one run could enforce
# different lifecycle rules depending on their base commits.
#
# THE PIN IS TWO PARTS AND NEITHER ALONE IS SUFFICIENT. Measured with three distinguishable
# packages (a decoy in the child cwd, a designated parent copy, and a third copy reachable only
# via the default path), because a two-package fixture cannot tell "pinned to the runner" from
# "merely not the lane":
#   1. plain `-m`                     -> imports the DECOY                      (the defect)
#   2. PYTHONPATH=<runner root> only  -> STILL imports the decoy, because the cwd entry
#                                        PRECEDES PYTHONPATH in sys.path        (inert)
#   3. cwd suppression only           -> imports the DEFAULT-PATH copy, which equals the
#                                        runner's own ONLY on an editable install (wrong copy)
#   4. suppression + PYTHONPATH       -> imports the RUNNER's OWN copy          (correct)
# So we need a SUPPRESSING part (remove the cwd entry) and a SELECTING part (put the runner's
# own package root first). Only (4) satisfies the goal.
#
# WHY NOT `-P` / PYTHONSAFEPATH ALONE. `-P` and its env spelling `PYTHONSAFEPATH` are BOTH
# CPython 3.11 features, so on the declared floor (`requires-python = ">=3.9"`, CI 3.9-3.14)
# NEITHER exists. Measured on a real CPython 3.9.25: `python3.9 -P` is rejected outright, and
# `PYTHONSAFEPATH=1` is SILENTLY IGNORED (it imported the decoy; `sys.flags.safe_path` is
# absent). A `-P`-only fix would thus have left every floor interpreter hijackable while
# looking green on 3.11+. `-I`/`-E` are NOT candidates either: both discard PYTHONPATH and so
# destroy the selecting half (`-I` failed to import at all; `-E` imported the decoy).
#
# WHAT WE DO INSTEAD (OQ-01 option (i-b)). A tiny `-c` bootstrap strips the cwd entry from
# `sys.path` and then hands off to `runpy.run_module("agent_workflows", run_name="__main__")`,
# which is exactly what `-m` does. This is version-uniform (verified identical on 3.9.25 and
# 3.14.6) and PRESERVES the lane cwd, which the plan requires: the lane cwd is deliberate for
# path resolution, and only IMPORT resolution changes here. NOTE a detail that makes the naive
# filter inert: under `-m`, `sys.path[0]` is the ABSOLUTE cwd, not `''`, so the bootstrap
# removes `""`, `"."` AND the resolved cwd. On 3.11+ `-P` is ALSO passed as belt-and-braces (it
# additionally blocks a cwd `sitecustomize.py`, which a post-startup filter cannot reach), but
# correctness does NOT depend on it.
#
# The alternative of always launching from a NEUTRAL cwd and addressing the tree with `--dir`
# was rejected: `--dir` is a PER-VERB flag (verified absent from `aw ipd lint`), so it cannot be
# enforced at one guard-checkable choke point, and it would change the cwd the plan requires be
# kept. See the plan's OQ-01 and decision 02-af7i6p-D1.

# The suppressing half: drop the cwd entry BEFORE `agent_workflows` is ever imported.

# Full bootstrap: strip the cwd, then do exactly what `-m agent_workflows` would do.

# Identity probe: same suppression, but report WHICH copy was selected instead of running the CLI.


def run_checked(
    argv: list[str], cwd: Path | None = None, env: dict[str, str] | None = None
) -> str:
    """Run ``argv``, returning stdout, raising `DriverError` on a nonzero exit.

    rununify 02 (`818uru`) E-05: the IMPLEMENTATION is the single shared
    `runner_shared.run_checked`; this is a one-line wrapper that binds THIS host's
    `pinned_child_env`. It deliberately keeps the ORIGINAL name and signature, so all 13 call
    sites in this module are untouched.

    WHY A WRAPPER AND NOT A THREADED PARAMETER (maintainer ruling, `818uru` OQ-02): passing the
    env-builder at every call site would have rewritten ~86 call sites across the two
    highest-contention files in the repo, and would have broken the plan's own AST-fingerprint
    proof on exactly its riskiest symbols. A registration seam was declined separately, because
    process-global state makes behavior depend on import order. So the dependency is passed
    EXPLICITLY, at exactly one visible site per runner, with no mutable module state.
    """
    return runner_shared.run_checked(argv, cwd, env, env_builder=pinned_child_env)


# rununify 02 (`818uru`) E-05: three one-line wrappers over the shared git helpers. Their bodies call
# `run_checked`, which is also shared and which takes the env-builder as a parameter, so they receive
# THIS module's `run_checked` wrapper by injection. Do NOT "simplify" them onto the shared `_run_git`:
# that would change `git_head` from raising `DriverError` to returning "" and drop `git_status`'s
# `--short`, and both feed every run's outcome record. See the note in `runner_shared`.
def git_head(repo: Path) -> str:
    return runner_shared.git_head(repo, run_checked=run_checked)


def git_status(repo: Path) -> str:
    return runner_shared.git_status(repo, run_checked=run_checked)


def git_common_dir(repo: Path) -> Path:
    return runner_shared.git_common_dir(repo, run_checked=run_checked)


class StallWatchdog(runner_shared.StallWatchdog):
    """Watchdog thread that terminates the child process if its stream is quiet for too long.

    hostdedup Order 01 (`li44r9`) E-02: the LOGIC now has one definition, in `runner_shared`. This
    subclass exists to bind THIS host's `terminate_process`, which forwards this module's tunable
    `_SIGINT_GRACE_SECONDS` / `_SIGTERM_GRACE_SECONDS` at call time. A bare alias would have reaped with
    the shared defaults and silently made those constants inert.

    A SUBCLASS RATHER THAN A FACTORY FUNCTION, because the name is used as a TYPE as well as a
    constructor (`__enter__` returns it, and call sites annotate against it), so a function returning an
    instance would not be a drop-in replacement.
    """

    def __init__(
        self,
        process: subprocess.Popen,
        timeout: float | None = 1800.0,
        check_interval: float = 1.0,
        *,
        progress_checker: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(
            process,
            timeout,
            check_interval,
            reaper=lambda p: terminate_process(p),
            progress_checker=progress_checker,
        )


# fullauto Order 01 (97df1z), OQ-02: the automated-actor provenance for a `--full-auto` clear. This
# is what replaces the machine self-asserting `--by-human`: the history record names the automation
# that cleared the plan, so the audit trail is honest about who advanced it.
#
# hostdedup Order 01 (`li44r9`) E-08: READ FROM THE DESCRIPTOR rather than re-spelled as a literal, so
# this name and `OC_HOST_LABELS.full_auto_actor` CANNOT DISAGREE. The value is unchanged
# (`"aw oc run --full-auto"`); what changes is that there is now one place it is written. That matters
# because it reaches a plan's PERMANENT `## Workflow history` as `--actor`, so two spellings drifting
# apart would be a durable-history defect that no test currently in the suite would catch: the shipped
# assertion (`tests/test_oc_runipd.py`) checks the argv against THIS name, so a literal here that drifted
# from the descriptor would keep passing while the runner wrote the other value.
FULL_AUTO_ACTOR = runner_shared.OC_HOST_LABELS.full_auto_actor
# Plan 90z361 E-02: READ FROM RUNNER_SHARED rather than defined as an independent literal. The actor
# above is host-VARYING and so is descriptor data; the approval message is host-INVARIANT and so is a
# shared constant. Both are references for the same underlying reason: exactly one place each value
# is written.
FULL_AUTO_APPROVAL_MESSAGE = runner_shared.FULL_AUTO_APPROVAL_MESSAGE


def set_plan_approved(
    repo: Path, id6: str, message: str = FULL_AUTO_APPROVAL_MESSAGE
) -> None:
    """Transition a reviewed plan to `auto-approved` via `aw set` - NOT to human `approved`.

    hostdedup Order 01 (`li44r9`) E-02/E-08: now a thin wrapper over the ONE definition in
    `runner_shared`, which holds the full rationale. THE ACTOR IS PASSED AS DATA, through
    `OC_HOST_LABELS.full_auto_actor`, and that is the whole reason this symbol needed a decision rather
    than a verbatim move: its two host bodies WERE byte-identical, yet each read a module-level
    `FULL_AUTO_ACTOR` resolving to a DIFFERENT string, and that string lands in a plan's permanent
    `## Workflow history` through `--actor`. This module's `FULL_AUTO_ACTOR` is retained below as the
    single source of that value and is still asserted by `tests/test_oc_runipd.py`.
    """
    return runner_shared.set_plan_approved(
        repo,
        id6,
        message,
        labels=runner_shared.OC_HOST_LABELS,
        argv_builder=pinned_module_argv,
        run_checked=run_checked,
    )


def _set_children_all_executed(
    state: dict[str, Any], setid: str, orchestrator_id6: str
) -> tuple[bool, list[str]]:
    """Return (all_executed, unfinished) for the NON-orchestrator members of `setid`
    within this run's queue. A child counts as done ONLY if it reached `executed`
    (substantially-complete / partial / blocked / reviewed / queued all count as NOT
    done). Used to decide whether the runner may administratively finalize the set's
    orchestrator."""
    unfinished: list[str] = []
    saw_child = False
    for item in state["queue"]:
        if item["setid"] != setid:
            continue
        if item["id6"] == orchestrator_id6 or item.get("action") == "orchestrate":
            continue
        saw_child = True
        if item.get("status") != "executed":
            unfinished.append(item["id6"])
    # No children in-queue means nothing to gate on; treat as not-all-done (safe).
    return (saw_child and not unfinished), unfinished


def finalize_orchestrator(repo: Path, id6: str, message: str) -> bool:
    """Administratively transition an orchestrator to executed via `aw ipd set executed`
    (no agent turn). Returns True on success, False if the gated transition refused
    (in which case the caller leaves it for a human). The runner NEVER forces it.

    NOT ON THE LIVE ROLLUP PATH, and the actor below is why that matters. This function has ZERO
    callers (AST-verified: no call, no attribute reference, no name reference anywhere in the package,
    the tests, or `tools/`); the live rollup goes `runner_shared` -> `ipd_lifecycle.retire_orchestrator`
    with :func:`driver_actor`. Its actor used to read ``aw oc run (orchestrator rollup)``, which is the
    exact string the actor-parenthesis defect was first diagnosed from, and which the setter guard now
    REFUSES (plan fn2l1u E-07). It was FIXED rather than deleted, deliberately: the function is the one
    documented `oc`-only module-launch site that `tests/test_lane_tool_identity.py` (deleted in
    `19313eed`; no live guard currently asserts this) asserted as an expected asymmetry against
    `agy`, so deleting it would quietly erase a discussed design point, while leaving the old string
    would leave a call site the guard refuses as a trap for whoever next wires it up. Do NOT add
    an `agy` twin; the deleted test forbade it.
    """
    # lanetruth Order 01 (af7i6p): pinned to the runner's OWN tooling, not the cwd's copy.
    cmd = pinned_module_argv(
        [
            "ipd",
            "set",
            "executed",
            id6,
            "--actor",
            # Parenthesis-free `key=value`, the shape every writer in the toolkit emits (see
            # `driver_actor` below and `attention_contract.actor_refusal`).
            "aw oc run step=orchestrator-rollup",
            # setterguard `4bc1nd` E-03: `--yes` matches the sibling `set_plan_approved` above and
            # STATES THE INTENT of a deliberate unattended transition. This site is a LATENT break,
            # not an observed one: `run_set_command` now refuses an unconfirmed mutation from every
            # caller, and this argv is saved TODAY only because a plan->`executed` request is
            # intercepted by the `aw ipd finalize` delegation which returns BEFORE the confirmation
            # check is reached. That ordering is incidental rather than a guarantee, so relying on it
            # would leave a trap for whoever next changes either path.
            "--yes",
            "--dir",
            str(repo),
            "-m",
            message,
        ]
    )
    try:
        run_checked(cmd, cwd=repo)
        return True
    except (DriverError, FileNotFoundError, OSError):
        return False


# rununify 04 (`tx6q0h`): one-line wrapper over the shared definition. Measured before the lift, the
# shared body returns byte-identically to each host's own copy on every state that host produces.
def driver_actor(state: dict[str, Any]) -> str:
    return runner_shared.driver_actor(state, labels=runner_shared.OC_HOST_LABELS)


# rununify 05 (`ct4w0a`) E-04: `begin_baseline_env` and the `driver_begin` LAUNCHER BODY are now
# defined ONCE in `runner_shared` and this is the one-line wrapper that binds THIS host's pin
# helpers. It keeps the ORIGINAL name and signature, so both call sites in this module are untouched.
#
# WHY A WRAPPER AND NOT A PURE MOVE, since the plan that ordered this lift expected one: the shared
# module may never import a runner, and `pinned_child_env`/`pinned_module_argv` are DEFINED here in
# `oc_runipd` (agy imports them FROM here, which makes them the same object in both hosts but does
# not make them reachable from `runner_shared`). So they are INJECTED, which is the maintainer's
# ruled mechanism for exactly this case (`818uru` OQ-02) and is already how `run_checked` -- the
# OTHER nested-`aw` launcher, also living in `runner_shared` -- consumes this same dependency.
#
# WHAT AGY GAINS: agy's own `driver_begin` accepted no `isolated` and layered no baseline overlay, so
# an ISOLATED `aw agy run` turn asked `aw ipd begin` to gate on the MAIN tree while the turn would
# execute in a LANE. Both hosts now reach this one launcher, so that asymmetry cannot recur.
def driver_begin(
    repo: Path,
    id6: str,
    actor: str,
    *,
    isolated: bool = False,
    run_id: str | None = None,
) -> tuple[int, str]:
    """Run the fail-closed `aw ipd begin <id6> --actor` gate before an execute turn.

    Delegates ENTIRELY to `runner_shared.driver_begin`, binding this host's `pinned_child_env` and
    `pinned_module_argv`. See that function for the contract and for what `isolated` declares."""
    return runner_shared.driver_begin(
        repo,
        id6,
        actor,
        isolated=isolated,
        run_id=run_id,
        env_builder=pinned_child_env,
        argv_builder=pinned_module_argv,
    )


# rununify 04 (`tx6q0h`): one-line wrapper over the shared definition, binding THIS host's labels.
# The two copies differed ONLY by the `aw oc run` / `aw agy run` string they write into a plan's
# PERMANENT finalize record, which is why the shared version takes no default for it.
def _compute_scope_reconciliation(
    repo: Path, plan_path: Path
) -> runner_shared.ScopeReconciliation:
    return runner_shared.compute_scope_reconciliation(
        repo, plan_path, labels=runner_shared.OC_HOST_LABELS
    )


def driver_finalize(
    repo: Path,
    plan_path: Path,
    id6: str,
    actor: str,
    message: str,
    *,
    run_id: str | None = None,
) -> tuple[int, str]:
    """Run `aw ipd finalize <id6> --actor --message --apply` after a verified turn.

    hostdedup Order 01 (`li44r9`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full rationale for computing the two-way scope reconciliation and for never forcing
    the transition. The labels are this host's own because the auto-reconciliation reason and ack
    strings name the driver inside a plan's PERMANENT finalize record.
    """
    return runner_shared.driver_finalize(
        repo,
        plan_path,
        id6,
        actor,
        message,
        labels=runner_shared.OC_HOST_LABELS,
        env_builder=pinned_child_env,
        argv_builder=pinned_module_argv,
        run_id=run_id,
    )


# runnerlayer Order 02 (`1f7xno`), backlog `cnwy8g`: FOUR ONE-LINE WRAPPERS, in the shape `818uru`
# E-05 established and for the identical MEASURED reason. Each shared body calls the shared
# `run_checked`, which takes a host-specific `env_builder` a shared body cannot resolve, so the
# dependency is passed EXPLICITLY at exactly one visible site per runner with no mutable module state.
# Lifting them without the injection raised `TypeError: run_checked() missing 1 required keyword-only
# argument: 'env_builder'` on ten tests in `tests/test_runner_backlog_close.py`.
#
# EACH WRAPPER KEEPS THE ORIGINAL NAME AND SIGNATURE, so every call site in this module and in the
# peer driver is untouched and both hosts run ONE implementation.
# The structural single-statement assertion previously in `tests/test_runner_backlog_close.py` was
# deleted in commit 19313eed and will not be restored (GUIDING_PRINCIPLES P16 and maintainer rulings).
# Instead, `tests/test_runner_delegation_and_host_independence.py` guards delegation by OUTCOME:
# proving each wrapper resolves `runner_shared.<same name>` at call time, forwards its return value
# unchanged, and injects this host's own `run_checked` rather than the peer's. A behavioral guard
# cannot catch a wrapper that grew an extra harmless statement, but it does catch every shape where
# delegation ceases to delegate.
#
# `process_backlog_close` ALSO TAKES ITS TWO CLOSERS INJECTED, and that is not symmetry for its own
# sake: four in-tree tests patch `oc_runipd.close_backlog_item` to spy on the argv the gated setter
# receives and to induce a setter failure. A shared body resolving those names in its OWN globals would
# bypass every such patch, turning a fail-closed test green while the gate it guards went unexercised.
def collect_earned_paths(repo: Path, item: dict[str, Any]) -> list[str]:
    """The paths one item's turn produced. See `runner_shared.collect_earned_paths`."""
    return runner_shared.collect_earned_paths(repo, item, run_checked=run_checked)


def close_backlog_item(
    repo: Path,
    item_path: Path,
    item_id6: str,
    evidence: str,
    message: str,
    *,
    gate_root: Path | None = None,
    lane_carrier_ref: str | None = None,
    lane_carrier_path: str | None = None,
) -> tuple[int, str]:
    """Close an item through the gated setter. See `runner_shared.close_backlog_item`."""
    return runner_shared.close_backlog_item(
        repo,
        item_path,
        item_id6,
        evidence,
        message,
        gate_root=gate_root,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
        run_checked=run_checked,
    )


def commit_backlog_close(
    repo: Path,
    item_id6: str,
    message: str,
    *,
    run_id: str | None = None,
    plan_id6: str | None = None,
) -> str | None:
    """Path-scoped-commit the moved item file. See `runner_shared.commit_backlog_close`."""
    return runner_shared.commit_backlog_close(
        repo,
        item_id6,
        message,
        run_id=run_id,
        plan_id6=plan_id6,
        run_checked=run_checked,
    )


def process_backlog_close(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    *,
    lane_repo: Path | None = None,
    lane_handle: Any = None,
) -> None:
    """Close this item's carrier if the run earned it. See `runner_shared` for the contract."""
    return runner_shared.process_backlog_close(
        run_dir,
        state,
        item,
        lane_repo=lane_repo,
        lane_handle=lane_handle,
        run_checked=run_checked,
        close_backlog_item=close_backlog_item,
        commit_backlog_close=commit_backlog_close,
        host_label=runner_shared.OC_HOST_LABELS.command,
    )


def collect_lane_earned_paths(repo: Path, handle: Any) -> list[str]:
    """The repo-relative paths a LANE BRANCH produced (dirtygates-03 `9iq461` E-03).

    A one-line wrapper binding THIS host's `run_checked`, in the SAME shape as the other four
    injected-dependency wrappers in this module (`git_head`, `git_status`, `git_common_dir`,
    `build_lane_outcome`). The IMPLEMENTATION and the full rationale live in
    `runner_shared.collect_lane_earned_paths`; it is defined there, not here, so BOTH hosts reach it
    through `runner_shared` rather than one host importing it from the other (backlog `cnwy8g`).
    """
    return runner_shared.collect_lane_earned_paths(
        repo, handle, run_checked=run_checked
    )


# --- driverfin-02 (emus4n): per-run worktree isolation + integrate-back ---------------------------
#
# Each execute-action child runs in its OWN git worktree on a per-lane branch (via the reused
# `worktree_lease`), so the MAIN working tree is untouched during the turn (no cross-run
# contamination). begin runs against the MAIN repo (the receipt lives under the main repo's gitignored
# `.aw/state/`, findable regardless of worktree); the agent turn + verifier + `aw ipd finalize` all run
# INSIDE the worktree, so the plan-move (pending/ -> executed/) commits on the lane branch. After a
# verified finalize, the verified branch is integrated back to main by REUSING
# `orchestrate_isolation.execute_merge_and_revalidate_gate` (detect conflicts + revalidate) followed by
# a driver fast-forward/controlled merge; the worktree is torn down on success. A non-passing gate
# result leaves the child NOT integrated (recorded, deferred to child-03), never faked executed.
#
# laneorphan-01 (`zwnjp3`): the lane name is NO LONGER always `aw/lane/<id6>`. Allocation is now
# idempotent for the same lane identity, so when a leftover lane holds work (or a live process owns
# it) allocation returns an ATTEMPT-SCOPED lane instead (`aw/lane/<id6>_attemptN`). ALWAYS read
# `handle.branch`/`handle.path`; never reconstruct the name from the id6.


# --- laneorphan-01 (`zwnjp3`) E-05/E-06/E-09/E-10: lane reclamation on interrupt -------------------
#
# An interrupt must PRESERVE-AND-RECORD, never leak and never destroy. Before this, a CTRL-C left lane
# worktrees and branches behind with no record, and the next run of that Set hard-failed at allocation
# on its own debris.
#
# NO SIGNAL HANDLER IS REGISTERED HERE, deliberately. `runstop` Phase 5 (`71vjbn`, already approved)
# owns installing the SIGINT escalation ladder (spec `c4gd2h` R12) and the SIGTERM handler (R13) in
# THIS file, and spec R5 forbids divergent per-level cleanup. So the lane decision is exposed as an
# idempotent CALLABLE that the EXISTING `KeyboardInterrupt` teardown path invokes today and that
# Phase 5's handlers and Phase 0's `clean_shutdown` can both call later. That satisfies "exactly ONE
# lane-preservation decision in the codebase" without racing another approved plan for the handler slot.
#
# The asymmetry (reclaim only provably-empty lanes, preserve everything else) is a DATA-SAFETY
# requirement, not a preference: `teardown_worktree(force=True)` deletes the lane branch, leaving its
# commits unreferenced with an empty reflog, and `--force` erases uncommitted lane files from disk.


# E-10: set once a SECOND interrupt (or a forced kill path) is seen, after which the prompt is
# skipped entirely and the automatic decision runs unattended. A prompt during a repeated interrupt
# would be the worst case: the operator is already trying harder to stop the run.
# kz4j7o / s2ewh8 E-05: Declined to share. `_LANE_PROMPT_DISABLED` is mutable per-process state
# modified via `global`, so sharing would leak prompt suppression across host runners.
# `runner_shared`'s module docstring explicitly prohibits module-level mutable state, and
# `tests/test_forkresid_shared_shells.py::LanePromptSuppressionTests` pins per-host suppression.
_LANE_PROMPT_DISABLED = False


def disable_lane_prompt() -> None:
    """Skip the OPTIONAL lane prompt from here on (a repeated interrupt or a forced kill)."""
    global _LANE_PROMPT_DISABLED
    _LANE_PROMPT_DISABLED = True


def _lane_reclaim_prompt(lane: dict[str, Any], default_action: str) -> str | None:
    """Offer the operator a choice for ONE lane, but ONLY with a real TTY (E-10).

    HARD CONSTRAINTS, because these runs are non-interactive by design and usually unattended: no TTY
    means no prompt and no waiting, ever; an unanswered prompt falls through to the automatic decision
    rather than blocking shutdown; a repeated interrupt skips the prompt entirely; and the offered
    default IS the automatic decision. The content-based decision is the authority; this only
    front-runs it, and it can never be the safety net.
    """
    return runner_shared.lane_reclaim_prompt(
        lane,
        default_action,
        disabled=_LANE_PROMPT_DISABLED,
        timeout=LANE_PROMPT_TIMEOUT,
    )


def reclaim_lanes_on_interrupt(
    repo: Path,
    run_dir: Path,
    state: dict[str, Any],
    *,
    interactive: bool = True,
    reason: str = "interrupt",
    mode: str = "interrupt",
) -> list[dict[str, Any]]:
    """THE lane-reclamation decision, ONE implementation in `runner_shared` (`gqo6if` E-03).

    A HOST SHELL, NOT A SECOND BODY. The two drivers carried 73 `ast.unparse` lines each at 0.998
    host-token-normalised similarity, differing in ONE statement and only in its SPELLING, so the logic
    is shared and this keeps the original name, signature and defaults: every call site in this module
    and every test that drives `<driver>.reclaim_lanes_on_interrupt` is untouched.

    WHAT THE SHELL EXISTS TO INJECT, which is why this is a wrapper and not a bare re-export. The two
    prompt symbols stay PER HOST because `disable_lane_prompt` writes a module-level
    `_LANE_PROMPT_DISABLED` through `global` and THIS module's `_lane_reclaim_prompt` reads THIS
    module's copy. Binding the shared module's pair instead would set a flag nobody reads, silently
    breaking prompt suppression on a repeated interrupt. See the shared implementation's docstring and
    `tests/test_forkresid_shared_shells.py::LanePromptSuppressionTests`.
    """
    return runner_shared.reclaim_lanes_on_interrupt(
        repo,
        run_dir,
        state,
        interactive=interactive,
        reason=reason,
        mode=mode,
        lane_prompt=_lane_reclaim_prompt,
        disable_prompt=disable_lane_prompt,
    )


def reclaim_run_lanes(
    repo: Path,
    run_dir: Path,
    state: dict[str, Any],
    *,
    interactive: bool = False,
    reason: str = "run-end",
) -> list[dict[str, Any]]:
    """Reclaim lanes allocated to this run at run end (lanegc 45z93e E-02)."""
    return runner_shared.reclaim_run_lanes(
        repo,
        run_dir,
        state,
        interactive=interactive,
        reason=reason,
    )


# `sync_receipt_into_worktree` is now defined ONCE in `runner_shared` and imported above (rununify 03 `i3d6ml`).


# integpath-02 (`6sb3yu`): the THREE lane-integration symbols below were defined in BOTH runners and
# had already drifted, so each of this Set's behavior changes would have had to be written twice. The
# implementations are now the single shared ones in `runner_shared`; these are one-line wrappers that
# keep the ORIGINAL name and signature, so every call site in this module is untouched. That is the
# same form the maintainer ruled for `run_checked` and the three git helpers (`818uru` OQ-02).
#
# EACH WRAPPER BINDS THIS HOST'S OWN VALUES, and the two kinds of binding are different:
#   * `run_checked` is an INJECTED DEPENDENCY - it takes an opencode-only `env_builder`, so shared
#     code cannot resolve it. Same reason as `git_head`/`git_status`/`git_common_dir`.
#   * `host_label` is the ONE value the two runners' `integrate_lane_branch` bodies actually differed
#     by. It lands in a merge commit subject on MAIN, so it identifies WHICH driver integrated a lane.
#     The shared function gives it NO DEFAULT on purpose; binding it here is what keeps this host's
#     git history saying `aw oc run` and not the other driver's name.


def build_lane_outcome(repo: Path, handle: Any, id6: str) -> Any:
    """Build this host's `orchestrate_isolation.LaneOutcome` for a finalized lane branch.

    integpath-02 (`6sb3yu`): the IMPLEMENTATION is the single shared `runner_shared
    .build_lane_outcome`; this wrapper binds THIS host's `run_checked`. See the note above.
    """
    return runner_shared.build_lane_outcome(repo, handle, id6, run_checked=run_checked)


def evaluate_clean_base_for_launch(
    repo: Path, *, shared_tree: bool = False
) -> lane_containment.CleanBaseResult:
    """lanectn Order 02 (`nna8yz`) E-05, spec R5.4: is `repo` a complete base for an unattended turn?

    hostdedup Order 01 (`li44r9`): now a thin wrapper. ONE definition lives in `runner_shared`, which
    every host reaches, so no host can drift from the rule (CID-3). The previous docstring said the
    rule was shared because "the agy twin calls it with its own runner", which named one particular
    host and would read as false the moment a third host exists; the property that actually matters is
    that there is one body and every host reaches it.

    The shared definition supplies the git runner and the `--untracked-files=no` scope; the RULE is
    `lane_containment.evaluate_clean_base`. See that function for why untracked files are excluded and
    for how this differs from the integration-time `dirty_tree_overlap` above.

    `shared_tree` is PASSED THROUGH, never interpreted (dirtybase `3i0aaz` E-03). It selects which
    true refusal sentence the shared rule produces - a `--no-isolate-worktree` turn is not isolated
    and omits nothing, so the lane wording would be false for it - and it changes NOTHING about what
    counts as dirty. Deciding the message here would fork the rule (R6.1) and let the hosts drift on a
    containment guarantee (CID-3).
    """
    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree)


def integrate_lane_branch(
    repo: Path, handle: Any, id6: str, validation_runner: Any
) -> tuple[bool, str, str]:
    """Integrate a verified lane branch back to main behind the REUSED integration gate.

    integpath-02 (`6sb3yu`): the IMPLEMENTATION is the single shared `runner_shared
    .integrate_lane_branch` (which carries the full contract in its docstring: the dirty-tree refusal,
    the gate call, `--ff-only` then the controlled `--no-ff` fallback, the abort that leaves main
    clean, and the three returned `kind` values). This wrapper binds THIS host's `run_checked` and its
    OWN `host_label`, so the merge subject on main still reads `integrate(aw oc run): ...`.

    dirtygates Order 05 (`ajxr5d`) E-03: it now also binds `action_kind="execute"` as a LITERAL, exactly
    as it binds `host_label`. THE SIGNATURE IS DELIBERATELY UNCHANGED, and that is the point:
    `tests/test_runner_shared.py::LaneIntegrationExtractionTests
    ::test_each_wrapper_keeps_the_ORIGINAL_signature` asserts each wrapper's kwonly list is EMPTY with
    the docstring "no wrapper may expose the injected parameter", and adding `*, action_kind: str` here
    was MEASURED to fail it. The review path calls `integrate_review_lane_branch` below rather than
    reaching around either wrapper, so no existing call site changes.
    """
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        validation_runner,
        host_label="aw oc run",
        run_checked=run_checked,
        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
    )


def integrate_review_lane_branch(
    repo: Path, handle: Any, id6: str
) -> tuple[bool, str, str]:
    """Integrate a REVIEW lane back to main: one merge, no revalidation (`ajxr5d` E-03, OQ-01).

    THE SIBLING WRAPPER, not a second implementation. Steps 0 and 2-4 of the shared function (the
    dirty-overlap guard, the ff-only-then-no-ff merge sequence, the capture-conflicted-paths-BEFORE-abort
    ordering, the `host_label` merge subject) are the SAME code an execute integration runs; only the
    revalidation gate is skipped, and it is skipped by NOT RUNNING rather than by any fabricated verdict.

    `validation_runner` IS NOT A PARAMETER HERE, and its absence is the contract made structural. There
    is no runner to pass because there is nothing to validate: a review's whole output is the plan under
    review plus its review record. `None` is handed to the shared function, which for `action_kind
    ="review"` never touches it. A caller therefore CANNOT supply a synthetic validation result through
    this path even by mistake, which is what OQ-01's load-bearing line requires.
    """
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        None,
        host_label="aw oc run",
        run_checked=run_checked,
        action_kind=runner_shared.INTEGRATION_ACTION_REVIEW,
    )


def retry_deferred_integrations(
    run_dir: Path,
    state: dict[str, Any],
    *,
    poll: bool = False,
    ask: bool = False,
) -> list[dict[str, Any]]:
    """integpath-03 (`51vw4y`) E-03/E-04/E-05, forkresid (`184tn9`) E-04: re-attempt this host's DEFERRED integrations.

    Delegates to :func:`runner_shared.retry_deferred_integrations` with host bindings.
    """
    return runner_shared.retry_deferred_integrations(
        run_dir,
        state,
        poll=poll,
        ask=ask,
        integrate_lane_branch=integrate_lane_branch,
        integrate_review_lane_branch=integrate_review_lane_branch,
        make_validation_runner=make_integration_validation_runner,
        run_suite_check=run_suite_check,
        process_backlog_close=process_backlog_close,
        save_state=save_state,
    )


def _integrate_stranded_lanes(
    run_dir: Path, state: dict[str, Any]
) -> list[dict[str, Any]]:
    """integpath-04 (`rl67b0`) / baskrx (`9oj6t2`): thin wrapper over runner_shared."""
    return runner_shared._integrate_stranded_lanes(
        run_dir,
        state,
        integrate=integrate_lane_branch,
        suite_check=run_suite_check,
        save_state=save_state,
        process_backlog_close=process_backlog_close,
    )


# `make_integration_validation_runner` is now defined ONCE in `runner_shared` and imported above (rununify 03 `i3d6ml`).


# hostdedup Order 01 (`li44r9`) E-02/E-03: `run_lock` and `locked_run` now have ONE definition each in
# `runner_shared`, and each host keeps a thin wrapper at the original name and signature.
#
# BOTH ARE CONTEXT MANAGERS, so the wrapper shape needs one word of explanation. A wrapper that merely
# RETURNED the shared call would be a plain function returning a context manager, which behaves
# identically at every `with` site but is no longer a `@contextlib.contextmanager` generator; a wrapper
# that re-`yield`ed inside its own `@contextlib.contextmanager` would nest two context managers and
# double the teardown path. `contextlib.contextmanager` already returns a re-usable factory, so
# delegating with a bare `return` is both the thinnest and the most faithful form: the yielded handle,
# the `finally` release ORDERING (handle before platform lock) and exception propagation are the shared
# definition's, unchanged.


def run_lock(run_dir: Path):
    """Hold the run's ``driver.lock`` for this driver process.

    Thin wrapper over the ONE definition in `runner_shared`, which holds the full rationale for the
    `platform_lock` acquisition, the ``dup``ed-descriptor ``pid=`` write and the observable release
    (spec `c4gd2h` R2, IPD `y6mfgo`).
    """
    return runner_shared.run_lock(run_dir)


def locked_run(run_dir: Path):
    """Hold the run lock AND guarantee the shared clean shutdown when the scope ends.

    Thin wrapper over the ONE definition in `runner_shared`, which holds the full rationale for why
    this layer -- and not a per-turn launch handler -- is the only scope that can satisfy all four
    clean-shutdown invariants (spec `c4gd2h` R1-R4, R6, R23).
    """
    return runner_shared.locked_run(run_dir)


# rununify 06 (`sy7uwh`) E-02/E-03: `_read_kind`, `_read_item_dependencies`, `PlanRecord` and
# `parse_plan_file` are IMPORTED from `runner_shared`, not defined here. All four used to live in THIS
# module, with `agy_runipd` importing the two readers FROM here (three oc-to-agy imports removed by the
# move) and carrying its OWN divergent `PlanRecord`/`parse_plan_file`. There is now ONE of each, so the
# two hosts cannot come to disagree about what a plan record IS.
#
# WHY THE RECORD COULD BE UNIFIED AT ALL, since `818uru` deliberately pinned it as un-unifiable: the
# reason it gave (agy had no use for `kind`) has DISSOLVED. agy imports the shared `action_for`, which
# READS `kind` to detect an orchestrator, so the split had come to cost a redundant disk read per plan
# and buy nothing. Measured: oc's field set was a strict SUPERSET of agy's, differing in exactly `kind`,
# and the two `parse_plan_file` bodies differed in exactly the two lines that read and pass it.
#
# `_read_from_backlog` STAYS DEFINED HERE, deliberately and only for now: it is re-exported to agy by
# name and is guarded by `tests/test_runner_delegation_and_host_independence.py`, which asserts object
# identity across the hosts and `runner_shared`. Lifting it is a `cnwy8g` reduction for a later child,
# and the shared module carries its own copy for `parse_plan_file`'s use; this module keeps binding its
# OWN so that the identity assertion still names one object. See the note at the shared definition.
# (The import itself is hoisted to the top-of-file shared-import block, per E402.)


# runnerlayer Order 02 (`1f7xno`), plan `0i4fkt`: re-export discover_plans from runner_shared.
# Formerly wrapped with parse_plan_file; runner_shared_premove_fingerprints.json is a retained
# historical capture that no test reads, rather than a live pin.
# (The import itself is hoisted to the top-of-file shared-import block, per E402.)


# rununify 02 (`818uru`) E-08: one-line wrapper over the shared `validate_manifest`, binding
# `parse_dependency_token` (opencode-owned; the token grammar has ONE definition by design).
def validate_manifest(manifest: dict[str, Any]) -> None:
    runner_shared.validate_manifest(
        manifest, parse_dependency_token=parse_dependency_token
    )


# rununify 06 (`sy7uwh`) E-03: `build_dynamic_manifest` is IMPORTED from `runner_shared` (see the
# import block beside `PlanRecord` above), not defined here. The two hosts' versions differed in
# exactly ONE expression - `'kind': rec.kind` here versus `'kind': _plan_kind(rec.path)` there - so
# unifying the record collapsed this symbol for free, with oc's form surviving because it was already
# the one in production on this host.


def expand_selectors(
    manifest: dict[str, Any],
    selectors: Iterable[str],
    repo: Path | None = None,
    types: Any = None,
) -> list[str]:
    """A THIN WRAPPER over the ONE definition in `runner_shared`, supplying THIS host's labels.

    The two host bodies were 97 `ast.unparse` code lines each at similarity 0.958 and differed in only
    two things: the `HostLabels` handed to `describe_spec_selector_refusal` (now the shared function's
    keyword-only `labels` argument, bound here) and the name of an unused loop variable. So this host's
    behavior is unchanged and the refusal text it renders is still its own.

    This is the residue `1f7xno` left behind: it re-homed 64 symbols and deliberately did not take
    this one, and retired plan `nmlx47` would have taken it as part of a twelve-symbol lift whose other
    half main had already done differently. Lifted on its own, 2026-09-23.

    THE POSITIONAL SIGNATURE IS PRESERVED, including `types` defaulting to `None`, because shipped
    tests call this with three positional arguments.
    """
    return runner_shared.expand_selectors(
        manifest, selectors, repo, types, labels=runner_shared.OC_HOST_LABELS
    )


# orchretire-03 (`pgq326`) E-04: `determine_action` and `action_for` MOVED to `runner_shared` and are
# imported at the top of this module, so BOTH hosts bind the same objects. Do NOT reintroduce a local
# copy here; `tests/test_orchestrator_retirement.py::TheActionDecisionIsSHAREDCode` fails if you do.


# revsweep 76gsmv E-03: the `--action` vocabulary spec 25kzda 2.1 declares. `review` and `plan` are
# implemented; `execute` is registered for grammar parity and refused honestly.
# rununify 04 (`tx6q0h`): relocated to `runner_shared`; re-exported for existing call sites.
ACTION_CHOICES = runner_shared.ACTION_CHOICES
ACTION_IMPLEMENTED = runner_shared.ACTION_IMPLEMENTED


# rununify 04 (`tx6q0h`): one-line wrapper over the shared definition. The safety content (spec
# 25kzda 2.6's three refusals) now has ONE implementation; only the `aw oc review` hint is per-host.
def enforce_requested_action(
    requested: str | None,
    items: list[tuple[str, str, str]],
) -> None:
    runner_shared.enforce_requested_action(
        requested, items, labels=runner_shared.OC_HOST_LABELS
    )


# Default runbook text read from `runner_shared` (kz4j7o / s2ewh8 E-04).
DEFAULT_RUNBOOK_TEXT = runner_shared.DEFAULT_RUNBOOK_TEXT


def resolve_launch_profile(args: argparse.Namespace) -> runner_profiles.ResolvedLaunch:
    """Resolve THIS run's OpenCode launch identity once, before any durable side effect (E-02).

    Delegates the whole precedence decision to the Order-01 resolver
    (:func:`agent_workflows.runner_profiles.resolve`, executed plan `f2mrsw`) rather than forking
    profile parsing here, which this plan's execution contract item 2 requires. Precedence, highest
    first, is that resolver's: `explicit --model/--variant/--agent > named profile > per-runner
    default profile > host default`, applied PER FIELD, so `--variant high` on top of a profile does
    not drop the profile's model (the "direct override replaces whole profile" failure mode).

    `runner="oc"` is passed rather than `generic=True`: this is the OpenCode host command, so the
    runner is already known and must never be re-guessed from `default_runner` (that is Order 04's
    host-neutral dispatch, explicitly out of scope here).

    Every failure raises :class:`DriverError`, and this function is called BEFORE the run directory
    is created, so an unknown/wrong-runner/malformed configuration leaves NO run id, directory,
    events, or partial state. An ABSENT store is NOT a failure: `load()` returns an empty config with
    `present=False`, which resolves to the host default and preserves current behavior exactly
    (DECISION 18-3cm15q-D3).
    """

    requested = getattr(args, "profile", None)
    raw_agent = getattr(args, "agent", None)
    eff_agent = raw_agent if isinstance(raw_agent, str) else None
    try:
        cfg = runner_profiles.load()
        return runner_profiles.resolve(
            cfg,
            runner="oc",
            profile=requested,
            model=getattr(args, "model", None),
            variant=getattr(args, "variant", None),
            agent=eff_agent,
            verify_with=getattr(args, "verify_with", None),
        )
    except runner_profiles.RunnerProfileError as exc:
        # Typed at the boundary, so the operator gets the resolver's exact diagnostic (which names the
        # known profiles, or the offending field) with the driver's exit-2 contract.
        raise DriverError(f"runner profile: {exc}") from exc


def resolve_launch_pair(
    args: argparse.Namespace,
) -> tuple[runner_profiles.ResolvedLaunch, runner_profiles.ResolvedLaunch | None]:
    """Resolve the EXECUTOR launch and the VERIFIER launch from ONE store read (`kgpptv` E-02).

    Returns ``(executor, verifier_or_None)``. ``None`` for the verifier means "reuse the executor's
    launch", which is what every run did before this field existed and is what an absent
    `verify_with` resolves to at every level.

    ONE STORE READ, deliberately. Two independent `runner_profiles.load()` calls would leave a
    window in which the file is edited between them, so a run could freeze an executor from one
    document and a verifier from another while recording ONE `config_digest` for both. Loading once
    makes the two records provably describe the same configuration, which is asserted below.

    ONE HOP (DECISION 06-kgpptv-D1): `executor.verify_with` names a profile, and that profile is
    resolved as a launch in its own right. The verifier profile's own `verify_with` is carried but
    INERT, so there is no chain to walk and a cycle is unreachable rather than merely detected.

    Called as the FIRST statement of `initialize_run`, so a dangling `verify_with` refuses before any
    run directory, event, or `state.json` exists (`3cm15q` F-13's guarantee, extended to this field).
    """

    raw_agent = getattr(args, "agent", None)
    eff_agent = raw_agent if isinstance(raw_agent, str) else None
    try:
        cfg = runner_profiles.load()
        executor = runner_profiles.resolve(
            cfg,
            runner="oc",
            profile=getattr(args, "profile", None),
            model=getattr(args, "model", None),
            variant=getattr(args, "variant", None),
            agent=eff_agent,
            # hostdefault-02 (`ybkmzp`) E-03: the operator's TRI-STATE verification flag, threaded
            # into the EXECUTOR resolution so tier 1 registers as `explicit` and the stored
            # per-model choice reaches the run when the operator said nothing. `None` here means
            # SILENCE and must fall through to the profile store; it must never collapse to `False`,
            # which is why `start`'s `--validate` now defaults `None` like `resume`'s always has.
            validate=getattr(args, "validate", None),
            verify_with=getattr(args, "verify_with", None),
        )
        if executor.verify_with is None:
            return executor, None
        # NO `validate=` HERE, DELIBERATELY. This second resolution answers WHICH profile verifies,
        # never WHETHER one does (`docs/runner-profiles.md`: "IT SAYS WHICH, NOT WHETHER"). Threading
        # the flag in would let a verifier profile's own `validate` field re-decide the gate, which
        # is a second switch for one behavior and exactly what the tri-state chain exists to prevent.
        verifier = runner_profiles.resolve(
            cfg, runner="oc", profile=executor.verify_with
        )
    except runner_profiles.RunnerProfileError as exc:
        raise DriverError(f"runner profile: {exc}") from exc
    # Both launches came from ONE in-memory config, so this cannot fail; it is asserted rather than
    # assumed because a future refactor that re-read the store would silently break the guarantee
    # the two frozen records make by sharing a digest.
    if verifier.config_digest != executor.config_digest:
        raise DriverError(
            "runner profile: the executor and verifier launches were resolved from different "
            "configurations; refusing rather than freezing an inconsistent pair"
        )
    return executor, verifier


def launch_profile_record(
    resolved: runner_profiles.ResolvedLaunch,
) -> dict[str, Any]:
    """The durable `options.launch_profile` provenance object (E-03).

    Records WHICH configuration produced this run's launch and WHERE each field came from, so an
    operator reading `state.json` months later can distinguish an explicit flag from a named profile,
    a per-runner default, and the host default. `config_digest` is what makes a later edit to
    `runner-profiles.json` detectable rather than invisible.

    Contains NO credentials: only the model/variant/agent identifiers, the profile names, and the
    store path. `runner_profiles` stores no secrets by construction (its schema admits only
    `runner`/`model`/`variant`/`agent`/`validate`/`verify_with`/`execution_profile`, the last two
    being NAMES from vocabularies that module owns).
    """

    record: dict[str, Any] = {
        "requested": resolved.requested_profile,
        "applied": resolved.applied_profile,
        "runner": resolved.runner,
        "config_source": resolved.config_source,
        "config_present": resolved.config_present,
        "config_digest": resolved.config_digest,
        "model": resolved.model,
        "variant": resolved.variant,
        "agent": resolved.agent,
        # hostdefault-02 (`ybkmzp`) E-05: the resolved verification DECISION, recorded beside the
        # tier that produced it so `state.json` says both what was decided and who decided it. ONE
        # key, not two: the `provenance` mapping copied below ALREADY carries `validate`'s tier
        # (`explicit` / `profile` / `default-profile` / `defaults` / `shipped-default`), so
        # duplicating the tier here would create a second place for it to drift.
        #
        # A RUN CREATED BEFORE THIS CHANGE HAS NO SUCH KEY, so every reader of this record must read
        # it defensively; the shipped test that renders an older record must keep passing.
        "validate": resolved.validate,
        "provenance": dict(resolved.provenance),
    }
    # hardreach Order 01 (`n5qca5`) E-03: the resolved SANDBOX REQUEST, recorded in the provenance
    # object beside the fields it travels with. CONDITIONAL, matching `kgpptv`'s `verify_*` treatment:
    # a run that requested nothing freezes the record it always froze, byte for byte, so no existing
    # reader of `options.launch_profile` sees a new key it must learn.
    #
    # THIS IS THE AUDIT COPY, NOT THE READ PATH. `_apply_execution_profile` reads
    # `options["execution_profile"]`, which `initialize_run` writes beside this record; the value here
    # exists so an operator reading `state.json` can see WHICH profile asked and via which tier.
    if resolved.execution_profile is not None:
        record["execution_profile"] = resolved.execution_profile
    return record


def initialize_run(args: argparse.Namespace) -> Path:
    """Initialize a run, freezing queue items (including "from_backlog") and options via runner_shared.initialize_run_core.

    Freezes queue items with "from_backlog" and runs report_untracked_dirt_at_run_start.
    Evaluates __file__ in the runner module so driver identity attributes to this host.
    """
    # zdgc6t E-04: refuse contradictory verification flags before anything durable exists.
    runner_shared.refuse_contradictory_verification_flags(args)
    # runprofile-03 (`3cm15q`) E-02: FIRST statement in the function, deliberately. The launch
    # identity is decided before the repository is even validated, so no ordering change can later
    # slip a durable write ahead of a refusal.
    # runprofile-06 (`kgpptv`) E-02: BOTH launches are resolved here in this same position.
    resolved_launch, resolved_verify = resolve_launch_pair(args)

    raw_review_effort = getattr(args, "review_effort", None)
    review_effort_val: str | None = None
    if raw_review_effort is not None:
        try:
            review_effort_val = runner_profiles._validate_field(
                "variant", raw_review_effort
            )
        except runner_profiles.RunnerProfileError as exc:
            raise DriverError(f"--review-effort: {exc}") from exc

    host_options = {
        "opencode": getattr(args, "opencode", "opencode"),
        "model": resolved_launch.model,
        "variant": resolved_launch.variant,
        "agent": resolved_launch.agent,
        **(
            {"review_effort": review_effort_val}
            if review_effort_val is not None
            else {}
        ),
        "launch_profile": launch_profile_record(resolved_launch),
        # runverdict Order 07 (`w33lrl`) E-01/E-02: WHICH model incurred this run's cost and at WHAT
        # PRICES. Before this, `options.model` was `null` on a run where no `--model` was passed and
        # `launch_profile.provenance.model` read `host-default` ("nothing supplied it; pass no
        # argument"), which HONESTLY named the gap rather than filling it: the record said it did not
        # know. This resolves the host's own default and freezes the rate card in effect at launch,
        # with the config's DIGEST so a later `aw oc update-models` cannot silently reprice history.
        #
        # A SEPARATE KEY FROM `launch_profile`, DELIBERATELY. That record's `config_digest` covers
        # `runner-profiles.json`; this one covers the OpenCode config. Two files need two digests,
        # and overloading the existing key would break the shipped invariants that the executor and
        # verifier SHARE one profile digest and that it survives a resume unchanged.
        runner_shared.COST_ATTRIBUTION_KEY: runner_shared.cost_attribution_record(
            host="oc",
            model=resolved_launch.model,
            model_source=(resolved_launch.provenance or {}).get("model", ""),
            agent=resolved_launch.agent,
        ),
        **(
            {
                "verify_model": resolved_verify.model,
                "verify_variant": resolved_verify.variant,
                "verify_agent": resolved_verify.agent,
                "verify_launch_profile": launch_profile_record(resolved_verify),
                # `w33lrl` OQ-01: the VERIFIER launch gets its OWN snapshot. The two-model case is
                # live today (`--verify-with` ships), and one run-level field that silently described
                # only the executor would misattribute the verifier's cost the first time it is used.
                # CONDITIONAL, like its three siblings, so a run with no verifier profile freezes the
                # state it always froze.
                "verify_"
                + runner_shared.COST_ATTRIBUTION_KEY: runner_shared.cost_attribution_record(
                    host="oc",
                    model=resolved_verify.model,
                    model_source=(resolved_verify.provenance or {}).get("model", ""),
                    agent=resolved_verify.agent,
                ),
            }
            if resolved_verify is not None
            else {}
        ),
        # hardreach Order 01 (`n5qca5`) E-03: THE WRITER for the key `_apply_execution_profile` has
        # always read. Before this, `options["execution_profile"]` was set by NOTHING in the package
        # (its single occurrence outside the reader was a COMMENT), so `select_execution_profile`
        # returned "default" on every real invocation and the whole hardened branch below it was
        # unreachable in production even on a host whose EXECUTED probe reports it CAN enforce.
        #
        # THE EXISTING KEY, NOT A PARALLEL ONE. The reader, the closed vocabulary, and the fail-closed
        # resolver all already existed and are tested; this plan adds only a writer, and deliberately
        # changes nothing about what the sandbox does once selected.
        #
        # RESOLVED AT THE EXISTING SEAM, which is what makes it safe. `resolve_launch_pair` ran as the
        # FIRST statement of this function, before the run directory exists, so a malformed config
        # leaves no run id and no partial state; and this dict is FROZEN ONCE into `state.json`, so a
        # later edit to `runner-profiles.json` cannot change an in-flight run's sandbox posture.
        #
        # CONDITIONAL, so a run that requested nothing freezes byte-identically to what it froze
        # before this field existed. A `None` here would be a THIRD state the resolver does not have
        # (it reads absent and "default" identically) and would change every existing run's shape.
        #
        # OPENCODE ONLY BY CONSTRUCTION. `agy_runipd` contains zero references to `execution_profile`,
        # `host_sandbox_profile`, `runner_profiles`, `resolve_launch_profile` or `launch_profile`
        # (measured at execution HEAD), so it has no seam to carry this and an agy run SILENTLY
        # IGNORES a stored request rather than refusing it. That is degradation-by-omission, the very
        # thing `select_execution_profile` refuses by raising, so it is stated here and in
        # `docs/runner-profiles.md` instead of being left for an operator to discover. Making agy
        # refuse is a change to that host and is deliberately not smuggled in here.
        **(
            {"execution_profile": resolved_launch.execution_profile}
            if resolved_launch.execution_profile is not None
            else {}
        ),
        "auto": getattr(args, "auto", True),
        "validate": resolved_launch.validate,
        "no_audit": not resolved_launch.validate,
    }

    return runner_shared.initialize_run_core(
        args,
        host="oc",
        driver_path=Path(__file__),
        host_options=host_options,
        labels=runner_shared.OC_HOST_LABELS,
        turn_ceiling_seconds=lane_containment.driver_bound_for_host(None),
        expand_selectors_fn=expand_selectors,
        enforce_dependency_preflight_fn=enforce_dependency_preflight,
        # depclosure 01 (`dhycim`): the closure asks THIS host's satisfaction predicate
        # whether an edge is already met, so it never adds a target adding cannot help.
        # INJECTED because `runner_shared` must import neither runner (two shipped guards
        # enforce that), and because one shared definition is what keeps the closure's
        # judgement identical to the dispatch-time re-check's.
        edge_satisfied_fn=edge_satisfied,
        set_plan_approved_fn=set_plan_approved,
        announce_run_order_fn=announce_run_order,
        is_plan_review_approved_fn=is_plan_review_approved,
        run_order_rationale_fn=run_order_rationale,
        write_report_fn=write_report,
        git_common_dir_fn=git_common_dir,
        parse_dependency_token_fn=parse_dependency_token,
        default_runbook_text=DEFAULT_RUNBOOK_TEXT,
        default_stall_timeout=DEFAULT_STALL_TIMEOUT,
    )


def render_launch_identity(state: dict[str, Any]) -> str:
    """One human line naming the run's frozen launch identity and WHERE each field came from (E-03).

    Shared by `write_report` and `print_status` so the two can never describe the same run
    differently. Reads only frozen state, never the profile store, so it renders the same string
    before and after `runner-profiles.json` is edited.

    Renders the provenance in parentheses per field, which is what lets an operator distinguish the
    four cases the plan requires them to tell apart: `explicit` (a flag), `profile` (the profile named
    with `as`), `default-profile` (the per-runner default), and `host-default` (nothing was
    configured, so no argument is passed and OpenCode chooses).
    """

    options = state.get("options", {}) or {}
    lp = options.get("launch_profile") or {}
    provenance = lp.get("provenance") or {}

    def field(label: str, value: Any) -> str | None:
        if not value:
            # An absent model/variant/agent is a DELIBERATE "pass no argument"; say so rather than
            # printing an empty value that reads like missing data.
            return f"{label}=(host default)" if label == "model" else None
        src = provenance.get(label)
        return f"{label}={value}" + (f" ({src})" if src else "")

    parts = [
        p
        for p in (
            field("model", options.get("model")),
            field("variant", options.get("variant")),
            field("agent", options.get("agent")),
        )
        if p
    ]
    requested, applied = lp.get("requested"), lp.get("applied")
    if requested:
        parts.append(f"profile={requested} (requested)")
    elif applied:
        parts.append(f"profile={applied} (default)")
    # runprofile-06 (`kgpptv`) E-03: name the VERIFIER's launch when the run froze a separate one,
    # so "which model checked this work" needs no `state.json` archaeology either. Emitted ONLY when
    # a verifier profile was configured, so the line is unchanged for every other run.
    vlp = options.get("verify_launch_profile") or {}
    if vlp:
        verify_bits = [
            f"verify-model={options.get('verify_model') or '(host default)'}"
        ]
        if options.get("verify_variant"):
            verify_bits.append(f"verify-variant={options['verify_variant']}")
        if options.get("verify_agent"):
            verify_bits.append(f"verify-agent={options['verify_agent']}")
        vsrc = (provenance.get("verify_with") or "").strip()
        applied_v = vlp.get("applied")
        if applied_v:
            verify_bits.append(
                f"verify-profile={applied_v}" + (f" ({vsrc})" if vsrc else "")
            )
        parts.extend(verify_bits)
    if not lp:
        # A run created before this field existed, or by a path that froze no snapshot. Say that
        # plainly instead of implying the identity is unknown.
        parts.append("profile=(none recorded)")
    return "; ".join(parts) if parts else "(host defaults)"


# rununify 04 (`tx6q0h`): one-line wrapper over the shared report renderer, binding THIS host's
# labels and its `render_launch_identity` (the `- Launch:` line stays OpenCode-only; on a host with no
# profile subsystem it would render `profile=(none recorded)` forever - plan `tx6q0h` OQ-01).
def write_report(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.write_report(
        run_dir,
        state,
        labels=runner_shared.OC_HOST_LABELS,
        render_launch_identity=render_launch_identity,
    )


# rununify 02 (`818uru`) E-06: one-line wrapper over the shared `save_state`, binding THIS driver's
# `write_report`. `write_report` is class (c) DIVERGED (the two drivers render different reports), so
# importing one into shared code would silently give BOTH drivers that one's format. Keeping the
# original name and signature is what leaves this module's 32 `save_state` call sites untouched.
def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.save_state(run_dir, state, write_report=write_report)


# `_SESSION_ID_KEYS` and `extract_session_id` are now defined ONCE in `runner_shared` and imported
# above (rununify 05 `ct4w0a`). `_event_session_id` stays HERE because it is oc-only, and it is the
# SECOND consumer of that shared tuple: it reads the same key list LIVE during the turn. The tuple
# widened from three keys to four when it was shared, which is INERT for this function because it
# hard-filters on a `ses_` prefix and a `conversation_id` value never carries one.


def _event_session_id(raw_line: str) -> str | None:
    """Return the `ses_...` session id carried by ONE streamed stdout event, if any.

    Used LIVE during the turn (unlike :func:`extract_session_id`, which reads the finished
    log) so the subagent-progress observer learns the parent session id from the very first
    event. Fail-safe: a blank/unparseable line yields None.
    """
    line = raw_line.strip()
    if not line:
        return None
    try:
        event = json.loads(line)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(event, dict):
        return None
    for key in _SESSION_ID_KEYS:
        value = event.get(key)
        if isinstance(value, str) and value.startswith("ses_"):
            return value
    return None


#: Why an item did NOT reach the integration gate, or how it did. novalnomerge-01 (evgi9n) E-05:
#: `verify_disp` alone conflates "no verifier ran" (None, because validation is off) with "the
#: verifier declined" ("unverified"), and both previously landed the item in `substantially-complete`
#: with no way to tell them apart. These name the actual signal.
#:
#: RE-EXPORTS SINCE gatewire-01 (`h5pyqa`): the five signal names are now DEFINED ONCE, in
#: `runner_shared`, and bound here under their original names so every existing reader
#: (`oc_runipd.INTEGRATION_REFUSED_SUITE_FAILED`, the agy re-export, and the tests that read them off
#: this module) is unchanged. THEY HAD TO MOVE, and the reason is mechanical rather than stylistic:
#: `gate_answer_is_warranted` must compare against `INTEGRATION_REFUSED_SUITE_FAILED` to ask about the
#: suite refusal AND NOTHING ELSE, it lives in `runner_shared`, and `runner_shared` cannot import
#: `oc_runipd` (that is the import direction, and reversing it is a cycle). The alternative was to
#: spell the literal `"suite-failed"` a second time in the shared layer, which is precisely the
#: producer/reader drift this package has already paid for twice (render_stream F-4: a renderer read
#: `driver_error` while the producer wrote `integration_deferral`).
INTEGRATION_EARNED_BY_VERIFIER = runner_shared.INTEGRATION_EARNED_BY_VERIFIER
INTEGRATION_EARNED_BY_SUITE = runner_shared.INTEGRATION_EARNED_BY_SUITE
INTEGRATION_REFUSED_VERIFIER_DECLINED = (
    runner_shared.INTEGRATION_REFUSED_VERIFIER_DECLINED
)
INTEGRATION_REFUSED_SUITE_FAILED = runner_shared.INTEGRATION_REFUSED_SUITE_FAILED
INTEGRATION_REFUSED_NO_SIGNAL = runner_shared.INTEGRATION_REFUSED_NO_SIGNAL


# `build_review_prompt` is now defined ONCE in `runner_shared` and imported above (rununify 03 `i3d6ml`).


# ---- recovery routing: verify-and-continue vs fresh execution ------------------------------------
#
# resumedupe (`txc9l1`). A resumed turn used to be told, in prose, that it was continuing an
# interrupted attempt and that its predecessor's lane already held commits, and then decide for itself
# what to do. That was MEASURED INSUFFICIENT: after `build_recovery_lane_notice` shipped those exact
# facts, a resumed turn still re-implemented work a prior attempt had already committed. The
# reviewable proof is item `zhr6mc`, whose two sibling commits share the subject
# `feat(runner): close a backlog item when the run executes its last carrier` on INDEPENDENT parents
# (`42b38acf` on `bcbbfb07`, `8a9b8f32` on `144f3347`), 2118 vs 2260 insertions over the same four
# files; only the second was merged and the first was retired as provably superseded. Item `bmh754`
# repeats the shape. That is one full turn's work performed twice.
#
# So the judgment MOVES TO THE DRIVER, which already holds every fact required and needs no new
# observation machinery: `worktree_lease.inspect_lane` is non-mutating by contract and already reports
# `commits_ahead`, `dirty`, the lane's own base sha and one of five `LANE_STATES`, and the prior
# attempt's lane identity is already recorded durably. Informing an agent is necessary but not
# sufficient; reading the lane is decidable.
#
# WHICH LANE TO READ IS THE WHOLE CORRECTNESS QUESTION, and reading the obvious one ships a feature
# that changes nothing while its tests pass. ALLOCATION NEVER REUSES A LANE HOLDING WORK:
# `allocate_worktree` classifies such a lane `HOLDS-WORK` and ATTEMPT-SCOPES alongside it, leaving it
# byte-identical, so a resumed turn runs in a BRAND-NEW `aw/lane/<id6>_attemptN` at ZERO commits while
# the work sits on the lane it was displaced from. Measured: after one real commit on lane `ntf6sx`, a
# second `allocate_worktree(repo, 'ntf6sx')` returned `ntf6sx:attempt2` with
# `displaced_from=aw/lane/ntf6sx`, and `inspect_lane` reported the NEW lane `EMPTY commits_ahead=0`
# against the OLD one's `HOLDS-WORK commits_ahead=1`. A classifier keyed on the turn's OWN lane would
# therefore answer `fresh-execution` on EVERY resume. Hence this classifies the PRIOR attempt's lane,
# resolved from durable state, and `tests/test_recovone_single_definition.py` asserts the inspected lane id is the
# prior one so that regression fails loudly instead of silently disabling the feature.

# recovone (`cdxcbh`): `classify_recovery_disposition`, `build_verify_and_continue_notice`,
# `RecoveryDisposition`, `DISPOSITION_*`, and `_lane_commit_subjects` are now defined ONCE in
# `runner_shared` and re-exported above. `route_recovery_turn` is a one-line wrapper passing the
# host-bound `save_state`.


def route_recovery_turn(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    recovery: bool,
) -> RecoveryDisposition | None:
    """Decide how a recovery turn is dispatched and RECORD the decision durably (E-03, E-05)."""
    return runner_shared.route_recovery_turn(
        run_dir, state, item, recovery, save_state=save_state
    )


def build_isolation_notice(lane_root: Path | None) -> str:
    """The WORK HERE block for an isolated turn, or "" for a main-checkout turn.

    lanectn `cqx5v7` E-02 (spec `7ckptx` R1.2, R1.4): the TEXT lives in the host-neutral
    `lane_containment.isolation_notice`, which both drivers reach, and the EXCEPTION CLAUSE that used
    to authorize absolute out-of-lane paths is DELETED rather than reworded. See that function's
    docstring for the measured defect this block closes, for why the deletion is safe (the paths are
    lane-relative now, so there is nothing left to except), and for the honest limit.

    hostdedup Order 01 (`li44r9`): now a thin wrapper. This symbol was a THREE-WAY fork -- a real body
    in BOTH runners while `runner_shared.build_isolation_notice` also existed and was reached by
    nobody -- so the fix was to point both hosts at the definition that was already there rather than
    to add a fourth copy.
    """
    return runner_shared.build_isolation_notice(lane_root)


# rununify 04 (`tx6q0h`): one-line wrappers over the shared prompt builders. The INSTRUCTION TEXT is
# now identical on both hosts by the maintainer's ruling (plan `tx6q0h` OQ-03); only the host product
# name and, for the verifier, the host's shell-tool name vary. The two notice builders are injected
# because they still live per host at this point in the Set.
def build_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
    recovery: bool,
    lane_root: Path | None = None,
    routing: RecoveryDisposition | None = None,
) -> str:
    return runner_shared.build_prompt(
        item,
        state,
        run_dir,
        plan_path,
        recovery,
        lane_root,
        routing,
        labels=runner_shared.OC_HOST_LABELS,
        build_isolation_notice=build_isolation_notice,
        build_verify_and_continue_notice=build_verify_and_continue_notice,
    )


def build_verifier_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
    *,
    audit: bool = False,
    diff_basis: str = "",
) -> str:
    """This host's binding of the ONE shared verifier-prompt composer.

    ``audit`` / ``diff_basis`` are FORWARDED, not re-interpreted (reverify-01 `mp289j` E-06): the
    audit rendering is decided once, in `runner_shared.build_verifier_prompt`, so the standalone
    `audit` verb and the in-run turn 2 cannot drift. Both default to the in-run values, so every
    existing call site's output is byte-identical.
    """
    return runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=runner_shared.OC_HOST_LABELS,
        audit=audit,
        diff_basis=diff_basis,
    )


# `write_prompt` is now defined ONCE in `runner_shared` and imported above (rununify 03 `i3d6ml`).


# `attempt_log_path` is now defined ONCE in `runner_shared` and imported above (rununify 03 `i3d6ml`).


# kz4j7o / s2ewh8 E-05: Declined to share. Child-reaping timing is per-host policy rather than
# invariant mechanism; each host is free to differ in agent termination grace. While the tuning
# seam in `runner_shared.terminate_process` would technically survive shared initialization,
# keeping separate literals preserves independent policy ownership without coupling the runners.
_SIGINT_GRACE_SECONDS = 5.0
# kz4j7o / s2ewh8 E-05: Declined to share. Per-host policy tuning seam for SIGTERM grace before SIGKILL;
# see note on `_SIGINT_GRACE_SECONDS` above and `runner_shared.terminate_process`.
_SIGTERM_GRACE_SECONDS = 2.0
# Default stall timeout read from `runner_shared` (kz4j7o / s2ewh8 E-04).
DEFAULT_STALL_TIMEOUT = runner_shared.DEFAULT_STALL_TIMEOUT


def terminate_process(process: subprocess.Popen) -> None:
    """Reap this host's child agent process and its process group without leaving orphans.

    hostdedup Order 01 (`li44r9`) E-03: now a thin wrapper over the ONE definition in
    ``runner_shared``, which in turn delegates to the SINGLE shared reaper in ``runner_shutdown``
    (spec `c4gd2h` R5 forbids a second implementation).

    THE MODULE-LEVEL GRACE CONSTANTS ARE STILL READ HERE, AT CALL TIME, AND PASSED THROUGH, so a
    caller or test that tunes ``_SIGINT_GRACE_SECONDS`` / ``_SIGTERM_GRACE_SECONDS`` on THIS module
    still takes effect. That is the reason the shared function takes them as no-default parameters
    rather than reading constants of its own: a shared read would have left this tuning seam silently
    inert (`tests/test_runner_shutdown.py` was deleted in `19313eed`; no live guard currently asserts
    this passthrough tuning).
    """

    runner_shared.terminate_process(
        process,
        sigint_grace=_SIGINT_GRACE_SECONDS,
        sigterm_grace=_SIGTERM_GRACE_SECONDS,
    )


def _apply_execution_profile(
    state: dict[str, Any],
    item: dict[str, Any],
    argv: list[str],
    agent_dir: str,
    work_dir: str | None,
) -> list[str]:
    """Wrap `argv` in the OS sandbox iff the hardened profile was explicitly requested.

    wtiso-07 (`1o4eif`) E-05/E-06. Returns `argv` UNCHANGED for the default profile, which
    is what keeps this phase strictly additive: no default-path behavior is altered.

    Raises `HardModeUnavailableError` when `hardened` is requested on a host whose EXECUTED
    probe reports it cannot enforce the sandbox (fail closed, never silent degradation), and
    `SandboxProfileError` when hardened mode is requested without an isolated lane, because
    there would be no lane boundary to enforce.

    WHO WRITES THE KEY THIS READS (`hardreach` Order 01, `n5qca5`): a per-profile
    `execution_profile` field in the operator's own `runner-profiles.json`, resolved by
    `resolve_launch_pair` and frozen into `state["options"]` by `initialize_run`. Until that
    plan there was NO writer at all, so both branches below were unreachable in production. There
    is deliberately no CLI flag: the enforcement is Linux/Landlock only, and a documented flag on a
    cross-platform tool reads as a cross-platform guarantee (that plan's OQ-01).
    """
    options = state.get("options", {})
    requested = options.get("execution_profile")
    req_norm = (requested or "default").strip().lower()
    if req_norm in ("", "default"):
        select_execution_profile(requested, HostSandboxCapabilities())
        return argv

    # Hardened or unknown profile requested (bqtgmo E-06). Capabilities are rehydrated
    # from the run-scoped frozen descriptor (self-healing if absent). Fails closed
    # with an all-False descriptor on rehydration error, raising HardModeUnavailableError.
    try:
        from agent_workflows import runner_shared

        capabilities = runner_shared.ensure_frozen_host_capabilities(
            state,
            "opencode",
            detect_host_fn=detect_host_capabilities,
        )
    except Exception:
        capabilities = HostSandboxCapabilities()

    # Raises rather than returning "default" when hardened is unavailable.
    profile = select_execution_profile(requested, capabilities)
    if profile != "hardened":
        return argv

    if not work_dir:
        raise SandboxProfileError(
            "the hardened execution profile requires an isolated lane worktree, but this "
            "turn would run in the main checkout (work_dir is unset). There is no lane "
            "boundary to enforce; refusing rather than pretending to sandbox."
        )

    repo_root = Path(state["repo"]).resolve()
    from agent_workflows import ipd_lifecycle

    if ipd_lifecycle.clean_delta_control_root(repo_root) is not None:
        raise SandboxProfileError(
            "the hardened execution profile is not supported for clean-delta repositories: "
            "the sandbox plan grants no read access to <AW_HOME>/projects/<id>/{config,system,records}, "
            "so the jailed inner aw cannot resolve its project."
        )

    lane_root = Path(work_dir).resolve()
    # The lane's own scratch/submission channel, keyed by run and item so a retry or a
    # co-resident lane never collides. Kept INSIDE the lane so it is writable by
    # construction and disappears with the lane.
    lane_scratch = lane_root / LANE_SCRATCH_SUBDIR / state["run_id"] / item["id6"]
    lane_scratch.mkdir(parents=True, exist_ok=True)

    sibling_lanes = [
        p
        for p in worktrees_root(repo_root).glob("*")
        if p.is_dir() and p.resolve() != lane_root
    ]
    plan = build_sandbox_plan(
        lane_worktree=lane_root,
        lane_scratch=lane_scratch,
        control_root=state.get("control_root") or state_root(repo_root),
        main_worktree=repo_root,
        sibling_lane_roots=sibling_lanes,
        git_common_dir=_git_common_dir(repo_root),
        credential_paths=_hardened_credential_paths(),
    )
    return enter_sandbox(
        argv,
        plan,
        capabilities,
        cwd=agent_dir,
        scratch_dir=lane_scratch,
    )


def _git_common_dir(repo_root: Path) -> str | None:
    """The shared git common directory, which hardened mode keeps READ-ONLY."""
    try:
        raw = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if raw.returncode != 0:
        return None
    common = raw.stdout.strip()
    if not common:
        return None
    return str((repo_root / common).resolve())


def _hardened_credential_paths() -> list[str]:
    """Credential locations a coding worker never needs, made INACCESSIBLE in hardened mode.

    Only paths that exist are returned; a missing path is already unreachable.
    """
    home = Path(os.path.expanduser("~"))
    candidates = [
        home / ".ssh",
        home / ".aws",
        home / ".gnupg",
        home / ".netrc",
        home / ".git-credentials",
        home / ".config" / "gh",
        home / ".docker" / "config.json",
        home / ".kube",
        home / ".npmrc",
        home / ".pypirc",
    ]
    return [str(p) for p in candidates if p.exists()]


def _budget_breach_recorder(
    run_dir: Path,
    item: dict[str, Any],
    request: runner_stop.StopRequest,
    checkpoint_observer: runner_stop.CheckpointObserver,
) -> Callable[[], None]:
    """Build the callback `BudgetBreachWatch` invokes when the wind-down deadline passes.

    hostdedup Order 01 (`li44r9`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for why this RECORDS the breach and deliberately does not escalate
    (runstop foi1b3 E-04, spec R11/A7).
    """
    return runner_shared._budget_breach_recorder(
        run_dir, item, request, checkpoint_observer
    )


def _escalation_recorder(
    run_dir: Path, item: dict[str, Any]
) -> Callable[[int, int, str], None]:
    """Build the callback `EscalationWatch` invokes when it PERFORMS an escalation (71vjbn E-06).

    hostdedup Order 01 (`li44r9`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full rationale (spec R11 records the escalation, R23 forbids claiming work not
    done). THE LABELS ARE PASSED AS DATA: the shared body reports the escalation to the operator with a
    driver command, and that command must name THIS host. Before the lift each host body called its own
    `_detect_driver_command`, which IS the labels binding, so a shared call would have named one host
    for all of them.
    """
    return runner_shared._escalation_recorder(
        run_dir, item, labels=runner_shared.OC_HOST_LABELS
    )


def _record_checkpoint_stop(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    checkpoint_observer: runner_stop.CheckpointObserver,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record a level-3 stop on the item with KNOWN certainty (spec R18), returning the record.

    hostdedup Order 01 (`li44r9`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale. THIS HOST'S `git_status` IS BOUND HERE because the shared `git_status`
    needs each host's own `run_checked`; see the shared definition for the defect that made this
    explicit rather than implicit.
    """

    return runner_shared._record_checkpoint_stop(
        run_dir,
        state,
        item,
        checkpoint_observer,
        work_dir=work_dir,
        git_status_fn=git_status,
    )


# lanectn Order 03 (`lhmrhx`) E-02, spec R4.2: the HOST-SPECIFIC half of policy observation.
#
# The DECISION is host-neutral (`lane_containment.evaluate_policy_observation`); only the I/O is here,
# because the probe command, its flag, and its output shape are opencode's, not a shared rule.
#
# `opencode debug config` prints the host's OWN RESOLVED configuration after every precedence layer
# has been merged, which is precisely what R4.2 asks be observed rather than assumed: it reflects a
# managed or higher-precedence source that overrode the runner's request. Measured on 1.18.27 at
# roughly 1.4s, so this is a bounded per-turn cost, not a per-call one.
_POLICY_PROBE_TIMEOUT_SECONDS = 30.0


def observe_opencode_policy(
    opencode: str,
    child_env: dict[str, str],
    requested: dict[str, str],
    cwd: str | Path | None = None,
) -> lane_containment.PolicyObservation:
    """Ask the host what its EFFECTIVE permission policy is, under the SAME env the child will get.

    NEVER RAISES, and that is a requirement rather than defensiveness (spec R4.2, plan OQ-01): the
    observation is a DIAGNOSTIC, not a precondition. If the probe cannot run we return an
    `unverified` marker naming the reason and the turn continues, because the R4.4 bounds hold
    regardless of what the host decided. Letting a probe failure propagate would abort turns that
    were otherwise fine, which is strictly worse than the unknown it was trying to remove. What is
    NOT acceptable is recording nothing, because then a run silently believes it is protected.

    The probe runs with the CHILD's environment, so it observes the same precedence stack the child
    will, rather than the driver's.
    """

    probe_cwd = str(cwd) if cwd is not None else None
    version: str | None = None
    try:
        version_proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [opencode, "--version"],
            capture_output=True,
            text=True,
            timeout=_POLICY_PROBE_TIMEOUT_SECONDS,
            env=child_env,
            cwd=probe_cwd,
        )
        if version_proc.returncode == 0:
            version = version_proc.stdout.strip().splitlines()[-1].strip() or None
    except Exception:
        version = None

    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [opencode, "debug", "config"],
            capture_output=True,
            text=True,
            timeout=_POLICY_PROBE_TIMEOUT_SECONDS,
            env=child_env,
            cwd=probe_cwd,
        )
    except Exception as exc:
        return lane_containment.evaluate_policy_observation(
            None,
            requested,
            host_version=version,
            failure_reason=f"the policy probe could not run ({type(exc).__name__}: {exc})",
        )
    if proc.returncode != 0:
        return lane_containment.evaluate_policy_observation(
            None,
            requested,
            host_version=version,
            failure_reason=(
                f"`opencode debug config` exited {proc.returncode}: "
                f"{(proc.stderr or proc.stdout or '').strip()[:200]}"
            ),
        )
    return lane_containment.evaluate_policy_observation(
        proc.stdout, requested, host_version=version
    )


def run_opencode(
    state: dict[str, Any],
    run_dir: Path,
    item: dict[str, Any],
    plan_path: Path | None = None,
    prompt_path: Path | None = None,
    attempt_no: int = 1,
    fresh_session: bool = False,
    log_suffix: str = "",
    label_suffix: str = "",
    tracker: StreamTracker | None = None,
    work_dir: str | None = None,
    use_verifier_launch: bool = False,
    # runanalytics Order 04 (`5f2h8i`) E-02/E-03: the invocation's PHASE, stated by the call site
    # and never inferred. Today an executor turn and a verifier turn are distinguishable only by the
    # `log_suffix="verify"` string this function hands to `attempt_log_path`, so phase is recoverable
    # from a FILENAME; deriving telemetry's phase that way would couple a data field to a
    # presentation detail and would break silently the day a log filename changes. Defaulted, so
    # every existing call site and every test that calls this function positionally is unchanged.
    telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
    # defreport 01 (`b7xarm`) E-05: an EXPLICIT session to resume, used only by the defect re-ask.
    # Keyword-only and defaulted, so no existing call site changes and no existing turn's argv moves.
    # See where it is consumed below for why resuming here is safe on an isolated lane.
    resume_session: str | None = None,
    use_continue: bool = False,
) -> tuple[int, str | None, Path, list[str]]:
    if prompt_path is None:
        raise DriverError("run_opencode requires prompt_path")
    options = state.get("options", {})
    opencode = options.get("opencode") or "opencode"
    argv = [opencode, "run"]
    # driverfin-02 (emus4n): when the child runs in an isolated worktree, the agent turn edits/commits
    # only there (`--dir <worktree>` + cwd), leaving the MAIN tree untouched. Defaults to the main repo.
    agent_dir = work_dir or state["repo"]

    # A verifier turn (fresh_session=True) runs in a clean session with no inherited
    # context, so it audits the executed work independently.
    #
    # lanesess (xd9sll): a session must NEVER be carried into a DIFFERENT tree. Sessions were keyed
    # per SET while worktrees are allocated per ITEM, so lanes 2..N of a set were launched with lane
    # 1's session, resulting in silent exit-0 turns (the directory-override-plus-stall explanation is
    # unproven and contradicted by opencode's store schema, F-03/F-07). Measured: qcqhj7 booted in its
    # own lane, then streamed under 8zgybk's session; four consecutive lanes were lost to this cardinality
    # mismatch. Therefore an isolated turn (work_dir set) is ALWAYS a fresh session, exactly like the verifier.
    isolated_turn = bool(work_dir)
    # dirtygates Order 05 (`ajxr5d`) E-04: THE ONE ISOLATED TREE A SESSION MAY LEGITIMATELY PERSIST IN,
    # and it does NOT relax `xd9sll`'s rule - it states that rule precisely for the first time.
    #
    # The recorded cause of `xd9sll` is a CARDINALITY MISMATCH, not isolation as such: sessions were
    # keyed per SET while worktrees were allocated per ITEM, so lanes 2..N inherited lane 1's session and
    # carrying across trees caused silent exit-0 failures (the override explanation is unproven; F-03/F-07).
    # So the invariant is "never carry one session into a DIFFERENT tree", and a per-item execute lane
    # violates it on every turn (unchanged below, still always fresh) while the REVIEW SWEEP LANE cannot
    # violate it at all: it is ONE tree for every review in the run, which is exactly why OQ-02 chose one
    # lane for the sweep.
    #
    # THE SESSION READ HERE IS THE SWEEP'S OWN, not the set's. A review sweep is run-wide (`reviews`
    # selects across every Set), and the CLI promises continuity across the whole sweep, so a per-set key
    # would split it the first time a sweep spanned two Sets. `set_sessions` is deliberately left
    # untouched for the sweep: promoting a lane session into it is what would re-arm the carryover for a
    # LATER execute turn in the same set.
    sweep_lane_turn = runner_shared.turn_runs_in_review_sweep_lane(state, work_dir)
    max_items = options.get("max_items_per_session", 4)
    raw_session = None
    if sweep_lane_turn:
        is_steps_mode = options.get("review_mode") == "steps"
        last_reviewed_set = state.get("review_sweep_set")
        current_set = item.get("setid")
        if (
            is_steps_mode
            and last_reviewed_set is not None
            and current_set != last_reviewed_set
        ):
            recorded_sweep_session = None
        else:
            recorded_sweep_session = state.get(runner_shared.REVIEW_SWEEP_SESSION_KEY)
        if recorded_sweep_session:
            raw_session = recorded_sweep_session
        elif options.get("session"):
            # r0iob3 E-03: The operator's explicit `--session` was bound to the tree the operator ran in,
            # not to this isolated sweep lane. Carrying it into a different tree produces silent exit-0 turns.
            # Refuse loudly, naming both directories, record the refusal, and continue with a fresh session.
            op_session = options.get("session")
            op_tree = str(state.get("repo") or "main repository")
            lane_tree = str(work_dir)
            refusal_reason = (
                f"cannot carry operator session {op_session!r} bound to {op_tree!r} into isolated "
                f"sweep lane {lane_tree!r}: cross-tree session reuse is refused to prevent silent "
                f"execution failure; continuing with a fresh session"
            )
            runner_shared.record_refusal(
                item,
                code="cross-tree-session-refused",
                reason=refusal_reason,
                remedy=f"run without --session or use a session bound to {lane_tree!r}",
            )
            append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": runner_shared.utc_now(),
                    "event": "cross-tree-session-refused",
                    "id6": item.get("id6"),
                    "session_id": op_session,
                    "operator_tree": op_tree,
                    "lane_tree": lane_tree,
                    "reason": refusal_reason,
                },
            )
            pal = runner_shared.Palette(runner_shared.should_color(sys.stderr))
            print(
                pal(
                    f"  ! Refused carrying operator session {op_session!r} into isolated sweep lane: "
                    f"{refusal_reason}",
                    "yellow",
                ),
                file=sys.stderr,
            )
            raw_session = None
        else:
            raw_session = None
    else:
        raw_session = (
            state.get("session_id")
            or state.get("set_sessions", {}).get(item["setid"])
            or options.get("session")
        )
    is_rotation = False
    if raw_session and max_items and max_items > 0:
        session_turns = state.get("session_turn_counts", {}).get(raw_session, 0)
        if session_turns >= max_items:
            is_rotation = True
            raw_session = None

    session = (
        None
        if (fresh_session or (isolated_turn and not sweep_lane_turn) or is_rotation)
        else raw_session
    )
    # defreport 01 (`b7xarm`) E-05: the ONE caller that may resume a session an isolated turn would
    # otherwise refuse, and it is safe for the exact reason the isolated-turn refusal above exists.
    # That refusal prevents carrying ANOTHER lane's session into THIS tree (lanesess `xd9sll`: carrying
    # a session across trees causes silent no-op turns, and four consecutive lanes were lost to the
    # cardinality mismatch; the override mechanism is unproven).
    # The defect re-ask resumes THIS attempt's OWN session, observed from THIS turn in THIS lane, so
    # the binding it carries is the lane we want; a fresh session would instead have to re-derive the
    # agent's findings from the diff, which is both more expensive and less accurate.
    #
    # Passed ONLY by the re-ask call site and defaulted to None, so every other turn's argv is
    # byte-identical and sees no `--session` on a lane (`tests/test_lane_session_isolation.py` was
    # trimmed in `19313eed`; coverage now asserted in `tests/test_cross_tree_session_refusal.py`).
    if resume_session:
        session = resume_session
    if session:
        argv.extend(["--session", session])
    elif use_continue and not isolated_turn:
        argv.append("--continue")

    argv.extend(["--dir", agent_dir, "--format", "json"])
    # runprofile-06 (`kgpptv`) E-03: WHICH frozen launch this turn uses. ONE argv builder serves
    # every turn (a second builder for the verifier is how the two hosts' flag surfaces diverged),
    # so the ROLE is passed in explicitly by the caller and never inferred here.
    #
    # SELECTED BY THE CALL SITE, NOT BY `fresh_session`, and that distinction is the whole trap
    # (F-10). `fresh_session` is true for the verifier AND for every ISOLATED turn, and
    # `isolate_worktree` defaults True (via repository policy or default), so keying the verifier launch off `fresh_session` - or off
    # session-absence - would hand the VERIFIER's model to nearly every EXECUTE turn, which is the
    # DEFAULT configuration. Only the verifier call site passes `use_verifier_launch=True`.
    #
    # A REVIEW turn needs no branch at all: it IS the execute call site with
    # `item["action"] == "review"` (read below only to pick a `--title` label), so it keeps the
    # executor's launch automatically (F-11).
    #
    # `verify_launch` is falsy for every run created without a verifier profile (the keys are absent
    # from frozen state entirely), so the argv below is byte-identical to what it was before this
    # field existed.
    verify_launch = use_verifier_launch and bool(options.get("verify_launch_profile"))
    is_review = item.get("action") == "review"
    model_key, variant_key, agent_key = (
        ("verify_model", "verify_variant", "verify_agent")
        if verify_launch
        else ("model", "variant", "agent")
    )
    if options.get(model_key):
        argv.extend(["--model", options[model_key]])
    effective_variant = (
        options.get("review_effort")
        if (is_review and not verify_launch and options.get("review_effort"))
        else options.get(variant_key)
    )
    if effective_variant:
        argv.extend(["--variant", effective_variant])
    if options.get(agent_key):
        argv.extend(["--agent", options[agent_key]])
    if options.get("auto", True):
        argv.append("--auto")

    is_adhoc_prompt = plan_path is None or item.get("action") == "prompt"
    action_label = label_suffix or (
        "prompt" if is_adhoc_prompt else ("review" if is_review else "exec")
    )
    argv.extend(
        [
            "--title",
            f"aw-{action_label}-{state['run_id']}-{item['setid']}-{item['id6']}",
        ]
    )

    # lanectn Order 02 (`nna8yz`) E-04, spec R5.3: EVERY `--file` attachment for an isolated turn must
    # resolve inside the lane. Both values below are therefore localized against the manifest E-01
    # materialized, via the shared `localize_attachment` (the agy twin has no `--file` surface at all -
    # it passes its prompt inline - so there is nothing to mirror there; see that driver's launch path).
    #
    # dirtygates Order 05 (`ajxr5d`) E-01/E-02: THE LOCALIZATION IS NOW REACHED BY A REVIEW TOO, and it
    # needed no change to be so. `lane_root_for_attachments` is derived from `work_dir`, which is now set
    # for an isolated review, so a review's plan attachment resolves inside the sweep lane exactly as an
    # execute turn's does. This site was the SEVENTH `not is_review` guard, which the plan's original
    # six-site census omitted (finding F-8): the `not is_review` test remaining below governs only the
    # RUNBOOK attachment, and it is correct there for a reason of substance rather than of tree - a
    # review turn is not given the driver runbook at all, because its whole instruction is the
    # `/plan-review` slash command (see `build_review_prompt`, which is deliberately prose-free).
    #
    # CORRECTION TO THIS PLAN'S FINDING F-3, recorded because the plan asserted the opposite and an
    # executor trusting it would have fixed only half the defect. F-3 says "the plan path is ALREADY
    # lane-local (the driver passes the lane-resolved plan)" and that only the runbook needed changing.
    # MEASURED AT 44d4950d: FALSE for the argv. `execute_item` computes `lane_plan_path` and passes it
    # to `build_prompt`, so the PROMPT TEXT names the lane copy - which is what F-3 actually observed -
    # but the `run_opencode(...)` call a few lines later still passes the outer `plan_path`, which is
    # `resolve_plan_path(repo, ...)` against MAIN. So BOTH attachments named the main checkout and both
    # are localized here. The decisions register carries this as a DECISION with the evidence.
    #
    # lanevocab Order 01 (`xzroy8`) E-05: SCOPE LOCALIZATION TO THIS TURN'S REVISION.
    # On a shared sweep lane, revisions are materialized per turn (at `revision=item["position"]`),
    # but dispatch order is dependency-depth first, so position order is not dispatch order.
    # Passing no revision caused `localize_attachment` to read the latest revision on disk, attaching
    # another review's plan whenever a higher-positioned turn dispatched first (measured mismatch:
    # four review turns in recorded runs attached another plan's `rev-<N>` copy). Passing
    # `revision=turn_revision` addresses this turn's own materialized revision; `None` preserves
    # the latest-revision fallback for callers with no materialized revision.
    lane_root_for_attachments = Path(work_dir) if work_dir else None
    turn_revision = ((item.get("attempts") or [{}])[-1]).get("lane_input_revision")

    if (
        not is_review
        and not is_adhoc_prompt
        and not log_suffix
        and state.get("runbook")
        and Path(state["runbook"]).exists()
    ):
        argv.extend(
            [
                "--file",
                lane_containment.localize_attachment(
                    lane_root=lane_root_for_attachments,
                    fallback=state["runbook"],
                    input_class=lane_containment.INPUT_CLASS_RUNBOOK,
                    revision=turn_revision,
                ),
            ]
        )

    if not is_adhoc_prompt and plan_path is not None:
        argv.extend(
            [
                "--file",
                lane_containment.localize_attachment(
                    lane_root=lane_root_for_attachments,
                    fallback=plan_path,
                    input_class=lane_containment.INPUT_CLASS_PLAN,
                    revision=turn_revision,
                ),
            ]
        )

    argv.extend(
        [
            "--",
            prompt_path.read_text(encoding="utf-8"),
        ]
    )

    # wtiso-07 (1o4eif) E-05/E-06: OPTIONAL hardened OS-sandbox profile.
    #
    # This is the ONLY hardened-mode seam in the launch path and it is inert unless
    # `options["execution_profile"]` is explicitly "hardened": `select_execution_profile`
    # returns "default" for unset/"default", so `argv` below is untouched and the default
    # launch is byte-for-byte what it was before this phase.
    #
    # hardreach Order 01 (`n5qca5`): that key now HAS a writer, an `execution_profile` field in the
    # operator's own `runner-profiles.json` resolved and frozen at run creation. Until then nothing
    # in the package assigned it, so this seam could never fire in production. Reading it from the
    # FROZEN options (not from a store read here) is what makes a resume honor the posture the run
    # was created with.
    #
    # When "hardened" IS requested, `select_execution_profile` FAILS CLOSED - it raises
    # `HardModeUnavailableError` on a host whose EXECUTED probe cannot enforce the sandbox,
    # rather than silently running the worker unsandboxed (x03wgn Section 8 Phase 6.3).
    # The worker gets a writable lane worktree + lane scratch and a READ-ONLY git common
    # dir; the control root, main worktree, and every sibling lane are inaccessible. The
    # DRIVER performs all git mutation after the worker exits, so a read-only common dir
    # costs the worker nothing it is allowed to do (x03wgn Section 4).
    argv = _apply_execution_profile(state, item, argv, agent_dir, work_dir)

    output_mode = options.get("output_mode", "clean")
    # streamfmt (mm6wuz) E-05: read from the FROZEN run options (not from `args`), which is the same
    # path `output_mode` takes, so a resume honors the tier the run was created or resumed with.
    verbosity = int(options.get("verbosity") or 0)
    pal = Palette(should_color(sys.stdout), use_unicode=should_unicode(sys.stdout))
    log_path = attempt_log_path(run_dir, item, attempt_no, suffix=log_suffix)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    popen_kwargs: dict[str, Any] = {
        "cwd": agent_dir,
        "text": True,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "bufsize": 1,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True

    # lanefinal (i452hf) / wtiso-03 (rchpms) E-06: mark an ISOLATED lane turn as the managed WORKER
    # role, so an in-lane `aw ipd begin`/`aw ipd finalize` hits the deterministic
    # AW-LIFECYCLE-ROLE-001 refusal instead of forking a SECOND receipt and a second lifecycle
    # transaction the driver cannot see. That fork is the measured cause of i452hf: the agent
    # correctly followed the repo contract, finalized in its lane, and the driver's own
    # self-finalize then refused against state it could not observe, stranding the work.
    #
    # Keyed on `work_dir` (the lane worktree), which is exactly "this turn runs in a managed lane".
    # A non-isolated turn is NOT marked, and the DRIVER's own process is never marked, so
    # `driver_begin`/`driver_finalize` keep full authority. Any inherited value is REMOVED when the
    # turn is not isolated, so a coordinator turn can never accidentally inherit a stale `worker`
    # marking from an outer process and refuse its own lifecycle verbs.
    #
    # The child previously INHERITED the environment implicitly (no `env` key at all). This builds it
    # explicitly via the SHARED `pinned_child_env` helper rather than a second construction, so the
    # runner's import pin is preserved and PATH/auth/toolchain vars still survive.
    #
    # HONEST LIMIT: this is an environment SELECTOR, not a hardened boundary. A same-user worker with
    # shell access can unset it. It stops an agent that is FOLLOWING the contract (the actual i452hf
    # case), not a determined one; hard enforcement is an OS sandbox / separate principal.
    from agent_workflows import git_commit_helper as _gch
    from agent_workflows import ipd_lifecycle

    child_env = pinned_child_env()
    # vl3pvt: OpenCode v2 dropped `run --dir` and resolves its workspace from `$PWD` before
    # `getcwd()`. `pinned_child_env()` copies the driver's environment (whose `$PWD` points at the
    # main checkout), so a lane turn spawned with `cwd=agent_dir` would bind its session and shell
    # to the main checkout instead of the isolated worktree. Stripping `PWD` and `OLDPWD` forces
    # OpenCode and its child shells to resolve the working directory from the OS cwd (`agent_dir`).
    child_env.pop("PWD", None)
    child_env.pop("OLDPWD", None)
    self_finalize = options.get("self_finalize", True)
    if work_dir and self_finalize:
        child_env[ipd_lifecycle.EXECUTION_ROLE_ENV] = ipd_lifecycle.ROLE_WORKER
    else:
        child_env.pop(ipd_lifecycle.EXECUTION_ROLE_ENV, None)

    # trailread (a6xbso) E-04: export live run and item ids to the agent turn so `aw commit`
    # can stamp AW-Run and AW-Item trailers. Set for both isolated and non-isolated turns
    # (unlike the role marker, a trailer is truthful in both). Always overwrite or pop, never
    # inherit: `pinned_child_env` copies `os.environ`, so a driver launched from inside
    # another run's turn would otherwise stamp the outer run's id. Unvalidated at the write
    # side: reporting what the live run actually calls itself belongs here, while validation
    # lives at the read side in `work_cmd`.
    if state.get("run_id"):
        child_env[_gch.RUN_ID_ENV] = str(state["run_id"])
    else:
        child_env.pop(_gch.RUN_ID_ENV, None)
    if item.get("id6"):
        child_env[_gch.ITEM_ID6_ENV] = str(item["id6"])
    else:
        child_env.pop(_gch.ITEM_ID6_ENV, None)

    # agentident (yr3d4o) E-04: export GIT_COMMITTER_NAME, GIT_COMMITTER_EMAIL, AW_AGENT_MODEL,
    # and AW_RUNNER into the agent turn's child env so both `aw commit` and any direct `git commit`
    # inside the turn carry the agent committer identity and runner label.
    _gch.export_agent_child_env(
        child_env,
        Path(agent_dir),
        runner=_gch.RUNNER_OC_RUN,
        model=options.get(model_key) or options.get("model"),
    )

    # userconfig (9y27t2) E-04: contain agent writes to user config via per-turn sandbox.
    from agent_workflows import config as _config

    user_config_handle = runner_shared.prepare_agent_user_config(
        run_dir, item, attempt_no, suffix=log_suffix
    )
    if user_config_handle is not None:
        child_env[_config.CONFIG_DIR_ENV] = str(user_config_handle.path)
    else:
        child_env.pop(_config.CONFIG_DIR_ENV, None)

    aw_home_handle = runner_shared.prepare_agent_aw_home(
        run_dir,
        item,
        attempt_no,
        suffix=log_suffix,
        repo=Path(state["repo"]),
        agent_dir=Path(agent_dir),
    )
    if aw_home_handle is not None:
        child_env[runner_shared.AW_HOME_ENV] = str(aw_home_handle.path)

    # lanectn Order 03 (`lhmrhx`) E-01/E-02/E-03, spec R4.1/R4.2/R4.3/R4.6: ask THIS host for the
    # strongest permission posture it actually supports, then OBSERVE what took effect.
    #
    # Extends the ONE child-env construction above rather than forking a second one, which the plan
    # requires for the same reason the role selector does: two constructions drift.
    #
    # OPENCODE HAS A REAL DENIAL (unlike antigravity, R4.1a): `permission.external_directory=deny`
    # and `permission.question=deny` are supplied through the host's own runtime-config env var, so
    # the HOST refuses. Never by editing repository configuration (R4.1 forbids it): inline content
    # is owned by this process and vanishes with it, where a file would be a durable artifact
    # somebody could later mistake for project config.
    #
    # ORDERING IS SPEC-NORMATIVE, NOT STYLISTIC (R4.6). This denial MUST NOT precede the lane-relative
    # prompt work (child `cqx5v7`), because the host currently PERMITS out-of-lane writes (measured:
    # run `run-20260901T042331Z-118022` recorded zero permission events and both workers wrote all
    # five out-of-lane paths). Denying paths the prompt still NAMED would have converted a working
    # runner into a hard failure. `cqx5v7` is in `executed/`, so the prompt no longer names them.
    # ISOLATED VS NON-ISOLATED SPLIT (spec R4.1, R4.1d). An unattended isolated turn requests both
    # `external_directory` and `question` denied (R4.1). An unattended non-isolated turn requests
    # only `question` denied (R4.1d, plan `thzrpo`, carrier `8ctu3u`), because it legitimately works
    # in the main checkout where an external-directory denial would refuse its ordinary work.
    # Neither turn class can answer an interactive question, so `question` is denied on both.
    #
    # R4.3: an operator value is MERGED or LOUDLY OVERRIDDEN, never silently dropped. The risk is real
    # rather than hypothetical: `pinned_child_env` copies the process environment, so a blind
    # assignment here would discard whatever an operator had exported, with no warning.
    if work_dir:
        requested_policy = lane_containment.LANE_PERMISSION_POLICY
        posture_factory = lane_containment.opencode_posture_record
    else:
        requested_policy = lane_containment.NON_ISOLATED_PERMISSION_POLICY
        posture_factory = lane_containment.opencode_non_isolated_posture_record

    policy_request = lane_containment.build_permission_policy_env(
        child_env.get(lane_containment.OPENCODE_RUNTIME_CONFIG_ENV),
        policy=requested_policy,
    )
    child_env[lane_containment.OPENCODE_RUNTIME_CONFIG_ENV] = policy_request.env_value
    posture = posture_factory(policy_request)
    # R4.2: OBSERVE, do not assume the request won. Host configuration precedence can place a
    # managed source ABOVE the runner's, so a run that only SET the policy can believe it is
    # protected when it is not. OQ-01 resolved that an unobservable policy is recorded
    # `unverified` and the turn CONTINUES: the probe is a DIAGNOSTIC, and the R4.4 bounds below
    # hold regardless of what the host decided, so letting a probe failure propagate would abort
    # turns that were otherwise fine.
    observation = observe_opencode_policy(
        opencode, child_env, policy_request.policy, cwd=agent_dir
    )
    # The RECORDING is host-neutral (`lane_containment.record_host_posture`), so the record shape
    # is identical on both hosts and only the posture VALUE differs. See the agy twin for the
    # sanctioned asymmetry: that host passes no observation because it has no policy to observe.
    lane_containment.record_host_posture(
        run_dir, item, attempt_no, posture, observation
    )

    popen_kwargs["env"] = child_env

    # OpenCode v2 dropped `run --dir` and `run --variant` (see `opencode_cli`). The argv above is
    # built in the v1 shape and adapted HERE, using the version the policy probe just read under the
    # child's own environment, so detecting the generation costs no extra spawn. Applied to the
    # `opencode run` segment only, so a hardened-profile sandbox prefix is left intact.
    argv = opencode_cli.adapt_embedded_run_argv(
        argv,
        opencode,
        opencode_cli.parse_major(getattr(observation, "host_version", None) or ""),
    )

    stall_timeout = options.get("stall_timeout", DEFAULT_STALL_TIMEOUT)

    queue = state.get("queue", [])
    total_items = dispatchable_work_total(queue) or 1
    # Settled entries, not run-order position: an item resumed after later items finished must not
    # read `0/N` beside a non-zero ok tally.
    current_idx = completed_work_count(item, state)

    is_tty = bool(getattr(sys.stdout, "isatty", None) and sys.stdout.isatty())

    run_start_mono = state.get("_invocation_start_mono")
    if run_start_mono is None:
        run_start_mono = time.monotonic()

    # streamfmt (mm6wuz) E-02: reset PER-TURN tracker state at the turn boundary. One
    # `StreamTracker` serves the whole invocation (`run_queue` constructs it once and passes it to
    # every item), so without this the first `todowrite` of queue item 2 would be diffed against
    # item 1's FINAL list and render a transition that never happened. Only the per-turn todo state
    # is cleared: token/cost totals and `modified_files` are run-scoped by design.
    if tracker is not None:
        tracker.begin_turn()

    # runanalytics Order 04 (`5f2h8i`) E-01/E-02/E-03: per-invocation telemetry, opened around THE
    # AGENT LAUNCH and nothing else.
    #
    # WHY EXACTLY HERE, AND NOWHERE ELSE IN THIS MODULE. This function holds the module's ONE
    # agent-launch `subprocess.Popen` (immediately below, already wrapped in
    # `runner_shutdown.track_child`), and it has exactly TWO callers: the executor in
    # `execute_item` and the verifier later in that same function. The module's other
    # `subprocess.run` calls are version probes, `git` helpers, and the lifecycle verbs; wrapping
    # those would emit telemetry for work nobody wants measured and would inflate the event volume
    # Order 03's overhead budget is sized against. So: wrap the agent turn.
    #
    # THE SEAM IS SHARED, NOT LOCAL. `runner_shared.turn_telemetry` is the ONE definition and the
    # agy driver reaches the SAME object; a copy here (or an import of a helper defined in this
    # module BY the agy driver) is precisely the re-fork `tests/test_runner_refork_guard.py` (deleted
    # in `19313eed`; no live guard currently covers this) existed to catch. It never raises, so no
    # failure mode it has can change this turn's outcome, and the `with` adds no branch to any code path
    # below.
    telemetry_identity = runner_shared.telemetry_identity(
        run_id=str(state.get("run_id") or ""),
        item=item,
        attempt_no=attempt_no,
        phase=telemetry_phase,
        host="opencode",
    )
    try:
        with (
            runner_shared.turn_telemetry(
                run_dir,
                telemetry_identity,
                repo=state.get("repo"),
                # The launch identity this turn actually used, read from the SAME keys the argv above
                # was built from, so telemetry records the verifier's model on a verifier turn rather
                # than the executor's.
                extra_context={"model": options.get(model_key)},
            ),
            log_path.open("w", encoding="utf-8") as log,
        ):
            # Track the child so a clean shutdown at ANY layer can reap it even when this frame is
            # gone (spec `c4gd2h` R1: no descendant left alive or reparented to init).
            process = runner_shutdown.track_child(
                subprocess.Popen(argv, **popen_kwargs)
            )
            assert process.stdout is not None
            watchdog = StallWatchdog(process, timeout=stall_timeout)

            # SUBAGENT PROGRESS (stallfp kaga7s): stdout carries ONLY parent-session events, so a
            # turn working inside a Task/subagent looks idle and used to be killed at the timeout.
            # This observer supplies the missing signal from opencode's own log. It is BEST-EFFORT
            # by contract: if the log is missing/unreadable/changed, it yields nothing and the
            # watchdog behaves exactly as it did before (stdout-only). It must never raise into
            # the turn, and it counts ONLY agent-loop lines, so a permission-deadlocked child
            # (which keeps emitting housekeeping lines) is still correctly killed.
            observer = stall_progress.SubagentProgressObserver()
            suite_observer = stall_progress.SuiteHeartbeatObserver(
                state.get("run_id"), item.get("id6")
            )
            watchdog.progress_checker = runner_shared.any_progress(
                observer.poll, suite_observer.poll
            )

            def _subagent_progress() -> None:
                watchdog.touch()
                active_sl = get_active_statusline()
                if active_sl is not None:
                    active_sl.touch("subagent")

            # Poll often enough that progress is always seen before the watchdog could fire.
            # Mirrors StallWatchdog.check_interval's own timeout/4 clamp, so a short timeout (as
            # used by tests) is still sampled several times per timeout window.
            poll_interval = (
                min(1.0, max(0.05, stall_timeout / 4.0)) if stall_timeout else 1.0
            )
            poller = stall_progress.ProgressPoller(
                observer, touch_callbacks=(_subagent_progress,), interval=poll_interval
            )
            # runstop foi1b3 (level 3): the OBSERVED safe-checkpoint tracker. Fed every stream line
            # regardless of `output_mode` - see the comment at the parse site below for why that matters.
            checkpoint_observer = runner_stop.CheckpointObserver(
                detector=runner_stop.is_oc_safe_checkpoint
            )
            breach_watch: runner_stop.BudgetBreachWatch | None = None
            # runstop m0z0ti (level 4, E-01): the IMMEDIATE interrupt is observed OUT OF BAND, for the
            # same measured reason Phase 3's budget watch is: `for line in process.stdout` BLOCKS, so a
            # poll inside the loop only runs when the next line arrives and a silent child would make
            # "immediately" mean "whenever the child next speaks". The watch only RECORDS the request;
            # the cut itself is raised on the main thread below and reaped by the ONE shared
            # `clean_shutdown` (spec R5) - never by a bare kill and never by a second reaper.
            forced: dict[str, Any] = {}

            def _note_force(level: int, requester: str) -> None:
                """Record the level-4 request and INTERRUPT the turn through the SHARED reaper.

                The reap happens HERE, not only in the teardown below, because the main thread may be
                blocked in `for line in process.stdout` with nothing more coming - which is exactly the
                silent-child case Phase 3's budget breach escalates FROM (spec A7). Reaping closes the
                child's stdout, the blocked iteration ends, and the main thread raises `StopNowForce`.
                `StallWatchdog._run` is the in-repo precedent for a supervisor thread reaping the child.

                It goes through `runner_shutdown.clean_shutdown`, which is the ONE shared routine and the
                ONE process-group escalation (spec R5): NOT a bare kill, NOT a second reaper, and not a
                local `terminate_process` call.
                """

                if forced:
                    return
                forced["level"] = level
                forced["requester"] = requester
                report = runner_shutdown.clean_shutdown(process, run_dir=run_dir)
                if not report.all_satisfied:
                    print(report.render(), file=sys.stderr)

            force_watch = runner_stop.ForceStopWatch(
                run_dir,
                on_force=_note_force,
                is_alive=lambda: process.poll() is None,
            )
            # runstop 71vjbn (E-06, spec R11/A7): ENFORCE the wind-down budget Phase 3 only RECORDED.
            #
            # It is armed for the WHOLE turn, not only after a stop is observed, and out-of-band for the
            # same measured reason every other watch here is: `for line in process.stdout` BLOCKS, so a
            # deadline on a silent child can only be noticed from another thread. Arming it
            # unconditionally also covers the level-1/2 case, whose wind-down deadline can expire while
            # this turn is still running and which the in-loop level-3 branch below never reaches.
            #
            # It only RAISES THE DURABLE LEVEL. The escalated level is then honored by the machinery that
            # already exists (the poll, `force_watch`, and the ONE shared `clean_shutdown`), so no second
            # reaper and no second teardown path is introduced (spec R5).
            escalation_watch = runner_stop.EscalationWatch(
                run_dir,
                on_escalate=_escalation_recorder(run_dir, item),
                is_alive=lambda: process.poll() is None,
            )

            def _raise_if_forced() -> None:
                """Cut the turn NOW if a level-4 request has been observed (spec R7 level 4)."""

                if not forced:
                    return
                raise runner_stop.StopNowForce(
                    level=forced.get("level", runner_stop.LEVEL_NOW_FORCE),
                    requester=forced.get("requester", ""),
                    events_seen=checkpoint_observer.events_seen,
                    # What had ALREADY been observed completing before the request. Passed so the record
                    # can carry it under its `prior_observed_*` keys; it is NEVER promoted to "the last
                    # completed operation", because the cut point itself was not observed.
                    prior_completed_index=checkpoint_observer.last_checkpoint_index,
                    prior_completed_label=checkpoint_observer.last_checkpoint_label,
                )

            # lanectn Order 03 (`lhmrhx`) E-04, spec R4.4/R4.4a/R4.4c/R4.4d: the driver-side
            # bound that does not trust the host. See `lane_containment.MAX_TURN_TIMEOUT` for its
            # measured-from instant and reset semantics, which are the facts an identifier cannot carry,
            # and for the one-turn (not one-run) scope.
            #
            # ARMED FOR EVERY UNATTENDED TURN, ISOLATED OR NOT (R4.4a): constructed here, outside any
            # `work_dir` branch, on purpose. R1.3 protects the non-isolated turn's PROMPT TEXT, which
            # stays byte-identical; this is driver-side SUPERVISION and changes no instruction an agent
            # reads. OpenCode has NO host-enforced per-turn ceiling (contrast antigravity's 240m
            # `--print-timeout`, R4.4d), so `None` is passed and the driver bound is genuinely new here.
            turn_bounds = lane_containment.TurnBoundWatch(
                reap=lane_containment.bound_expiry_reaper(process, run_dir, item),
                is_alive=lambda: process.poll() is None,
                max_turn_timeout=lane_containment.driver_bound_for_host(
                    lane_containment.parse_host_ceiling_seconds(options.get("timeout"))
                ),
            )

            # lanectn Order 04 (`y5od1h`) E-01/E-06, spec R3.1/R3.2/R3.5: the missing-input
            # REPORT-AND-REFUSE cycle. The observer is HOST-NEUTRAL (spec R2.6) and this is its whole
            # adapter here; the agy twin constructs the identical object (CID-3). Scoped to the turn, so
            # a refusal is attributed to the attempt that produced it.
            #
            # THE CHECKOUT IT CLASSIFIES AGAINST is the repo, NOT `agent_dir`. Classification is
            # COORDINATOR-SIDE (R3.3) and a report names a REPO-RELATIVE path, so resolving it against
            # the lane would make an in-lane request look absent whenever the lane legitimately lacks an
            # ignored file - the exact case a report is for.
            missing_input = lane_containment.MissingInputObserver(state["repo"])

            try:
                # The poller shares the turn's scope, so its thread cannot outlive the turn or
                # leak across attempts. `force_watch` (runstop m0z0ti) joins the same scope so a
                # level-4 force stop is armed for exactly the turn's lifetime, no longer, and
                # `escalation_watch` (runstop 71vjbn) joins it for the same reason. `turn_bounds`
                # (lanectn lhmrhx) joins it too: `__enter__` is what starts `MAX_TURN_TIMEOUT`'s clock,
                # so entering here means it measures from child start.
                with (
                    open_or_reuse_statusline(
                        pal=pal,
                        stream=sys.stdout,
                        tracker=tracker,
                        interval=1.0 if is_tty and output_mode == "clean" else 0.0,
                        current_idx=current_idx,
                        total_items=total_items or 1,
                        setid=item.get("setid", ""),
                        id6=item.get("id6", ""),
                        run_start_mono=run_start_mono,
                        watchdog=watchdog,
                        action=statusline_action_for_item(item),
                        artifact_kind=statusline_artifact_kind_for_item(item),
                        activity=activity_for_item(
                            item,
                            telemetry_phase=telemetry_phase,
                            is_verifier=use_verifier_launch,
                        ),
                        runner="opencode",
                        model=options.get(model_key),
                        variant=options.get(variant_key),
                        run_dir=run_dir,
                        state=state,
                    ) as statusline,
                    watchdog,
                    poller,
                    force_watch,
                    escalation_watch,
                    turn_bounds,
                ):
                    for line in process.stdout:
                        log.write(line)
                        log.flush()
                        statusline.touch("stdout")
                        watchdog.touch()
                        # Learn our PARENT session id from the stream; it is the key the observer
                        # needs to attribute a subagent's log lines to THIS turn.
                        if observer.parent_session_id is None:
                            observer.set_parent_session(_event_session_id(line))
                        # runstop gq6m2u: the IN-TURN cooperative checkpoint (spec `c4gd2h` R7). This
                        # is the per-line point the existing StallWatchdog already proves the driver
                        # may act on from stream observation alone. The poll is SIDE-EFFECT FREE and
                        # only REPORTS the requested level here; acting on a level is owned by the
                        # later phases (levels 1-2 branch between items, level 3 at this point).
                        level = runner_stop.poll_stop(run_dir)
                        # lanectn y5od1h E-01/E-05 (spec R3.1/R3.2/R3.5): classify a missing-input report
                        # and RECORD the refusal. Per-line and INDEPENDENT of `output_mode`, for the same
                        # reason the poll just above is: a report must not be missed because of an
                        # unrelated display flag. The worker is NOT blocked - it emitted the token and
                        # continued (R3.1) - and nothing here prompts (R3.2).
                        #
                        # PLACED AFTER THE POLL, not beside the stall-watchdog heartbeat above, on
                        # purpose: `test_runner_stop.py::PollWiringTests` bounds the CHARACTER DISTANCE
                        # from that heartbeat to this poll (to prove the poll sits at the per-line
                        # checkpoint), and inserting this block between them pushed the gap past its
                        # window. The ordering is behaviorally equivalent - both run for EVERY line,
                        # before any `output_mode` branch - so honoring the sibling bound costs nothing.
                        # Do not name that heartbeat symbol in this comment: the sibling test locates it
                        # with `rindex`, so a mention here would become the anchor it measures from.
                        missing_input.note_line(line, run_dir, item, attempt_no)
                        # runstop m0z0ti (level 4, spec R7/A2): checked FIRST and BEFORE the line is
                        # classified, because level 4 must NOT wait for a checkpoint. The out-of-band
                        # `force_watch` above is what makes it prompt on a silent child; this is the
                        # main-thread half, so the cut always unwinds through the driver's own teardown.
                        if level is not None and level >= runner_stop.LEVEL_NOW_FORCE:
                            _note_force(
                                level,
                                (lambda r: r.requester if r is not None else "unknown")(
                                    runner_stop.read_stop_request(run_dir)
                                ),
                            )
                        _raise_if_forced()
                        # runstop foi1b3 (level 3, spec R10/A3): a level >= 3 request means the TURN
                        # itself must stop, at the next OBSERVED safe checkpoint.
                        #
                        # THE PARSE IS DELIBERATELY NOT `render_event`. Even though `render_event` updates
                        # `tracker` across output modes below, the detector in `runner_stop` does its own
                        # minimal decode and runs for EVERY line here, before any mode branch. Do not move
                        # it into the branch below.
                        #
                        # The definition itself is spec `c4gd2h` OQ-01's resolution: after a COMPLETED
                        # tool/step event, before the next is dispatched, observed from this very stream.
                        # No agent cooperation is involved, and none may be added (that was rejected).
                        if level is not None and level >= runner_stop.LEVEL_NOW:
                            if not checkpoint_observer.pending:
                                request = runner_stop.read_stop_request(run_dir)
                                checkpoint_observer.request(
                                    level,
                                    request.requester
                                    if request is not None
                                    else "unknown",
                                )
                                print(
                                    f"stop requested: level {level} "
                                    f"({runner_stop.LEVEL_NAMES.get(level, 'unknown')}); "
                                    f"the current turn will stop at its next observed safe checkpoint",
                                    file=sys.stderr,
                                )
                                # runstop foi1b3 (E-04, spec R11): arm the BOUNDED wait. A silent child
                                # never reaches another line, and `for line in process.stdout` BLOCKS, so
                                # a deadline can only be noticed from another thread (the shape
                                # StallWatchdog already uses). R10 is not violated: the checkpoint is
                                # still defined only by an observed event; this deadline is the GIVE-UP
                                # bound after which no checkpoint is awaited.
                                if request is not None:
                                    remaining = runner_stop.deadline_seconds_remaining(
                                        request
                                    )
                                    breach_watch = runner_stop.BudgetBreachWatch(
                                        deadline_monotonic=time.monotonic()
                                        + max(0.0, remaining),
                                        on_breach=_budget_breach_recorder(
                                            run_dir, item, request, checkpoint_observer
                                        ),
                                        is_alive=lambda: process.poll() is None,
                                    )
                                    breach_watch.__enter__()
                        if checkpoint_observer.observe(line):
                            # The turn stops HERE, after an event observed to have completed. Raising
                            # unwinds into the existing `except BaseException` below, which already
                            # routes to the shared reaper, so no second teardown path exists (spec R5).
                            raise runner_stop.StopAtCheckpoint(checkpoint_observer)
                        display_repo_root = state.get("repo") or agent_dir
                        if output_mode == "raw":
                            sys.stdout.write(line)
                            sys.stdout.flush()
                            if tracker is not None:
                                render_event(
                                    line,
                                    pal,
                                    tracker=tracker,
                                    verbosity=verbosity,
                                    repo_root=display_repo_root,
                                    work_dir=work_dir,
                                )
                        elif output_mode == "clean":
                            rendered = render_event(
                                line,
                                pal,
                                tracker=tracker,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                            )
                            if rendered is not None:
                                statusline.write_event(rendered)
                        elif tracker is not None:
                            render_event(
                                line,
                                pal,
                                tracker=tracker,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                            )
                    # runstop m0z0ti (level 4): the stream also ENDS when `force_watch` reaped a silent
                    # child, which is how the blocking iteration above is unblocked at all. Re-check here
                    # so that path raises the same `StopNowForce` rather than falling through to a normal
                    # `process.wait()` and reporting an ordinary nonzero exit.
                    _raise_if_forced()
            except BaseException:
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)
                # runstop foi1b3: the stop MECHANISM. `clean_shutdown` owns the reaper (spec R5), so the
                # level-3 stop routes there rather than calling `terminate_process` itself. Be clear about
                # what this is: the child is a one-shot `opencode run` with NO cooperative stop channel,
                # so stopping it IS termination - at an instant chosen by observation. Levels 3 and 4
                # share this mechanism and differ only in WHEN it is issued. "KNOWN" certainty therefore
                # means no PREVIOUSLY OBSERVED operation was cut mid-flight, not that the agent finished
                # tidily.
                #
                # runstop m0z0ti (level 4): the SAME endpoint, deliberately. Spec c4gd2h section 3 states
                # the only difference between levels 3 and 4 is outcome CERTAINTY, not cleanliness, so
                # level 4 must not acquire its own teardown, its own reaper, or a bare kill.
                report = runner_shutdown.clean_shutdown(process, run_dir=run_dir)
                if not report.all_satisfied:
                    print(report.render(), file=sys.stderr)
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                if watchdog.stalled:
                    timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                    stalled_session_id = getattr(
                        observer, "parent_session_id", None
                    ) or extract_session_id(log_path)
                    raise StallTimeout(
                        f"OpenCode child turn stalled: no output for {timeout_val}s",
                        session_id=stalled_session_id,
                    ) from None
                raise
            finally:
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)

            if watchdog.stalled:
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                stalled_session_id = getattr(
                    observer, "parent_session_id", None
                ) or extract_session_id(log_path)
                raise StallTimeout(
                    f"OpenCode child turn stalled: no output for {timeout_val}s",
                    session_id=stalled_session_id,
                )

            returncode = process.wait()
            log.flush()
            os.fsync(log.fileno())
    finally:
        with contextlib.suppress(Exception):
            suite_cache.remove_heartbeat_file(state.get("run_id"), item.get("id6"))
        if user_config_handle is not None:
            discarded_records = runner_shared.reconcile_agent_user_config(
                user_config_handle, run_dir, item
            )
            err_pal = runner_shared.Palette(runner_shared.should_color(sys.stderr))
            for rec in discarded_records:
                rec_id6 = rec.get("id6", item.get("id6", "unknown"))
                rec_file = rec.get("file", "unknown")
                rec_keys = rec.get("keys")
                rec_keys_str = (
                    ", ".join(rec_keys) if rec_keys else rec.get("change", "modified")
                )
                warning_line = (
                    f"  ! IPD {rec_id6}: agent changed user config {rec_file} "
                    f"({rec_keys_str}); change DISCARDED, your config is unchanged"
                )
                print(err_pal(warning_line, "yellow"), file=sys.stderr)
        if aw_home_handle is not None:
            discarded_records = runner_shared.reconcile_agent_aw_home(
                aw_home_handle, run_dir, item
            )
            err_pal = runner_shared.Palette(runner_shared.should_color(sys.stderr))
            for rec in discarded_records:
                rec_id6 = rec.get("id6", item.get("id6", "unknown"))
                rec_file = rec.get("file", "unknown")
                rec_keys = rec.get("keys")
                rec_keys_str = (
                    ", ".join(rec_keys) if rec_keys else rec.get("change", "modified")
                )
                warning_line = (
                    f"  ! IPD {rec_id6}: agent changed AW_HOME {rec_file} "
                    f"({rec_keys_str}); change DISCARDED, your AW_HOME is unchanged"
                )
                print(err_pal(warning_line, "yellow"), file=sys.stderr)
    return returncode, extract_session_id(log_path), log_path, argv


def execute_item(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    recovery: bool,
    tracker: StreamTracker | None = None,
) -> None:
    """Execute a single queue item via runner_shared.execute_item_core."""

    def _spawn_executor(
        prompt_path: Path,
        work_dir: Path | None,
        tracker: Any,
        plan_path: Path,
        attempt_no: int,
        session_id: str | None,
        use_continue: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        if item.get(runner_shared.ATTENDED_KEY):
            # rfofos / D176: an `Attended: required` plan at a terminal runs in an INTERACTIVE
            # session with the maintainer, then the normal post-turn path scores and lands it.
            opts = state.get("options") or {}
            return runner_shared.run_attended_turn(
                state,
                run_dir,
                item,
                prompt_path,
                attempt_no,
                work_dir=work_dir,
                host="opencode",
                binary=opts.get("opencode") or "opencode",
                model=opts.get("model"),
                agent=opts.get("agent"),
                extra_env={
                    "AW_RUN_ID": str(state.get("run_id") or ""),
                    "AW_ITEM_ID6": str(item.get("id6") or ""),
                },
            )
        return run_opencode(
            state,
            run_dir,
            item,
            plan_path,
            prompt_path,
            attempt_no,
            tracker=tracker,
            work_dir=work_dir,
            resume_session=session_id,
        )

    def _spawn_verifier(
        v_prompt_file: Path,
        current_plan_path: Path,
        work_dir: Path | None,
        tracker: Any,
        attempt_no: int,
    ) -> tuple[int, str | None, Path, list[str]]:
        return run_opencode(
            state,
            run_dir,
            item,
            current_plan_path,
            v_prompt_file,
            attempt_no,
            fresh_session=True,
            log_suffix="verify",
            label_suffix="verification",
            tracker=tracker,
            work_dir=work_dir,
            use_verifier_launch=True,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )

    pal = Palette(should_color(sys.stdout))
    with item_statusline(
        run_dir,
        state,
        item,
        pal=pal,
        tracker=tracker,
        runner="opencode",
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=_spawn_executor,
            spawn_verifier=_spawn_verifier,
            raw_launcher=run_opencode,
            run_suite_check=run_suite_check,
            process_backlog_close=process_backlog_close,
            driver_module=sys.modules[__name__],
            tracker=tracker,
        )


# attmodel Order 02 (`ov2c9n`) E-02 / E-03 / E-04:
#
# The source label 'export-session-current' names the mechanism (opencode export)
# and its grain (session-current, not turn-specific). Because info.model is the session's
# current model, a late read of a shared session would report a successor's model
# if called after later turns run. The read is therefore executed immediately after
# the turn ends, before subsequent turns launch, observing the model at that window
# without claiming unfalsifiable turn-level provenance.
HOST_MODEL_SOURCE = "export-session-current"

# Chosen timeout bound: 25.0 seconds. Re-derived on the executing box by timing bounded
# 4 KiB reads across three real sessions (including a 284 MB export) over two trials each:
# cold trials measured 5.13s to 15.67s (worst-case 15.67s on the 284 MB session), and warm
# trials measured 4.22s to 7.69s. 25.0s provides generous headroom (~1.6x) over the 15.67s
# maximum observed latency while reliably terminating hung processes.
DEFAULT_HOST_MODEL_TIMEOUT = 25.0

HOST_MODEL_PREFIX_BYTES = 4096


def is_host_model_observation_enabled(repo_root: Path | str | None) -> bool:
    """Check whether host model observation is enabled via repository telemetry config.

    Defaults to True (DEFAULT ON). Operators can opt out without code changes by setting
    `"enabled": false` or `"observe_host_model": false` under `"run_analytics_telemetry"`
    in `.aw/config/project.json` or `.aw/config/local.json`.
    """
    if repo_root is None:
        return True
    try:
        from agent_workflows.run_analytics_config import (
            _coerce_bool,
            read_local_settings,
            read_project_settings,
            read_telemetry_config,
        )

        for reader in (read_local_settings, read_project_settings):
            settings = reader(repo_root)
            if "observe_host_model" in settings:
                return _coerce_bool(settings["observe_host_model"], True)
        return bool(read_telemetry_config(repo_root).enabled)
    except Exception:
        return True


def _extract_model_from_prefix(prefix_text: str) -> dict[str, Any] | None:
    """Extract model identity from an opencode export JSON prefix.

    The joined identifier f'{providerID}/{id}' is recorded in host_model, with
    providerID and id preserved separately. The joined form is NOT asserted to equal
    the frozen launch model value even when no substitution happened (e.g. the launch
    value may use a profile alias or a differently-spelled prefix; run_dashboard._normalize_model
    already strips uri/, google/, anthropic/, openai/ for this reason). Comparing the two
    is Order 03's decision and this reader records what the host reported honestly.
    """
    match = re.search(r'"model"\s*:\s*(\{[^{}]*\})', prefix_text)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    model_id = data.get("id")
    if not model_id or not isinstance(model_id, str):
        return None
    provider_id = data.get("providerID")
    if provider_id and isinstance(provider_id, str):
        joined = f"{provider_id}/{model_id}"
        p_str = provider_id
    else:
        joined = model_id
        p_str = ""

    rec: dict[str, Any] = {
        "host_model": joined,
        "host_model_provider": p_str,
        "host_model_source": HOST_MODEL_SOURCE,
        "id": model_id,
        "providerID": p_str,
    }
    variant = data.get("variant")
    if variant is not None:
        rec["host_model_variant"] = str(variant)
        rec["variant"] = str(variant)
    return rec


def observe_host_model(
    session_id: str,
    options: Mapping[str, Any] | None = None,
    *,
    launcher: Callable[..., Any] | None = None,
    timeout: float = DEFAULT_HOST_MODEL_TIMEOUT,
    repo_root: Path | str | None = None,
) -> dict[str, Any] | None:
    """Bounded, streaming, never-raising observation of the OpenCode host model.

    Interrogates the host using `opencode export <session_id>`, reading only the first
    4 KiB prefix from stdout before terminating the process. Returns a dictionary with
    host_model, host_model_provider, host_model_source, and optionally host_model_variant,
    or None on any failure/timeout/opt-out.
    """
    if not session_id or not isinstance(session_id, str):
        return None
    opts = options or {}
    effective_repo = repo_root or opts.get("repo")
    if effective_repo and not is_host_model_observation_enabled(effective_repo):
        return None

    if launcher is None:
        launcher = opts.get("observe_host_model_launcher") or opts.get("launcher")

    # Guard: never spawn a real host subprocess from inside a test suite unless
    # explicitly permitted (e.g. opts['allow_real_host_export'] or AW_REAL_OPENCODE_SPAWN).
    # Tests verifying observe_host_model must inject a mock launcher or double.
    if launcher is None:
        in_test = bool(
            os.environ.get("PYTEST_CURRENT_TEST")
            or os.environ.get("AW_IN_TEST_SESSION")
            or os.environ.get("AW_TEST_ENV")
        )
        allow_spawn = bool(
            opts.get("allow_real_host_export")
            or os.environ.get("AW_REAL_OPENCODE_SPAWN")
        )
        if in_test and not allow_spawn:
            return None

    # Resolves the binary from options.get("opencode") or "opencode", identical to
    # run_opencode's launch resolution, falling back to "opencode" when the key is absent.
    # This ensures custom host binaries pinned via --opencode are interrogated rather than
    # falling back to an unpinned PATH binary.
    binary = opts.get("opencode") or "opencode"
    cmd = opencode_cli.export_argv(binary, session_id)

    try:
        if launcher is not None:
            proc = launcher(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        else:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception:
        return None

    # Check if the process exited nonzero immediately
    try:
        initial_poll = proc.poll() if hasattr(proc, "poll") else None
    except Exception:
        initial_poll = None
    if initial_poll is not None and initial_poll != 0:
        return None

    raw_bytes = bytearray()
    timed_out = False
    deadline = time.monotonic() + timeout
    reader_thread: Any = None
    stop_event: Any = None
    want_chunk: Any = None

    try:
        stdout_stream = getattr(proc, "stdout", None)
        if stdout_stream is None:
            return None

        fd = None
        if hasattr(stdout_stream, "fileno"):
            try:
                fd = stdout_stream.fileno()
            except Exception:
                fd = None

        if os.name == "nt":
            import queue
            import threading

            q: queue.Queue[bytes | None] = queue.Queue()
            stop_event = threading.Event()
            want_chunk = threading.Event()

            # Read on demand through stdout_stream (never a raw integer fd) and wait
            # for the thread to exit before closing stdout so Windows CRT fd reuse
            # cannot let a stale reader consume bytes from a newly opened file.
            def _win_reader() -> None:
                try:
                    while not stop_event.is_set():
                        want_chunk.wait()
                        if stop_event.is_set():
                            break
                        want_chunk.clear()
                        if hasattr(stdout_stream, "read1"):
                            chunk = stdout_stream.read1(HOST_MODEL_PREFIX_BYTES)
                        else:
                            chunk = stdout_stream.read(HOST_MODEL_PREFIX_BYTES)
                        if not chunk:
                            q.put(None)
                            break
                        q.put(chunk)
                except Exception:
                    q.put(None)

            reader_thread = threading.Thread(target=_win_reader, daemon=True)
            reader_thread.start()
            while len(raw_bytes) < HOST_MODEL_PREFIX_BYTES:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    timed_out = True
                    break
                want_chunk.set()
                try:
                    item_chunk = q.get(timeout=rem)
                except queue.Empty:
                    timed_out = True
                    break
                if item_chunk is None:
                    break
                raw_bytes.extend(item_chunk[: HOST_MODEL_PREFIX_BYTES - len(raw_bytes)])
                if (
                    _extract_model_from_prefix(
                        raw_bytes.decode("utf-8", errors="replace")
                    )
                    is not None
                ):
                    break
        else:
            while len(raw_bytes) < HOST_MODEL_PREFIX_BYTES:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    timed_out = True
                    break
                if fd is not None:
                    r, _, _ = select.select([fd], [], [], rem)
                    if not r:
                        timed_out = True
                        break
                    try:
                        chunk = os.read(fd, HOST_MODEL_PREFIX_BYTES - len(raw_bytes))
                    except Exception:
                        break
                    if not chunk:
                        break
                    raw_bytes.extend(chunk)
                else:
                    try:
                        chunk = stdout_stream.read(
                            HOST_MODEL_PREFIX_BYTES - len(raw_bytes)
                        )
                    except (TimeoutError, Exception):
                        timed_out = True
                        break
                    if not chunk:
                        break
                    raw_bytes.extend(chunk)

                # Check if model object is already in the read prefix
                if (
                    _extract_model_from_prefix(
                        raw_bytes.decode("utf-8", errors="replace")
                    )
                    is not None
                ):
                    break

    except Exception:
        return None
    finally:
        if stop_event is not None:
            stop_event.set()
        if want_chunk is not None:
            want_chunk.set()
        if reader_thread is not None and not timed_out:
            with contextlib.suppress(Exception):
                reader_thread.join(timeout=1.0)
        try:
            if timed_out:
                if hasattr(proc, "kill"):
                    proc.kill()
                if hasattr(proc, "wait"):
                    proc.wait(timeout=1.0)
            else:
                if hasattr(proc, "terminate"):
                    proc.terminate()
                try:
                    if hasattr(proc, "wait"):
                        proc.wait(timeout=1.0)
                except Exception:
                    if hasattr(proc, "kill"):
                        proc.kill()
                    if hasattr(proc, "wait"):
                        proc.wait(timeout=1.0)
        except Exception:
            pass
        if reader_thread is not None and reader_thread.is_alive():
            with contextlib.suppress(Exception):
                reader_thread.join(timeout=1.0)
        for s in (getattr(proc, "stdout", None), getattr(proc, "stderr", None)):
            if s is not None and hasattr(s, "close"):
                with contextlib.suppress(Exception):
                    s.close()

    if timed_out:
        return None

    try:
        post_poll = proc.poll() if hasattr(proc, "poll") else None
    except Exception:
        post_poll = None
    if post_poll is not None and post_poll != 0 and not raw_bytes:
        return None

    text = raw_bytes.decode("utf-8", errors="replace")
    return _extract_model_from_prefix(text)


# runrecon-02 (`fduoj4`) E-01: one-line wrapper over the shared `reconcile_interrupted`, binding THIS
# driver's `save_state`. The body was FORKED per host and the two copies had DIVERGED in one code line
# (oc indexed `item["configured_file"]`, agy used `.get(..., "")`, so oc raised `KeyError` past an
# `except DriverError` that does not catch it and aborted the whole loop before `save_state`); the
# shared version keeps agy's tolerant form. `save_state` is injected rather than imported because it
# needs `write_report`, which is class (c) DIVERGED: the maintainer's `818uru` OQ-02 wrapper ruling.
# Keeping the original name and signature is what leaves this module's call sites untouched.
def reconcile_interrupted(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.reconcile_interrupted(run_dir, state, save_state=save_state)


def requeue_interrupted(run_dir: Path, state: dict[str, Any]) -> list[str]:
    """Re-queue items left `interrupted` so resume retries in recovery mode.

    hostdedup Order 01 (`li44r9`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale, including why the INDETERMINATE refusal must live in the requeue itself
    rather than beside it (runstop m0z0ti E-04, spec R19, orchestrator CID-4).
    """
    return runner_shared.requeue_interrupted(run_dir, state)


def _observe_between_turn_stop(
    run_dir: Path,
    level: int | None,
    current_setid: str | None,
    existing: runner_stop.WindDown | None,
) -> runner_stop.WindDown | None:
    """Turn a polled stop LEVEL into a level-1/2 wind-down, capturing the set boundary ONCE.

    hostdedup Order 01 (`li44r9`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for freezing the captured `setid` at first observation and for leaving
    levels 3 and 4 to later phases (runstop 1qxuke).
    """
    return runner_shared._observe_between_turn_stop(
        run_dir, level, current_setid, existing
    )


def _record_deliberate_stop(
    run_dir: Path, state: dict[str, Any], wind_down: runner_stop.WindDown
) -> None:
    """Append the DELIBERATE-stop ledger event (spec R21) and leave un-run items `queued`.

    hostdedup Order 01 (`li44r9`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for using the established `events.jsonl` channel and for inventing no
    per-item status (runstop 1qxuke, spec R20/R21).
    """
    return runner_shared._record_deliberate_stop(run_dir, state, wind_down)


def run_queue(
    run_dir: Path,
    retry_incomplete: bool,
    output_mode: str | None = None,
    verbosity: int | None = None,
    *,
    replace: Any = None,
    package_root: Path | str | None = None,
    invocation_start_mono: float | None = None,
) -> int:
    state = load_state(run_dir)
    # bkclose (zhr6mc) E-06: publish the live ledger for the shutdown report BEFORE any turn starts,
    # so an interrupt at any point reports from real state. NO `signal.signal` registration here: it
    # is owned by `runstop` Phase 5 (`71vjbn`) and guarded by four executed plans (see the ownership
    # note on `signal_report_callback`). `register_signal_report` is called again after each state
    # reload so the report never runs off a stale snapshot.
    register_signal_report(run_dir, state)
    # streamfmt (mm6wuz) E-05: a resume may RE-CHOOSE the display tier, exactly as it may re-choose
    # `output_mode`. `None` means the operator did not pass the flag, so the frozen value is left
    # alone; `argparse` supplies `default=0` on `start`, so a bare `start` freezes 0.
    #
    # BOTH SETTINGS SHARE ONE `save_state` CALL deliberately. This used to be a bare
    # `if output_mode is not None: ...; save_state(...)` and adding a second such block would add a
    # second `save_state` CALL SITE, which `tests/test_runner_shared.py::WrapperTests::
    # test_no_call_site_was_rewritten` counts and pins per runner. Writing both display options in
    # one persist is also simply correct: they are set together on the same resume.
    display_options = {
        key: value
        for key, value in (
            ("output_mode", output_mode),
            ("verbosity", None if verbosity is None else int(verbosity)),
        )
        if value is not None
    }
    if display_options:
        state.setdefault("options", {}).update(display_options)
        save_state(run_dir, state)
    reconcile_interrupted(run_dir, state)
    if requeue_interrupted(run_dir, state):
        save_state(run_dir, state)
    if retry_incomplete:
        for item in state["queue"]:
            # runstop m0z0ti (E-04, spec R19): `--retry-incomplete` is the SECOND route into the
            # requeue and would otherwise re-run a force-interrupted item that `requeue_interrupted`
            # just refused, since its status set includes `interrupted`. Gate it on the SAME predicate
            # so the two routes cannot disagree. A broader retry flag is still not permission to
            # re-run work whose outcome the driver never established.
            if runner_stop.is_indeterminate(item):
                continue
            # artdispatch 7icz68 (E-08): exclude a skip entry from requeue so a correctly skipped item
            # is not flipped to queued and executed.
            if item.get("action") == "skip":
                continue
            if item["status"] in {
                "interrupted",
                "substantially-complete",
                "partial",
                "failed-safely",
                "blocked",
                "dependency-blocked",
                "fail-gate",
                "fail-begin",
                "fail-lane",
                "fail-verify",
                "fail-depend",
                "fail-merge",
                "not-run",
                "failed",
                # driverfin-03 (7kbtkw): a fail-closed integration outcome is retryable once the base
                # is clean / the conflict is resolved on the preserved lane branch.
                "integration-blocked",
                "merge-conflict",
                # integpath-03 (`51vw4y`): a DEFERRED integration can outlive its run (an interrupt or
                # a crash between the deferral and the next loop iteration), and it is by definition
                # non-terminal, so a resume must be able to pick it up. Listed here rather than left to
                # the ladder alone because the ladder only runs inside a live dispatch loop.
                "integration-deferred",
                # `l2mzxn` renamed all four. BOTH vocabularies are listed because this set is matched
                # against a status read from a DURABLE run directory: the pre-rename spellings keep an
                # already-stranded item recoverable, and the canonical ones cover every new run.
                "merge-needs-human",
                "merge-refused",
                "merge-retry",
                "merge-unchecked",
            }:
                # integpath-04 (`rl67b0`) E-03/E-04: REMEMBER the status being overwritten. This flip
                # runs BEFORE the point where the integration pass may legally sit (the pass must
                # follow the indeterminate refusal below, which itself follows this block), so by then
                # `item["status"]` no longer says the item was `integration-blocked`. The integration
                # pass therefore selects on DURABLE LANE FACTS plus this recorded prior disposition,
                # and E-04's hold-back restores exactly this value rather than inventing one. Additive,
                # so nothing that reads `status` is affected.
                runner_shared.remark_attended_on_requeue(item)
                runner_shared._archive_prior_stopped(item)
                item["requeue_from_status"] = item["status"]
                item["status"] = "queued"
                item["recovery_next"] = True
        save_state(run_dir, state)
    # runstop m0z0ti (E-04, spec R19/A6): REFUSE the resume outright when the queue still holds an
    # indeterminate item. Skipping it silently would satisfy "did not re-run it" while leaving the
    # operator with no signal, so the refusal exits NONZERO and names the item, its state, and the
    # required reconciliation. The remaining items are NOT started: an indeterminate item may well be
    # a dependency of theirs, and the driver cannot know what it did.
    refusal_rc = runner_shared.refuse_unresolved_indeterminate_resume(
        run_dir,
        state,
        host_cmd="aw oc run",
        save_state=save_state,
        write_report=write_report,
    )
    if refusal_rc is not None:
        return refusal_rc
    # integpath-04 (`rl67b0`) E-03/E-04: MERGE ALREADY-VERIFIED LANES INSTEAD OF RE-DISPATCHING THEM.
    #
    # PLACEMENT IS THE SUBSTANCE OF THIS CHANGE, so it is stated exactly. It sits AFTER the
    # indeterminate refusal above, because that refusal `return 1`s before anything starts and main must
    # NOT be mutated during a resume the driver is about to decline; and BEFORE the dispatch loop below,
    # because once an item is dispatched the lane has already been attempt-scoped into a second branch
    # and the finished one abandoned. The `--retry-incomplete` requeue above only rewrites
    # `status`/`recovery_next` in memory-plus-state and dispatches nothing, so acting after it is still
    # strictly before any turn is launched; what it DOES mean is that the pass cannot select on
    # `status`, which is why it selects on durable lane facts and on `requeue_from_status`.
    #
    # NO SECOND LOCK: `run_queue` is only ever entered under `locked_run`, so the run lock is already
    # held here. NOT BEHIND A FLAG: the alternative default is silent re-dispatch of finished work,
    # which is the measured defect. It CANNOT ABORT THE RESUME: every failure inside is converted to a
    # recorded refusal, and the loop below still runs.
    #
    # NO STATE RELOAD AND NO `register_signal_report` REFRESH HERE, deliberately. The pass MUTATES the
    # very `state` dict this function holds and persists it through the injected `save_state`, so the
    # in-memory view is already current and the published reporter reference is still the same object; a
    # reload would rebind `state` to an equal dict for no gain, and would add a sixth
    # `register_signal_report` site to a function whose five sites were pinned as a measured invariant
    # (`tests/test_rununify_run_queue.py::TheSignalReportRefreshSitesArePinned` was deleted in
    # `19313eed`; no live guard currently asserts this). The loop below reloads on its own first
    # iteration regardless.
    _integrate_stranded_lanes(run_dir, state)
    tracker = StreamTracker()
    tracker.seed_from_state(state)
    state["_tracker"] = tracker
    if invocation_start_mono is None:
        invocation_start_mono = time.monotonic()
    state["_invocation_start_mono"] = invocation_start_mono
    # runstop 1qxuke: the observed level-1/2 wind-down, or None while no between-turn stop has been
    # requested. Captured ONCE at observation time (see `_observe_between_turn_stop`) because level
    # 2's boundary is the set that was in flight THEN, and the dependency-ordered dequeue below lets
    # sets interleave.
    wind_down: runner_stop.WindDown | None = None
    current_setid: str | None = None
    previous_id6: str | None = None
    integration_progressed = False
    # The deliberate stop is recorded EXACTLY ONCE, whichever boundary the loop actually exits at
    # (declined item, drained queue, or dependency-blocked remainder).
    stop_recorded = False
    # runstop foi1b3: True once a level-3 stop cut the running TURN at an observed safe checkpoint.
    # Tracked separately from `wind_down` because levels 1-2 stop BETWEEN turns while level 3 stops
    # inside one, yet both are DELIBERATE and so must share the honest exit contract below.
    rounds_used = int(state.get("question_rounds_used", 0))
    stopped_at_checkpoint = False
    while True:
        # runstop gq6m2u: the BETWEEN-ITEM cooperative checkpoint (spec `c4gd2h` R7), evaluated
        # before the next item is selected. runstop 1qxuke acts on it for the two BETWEEN-TURN
        # levels: level 1 = stop-after-call (R20/A1), level 2 = stop-after-set (R20/A4). Neither
        # interrupts the turn that just finished, so neither can produce an indeterminate outcome.
        level = runner_stop.poll_stop(run_dir)
        state = load_state(run_dir)
        state["_invocation_start_mono"] = invocation_start_mono
        # bkclose (zhr6mc) E-06: `state` is REBOUND to a fresh dict on every reload, so the handler's
        # published reference must be refreshed or it would report from a stale snapshot taken before
        # the turns that actually linked the items.
        register_signal_report(run_dir, state)
        wind_down = _observe_between_turn_stop(run_dir, level, current_setid, wind_down)
        if runner_shared.restart_on_new_code_if_needed(
            run_dir,
            state,
            host_labels=runner_shared.OC_HOST_LABELS,
            previous_id6=previous_id6,
            made_progress=(previous_id6 is not None) or integration_progressed,
            stop_level=level,
            replace=replace,
            package_root=package_root,
        ) in ("restart", "limit-reached"):
            break
        integration_progressed = False
        if state.get("runaway_escalation"):
            break
        # qchan-10 (qrup8m) E-03: ensure receiver is running or take over if holder exited
        with contextlib.suppress(Exception):
            from agent_workflows.notify import telegram as notify_telegram

            notify_telegram.ensure_receiver(
                run_dir, repo=Path(state.get("repo") or Path.cwd())
            )
        from agent_workflows import question_inbox

        with contextlib.suppress(Exception):
            question_inbox.ingest_answers_file(run_dir, state)
        # qchan-04 (j0ufrj) E-01: consume answers at dispatch checkpoints before cascade and selection
        if runner_shared.consume_answers(run_dir, state):
            save_state(run_dir, state)
            state = load_state(run_dir)
            register_signal_report(run_dir, state)
        # qchan-09 (txl556) E-03: dispatch notifications for parked questions and acknowledgements
        with contextlib.suppress(Exception):
            from agent_workflows.notify import core as notify_core

            notify_core.dispatch_checkpoint(
                run_dir, state, Path(state.get("repo") or Path.cwd())
            )
        # 8guhs0 E-04: cascade FIRST. An item whose prerequisite already reached a non-success
        # terminal state can never become runnable, so mark it (and its dependents, transitively)
        # `dependency-blocked` and keep going with independent work rather than stalling the queue.
        if cascade_dependency_blocked(
            state,
            run_dir,
            recovery_hint=runner_shared.OC_HOST_LABELS.dependency_block_recovery,
        ):
            save_state(run_dir, state)
            state = load_state(run_dir)
        # integpath-03 (`51vw4y`) E-03: RUNG 1. Re-attempt every DEFERRED integration here, at the top
        # of the loop, which is why it costs nothing: this loop already reloads state and already
        # cascades each iteration, so the previous item's completion IS the natural retry trigger. Zero
        # waiting, zero tokens, no agent turn. Every attempt routes through the full revalidate gate.
        #
        # ORDERED AFTER THE CASCADE DELIBERATELY: `integration-deferred` is NOT in `TERMINAL_STATES`,
        # so the cascade leaves a deferred item's dependents alone rather than killing them, and an
        # integration that succeeds HERE promotes the item to `executed` before the selection below
        # asks whether anything depends on it. That ordering is what converts the measured seven-of-34
        # cascade loss into no loss at all.
        deferred_before = {
            it.get("id6") for it in runner_shared.deferred_integration_items(state)
        }
        if deferred_before:
            retry_deferred_integrations(run_dir, state)
            save_state(run_dir, state)
            state = load_state(run_dir)
            register_signal_report(run_dir, state)
            if any(
                it.get("id6") in deferred_before and it.get("status") == "executed"
                for it in state.get("queue", [])
            ):
                integration_progressed = True
        runner_shared.update_awaiting_upstream(state)
        queued = [item for item in state["queue"] if item["status"] == "queued"]
        if not queued and not runner_shared.deferred_integration_items(state):
            # runstop 1qxuke (E-03, OQ-01): the FINAL-set boundary. A level-2 request on the last set
            # drains the queue, so the loop leaves here rather than at the consent check below. The
            # deliberate stop must STILL be recorded (spec R21), otherwise a stop that happened to
            # skip nothing would be indistinguishable from an ordinary finish and the operator's
            # intent would vanish from the history. `stop_recorded` keeps it exactly-once.
            if wind_down is not None and not stop_recorded:
                _record_deliberate_stop(run_dir, state, wind_down)
                stop_recorded = True
            drain_act = runner_shared.drain_parked_questions(
                run_dir,
                state,
                labels=runner_shared.OC_HOST_LABELS,
                rounds_used=rounds_used,
                save_state=save_state,
                append_jsonl=append_jsonl,
            )
            if drain_act == "continue":
                rounds_used += 1
                state = load_state(run_dir)
                continue
            runner_shared.report_parked_drain_summary(run_dir, state)
            break
        runnable = None
        # 8guhs0 E-04: DECLARED EDGES are authoritative; Set/Order only breaks ties among nodes that
        # are ALREADY ready (spec 25kzda 5.4 rules 3-5). Selecting from a dependency-ordered list is
        # what demotes Set/Order: a lower Order can no longer make an unsatisfied node runnable, and
        # a higher Order can no longer delay an otherwise independent prerequisite.
        # qchan-04 (j0ufrj) E-02: dispatch_sort_key prioritizes answered items ahead of not-yet-started items
        by_id = {entry["id6"]: entry for entry in state["queue"]}
        for item in sorted(
            queued, key=lambda it: runner_shared.dispatch_sort_key(it, by_id)
        ):
            satisfied, _ = dependency_status(item, state)
            if satisfied:
                runnable = item
                break
        # runstop 1qxuke: the wind-down decides only whether the driver still CONSENTS to start the
        # selected item; it never reorders the queue. An item outside the boundary is left `queued`
        # (spec R22: no fabricated disposition), which for level 2 can legitimately mean ending with
        # runnable work outstanding (the operator asked to wind down, not to drain).
        if (
            wind_down is not None
            and runnable is not None
            and not wind_down.permits(runnable.get("setid"))
        ):
            if not stop_recorded:
                _record_deliberate_stop(run_dir, state, wind_down)
                stop_recorded = True
            break
        if runnable is None:
            # runstop 1qxuke: during a wind-down, do NOT relabel the remainder. Outside a stop,
            # marking every queued item `dependency-blocked` is the truthful description of why the
            # run ended. Under a stop it would not be: items of another set are `queued` because the
            # OPERATOR asked to stop, not because their dependencies are unmet, and rewriting their
            # status would be exactly the fabricated disposition spec R22 forbids. So record the
            # deliberate stop and leave the remainder `queued`.
            if wind_down is not None:
                if not stop_recorded:
                    _record_deliberate_stop(run_dir, state, wind_down)
                    stop_recorded = True
                break
            # integpath-03 (`51vw4y`) E-04/E-05: RUNGS 2 AND 3, and `runnable is None` IS the trigger.
            #
            # THE TRIGGER IS "is there anything else I could dispatch", not "is this the last item",
            # and that distinction is why this sits here rather than behind a queue-length test: this
            # one condition covers BOTH the last-item case and the case where five items remain and ALL
            # are deferred, which a last-item test would miss entirely.
            #
            # Rung 2 polls, bounded BOTH by count and by main's activity staleness; rung 3 then asks,
            # suppressed without a TTY and bounded by its own timeout. `ask=True` is passed
            # unconditionally because the SHARED ladder resolves the interactive predicate itself
            # (`is_interactive_run`, which also honors `--unattended`), so an unattended overnight run
            # can never stop on a question nobody will see.
            #
            # SPEC OQ-03: the run must NOT end leaving an item in a non-terminal state, so after these
            # rungs any still-deferred item is resolved to terminal `integration-blocked` with the lane
            # preserved, which is today's honest outcome reached LAST instead of FIRST.
            if runner_shared.deferred_integration_items(state):
                retry_deferred_integrations(run_dir, state, poll=True, ask=True)
                save_state(run_dir, state)
                state = load_state(run_dir)
                register_signal_report(run_dir, state)
                if runner_shared.deferred_integration_items(state):
                    runner_shared.resolve_exhausted_deferrals(
                        run_dir,
                        state,
                        save_state=save_state,
                        append_jsonl=append_jsonl,
                    )
                    save_state(run_dir, state)
                if [it for it in state["queue"] if it["status"] == "queued"]:
                    # An integration that landed during the rungs above can have unblocked a dependent,
                    # so go round again rather than declaring the queue drained.
                    continue
            peer_wait = runner_shared.wait_for_peer_prerequisites(
                run_dir,
                state,
                queued,
                append_jsonl=append_jsonl,
            )
            if peer_wait.released:
                state = load_state(run_dir)
                register_signal_report(run_dir, state)
                continue
            if peer_wait.stopped:
                # e54nz9 verify fix: a BETWEEN-TURN stop (levels 1-2) is honored by the loop's own
                # checkpoint on the next pass, which becomes a wind-down and exits. A level-3/4 stop
                # is NOT turned into a wind-down by `_observe_between_turn_stop` (it returns None for
                # it), so a bare `continue` re-entered the drain arm, re-waited, and spun forever
                # (measured: 51 wait calls in 30s, never exiting). With no turn in flight there is
                # nothing to interrupt, so stop the run here like a checkpoint stop: the remainder
                # stays `queued` (spec R22), nothing is labelled.
                if runner_stop.poll_stop(run_dir) in runner_stop.BETWEEN_TURN_LEVELS:
                    continue
                stopped_at_checkpoint = True
                break
            drain_act = runner_shared.drain_parked_questions(
                run_dir,
                state,
                labels=runner_shared.OC_HOST_LABELS,
                rounds_used=rounds_used,
                save_state=save_state,
                append_jsonl=append_jsonl,
            )
            if drain_act == "continue":
                rounds_used += 1
                state = load_state(run_dir)
                continue
            # depblock 01 (`akzy45`) E-02: CLASSIFY BEFORE LABELLING. This loop used to write the
            # TERMINAL `dependency-blocked` on EVERY remaining queued item unconditionally, which
            # conflated "not ready yet" with "can never be ready" and made the first one unrecoverable
            # without `--retry-incomplete`. The shared predicate decides which of the two each item is;
            # a PERMANENT verdict takes the byte-identical path below, and a TRANSIENT one is left
            # `queued` and REPORTED instead. The classification is host-neutral and lives in
            # `runner_shared`, never here, so agy's copy of this arm cannot drift from it.
            for item in queued:
                _, missing, why = dependency_status_detailed(item, state)
                verdict = classify_drain_block(
                    item,
                    state,
                    missing,
                    why,
                    terminal_states=TERMINAL_STATES,
                    success_states=EXECUTION_SUCCESS_STATES,
                    review_success_states=SUCCESS_STATES,
                    parse_token=parse_dependency_token,
                )
                if verdict.transient:
                    # WRITE NO STATUS, exactly as `dispatch_orchestrator_item`'s RECONSIDER outcome
                    # does. The item stays `queued`, so the NEXT invocation re-tests it with no flag -
                    # a bare `resume` re-queues an `interrupted` prerequisite through
                    # `requeue_interrupted`. The record is still written: an unlabelled item with no
                    # event would be indistinguishable from one never reached.
                    if runner_shared.waits_on_awaiting_human(item, state):
                        upstream_ids = runner_shared.find_awaiting_human_upstream(
                            item, state
                        )
                        up_str = ", ".join(upstream_ids) or "upstream"
                        parked_hint = f"item left queued: prerequisite {up_str} is parked awaiting answers; answer with 'aw runs answer'"
                    else:
                        parked_hint = None
                    record_transient_dependency_wait(
                        run_dir,
                        item,
                        verdict,
                        unsatisfied=missing,
                        reasons=why,
                        append_jsonl=append_jsonl,
                        recovery_hint=parked_hint,
                    )
                    continue
                item["status"] = "fail-depend"
                item["unsatisfied_dependencies"] = missing
                # revgate Order 03 (7nkcgp) E-04: an ADDITIVE companion key. The flat
                # `unsatisfied_dependencies` list[str] keeps its exact shape and meaning, so every
                # existing consumer is untouched; the reasons live alongside it.
                item["unsatisfied_dependency_reasons"] = why
                item["dependency_block_recovery"] = (
                    runner_shared.OC_HOST_LABELS.dependency_block_recovery
                )
                append_jsonl(
                    run_dir / "events.jsonl",
                    {
                        "at": utc_now(),
                        "event": "dependency-blocked",
                        "id6": item["id6"],
                        "dependencies": missing,
                        # Additive: the flat `dependencies` list above is unchanged.
                        "reasons": why,
                        "recovery": (
                            runner_shared.OC_HOST_LABELS.dependency_block_recovery
                        ),
                        # depblock 01 (`akzy45`): the classification that JUSTIFIED the terminal label,
                        # so a reader of the stream can see it was decided rather than assumed.
                        "block_class": verdict.verdict,
                        "block_detail": verdict.detail,
                    },
                )
            save_state(run_dir, state)
            runner_shared.report_parked_drain_summary(run_dir, state)
            break
        recovery = bool(runnable.pop("recovery_next", False))
        update_execution_order(state, runnable)
        # Orchestrators are NOT agent-executed. orchretire-03 (`pgq326`) E-01/E-02: the outcome is the
        # SHARED three-way `dispatch_orchestrator_item`, replacing the single `else` that wrote a
        # TERMINAL `dependency-blocked` on ANY failure.
        #
        # WHY THE SINGLE WRITE WAS WRONG, both halves measured on real runs. `dependency-blocked` is in
        # `TERMINAL_STATES` and the selection filter admits only `queued`, so an orchestrator whose
        # children finished LATER IN THE SAME RUN was excluded forever, from an event literally named
        # `orchestrator-deferred`. But "just leave it queued" (backlog `kxkc04`) fixes only ONE of the
        # two failures that `else` covered: one run recorded both `not-all-children-executed` AND
        # `finalize-refused`, and leaving the second reconsiderable would retry a structural refusal
        # every iteration and SPIN. Hence three outcomes; `runner_shared` carries the full contract.
        if runnable.get("action") == "orchestrate":
            runner_shared.record_startup_first_execution(
                run_dir,
                state,
                save_state=save_state,
                append_jsonl_fn=append_jsonl,
            )
            repo = Path(state["repo"])
            dispatch_orchestrator_item(
                repo,
                run_dir,
                state,
                runnable,
                actor=driver_actor(state),
                terminal_states=TERMINAL_STATES,
                success_states=EXECUTION_SUCCESS_STATES,
                recovery_hint=runner_shared.OC_HOST_LABELS.dependency_block_recovery,
                host="oc",
                process_backlog_close=process_backlog_close,
            )
            save_state(run_dir, state)
            continue
        if runner_shared.skip_dispatch_if_already_landed(
            Path(state["repo"]),
            run_dir,
            state,
            runnable,
            save_state=save_state,
            append_jsonl=append_jsonl,
        ):
            save_state(run_dir, state)
            continue
        if runner_shared.refuse_undispatchable_typed_entry(
            Path(state["repo"]),
            run_dir,
            state,
            runnable,
            save_state=save_state,
            append_jsonl=append_jsonl,
        ):
            save_state(run_dir, state)
            continue
        if runner_shared.hold_attended_if_unattended(
            run_dir, state, runnable, save_state=save_state, append_jsonl=append_jsonl
        ):
            save_state(run_dir, state)
            continue
        # runstop 1qxuke: the set now in flight. Recorded BEFORE the turn so that a stop requested
        # DURING this turn is observed at the next checkpoint with this set already captured.
        current_setid = runnable.get("setid")
        previous_id6 = runnable["id6"]
        runner_shared.record_startup_first_execution(
            run_dir,
            state,
            save_state=save_state,
            append_jsonl_fn=append_jsonl,
        )
        try:
            execute_item(run_dir, state, runnable, recovery=recovery, tracker=tracker)
        except ToolIdentityError as exc:
            # tb6lw3 OQ-02 Option B, backlog 03y5g6, plan s2tn4q: a tool-identity mismatch fails ONLY
            # the item (fail-gate with named refusal `tool-identity-mismatch`) instead of aborting the
            # whole run. Must precede the generic item-local `except DriverError` below
            # (ToolIdentityError subclasses DriverError) so the dedicated handler labels the item
            # `fail-gate` rather than `failed-safely`. Independent items continue.
            runner_shared.fail_item_on_tool_identity(
                run_dir,
                state,
                runnable,
                exc,
                save_state=save_state,
                append_jsonl=append_jsonl,
                host_labels=runner_shared.OC_HOST_LABELS,
            )
            with contextlib.suppress(Exception):
                from agent_workflows import tab_status as _tab_status

                _tab_status.refresh_active_failure(state)
        except KeyboardInterrupt:
            # laneorphan-01 (`zwnjp3`) E-05: PRESERVE-AND-RECORD before the interrupt propagates,
            # so the run does not leak lanes (which wedged the next run at allocation) and does not
            # destroy any lane holding work. Wired into this EXISTING teardown path; NO signal handler
            # is registered here (`runstop` Phase 5 `71vjbn` owns SIGINT/SIGTERM registration).
            if "just-terminate-no-cleanup" in str(sys.exc_info()[1] or ""):
                save_state(run_dir, state)
            else:
                state = load_state(run_dir)
                try:
                    lanes = reclaim_lanes_on_interrupt(
                        Path(state["repo"]), run_dir, state, reason="interrupt"
                    )
                    save_state(run_dir, state)
                    print_lane_interrupt_report(lanes)
                except KeyboardInterrupt:
                    # E-10: a SECOND interrupt while reclaiming. The operator is trying harder to stop, so
                    # never prompt again and finish the automatic content-based decision unattended. The
                    # preservation half must still run: it is what keeps work from being lost.
                    disable_lane_prompt()
                    with contextlib.suppress(Exception):
                        lanes = reclaim_lanes_on_interrupt(
                            Path(state["repo"]),
                            run_dir,
                            state,
                            interactive=False,
                            reason="repeated-interrupt",
                        )
                        save_state(run_dir, state)
                        print_lane_interrupt_report(lanes)
                except Exception:
                    pass
            raise
        except runner_stop.StopNowForce:
            # runstop m0z0ti (E-01/E-03, spec A2): the current TURN was interrupted IMMEDIATELY, so
            # the RUN stops here too. `execute_item` already recorded the item as INDETERMINATE and
            # the child was reaped through the shared `clean_shutdown`. Remaining items keep `queued`
            # (spec R22 forbids relabeling work that never ran), and NOTHING is marked executed,
            # complete, or successful anywhere on this path.
            stopped_at_checkpoint = True
            state = load_state(run_dir)
            break
        except runner_stop.StopAtCheckpoint:
            # runstop foi1b3 (E-02, spec A3): the current TURN was stopped at an observed safe
            # checkpoint, so the RUN stops here too. `execute_item` already recorded the item with
            # KNOWN certainty and the child was reaped through `clean_shutdown`; the remaining queued
            # items are left `queued` untouched (spec R22 forbids relabeling work that never ran).
            stopped_at_checkpoint = True
            state = load_state(run_dir)
            break
        except DriverError as exc:
            runnable["status"] = "failed-safely"
            runnable["driver_error"] = str(exc)
            save_state(run_dir, state)
            append_jsonl(
                run_dir / "events.jsonl",
                {
                    "at": utc_now(),
                    "event": "ipd-driver-error",
                    "id6": runnable["id6"],
                    "error": str(exc),
                },
            )
            print(f"IPD {runnable['id6']} failed safely: {exc}", file=sys.stderr)
            with contextlib.suppress(Exception):
                from agent_workflows import tab_status as _tab_status

                _tab_status.refresh_active_failure(state)
        else:
            with contextlib.suppress(Exception):
                from agent_workflows import tab_status as _tab_status

                _tab_status.refresh_active_failure(state)
            # reaskscore-03 (`dy9ymn`) E-04/E-06: A TURN THAT PROVABLY ATTEMPTED NOTHING GETS ONE MORE
            # ATTEMPT INSTEAD OF TAKING ITS WHOLE SET DOWN.
            #
            # PLACEMENT IS THE SUBSTANCE, so it is stated exactly. It is INSIDE the dispatch loop, on
            # the `else` of the `try` above, so it runs when and only when `execute_item` RETURNED
            # (never after a deliberate stop, an interrupt, or a `DriverError`, each of which breaks or
            # re-raises). The requeue SHAPE it copies lives in the pre-loop `--retry-incomplete` block,
            # and that is the WRONG PLACE for the call: that block runs BEFORE `while True:` and
            # inspects statuses left by a PREVIOUS invocation, so a check placed there would never
            # observe a zero-work turn that happened during THIS run.
            #
            # AND IT MUST PRECEDE THE CASCADE, which is why "inside the loop" is not enough on its own:
            # `cascade_dependency_blocked` runs at the TOP of the loop and first sees this turn's
            # terminal status on the NEXT iteration, by which point the siblings would already be
            # `dependency-blocked` and a retry would rescue nothing. The window between here and that
            # iteration is generous, but it is not optional.
            #
            # THE RULE ITSELF IS SHARED (spec `7ckptx` R2.6/R6.1) and this host contributes only the
            # seam and its own `save_state`/`append_jsonl`/labels bindings, so the two drivers cannot
            # drift on the predicate, the budget arithmetic, or the event.
            runner_shared.handle_zero_work_retry(
                repo=Path(state["repo"]),
                run_dir=run_dir,
                state=state,
                item=runnable,
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=save_state,
                append_jsonl=append_jsonl,
            )
    state = load_state(run_dir)
    # dirtygates Order 05 (`ajxr5d`) E-11: RETIRE THE REVIEW SWEEP LANE, once, HERE.
    #
    # WHY HERE AND NOT PER ITEM. The sweep lane is ONE tree serving every review in the run, so the only
    # correct owner of its teardown is the coordinator at the point where no further review can be
    # dispatched. A per-item teardown would delete the lane the next review needs. This also closes the
    # gap finding F-12 measured: `teardown_isolation_worktree` has exactly ONE call site per host and it
    # is gated on `driver_finalize`'s return code, which a review never produces, so a review lane had NO
    # reachable teardown at any nesting.
    #
    # IT CLASSIFIES BEFORE DESTROYING and therefore PRESERVES a lane that still holds work - a stranded
    # review whose merge conflicted, or an interrupt between reviews. That is the shared spec-R5.5 gate's
    # decision, not a second classifier: `teardown_isolation_worktree`'s own docstring forbids calling it
    # on a lane holding work, and force-removing a stranded review's lane would turn a recoverable
    # stranding into destroyed work.
    #
    # PLACED AFTER THE LOOP AND BEFORE THE REPORT so the report renders the retirement's outcome; and it
    # is IDEMPOTENT, so wiring it into a second exit path later cannot double-retire.
    with contextlib.suppress(Exception):
        runner_shared.retire_review_sweep_lane(
            Path(state["repo"]), run_dir, state, save_state=save_state
        )
        state = load_state(run_dir)
    with contextlib.suppress(Exception):
        runner_shared.reclaim_run_lanes(Path(state["repo"]), run_dir, state)
        save_state(run_dir, state)
        state = load_state(run_dir)
    write_report(run_dir, state)
    pal = Palette(should_color(sys.stdout), use_unicode=should_unicode(sys.stdout))
    exit_reason = None
    if wind_down is not None:
        exit_reason = f"STOPPED (Level {wind_down.level}: {runner_stop.LEVEL_NAMES.get(wind_down.level, 'wind-down')})"
    elif stopped_at_checkpoint:
        exit_reason = "STOPPED (at checkpoint)"
    elif state.get("runaway_escalation"):
        esc = state["runaway_escalation"]
        p = esc.get("parked", 0)
        d = esc.get("dispatched", 0)
        r = esc.get("ratio", 0.0)
        exit_reason = (
            f"RUNAWAY ESCALATION ({p} of {d} dispatched items parked, ratio {r:.2f})"
        )
    if exit_reason:
        state["exit_reason"] = exit_reason
        save_state(run_dir, state)
    with contextlib.suppress(Exception):
        from agent_workflows.notify import core as notify_core

        notify_core.dispatch_checkpoint(
            run_dir, state, Path(state.get("repo") or Path.cwd())
        )
    with contextlib.suppress(Exception):
        from agent_workflows.notify import telegram as notify_telegram

        notify_telegram.stop_receiver()
    print(
        render_run_summary_table(
            state,
            run_dir,
            tracker=tracker,
            pal=pal,
            exit_reason=exit_reason,
            driver_label="opencode",
            use_unicode=should_unicode(sys.stdout),
        )
    )
    in_queue_id6s = [
        str(it["id6"])
        for it in state.get("queue", [])
        if isinstance(it, dict) and it.get("id6")
    ]
    # specvis st5klo E-03: the PRIMARY end-of-run site. Sited with the summary table rather than on a
    # new surface, because this is the block an operator already reads at exit; a spec rewrite reported
    # anywhere else would be as easy to miss as it was when the only report was pre-dispatch. NOT
    # `partial`: this path runs after the queue drained normally.
    report_run_spec_edits(state)
    report_driver_committed_reviews(state)
    report_discarded_user_config(run_dir)
    report_discarded_aw_home(run_dir)
    # runnoop Order 03 (`bsc457`) E-03: THE CLOSING DISPOSITION SUMMARY, printed UNCONDITIONALLY,
    # INCLUDING for a run that acted on nothing - which is precisely the case that printed no answer
    # at all. Measured (backlog `em0z50`): `aw oc run wtiso` matched 8 plans, acted on none, and the
    # closing words an operator reacted to were `No OpenCode session was captured for this run.`
    # beneath a table reading `Outcome: COMPLETED` at 100%.
    #
    # UNCONDITIONAL FOLLOWS THE ESTABLISHED PRECEDENT rather than inventing a rule: `announce_run_order`
    # prints the run order whether or not anything was reordered, and its docstring gives the reason
    # ("the order must be auditable in the log even when nothing was reordered"). The argument is
    # stronger at exit, because the zero-action case is exactly the one a conditional print would skip.
    #
    # AT THE END AND SELF-CONTAINED (the plan's OQ-01, resolved from the maintainer's four-place ruling
    # recorded in `r2i1b1`'s OQ-01): the block repeats its own counts and remedies rather than referring
    # upward to the table, because readers pipe this output through `head` or `tail`. The START side is
    # already satisfied by `announce_run_order`, and a start-side print could not carry dispositions
    # that do not exist yet.
    #
    # BEFORE the continuation footer deliberately: the footer is session-continuity plumbing, so the
    # answer to "what did this run do?" must not sit beneath it. The wording and the remedy table live
    # in the pure `run_selection_policy` module, never in a driver, and `refusal_of_item` is
    # `r2i1b1`'s ONE reader, so a recorded refusal's own remedy is SOURCED rather than duplicated here.
    for _summary_line in render_disposition_summary(
        state.get("queue", []),
        refusal_reader=refusal_of_item,
        in_queue_id6s=in_queue_id6s,
    ):
        print(_summary_line)
    if state.get("lanes_summary"):
        print(state["lanes_summary"])
    print(render_continuation_hint(state, run_dir))
    report_red_ci_warning(state)
    from agent_workflows import review_basis as _review_basis

    _review_basis.report_stale_bases(
        state.get("repo") or Path.cwd(),
        host="oc",
        run_id=str(state.get("run_id") or ""),
    )
    state["_summary_table_printed"] = True
    # bkclose (zhr6mc) E-06/E-07: the NORMAL-exit half of the shutdown report. `emit_shutdown_report`
    # is the SAME idempotent routine the signal handlers use, so the normal and signal paths cannot
    # drift apart, and whichever fires first suppresses the other. Ledger BEFORE print, so an
    # uncatchable kill still leaves the answer on disk.
    register_signal_report(run_dir, state)
    emit_shutdown_report()
    run_options = state.get("options") or {}
    print_final_statusline(
        state,
        run_dir,
        tracker=tracker,
        pal=pal,
        runner="opencode",
        model=run_options.get("model"),
        variant=run_options.get("variant"),
    )
    with contextlib.suppress(Exception):
        from agent_workflows import term as _term_bell

        _term_bell.ring_bell()
    with contextlib.suppress(Exception):
        from agent_workflows import tab_status as _tab_status

        _tab_status.mark_active_finished(
            state, paused=runner_shared.parked_question_count(state) > 0
        )
    # runstop 1qxuke (E-05): a DELIBERATE stop exits 0 without lying about the queue. The plain
    # predicate treats any non-success status, INCLUDING the `queued` items a level-1/2 stop
    # intentionally never started, as failure; spec A1/A4 require 0. The shared helper ignores
    # `queued` only when a stop was actually observed, and still returns nonzero if an item that RAN
    # failed. No item's status is rewritten to manufacture the 0 (spec R22).
    #
    # runstop foi1b3: a level-3 stop is equally DELIBERATE, so it takes the same contract. Its own
    # item is `interrupted`, which is NOT a success state, so the run still exits nonzero for it -
    # deliberately. Level 3 admits the turn did not finish; only the items it never STARTED are
    # excused, exactly as for levels 1-2.
    #
    # runnoop zz5yxq (E-02), question (2) of the classification at `runner_shared.SUCCESS_STATES`:
    # "did the run succeed overall?". THE BAR IS NOW PER-ITEM AND ACTION-AWARE. It used to hand the
    # raw statuses against `SUCCESS_STATES`, which contains `reviewed` - correctly, for a REVIEW pass.
    # But `action_for` routes a `reviewed` plan to `execute` while the queue builder freezes it as
    # queue status `reviewed` rather than `queued`, so such an item is NEVER DISPATCHED and was then
    # counted a success: measured, `aw oc run wtiso` with 8 `reviewed` plans captured no session, ran
    # 0 attempts, and exited 0 (backlog `em0z50`). `exit_code_statuses` projects each entry onto the
    # bar its OWN action earns before the shared predicate judges it, so a `reviewed` EXECUTE item
    # exits 1 while a `reviewed` REVIEW item still exits 0. NO STATUS IS REWRITTEN (spec R22) and
    # `queued` is passed through verbatim so the deliberate-stop concession above still applies.
    #
    # mh60nd/q32qeg: wire the exit code to spec 25kzda 5.6's run aggregate via `runner_shared.run_exit_code`.
    # `run_evidence.aggregate_run_exit` now decides the run's exit code from the higher-fidelity
    # `aggregated_run_items` projection, preserving the deliberate-stop concession and action-aware
    # success bar while making exit 3 reachable when a human gate stopped the run.
    return runner_shared.run_exit_code(
        state["queue"],
        stopped=wind_down is not None or stopped_at_checkpoint,
        state=state,
    )


# `locked_run` is now defined ONCE in `runner_shared` and reached through the thin wrapper above
# (hostdedup Order 01, `li44r9`). A SECOND definition used to sit here and SHADOWED that wrapper,
# which is why the anti-re-fork guard (`tests/test_runner_refork_guard.py`, deleted in `19313eed`; no
# live guard currently covers locked_run) asserted one definition per host rather than merely that a
# wrapper exists: the wrapper existed and was unreachable.


# rununify 04 (`tx6q0h`): one-line wrappers over the shared definitions. The argv tokens and the
# host product name are DATA in `runner_shared.OC_HOST_LABELS`, not a second copy of the logic.
def _detect_driver_command() -> str:
    return runner_shared.detect_driver_command(labels=runner_shared.OC_HOST_LABELS)


def render_continuation_hint(
    state: dict[str, Any],
    run_dir: Path,
    driver_cmd: str | None = None,
) -> str:
    return runner_shared.render_continuation_hint(
        state, run_dir, driver_cmd, labels=runner_shared.OC_HOST_LABELS
    )


def _add_output_mode_flags(
    sub_parser: argparse.ArgumentParser,
    verbosity_default: int | None = 0,
) -> None:
    """A THIN WRAPPER over the ONE definition in `runner_shared`, supplying THIS host's help text.

    The two host copies were 6 `ast.unparse` code lines each and differed in nothing but two help
    strings, so the body moved and the strings stayed (`hostdedup` residue, 2026-09-23). `--help`
    renders byte-identically to before: this host keeps the `--raw` "(legacy behavior)" parenthetical
    and its own `-vv` sentence about diff hunks and diagnostics.
    """
    runner_shared.add_output_mode_flags(
        sub_parser,
        verbosity_default=verbosity_default,
        raw_help="Stream the child agent's raw JSON events verbatim (legacy behavior)",
        verbose_help=(
            "Increase live stream detail: -v also shows reads and searches (with line ranges "
            "and hit counts), -vv also shows diff hunks and diagnostics. Ignored under --raw/--quiet."
        ),
    )


# rununify 02 (`818uru`) E-06: one-line wrapper over the shared `print_status`, supplying THIS host's
# label. `print_status` is the ONE symbol of the 34 that was not AST-identical across the runners: the
# two bodies were identical EXCEPT for the literal `driver_label="opencode"`. So the host string is a
# parameter and each driver binds its own; the rendered output is byte-identical to before.
def print_status(run_dir: Path) -> None:
    runner_shared.print_status(run_dir, driver_label="opencode")


def print_launch_identity(run_dir: Path) -> None:
    """Print the run's frozen launch identity beneath the status table (E-03).

    A SEPARATE function rather than a line inside `print_status`, deliberately: `test_runner_shared`
    asserts that each host's `print_status` renders BYTE-IDENTICALLY to the shared definition it wraps
    (measured: adding the line there fails with "oc_runipd.print_status diverged from the shared
    definition"). That parity guard exists so the two runners' status output cannot drift, so the
    profile line is emitted by the CALL SITES that want it instead of by the wrapper.

    OpenCode-specific on purpose: `--variant` is an OpenCode flag and the Agy runner has no typed
    equivalent yet, which this plan explicitly defers. `--json` status is untouched, since it dumps
    `state.json` verbatim and already carries `options.launch_profile`.
    """

    try:
        print(f"Launch: {render_launch_identity(load_state(run_dir))}")
    except Exception:
        # Never let a status read fail over a cosmetic line; the table is the contract.
        pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="runipd",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""Autonomous OpenCode driver for Implementation Plan Documents (IPDs).

Drives pre-execution plan reviews for to-review IPDs and full non-interactive
execution for approved IPDs, persisting durable run state, session logs,
prompts, decisions, and outcomes under `.aw/records/runs/<run-id>/`.

SELECTOR TYPES:
  - id6:      6-character unique ID (e.g. 'pr2nd0', '5ahblp')
  - setid:    IPD Set identifier (e.g. 'ipdrunner', 'execset')
  - filename: Path or filename of an IPD file (e.g. '.aw/records/plans/pending/...ipd.md')
  - reviews:  Every IPD whose next legal action is review, swept in one shared session
              and one shared isolated worktree (so the sweep never writes to the shared
              checkout; each review lands as one merge).
              Spelled 'reviews', 'review', or 'to-review'. Selects IPDs only; specs and
              backlog items are not reachable by any selector yet. Matching nothing is a
              success and exits 0, because a repository with nothing awaiting review is
              the healthy state. 'aw oc review' is the spelled form of this sweep.
              A COMPLETE 'draft' is in this sweep only with --allow-drafts (the draft
              admission gate); an INCOMPLETE draft is never admitted, by any flag.
  - all:      Every actionable pending IPD in the repository

AUTOMATIC STATUS ROUTING:
  - to-review: Runs OpenCode with `/plan-review <plan_path>` to review and improve the plan.
               All reviews in a run share the same OpenCode session for continuity, and
               they run in ONE shared isolated worktree, so no review writes to the shared
               checkout. Each review's plan edit and review record reach the main checkout
               together, as one merge, after its turn.
  - approved:  Executes the plan step-by-step according to the execution runbook.

RED-CI GATE:
  A prominent warning banner is printed at run start and again at run end when
  the saved checkup record shows CI has not passed in `ci_checkup_interval_commits`
  commits, unless every queued item belongs to an exempt Set (`ci_red_exempt_sets`).
  An explicit reason can also be supplied via `--allow-red-ci "<why>"`.

LAUNCH IDENTITY (model / variant / agent):
  Give it directly, or name a saved profile with the `as` clause:

    aw oc run SELECTOR --model google/gemini-3.7-flash --variant high
    aw oc run as gem SELECTOR

  The `as <profile>` clause is POSITIONAL: it must come first, immediately after
  `run` (or `start`), and the very next token is always the profile name. So a
  profile may safely be named `status` or `all` without shadowing a command, and a
  profile-like token WITHOUT `as` is still just a selector.
  Manage profiles with `aw oc profile`.

  Precedence is per field, highest first:
    explicit --model/--variant/--agent  >  the named profile  >  the configured
    default profile for this runner  >  OpenCode's own default (no argument passed)
  So `--variant high` on top of a profile overrides ONLY the variant and keeps the
  profile's model.

  The resolution is FROZEN when the run is created and recorded in state.json
  (`options.launch_profile`, with per-field provenance). Every turn of the run,
  including the independent verifier turn and every resumed turn, uses that frozen
  identity; editing or deleting the profile afterwards cannot change a run in flight.

  To use the LITERAL selector `as`, end the options first: `aw oc run -- as`.
""",
        epilog="""EXAMPLES:
  # Review EVERYTHING awaiting review, in one shared session (the review sweep).
  # Spelled 'reviews', 'review', or 'to-review'; 'aw oc review' is the same command:
  runipd reviews

  # Review a single pending plan:
  runipd pr2nd0

  # Review all to-review plans in a set using an existing session:
  runipd ipdrunner --session <session_id>

  # Execute an approved plan:
  runipd 5ahblp

  # Execute using a saved launch profile (model + variant + agent):
  runipd as gem 5ahblp

  # Same launch, spelled out directly:
  runipd 5ahblp --model google/gemini-3.7-flash --variant high

  # Execute multiple sets and plans in sequence:
  runipd v6zie5 unifyfileio ipdgates execset

  # Resume an interrupted run:
  runipd resume run-20260824T150827Z-2301181

  # Check status of a run:
  runipd status run-20260824T150827Z-2301181
""",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    # stopdisc (`wqq8ua`) E-04: the run-level help matched NOTHING for stop, interrupt or ctrl
    # (measured), so an operator reading the command that STARTS a run was never told that graceful
    # stopping exists. The note POINTS AT the `stop` verb rather than restating its per-level help,
    # which `STOP_VERB_DESCRIPTION` and `STOP_LEVEL_FLAG_HELP` already do well (P8); a second copy
    # would drift, and the drift is the cost. The text is `runner_stop`'s, so both hosts and both
    # verbs say the same thing. It contains newlines and an indented command, which is why BOTH
    # parsers below need `RawDescriptionHelpFormatter`.
    _stopping_note = runner_stop.stop_run_help_note(_detect_driver_command())

    start = sub.add_parser(
        "start",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Create a run and execute its queue (default)",
        description="Create a durable queue of IPDs and execute or review them.\n\n"
        + _stopping_note,
    )
    start.add_argument(
        "selectors",
        nargs="+",
        help="One or more target selectors: id6 (e.g. 5ahblp), setid (e.g. execset), plan "
        "filenames/paths, 'reviews' (alias 'review'/'to-review'; every IPD whose next legal "
        "action is review, IPDs only), or 'all'",
    )
    start.add_argument(
        "--repo",
        default=".",
        help="Target Git repository root (default: current directory)",
    )
    start.add_argument(
        "--session",
        help="OpenCode session ID to attach/reuse across turns for multi-plan continuity",
    )
    start.add_argument(
        "--manifest",
        default=None,
        help="Optional pre-compiled driver manifest JSON (auto-discovered from repository if omitted)",
    )
    start.add_argument(
        "--runbook",
        default=None,
        help="Optional custom driver execution runbook Markdown (uses repo default if omitted)",
    )
    start.add_argument(
        "--run-id",
        help="Explicit unique run ID (default: auto-generated timestamped ID)",
    )
    start.add_argument(
        "--opencode",
        default="opencode",
        help="OpenCode executable name/path (default: 'opencode')",
    )
    start.add_argument(
        "--model",
        help="Exact provider/model identifier for OpenCode (e.g. 'anthropic/claude-3-7-sonnet'). "
        "Overrides the model of a profile named with 'as', leaving its other fields intact",
    )
    start.add_argument(
        "--variant",
        help="Model variant / reasoning effort for OpenCode (e.g. 'high', 'medium', 'low', "
        "'minimal'). Overrides only the variant of a profile named with 'as'",
    )
    start.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Model variant / reasoning effort used ONLY for review turns (e.g. 'medium', 'low', "
        "'high'). Overrides --variant and profile variant on review items while keeping execute "
        "turns unchanged",
    )
    start.add_argument(
        "--agent",
        nargs="?",
        const=True,
        default=None,
        help="Primary OpenCode agent name. Overrides only the agent of a profile named with 'as' (or emit aw.agent/v1 JSONL when passed bare)",
    )
    start.add_argument(
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit machine-readable output (aw.agent/v1 JSONL)",
    )
    # runprofile-06 (`kgpptv`) E-02: WHICH profile verifies, never WHETHER verification happens
    # (that is `--validate`). Takes a profile NAME, not a model: a reference reuses a whole
    # validated profile (its variant and agent too), and an inline model would be the first field
    # to escape the schema's own validation.
    start.add_argument(
        "--verify-with",
        dest="verify_with",
        default=None,
        metavar="PROFILE",
        help="Name the runner profile the INDEPENDENT VERIFIER turn launches with, so a run can "
        "execute with one model and be verified by another. Overrides a profile's own "
        "'verify_with' and the store's 'defaults.verify_with'. Omitted (the default) means the "
        "verifier reuses the executor's launch, exactly as before. This says WHICH profile "
        "verifies, not WHETHER verification runs (that is --validate). OpenCode host only.",
    )
    start.add_argument(
        "--auto",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable OpenCode auto mode",
    )
    start.add_argument(
        "--prepare-only",
        action="store_true",
        help="Create and display the durable queue without launching OpenCode",
    )
    # revsweep 76gsmv E-03: the flag `aw oc review` expands to (spec 25kzda 2.1). It NARROWS, never
    # widens: `--action review` refuses any selected item whose next legal action is not review,
    # BEFORE the queue is frozen, so the word "review" can never execute a plan. `plan` is also
    # implemented (for approved specs, implementing specs with uncited non-deferred TRACE IDs, or
    # open backlog items); `execute` is registered for grammar parity and refused honestly.
    start.add_argument(
        "--action",
        choices=ACTION_CHOICES,
        default=None,
        help="Require a specific action for every selected item. 'review' and 'plan' are "
        "implemented. 'review' refuses the run if any selected item's next legal action is not "
        "review, so it can never execute a plan (this is what 'aw oc review' expands to). 'plan' "
        "refuses the run if any selected item's next legal action is not plan (approved specs, "
        "implementing specs with uncited non-deferred TRACE IDs, or open backlog items). 'execute' "
        "is accepted by the grammar and refused as not yet implemented.",
    )
    start.add_argument(
        "-y",
        "--yes",
        dest="yes",
        action="store_true",
        default=False,
        help="confirm a re-review of a reviewed or approved plan named with --action review; approval is withdrawn and must be given again",
    )
    start.add_argument(
        "--stall-timeout",
        type=float,
        default=DEFAULT_STALL_TIMEOUT,
        help=(
            "Timeout in seconds with no observed PROGRESS from the child agent before "
            "terminating. Progress counts events on the child's stdout AND best-effort "
            "subagent activity from opencode's own log, so a turn working inside a "
            "subagent is not killed for a quiet stdout (default: 1800; 0 to disable)"
        ),
    )
    # runflags-01 (`uyeko5`) E-01..E-07: spec `25kzda` 2.1's EIGHT policy flags, registered from the
    # SHARED table so the two hosts cannot declare seven of them and then drift on the eighth - which
    # is exactly what happened to `--full-auto`, whose default was `False` here and `True` on agy
    # until E-07 normalized it. `--full-auto` is included in the table, so it is NO LONGER declared
    # by hand here; its help text and `BooleanOptionalAction` moved into `RUN_POLICY_FLAGS` unchanged.
    runner_shared.register_run_policy_flags(start)
    runner_shared.add_run_label_flags(start)
    start.add_argument(
        "--validate",
        "--verify",
        "--audit",
        dest="validate",
        action=runner_shared.RecordingBooleanOptionalAction,
        # hostdefault-02 (`ybkmzp`) E-03: `None`, NOT `False`, matching this driver's `resume` parser
        # which has always shipped `default=None` for exactly this reason. The flag is a genuine
        # TRI-STATE now: `None` means the operator said nothing, which falls THROUGH to the
        # runner-profile store's per-model choice, while an explicit `--no-validate` is a decision
        # that wins over every stored tier. With `default=False` those two cases are
        # indistinguishable, so a stored `validate: true` could never take effect.
        #
        # THE EFFECTIVE DEFAULT IS UNCHANGED: with nothing configured, tier 4 is
        # `RUNNER_REGISTRY["oc"].validate_default`, which is `False`, so a bare invocation still does
        # NOT verify. Only the mechanism moved, from a parser default to the resolver's bottom tier.
        default=None,
        help="Run the turn-2 independent clean-session verification of executed plans (default: the "
        "runner-profile store's per-model choice, which on this host resolves to false when nothing "
        "is configured; pass --validate to enable for this run)",
    )
    start.add_argument(
        "--no-self-finalize",
        dest="self_finalize",
        action="store_false",
        default=True,
        help="Do not run 'aw ipd begin' before / 'aw ipd finalize' after each verified execute "
        "turn (the agent must move the plan itself). Default: the driver self-finalizes.",
    )
    start.add_argument(
        "--no-isolate-worktree",
        dest="isolate_worktree",
        action="store_false",
        default=None,
        help="Do not isolate turns in git worktrees; run in the main tree instead "
        "(overrides run.isolate_worktree in project policy). Default: follow repository policy "
        "(both isolated if unset).",
    )
    start.add_argument(
        "--max-items-per-session",
        type=int,
        default=4,
        metavar="N",
        help="Maximum consecutive non-isolated turns per session before starting a fresh session (default: 4; 0 to disable rotation)",
    )
    _add_output_mode_flags(start)

    resume = sub.add_parser(
        "resume",
        # stopdisc (`wqq8ua`) E-04 / DECISION 03-wqq8ua-D3: `RawDescriptionHelpFormatter` ADDED here.
        # `start` above has always had it; `resume` did not, and argparse's DEFAULT formatter REFLOWS a
        # description, so the stopping paragraph below would collapse onto one line with its indented
        # command inlined (reproduced with a minimal argparse case at execution time). The keyword is
        # behavior-neutral for PARSING - argparse consults `formatter_class` only when formatting
        # usage/help - and it makes `start` and `resume` render their help the same way, which is what
        # an operator comparing the two verbs expects.
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Resume an existing run",
        description="Resume an interrupted run or retry incomplete items in recovery mode.\n\n"
        + _stopping_note,
    )
    resume.add_argument(
        "run_id",
        help="Run ID (e.g. 'run-20260824T150827Z-2301181') or state directory path",
    )
    resume.add_argument("--repo", default=".", help="Target Git repository root")
    resume.add_argument(
        "--session",
        help="Override or attach OpenCode session ID for resuming turns",
    )
    resume.add_argument(
        "--retry-incomplete",
        action="store_true",
        help="Retry interrupted, partial, failed, or blocked items in recovery mode",
    )
    resume.add_argument(
        "--reconcile",
        dest="reconcile_ids",
        action="append",
        default=[],
        metavar="ID6",
        help=(
            "Acknowledge an indeterminate (level-4 force-stopped) item by id6 after "
            "inspecting git/lane state so resume can requeue it (repeatable; spec c4gd2h R19)"
        ),
    )
    resume.add_argument(
        "--stall-timeout",
        type=float,
        default=None,
        help=(
            "Override timeout in seconds with no observed progress from the child agent "
            "(stdout events or best-effort subagent activity; default: 600; 0 to disable)"
        ),
    )
    # runflags-01 (`uyeko5`) E-06: the same eight flags on `resume`, every one with `default=None`.
    # That is the SHIPPED `--full-auto` pattern and it is what makes an OMITTED flag preserve the
    # frozen value: with `default=False`, resume could not tell "the operator passed `--no-X`" from
    # "the operator passed nothing" and would clobber frozen policy on every resume.
    # `--retry-budget` is registered here too although it is REFUSED (spec `25kzda` Section 2.1 freezes it), because
    # refusing it needs argparse to accept it first; otherwise the operator is told the flag does not
    # exist instead of being told the frozen value cannot change.
    runner_shared.register_run_policy_flags(resume, resume=True)
    resume.add_argument(
        "--agent",
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit machine-readable output (aw.agent/v1 JSONL)",
    )
    resume.add_argument(
        "--validate",
        "--verify",
        "--audit",
        dest="validate",
        action=runner_shared.RecordingBooleanOptionalAction,
        default=None,
        help="Override turn-2 independent verification of executed plans",
    )
    resume.add_argument(
        "--max-items-per-session",
        type=int,
        default=None,
        metavar="N",
        help="Override maximum consecutive non-isolated turns per session before starting a fresh session",
    )
    resume.add_argument(
        "--opencode",
        default=None,
        help="Override OpenCode executable name/path for resumed turns",
    )
    resume.add_argument(
        "--model",
        default=None,
        help="Override provider/model identifier for resumed OpenCode turns (clears incompatible saved sessions)",
    )
    resume.add_argument(
        "--variant",
        default=None,
        help="Override model variant / reasoning effort for OpenCode",
    )
    resume.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Override model variant / reasoning effort used ONLY for resumed review turns",
    )
    # runprofile-06 (`kgpptv`) E-02: registered with `default=None` so an OMITTED flag can never
    # clobber the frozen verifier launch, which is the `--full-auto`/`--retry-budget` pattern. When
    # it IS passed, it is REFUSED (see the refusal below), for the same reason `as <profile>` is
    # refused on resume: honoring a profile NAME requires re-reading `runner-profiles.json`, and
    # `3cm15q` E-04 forbids a resume from re-resolving it. Registered anyway because refusing needs
    # argparse to accept the flag first; otherwise the operator is told the flag does not exist
    # instead of being told the frozen value cannot change (DECISION 06-kgpptv-D5).
    resume.add_argument(
        "--verify-with",
        dest="verify_with",
        default=None,
        metavar="PROFILE",
        help="Refused on resume: the verifier launch is frozen when the run is created, because "
        "honoring a profile name here would mean re-reading runner-profiles.json. Omit it and the "
        "frozen value is used; start a new run to verify with a different profile.",
    )
    _add_output_mode_flags(resume, verbosity_default=None)

    status = sub.add_parser(
        "status",
        help="Show status of an existing run",
        description="Inspect queue positions, attempt counts, actions, and statuses for a run.",
    )
    status.add_argument("run_id", help="Run ID or state directory path")
    status.add_argument("--repo", default=".", help="Target Git repository root")
    status.add_argument(
        "--json",
        action="store_true",
        help="Output the full state.json payload as JSON (for tooling/CI)",
    )

    report = sub.add_parser(
        "report",
        help="Regenerate and print execution report path",
        description="Rebuild execution-report.md from latest state and print its file path.",
    )
    report.add_argument("run_id", help="Run ID or state directory path")
    report.add_argument("--repo", default=".", help="Target Git repository root")

    # runstop 71vjbn (E-03, spec R14/R15): the OUT-OF-BAND stop verb, declared through the SHARED
    # helper so both drivers expose the SAME verb rather than two that merely agree today
    # (orchestrator CID-3). It is declared on THIS parser, where `start` already lives, and NOT on
    # `cli.py`'s `oc` group, because `aw oc run` forwards `argparse.REMAINDER` verbatim to this
    # `main` - re-declaring the flags there would drift and would bypass the implicit-start shim that
    # lives in `main()` rather than here.
    runner_stop.add_stop_parser(sub, command=_detect_driver_command())

    # integpath-04 (`rl67b0`) E-02: the OUT-OF-BAND `integrate` verb, declared through the SHARED
    # helper for exactly the reason `stop` is (orchestrator CID-3: a verb must not exist on one host
    # only, and its help text must not drift between them). Declared on THIS parser, where `start`
    # already lives, because `aw oc run` forwards `argparse.REMAINDER` verbatim here; `cli.py` carries
    # a THIN host-noun alias (`aw oc integrate`) that rewrites argv into this same subcommand, and
    # nothing else.
    runner_shared.add_integrate_parser(sub, command=_detect_driver_command())

    # reverify-01 (`mp289j`) E-05: the OUT-OF-BAND `audit` verb, declared through the SHARED helper
    # for the same reason `stop` and `integrate` are (a verb must not exist on one host only, and its
    # help text must not drift between them), and on THIS parser because `aw oc run` forwards
    # `argparse.REMAINDER` verbatim to this `main`. Like those two it MUST also appear in the
    # implicit-start shim's subcommand set below, or `audit <id6>` launches a RUN with `audit` as a
    # selector.
    runner_shared.add_audit_parser(sub, command=_detect_driver_command())

    return parser


def handle_integrate_command(args: argparse.Namespace) -> int:
    """Execute the `integrate` verb: re-attempt integration for one verified lane, NO agent turn.

    Thin wrapper over runner_shared.handle_integrate_command (baskrx `9oj6t2`).
    """
    return runner_shared.handle_integrate_command(
        args, integrate=integrate_lane_branch, suite_check=run_suite_check
    )


def handle_audit_command(args: argparse.Namespace) -> int:
    """Execute the `audit` verb: ONE fresh-session independent opinion on an already-executed plan.

    reverify-01 (`mp289j`) E-05. This is the host binding; the two DECISIONS that are not
    host-specific live in `runner_shared` and are shared by construction: which plan is auditable and
    what it can be diffed against (`plan_audit_target`), and the prompt itself
    (`build_verifier_prompt(..., audit=True)`).

    NO SECOND VERIFIER, which is backlog `7u9kbm`'s hard constraint and `wlxkoz`'s argument against a
    second completion checker. This function composes NO prompt text of its own: it calls the SAME
    `build_verifier_prompt` the in-run turn calls, with `audit=True`, and launches it through the SAME
    `run_opencode` with the SAME `use_verifier_launch=True` the in-run verifier uses, so the verifier's
    configured model/variant/agent profile applies here too without a second resolution path.

    WHAT IT DELIBERATELY DOES NOT DO, since each omission is a design decision rather than a gap:

      * It mints a run directory but builds NO QUEUE and takes NO run lock. There is exactly one turn
        and no ordering to own, so `initialize_run` (selector expansion, dependency preflight, the
        mixed-type gate, the orchestrator coverage gate) would be machinery with nothing to decide.
        `stop` and `integrate` are the precedent for an out-of-band verb that touches no queue.
      * It performs NO LIFECYCLE TRANSITION and calls neither `aw ipd begin` nor `aw ipd finalize`.
        The subject plan is already terminal; a transition is exactly what OQ-05 forbids.
      * It does NOT INTEGRATE the lane. An audit's job is to form an opinion, and any CODE fix it makes
        is a fix behind a finished plan, which must be reviewed on its own merits rather than
        auto-merged by the verb that asked for it. The lane and its commits are reported by path so an
        operator can inspect, then `aw oc run integrate <id6>` or merge by hand.

    EXIT CONTRACT, matching `integrate`: 0 when the audit turn ran and wrote a verdict, 1 when the
    request was refused (no plan, not executed) or the turn produced no verdict, 2 for a driver error.
    """

    repo = Path(getattr(args, "repo", ".") or ".").resolve()
    id6 = str(getattr(args, "id6", "") or "")
    pal = Palette(should_color(sys.stdout))

    target = runner_shared.plan_audit_target(
        repo, id6, base=getattr(args, "base", None)
    )
    if target.refusal:
        print(f"audit refused ({target.refusal}): {target.reason}", file=sys.stderr)
        return 1

    run_id, run_dir = _fresh_audit_run_dir(repo)
    # ALL THREE, and `sessions/` is not optional decoration: `run_opencode` opens the attempt log with
    # `log_path.open("w")` and does NOT create its parent, so omitting it raises FileNotFoundError at
    # the moment of launch, after the prompt has been written and (with isolation on) after a lane has
    # been allocated. Measured while wiring this verb end to end.
    for sub in ("outcomes", "prompts", "sessions"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    # A MINIMAL STATE, written for the same reason a queued run writes one: the verdict must be
    # readable afterwards by somebody who did not watch the terminal. `action` is `audit` so
    # `aw runs` and the analytics reader can tell this apart from an execute or review turn rather
    # than mis-attributing its cost to an execution.
    item: dict[str, Any] = {
        "position": 1,
        "id6": target.id6,
        "setid": target.setid or "audit",
        "file": str(target.plan_path.relative_to(repo))
        if target.plan_path.is_relative_to(repo)
        else str(target.plan_path),
        "configured_file": "",
        "action": "audit",
        "status": "pending",
        "attempts": [],
    }
    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": runner_shared.utc_now(),
        "kind": "audit",
        "queue": [item],
        "options": {
            "opencode": getattr(args, "opencode", "opencode") or "opencode",
            "auto": True,
            # The audit reuses the VERIFIER launch profile when one is configured, which is the
            # point: the operator who configured a stronger checker for turn 2 wants it here too.
            **_audit_launch_options(args),
        },
        "audit": {
            "plan": item["file"],
            "diff_basis": target.basis,
            "diff_basis_detail": target.basis_detail,
        },
    }
    runner_shared.atomic_write_json(run_dir / "state.json", state)

    prompt = build_verifier_prompt(
        item,
        state,
        run_dir,
        target.plan_path,
        audit=True,
        diff_basis=target.basis_detail,
    )

    handle = None
    work_dir: str | None = None
    if getattr(args, "isolate_worktree", True):
        # THE SAME `worktree_lease` EVERY EXECUTE TURN USES, not a second isolation path. OQ-04 is
        # recorded resolved as "do NOT run it in the shared primary checkout", and isolation is
        # already the default for execute turns on both hosts, so a lane here is the consistent
        # choice rather than a novel one.
        try:
            handle = runner_shared.allocate_isolation_worktree(repo, f"audit-{id6}")
            work_dir = str(handle.path)
        except Exception as exc:
            print(
                f"audit: could not allocate an isolated worktree ({exc}); refusing rather than "
                f"running in the shared checkout, which other agents may be using. Pass "
                f"--no-isolate-worktree to override deliberately.",
                file=sys.stderr,
            )
            return 1

    prompt_path = runner_shared.write_prompt(run_dir, item, prompt, 1, suffix="audit")
    print(pal(f"Audit run: {run_id}", "cyan"))
    print(f"  plan:  {item['file']}")
    print(f"  basis: {target.basis}")
    print(
        f"  tree:  {work_dir or 'the shared primary checkout (--no-isolate-worktree)'}"
    )

    verdict_path = run_dir / "outcomes" / f"01-{target.id6}-verification.json"
    try:
        rc, _session, log_path, _argv = run_opencode(
            state,
            run_dir,
            item,
            target.plan_path,
            prompt_path,
            1,
            fresh_session=True,
            log_suffix="audit",
            label_suffix="audit",
            work_dir=work_dir,
            use_verifier_launch=True,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )
    finally:
        # THE LANE IS NEVER TORN DOWN HERE, even on an exception, and that is deliberate:
        # `teardown_isolation_worktree` is documented as destructive and safe only on a lane holding
        # NO work, and an audit that fixed code in scope holds exactly that work. Preserving it is the
        # same choice `reclaim_lanes_on_interrupt` makes for an interrupted execute lane.
        if handle is not None:
            print(f"  lane preserved: {handle.branch} at {handle.path}")

    verdict: dict[str, Any] | None = None
    for candidate in (
        verdict_path,
        (Path(work_dir) / verdict_path.relative_to(repo))
        if work_dir and verdict_path.is_relative_to(repo)
        else None,
    ):
        if candidate is not None and candidate.is_file():
            try:
                verdict = json.loads(candidate.read_text(encoding="utf-8"))
                break
            except (OSError, json.JSONDecodeError):
                continue

    item["attempts"].append(
        {
            "attempt": 1,
            "exit_code": rc,
            "log": str(log_path),
            "verdict": (verdict or {}).get("verdict", ""),
        }
    )
    item["status"] = "audited" if verdict else "no-verdict"
    state["audit"]["verdict"] = verdict or {}
    state["audit"]["lane"] = (
        {"branch": handle.branch, "path": str(handle.path)} if handle else None
    )
    runner_shared.atomic_write_json(run_dir / "state.json", state)

    if not verdict:
        print(
            f"audit: the turn exited {rc} but wrote no verdict to {verdict_path}. The session log is "
            f"at {log_path}; nothing about the audited plan changed.",
            file=sys.stderr,
        )
        return 1

    print(pal(f"  verdict: {verdict.get('verdict', '?')}", "cyan"))
    print(f"  summary: {verdict.get('summary', '')}")
    filed = verdict.get("findings_filed") or []
    if filed:
        print(f"  findings filed: {', '.join(str(f) for f in filed)}")
    print(f"  full verdict: {verdict_path}")
    return 0


def _fresh_audit_run_dir(repo: Path) -> tuple[str, Path]:
    """A run directory that does NOT already exist, returned as ``(run_id, path)``.

    reverify-01 (`mp289j`) E-03, runidcollide (`6mdtnu`) E-03. THIS SEAM EXISTS BECAUSE
    `new_run_id` ALONE IS NOT ENOUGH, which was measured while writing this verb's own tests: the id
    is `run-<UTC seconds>-<pid>`, so two invocations from ONE shell inside the SAME second produce the
    IDENTICAL id (`{new_run_id(), new_run_id()}` had length 1). A second opinion cannot erase the
    first, and two verdicts sharing a directory would overwrite each other.

    THE GUARANTEE IS STRUCTURAL rather than probabilistic: the base id is suffixed `-2`, `-3` ...
    until the path is free, using `mkdir` itself via `exist_ok=False` as the atomic reservation test.
    Lifted into :func:`runner_shared.mint_run_dir` so every runner and queued execution inherits it;
    this wrapper delegates to the shared helper while preserving the named seam spec `i4gpto` R-7
    requires.
    """
    return runner_shared.mint_run_dir(repo)


def _audit_launch_options(args: argparse.Namespace) -> dict[str, Any]:
    """The launch identity for an audit turn, resolved from the runner-profile store.

    SEPARATE FROM `handle_audit_command` so the resolution is testable without launching anything.

    It asks for the VERIFIER launch (`resolve_launch_pair`'s second element) and falls back to the
    ordinary one, because an audit IS a verification turn: an operator who configured
    `--verify-with opus` did so precisely to have a stronger checker read finished work, and this verb
    is that same request made after the fact. When no verifier profile is configured the keys are
    absent entirely, which is the same shape a run created without one has, so `run_opencode`'s argv is
    byte-identical to an ordinary turn's.
    """

    try:
        resolved_launch, resolved_verify = resolve_launch_pair(args)
    except Exception:
        return {}
    options: dict[str, Any] = {
        "model": resolved_launch.model,
        "variant": resolved_launch.variant,
        "agent": resolved_launch.agent,
    }
    if resolved_verify is not None:
        options.update(
            {
                "verify_model": resolved_verify.model,
                "verify_variant": resolved_verify.variant,
                "verify_agent": resolved_verify.agent,
                "verify_launch_profile": launch_profile_record(resolved_verify),
            }
        )
    return options


def handle_stop_command(args: argparse.Namespace) -> int:
    """Execute the `stop` verb: resolve the run, then apply the SHARED decision (spec R14/R17).

    hostdedup Order 01 (`li44r9`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`.
    This host supplies its OWN `resolve_run_dir` and its OWN labels; the labels matter because the stop
    record names the operator-facing driver command, and before the lift this body called
    `_detect_driver_command`, which IS the labels binding.
    """
    return runner_shared.handle_stop_command(
        args,
        labels=runner_shared.OC_HOST_LABELS,
        resolve_run_dir_fn=resolve_run_dir,
    )


def install_stop_triggers(run_dir: Path) -> dict[str, str]:
    """Install the SIGINT ladder and the SIGTERM handler for THIS run (runstop 71vjbn, spec R12/R13).

    hostdedup Order 01 (`li44r9`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full contract for the three-step Ctrl-C ladder, the SIGTERM replacement, and why
    the handler only RECORDS and never reaps. The labels are this host's own because the stop request
    names the operator-facing driver command.
    """
    return runner_shared.install_stop_triggers(
        run_dir, labels=runner_shared.OC_HOST_LABELS
    )


class ProfileClauseError(DriverError):
    """The `as PROFILE` clause was malformed (missing, repeated, or misplaced).

    A DriverError subclass so `main`'s existing handler renders it on stderr and exits 2 without a
    run directory ever being created; runprofile-03 (`3cm15q`) E-01/E-02 require a malformed
    invocation to cost the operator nothing durable.
    """


def extract_profile_clause(argv: list[str]) -> tuple[list[str], str | None]:
    """Split a FIXED `as PROFILE` clause off the front of a start argv (E-01).

    Returns `(argv_without_the_clause, profile_or_None)`. This is the whole grammar, and it is
    DELIBERATELY POSITIONAL rather than a scan for the word `as`:

      - `as` is recognized ONLY in the one fixed position, the token immediately after an implicit
        start (`aw oc run as gem SELECTOR`) or an explicit `start` (`aw oc run start as gem SEL`).
      - The token immediately after that `as` is ALWAYS the profile name, and every later token is a
        selector or option. So a profile may be named `status` or `--help` without shadowing
        anything, which is exactly the "alias named status" failure mode the plan's findings table
        requires protection against: no configured name can ever become a command, because the
        command position is decided BEFORE any configuration is read.
      - A profile-like token WITHOUT `as` stays a selector, so existing invocations are untouched.
      - A LITERAL `as` selector is reachable via the conventional end-of-options marker,
        `aw oc run -- as` (DECISION 18-3cm15q-D2). `--` also terminates the clause scan, so nothing
        after it is ever read as grammar.

    Raises :class:`ProfileClauseError` for a missing profile (`run as`), or for a repeated or
    misplaced clause (`run as gem as gem`, `run SEL as gem`), naming the exact usage. A MISPLACED
    clause must fail rather than be silently treated as a selector: `aw oc run 3cm15q as gem` looks
    like it requests a profile, and running it under the host default instead would launch the wrong
    model with no diagnostic at all.
    """

    usage = (
        "usage: aw oc run as <profile> [SELECTOR ...]   (the 'as' clause comes FIRST, "
        "immediately after 'run'/'start'; use 'aw oc run -- as' for a literal 'as' selector)"
    )

    # Only an explicit leading `start` is stepped over; `main` has not yet prepended one.
    head: list[str] = []
    rest = list(argv)
    if rest and rest[0] == "start":
        head.append(rest.pop(0))

    profile: str | None = None
    if rest and rest[0] == "as":
        if len(rest) < 2:
            raise ProfileClauseError(f"'as' requires a profile name. {usage}")
        candidate = rest[1]
        if candidate == "--":
            raise ProfileClauseError(f"'as' requires a profile name. {usage}")
        profile = candidate
        rest = rest[2:]

    # A SECOND or MISPLACED `as` anywhere in the remaining tokens is an error, not a selector. The
    # scan stops at `--`, which makes everything after it literal.
    for token in rest:
        if token == "--":
            break
        if token == "as":
            detail = (
                "the 'as' clause may appear only once"
                if profile is not None
                else "the 'as' clause must come FIRST, before any selector"
            )
            raise ProfileClauseError(f"misplaced 'as': {detail}. {usage}")

    return head + rest, profile


def main(argv: list[str] | None = None) -> int:
    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start()
    if argv is None:
        argv = sys.argv[1:]
    from agent_workflows import term as _term_stdio

    _term_stdio.ensure_encodable_stdio()

    # THE IMPLICIT-START SHIM. Any first token NOT in this set is treated as a selector and gets
    # `start` prepended. runstop 71vjbn (E-03): `"stop"` MUST be listed here. This shim lives in
    # `main()` and NOT in `build_parser()`, so adding the `stop` subparser alone does not cover it -
    # `stop <run-id> --now` would be rewritten to `start stop <run-id> --now`, i.e. it would LAUNCH a
    # run with the literal selector `stop`. That is a silent misfire in the exact opposite direction
    # of the operator's intent. Behavioral coverage asserting bare `stop` and `audit` are not rewritten
    # into `start` is driven through `main()` in `tests/test_runner_bare_verb_shim.py` (backlog `2ohbkj`).
    # KEEP THIS AS AN INLINE SET LITERAL. The inline literal is kept for symmetry with the agy twin and
    # because no test now constrains its form. The historical structural guard (`tests/test_runner_stop_triggers.py`),
    # which regexed `subcommands = \{(.*?)\}` in both drivers' sources, was a code pin deleted in `19313eed7`
    # that will not return under P16; lockstep of non-hazardous set tokens remains held by review.
    #
    # streamfmt (mm6wuz) E-05 / OQ-02 (resolved): `"-v"` and `"--version"` USED TO BE LISTED HERE and
    # were REMOVED. `-v` now means `--verbose` on `start` and `resume`, and while it sat in this set a
    # LEADING `-v` was treated as a subcommand and never prefixed with `start`, so `aw oc run -v SEL`
    # failed with `invalid choice: 'SEL'` while `aw oc run -vv SEL` (not in the set) failed
    # differently with `unrecognized arguments: -vv`. The reservation also guarded a `--version` flag
    # NEITHER driver registers (measured: `parse_args(["--version"])` exits 2 with
    # `unrecognized arguments`), so it protected nothing. If a real `--version` is ever added, add
    # BOTH tokens back to BOTH drivers together and give `--verbose` the long spelling only; the two
    # sets must stay IDENTICAL and lockstep is held by review.
    # integpath-04 (`rl67b0`) E-02: `"integrate"` MUST be listed here for the SAME measured reason
    # `stop` must: an unregistered first token is rewritten into `start <token>`, so
    # `integrate <id6>` would LAUNCH A RUN with `integrate` as a selector, which is the opposite of
    # the operator's intent and is silent. Added in lockstep with the agy twin. Bare `integrate` is
    # driven through the real `main` in `tests/test_oc_runipd.py` (e.g. `driver.main(["integrate", "mm6wuz"])`),
    # while bare `stop` and `audit` are driven through `main` in `tests/test_runner_bare_verb_shim.py`.
    # reverify-01 (`mp289j`) E-05: `"audit"` MUST be listed here for the SAME measured reason `stop`
    # and `integrate` must. An unregistered first token is rewritten into `start <token>`, so
    # `audit <id6>` would LAUNCH A RUN with `audit` as a selector - which for this verb is worse than
    # for the other two, because an operator asking for a cheap second opinion on FINISHED work would
    # instead pay for a full execution attempt against an already-executed plan. Bare `stop` and
    # `audit` are driven through `main()` in `tests/test_runner_bare_verb_shim.py` (backlog `2ohbkj`).
    subcommands = {
        "start",
        "resume",
        "status",
        "report",
        "stop",
        "integrate",
        "audit",
        "-h",
        "--help",
    }

    # runprofile-03 (`3cm15q`) E-01: strip the FIXED `as PROFILE` clause BEFORE the shim and before
    # argparse, because `as gem` is grammar rather than selectors and `start`'s `nargs="+"` would
    # otherwise swallow both tokens as selector names. Ordered FIRST so the clause is recognized in
    # the implicit form (`run as gem SEL`) as well as the explicit one (`run start as gem SEL`).
    # `resume`/`status`/`report`/`stop` never carry the clause: `extract_profile_clause` only
    # inspects the first token, which for those is the subcommand itself, so their routing is
    # untouched (asserted by test).
    # The clause is parsed OUTSIDE the big `try` below (that block needs `run_dir`, which does not
    # exist yet), so its refusal is rendered here: stderr + exit 2, the same contract every other
    # `DriverError` gets, rather than an uncaught traceback.
    profile_request: str | None = None
    if argv and (argv[0] not in subcommands or argv[0] == "start"):
        try:
            argv, profile_request = extract_profile_clause(argv)
        except ProfileClauseError as exc:
            print(f"runipd: {exc}", file=sys.stderr)
            return 2

    if argv and argv[0] not in subcommands:
        argv = ["start"] + argv
    elif not argv and profile_request is not None:
        # `run as gem` with no selector: argparse must see `start` so it reports the missing
        # selector in its own words rather than printing top-level help.
        argv = ["start"]

    parser = build_parser()
    args = parser.parse_args(argv)

    # runprofile-03 (`3cm15q`) E-01: carry the extracted clause on the namespace, so every downstream
    # consumer reads it from ONE place (`args.profile`) exactly as it reads `--model`/`--variant`.
    # Set unconditionally, including to None, so `getattr(args, "profile", None)` is never a silent
    # AttributeError-shaped default on the resume/status/report namespaces.
    # Only OVERWRITE when this invocation actually carried a clause. A namespace that already supplies
    # a profile (a future parser-declared `--profile`, or a caller building its own namespace) must not
    # be silently cleared to None, which would make the refusal below unreachable.
    if profile_request is not None or not getattr(args, "profile", None):
        setattr(args, "profile", profile_request)

    # E-04: a resumed run uses the identity FROZEN at creation, so naming a profile on resume cannot be
    # honored. Refuse LOUDLY rather than accept-and-ignore: the operator who typed `as gem` believes
    # the resumed turns will use `gem`, and silently continuing under the original model is exactly the
    # "alias edited before resume silently changes models" failure this plan exists to prevent. Not
    # reachable through the shipped shim (the clause is scanned for `start` only), so this is a
    # belt-and-braces guard that keeps a later shim change from creating that silent misfire.
    named_profile = getattr(args, "profile", None)
    if named_profile is not None and getattr(args, "command", None) != "start":
        print(
            f"runipd: a profile ('as {named_profile}') cannot be named on "
            f"'{args.command}': the launch identity is frozen when the run is created. "
            f"Resume uses the original profile; start a NEW run to launch with a different one.",
            file=sys.stderr,
        )
        return 2

    if not getattr(args, "command", None):
        parser.print_help()
        return 0

    run_dir = None
    # runstop 71vjbn (E-01/E-02): the SIGINT ladder and the SIGTERM handler are installed per-run,
    # inside the `start`/`resume` branches below, because a handler needs the run directory to record
    # into. `stop`, `status`, and `report` are short-lived out-of-band commands with no run to wind
    # down, so they keep the pre-existing SIGTERM->exit behavior.
    install_exit_signal_handler()

    from agent_workflows import tab_status as _tab_status

    _tab_stack = contextlib.ExitStack()
    if args.command in ("start", "resume") and not getattr(args, "prepare_only", False):
        _repo_arg = getattr(args, "repo", None) or Path.cwd()
        _tab_stack.enter_context(
            _tab_status.runner_status_session(
                host="oc",
                repo=Path(_repo_arg).resolve(),
                title_style=getattr(args, "title_style", None),
                agent_mode=runner_shared.is_agent_mode(args),
            )
        )

    def _mark_killed_tab_status() -> None:
        with contextlib.suppress(Exception):
            _st = (
                load_state(run_dir)
                if run_dir and (run_dir / "state.json").is_file()
                else None
            )
            _tab_status.mark_active_killed(_st, only_if_activated=True)

    try:
        if args.command == "stop":
            # runstop 71vjbn (E-03/E-04): out-of-band, and deliberately BEFORE any run-lock or state
            # mutation. It never starts a run and never creates the run directory.
            return handle_stop_command(args)
        if args.command == "integrate":
            # integpath-04 (`rl67b0`) E-02: out-of-band like `stop`, and likewise before any run-lock
            # or state mutation. It creates no run directory and spends no agent turn; it refuses a
            # lane a LIVE process owns precisely because it holds no run lock.
            return handle_integrate_command(args)
        if args.command == "audit":
            # reverify-01 (`mp289j`) E-05: out-of-band like `stop` and `integrate`, and dispatched here
            # BEFORE any queue is built or run lock taken. Unlike those two it DOES spend one agent
            # turn (that is the product), and unlike `start` it builds no queue, takes no lock, and
            # performs no lifecycle transition on the plan it audits.
            return handle_audit_command(args)
        if args.command == "start":
            with runner_shared.track_startup_timings(
                invocation_kind="start",
                start_mono=script_start_mono,
                start_wall=invocation_start_wall,
            ):
                try:
                    if runner_shared.is_agent_mode(args):
                        import contextlib as _contextlib

                        with _contextlib.redirect_stdout(sys.stderr):
                            run_dir = initialize_run(args)
                        if args.prepare_only:
                            runner_shared.flush_startup_timings(
                                run_dir,
                                load_state=load_state,
                                save_state=save_state,
                                append_jsonl_fn=append_jsonl,
                            )
                            runner_shared.emit_agent_run_start_record(
                                run_dir, cmd="oc run", exit_code=0
                            )
                            return 0
                        with _contextlib.redirect_stdout(sys.stderr):
                            install_stop_triggers(run_dir)
                            with locked_run(run_dir):
                                rc = run_queue(
                                    run_dir,
                                    retry_incomplete=False,
                                    invocation_start_mono=script_start_mono,
                                )
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )
                        runner_shared.emit_agent_run_start_record(
                            run_dir, cmd="oc run", exit_code=rc
                        )
                        return rc
                    run_dir = initialize_run(args)
                    print(f"Run ID: {run_dir.name}")
                    print(f"State directory: {run_dir}")
                    if args.prepare_only:
                        print_status(run_dir)
                        # runprofile-03 (`3cm15q`) E-03: `--prepare-only` exists so an operator can inspect
                        # what a run WILL do before it launches, so the model/variant it will launch with
                        # belongs here more than anywhere else.
                        print_launch_identity(run_dir)
                        report_red_ci_warning(run_dir)
                        return 0
                    # runstop 71vjbn: armed only now, because a handler needs the run dir to record into.
                    install_stop_triggers(run_dir)
                    with locked_run(run_dir):
                        return run_queue(
                            run_dir,
                            retry_incomplete=False,
                            invocation_start_mono=script_start_mono,
                        )
                finally:
                    with contextlib.suppress(Exception):
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )
        run_dir = resolve_run_dir(args.repo, args.run_id)
        output_mode = getattr(args, "output_mode", None)
        # streamfmt (mm6wuz) E-05: `None` on `resume` when the flag was omitted (see
        # `_add_output_mode_flags`), so an omitted `-v` does not clobber the frozen tier.
        verbosity = getattr(args, "verbosity", None)
        if args.command == "status":
            if getattr(args, "json", False):
                state = load_state(run_dir)
                print(json.dumps(state, indent=2, sort_keys=True))
                # bkclose (zhr6mc) E-07: NO pointer line here. `--json` output must stay parseable,
                # so a trailing human sentence is suppressed for machine-readable modes; the same
                # holds for `--agent`, which this driver does not expose (it forwards to a child).
                return 0
            print_status(run_dir)
            print_launch_identity(run_dir)
            print(render_runs_pointer(load_state(run_dir)))
            return 0
        if args.command == "report":
            state = load_state(run_dir)
            write_report(run_dir, state)
            print(run_dir / "execution-report.md")
            return 0
        if args.command == "resume":
            # zdgc6t E-04: refuse contradictory verification flags before any state is loaded or written
            # and before apply_run_policy_flags_on_resume can flip unrelated options (F-11).
            runner_shared.refuse_contradictory_verification_flags(args)
            # runflags-01 (`uyeko5`) E-06: REFUSE a flag spec 2.1 freezes, before any state is loaded
            # or written. Scoped to `--retry-budget`, the one flag spec `25kzda` Section 2.1 explicitly freezes ("the
            # frozen value cannot change on resume"). The blanket Section 2.1 `--resume` reading is NOT implemented,
            # because the shipped `--full-auto` on resume OVERWRITES the frozen option rather than
            # refusing, so the spec's two sentences disagree and converting a shipped flag's behavior
            # is out of this plan's fence. The divergence is recorded, not papered over.
            runner_shared.refuse_frozen_flags_on_resume(args)
            runner_shared.validate_resume_model_override(args)
            # runprofile-06 (`kgpptv`) E-02: REFUSE `--verify-with` on resume, before any state is
            # loaded or written, for exactly the reason `as <profile>` is refused: the flag names a
            # PROFILE, honoring it would require re-reading `runner-profiles.json`, and `3cm15q`
            # E-04 makes a resume use the identity frozen at creation. Refusing LOUDLY rather than
            # accepting-and-ignoring, because an operator who typed `--verify-with opus` believes
            # the resumed verifier turns will use `opus`, and silently continuing under the
            # original one is the "silently verified with the wrong model" failure this plan exists
            # to prevent.
            if getattr(args, "verify_with", None) is not None:
                raise DriverError(
                    f"--verify-with {args.verify_with!r} cannot be changed on resume: the "
                    "verifier launch is frozen when the run is created, because honoring a "
                    "profile name here would mean re-reading runner-profiles.json. Resume "
                    "without it to use the frozen value, or start a NEW run."
                )
            with runner_shared.track_startup_timings(
                invocation_kind="resume",
                start_mono=script_start_mono,
                start_wall=invocation_start_wall,
            ):
                try:
                    # Apply the policy flags the operator actually PASSED; leave the omitted ones frozen. This
                    # SUBSUMES the hand-written `--full-auto` block that was here: the shared helper applies
                    # the same `None`-means-absent rule to all eight, so `--full-auto`'s shipped resume
                    # behavior (it OVERWRITES the frozen option, it does not refuse) is preserved EXACTLY.
                    state = load_state(run_dir)
                    if runner_shared.reset_driver_restart_loop_state_on_manual_resume(
                        state
                    ):
                        save_state(run_dir, state)
                    if runner_shared.apply_run_policy_flags_on_resume(state, args):
                        save_state(run_dir, state)
                    if getattr(args, "validate", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["validate"] = args.validate
                        state["options"]["no_audit"] = not args.validate
                        save_state(run_dir, state)
                    if getattr(args, "max_items_per_session", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["max_items_per_session"] = (
                            args.max_items_per_session
                        )
                        save_state(run_dir, state)
                    if getattr(args, "stall_timeout", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["stall_timeout"] = (
                            args.stall_timeout
                        )
                        save_state(run_dir, state)
                    if getattr(args, "review_effort", None) is not None:
                        try:
                            validated_re = runner_profiles._validate_field(
                                "variant", args.review_effort
                            )
                        except runner_profiles.RunnerProfileError as exc:
                            raise DriverError(f"--review-effort: {exc}") from exc
                        state = load_state(run_dir)
                        state.setdefault("options", {})["review_effort"] = validated_re
                        save_state(run_dir, state)
                    # runprofile-03 (`3cm15q`) E-04 & `c9v6ie`: explicit `--model`, `--variant`,
                    # and `--opencode` overrides on resume (plus cross-host `agy -> oc` handoff)
                    # are applied without ever calling `runner_profiles.load()`. The frozen
                    # `options.launch_profile` snapshot is left untouched so creation provenance
                    # stays intact; operator overrides are recorded in live `options` and
                    # `state["resume_handoffs"]`.
                    state = load_state(run_dir)
                    switched, switch_notice = (
                        runner_shared.apply_resume_host_and_model_switch(
                            state,
                            args,
                            target_host="oc",
                            target_labels=runner_shared.OC_HOST_LABELS,
                            driver_path=Path(__file__),
                            default_host_options={
                                "opencode": getattr(args, "opencode", None)
                                or "opencode",
                                "auto": True,
                                "variant": None,
                                "agent": None,
                                "validate": False,
                                "no_audit": True,
                            },
                        )
                    )
                    if switched:
                        save_state(run_dir, state)
                        if switch_notice:
                            print(f"runipd: {switch_notice}", file=sys.stderr)
                    if getattr(args, "session", None):
                        state = load_state(run_dir)
                        state["session_id"] = args.session
                        state.setdefault("options", {})["session"] = args.session
                        for s in state.get("set_sessions", {}):
                            state["set_sessions"][s] = args.session
                        save_state(run_dir, state)
                    # runstop 71vjbn: a resumed run is just as interruptible as a fresh one.
                    install_stop_triggers(run_dir)
                    with locked_run(run_dir):
                        resume_state = load_state(run_dir)
                        reconcile_ids = getattr(args, "reconcile_ids", None) or []
                        if reconcile_ids:
                            reconcile_rc = runner_shared.apply_operator_reconciliation(
                                run_dir,
                                resume_state,
                                reconcile_ids=reconcile_ids,
                                save_state=save_state,
                                git_status_fn=git_status,
                            )
                            if reconcile_rc != 0:
                                return reconcile_rc
                        runner_shared.clear_stale_stop_request_on_manual_resume(
                            run_dir,
                            state=resume_state,
                            invocation_started_at=invocation_start_wall,
                        )
                        return run_queue(
                            run_dir,
                            retry_incomplete=args.retry_incomplete,
                            output_mode=output_mode,
                            verbosity=verbosity,
                            invocation_start_mono=script_start_mono,
                        )
                finally:
                    with contextlib.suppress(Exception):
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )
        raise DriverError(f"Unsupported command: {args.command}")
    except KeyboardInterrupt as exc:
        msg = str(exc)
        is_sigterm = "SIGTERM" in msg
        exit_reason = (
            "TERMINATED (SIGTERM)" if is_sigterm else "INTERRUPTED (SIGINT / Ctrl-C)"
        )
        if run_dir and (run_dir / "state.json").is_file():
            try:
                state = load_state(run_dir)
                if not state.get("_summary_table_printed"):
                    pal = Palette(
                        should_color(sys.stdout), use_unicode=should_unicode(sys.stdout)
                    )
                    print(
                        render_run_summary_table(
                            state,
                            run_dir,
                            pal=pal,
                            exit_reason=exit_reason,
                            driver_label="opencode",
                            use_unicode=should_unicode(sys.stdout),
                        )
                    )
                    # specvis st5klo E-03: WIRED on the interrupt/SIGTERM path and LABELLED
                    # possibly-incomplete (maintainer resolution of OQ-01, 2026-09-08). An aborted run
                    # is exactly when an operator most needs to know a spec was rewritten, so
                    # suppressing this would hide the interesting case; but items that never reached
                    # finalize have no reconciliation, so it must not read as authoritative.
                    report_run_spec_edits(state, partial=True)
                    print(render_continuation_hint(state, run_dir))
            except Exception:
                pass
        # bkclose (zhr6mc) E-05/E-06/E-07: the shutdown report on the SIGNAL paths, emitted
        # through the funnel that ALREADY exists rather than a `signal.signal` registration this
        # plan may not make (see the ownership note on `signal_report_callback`). BOTH signals
        # arrive here: CPython raises `KeyboardInterrupt` for SIGINT, and executed plan `bds6nd`
        # registers the SIGTERM handler in `render_stream.install_exit_signal_handler`, which
        # raises `KeyboardInterrupt("Terminated by SIGTERM")` from a module the guards do not
        # cover. Ledger BEFORE print, and idempotent, so a repeated signal cannot double-report.
        emit_shutdown_report(to_stderr=True)
        if "just-terminate-no-cleanup" in msg:
            print(
                "Terminated without clean up; worktree and lanes left in place.",
                file=sys.stderr,
            )
        else:
            print(
                f"{'Terminated by SIGTERM' if is_sigterm else 'Interrupted'}; durable run state was preserved.",
                file=sys.stderr,
            )
        # stopdisc (`wqq8ua`) E-03: this is the moment an operator learns what just happened, and it
        # said nothing about the gentler option that existed. Spec R16's report covers a LIVE request
        # (`render_request_accepted`); the message printed on the way OUT was the empty surface.
        #
        # AFTER THE BRANCH, NOT INSIDE EITHER, for two reasons. It is true on BOTH exits, and keeping
        # it out of the branch bodies leaves each existing sentence byte-identical and contiguous,
        # which is what `tests/test_oc_runipd_main_interrupt.py` asserts.
        #
        # PHRASED AS WHAT IS AVAILABLE NEXT TIME, because this handler cannot know which R12 path or
        # which ladder rung produced the exit, so naming a level would risk describing the wrong one.
        # The out-of-band verb is true either way and needs no terminal at all.
        #
        # NOT A PROMPT, AND MUST NOT BECOME ONE: Ctrl-C is taken by an operator who wants OUT, and
        # blocking it on a question risks the unbounded wait `runner_stop.interrupt_menu_is_safe`
        # documents. One sentence, then the pre-existing exit code, unchanged.
        print(
            runner_stop.stop_interrupt_hint(_detect_driver_command()),
            file=sys.stderr,
        )
        _mark_killed_tab_status()
        return 143 if is_sigterm else 130
    except EmptyStatusSelection:
        # revsweep 76gsmv E-04, spec 25kzda 2.4a property 3: an empty STATUS sweep is the HEALTHY
        # state, so it reports plainly on stdout and exits 0. Ordered BEFORE the generic
        # `except DriverError` because it is a subclass; a misspelled id6 raises the plain
        # `DriverError` below and still exits 2. Nothing was created: this raises out of
        # `expand_selectors`, which runs before the run directory is made, so there is no summary
        # table to render and no state to reconcile.
        print("Nothing awaiting review; no run started.")
        return 0
    except CorruptRunStateError as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(
                exc, cmd="oc run", run_dir=run_dir
            )
        print(f"runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except DriverError as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(
                exc, cmd="oc run", run_dir=run_dir
            )
            print(f"runipd: {exc}", file=sys.stderr)
            _mark_killed_tab_status()
            return 2
        if run_dir and (run_dir / "state.json").is_file():
            try:
                state = load_state(run_dir)
                if not state.get("_summary_table_printed"):
                    pal = Palette(
                        should_color(sys.stdout), use_unicode=should_unicode(sys.stdout)
                    )
                    print(
                        render_run_summary_table(
                            state,
                            run_dir,
                            pal=pal,
                            exit_reason=f"FAILED ({exc})",
                            driver_label="opencode",
                            use_unicode=should_unicode(sys.stdout),
                        )
                    )
                    # specvis st5klo E-03: the DriverError path, likewise wired and labelled (OQ-01).
                    report_run_spec_edits(state, partial=True)
                    print(render_continuation_hint(state, run_dir))
                    report_red_ci_warning(state)
            except Exception:
                pass
        print(f"runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except Exception as exc:
        _mark_killed_tab_status()
        return runner_shared.handle_unexpected_runner_failure(
            exc,
            prefix="runipd",
            cmd="oc run",
            driver_label="opencode",
            run_dir=run_dir,
            args=args,
            load_state_fn=load_state,
            save_state_fn=save_state,
            append_jsonl_fn=append_jsonl,
            render_summary_fn=render_run_summary_table,
            render_hint_fn=render_continuation_hint,
            report_spec_edits_fn=report_run_spec_edits,
            report_red_ci_fn=report_red_ci_warning,
        )
    finally:
        _tab_stack.close()


def build_prompt_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw oc prompt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Run an ad-hoc prompt turn through OpenCode with live streaming output, "
            "launch-profile resolution, optional session continuation, optional worktree "
            "isolation, and lightweight aw runs logging."
        ),
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default=None,
        help="Inline prompt text, or '-' to read prompt text from stdin.",
    )
    parser.add_argument(
        "-f",
        "--file",
        dest="file",
        default=None,
        metavar="PATH",
        help="Read prompt text from a file (strips optional UTF-8 BOM and leading prompt metadata comment).",
    )
    parser.add_argument(
        "--session",
        default=None,
        metavar="SESSION_ID",
        help="Continue an existing OpenCode session ID.",
    )
    parser.add_argument(
        "-c",
        "--continue",
        dest="use_continue",
        action="store_true",
        default=False,
        help="Continue the most recent OpenCode session.",
    )
    parser.add_argument(
        "--isolate-worktree",
        dest="isolate_worktree",
        action="store_true",
        default=False,
        help="Execute in a temporary isolated git worktree (torn down when clean; preserved if changes exist).",
    )
    parser.add_argument(
        "--repo",
        default=".",
        metavar="PATH",
        help="Target Git repository root (default: current directory).",
    )
    parser.add_argument(
        "--as",
        dest="profile",
        default=None,
        metavar="PROFILE",
        help="Named OpenCode launch profile from runner-profiles.json.",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="OpenCode model identifier (overrides any profile model).",
    )
    parser.add_argument(
        "--variant",
        default=None,
        metavar="VARIANT",
        help="OpenCode provider variant/reasoning level (overrides any profile variant).",
    )
    parser.add_argument(
        "--oc-agent",
        dest="agent",
        default=None,
        metavar="AGENT",
        help="OpenCode agent name (overrides any profile agent).",
    )
    parser.add_argument(
        "--opencode",
        default="opencode",
        metavar="PATH",
        help="Path to opencode executable (default: opencode).",
    )
    parser.add_argument(
        "--timeout",
        default=None,
        metavar="DURATION",
        help="Per-turn timeout duration (e.g. 480m, 120s, 300).",
    )
    parser.add_argument(
        "--stall-timeout",
        dest="stall_timeout",
        type=float,
        default=DEFAULT_STALL_TIMEOUT,
        metavar="SECONDS",
        help=f"Seconds without stream output before stalling (default: {DEFAULT_STALL_TIMEOUT}).",
    )
    _add_output_mode_flags(parser)
    return parser


def main_prompt(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    from agent_workflows import term as _term_stdio

    _term_stdio.ensure_encodable_stdio()
    parser = build_prompt_parser()
    args = parser.parse_args(argv)

    try:
        runner_shared.validate_adhoc_prompt_options(
            session_id=args.session,
            use_continue=bool(args.use_continue),
            isolate_worktree=bool(args.isolate_worktree),
        )
        if (
            args.timeout is not None
            and lane_containment.parse_host_ceiling_seconds(args.timeout) is None
        ):
            raise DriverError(
                f"Invalid --timeout duration: {args.timeout!r} (expected e.g. 480m, 120s, 300)."
            )
        prompt_text = runner_shared.resolve_adhoc_prompt_text(args.prompt, args.file)
        resolved = resolve_launch_profile(args)
    except DriverError as exc:
        print(f"oc prompt: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    from agent_workflows import tab_status as _tab_status

    options: dict[str, Any] = {
        "opencode": args.opencode,
        "model": resolved.model,
        "variant": resolved.variant,
        "agent": resolved.agent,
        "launch_profile": launch_profile_record(resolved),
        "timeout": args.timeout,
        "stall_timeout": args.stall_timeout,
        "output_mode": args.output_mode,
        "verbosity": args.verbosity or 0,
        "title_style": args.title_style or _tab_status.get_title_style_override(),
        "auto": True,
        "self_finalize": False,
    }

    def _spawn_turn(
        *,
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        prompt_path: Path,
        attempt_no: int,
        session_id: str | None,
        use_continue: bool,
        work_dir: str | None,
        tracker: Any,
        suffix: str = "",
    ) -> tuple[int, str | None, Path, list[str]]:
        return run_opencode(
            state,
            run_dir,
            item,
            plan_path=None,
            prompt_path=prompt_path,
            attempt_no=attempt_no,
            fresh_session=False,
            log_suffix=suffix,
            label_suffix=suffix or "prompt",
            tracker=tracker,
            work_dir=work_dir,
            resume_session=session_id,
            use_continue=use_continue,
        )

    install_exit_signal_handler()
    return runner_shared.run_adhoc_prompt_turn(
        repo=Path(args.repo),
        host_labels=runner_shared.OC_HOST_LABELS,
        options=options,
        prompt_text=prompt_text,
        spawn_turn_fn=_spawn_turn,
        session_id=args.session,
        use_continue=bool(args.use_continue),
        isolate_worktree=bool(args.isolate_worktree),
        write_report_fn=write_report,
    )


if __name__ == "__main__":
    raise SystemExit(main())
