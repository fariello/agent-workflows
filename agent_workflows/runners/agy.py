#!/usr/bin/env python3
"""Restartable non-interactive Antigravity (agy) driver for reviewing and executing IPDs (runagy).

This driver manages execution, review, and verification queues for IPDs, Sets, and plan files:
- For plans with status 'to-review' (or 'draft'), it invokes Antigravity with `/plan-review <path>`.
- For plans with status 'approved', it executes them step-by-step using the durable
  driver runbook and records outcome state.
- After an execution turn, it automatically executes a rigorous skeptical verification turn
  in a clean, fresh Antigravity session (unless --no-verify is passed).
- Stores durable run records under the repository's `.aw/records/runs/` directory.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

# stallfp 18wuv-bus80: `Heartbeat` was a byte-identical INLINE COPY here, so a display fix in
# `render_stream` silently did not reach `aw agy run`. It is now imported, like `Statusline`,
# so there is exactly ONE definition. This unifies only the already-identical display class;
# it does NOT unify the two runners (that is backlog `84qez-jip37`), and agy's watchdog wiring is
# unchanged because agy's stdout stream ALREADY carries `step_type == "subagent"` events and
# therefore has no subagent blind spot to fix.
# `Heartbeat` is re-exported (not used directly in this module): it is part of this module's
# public surface, because the `agy_runipd` shim re-exports it and asserts OBJECT IDENTITY with
# `agy_runipd.Heartbeat`. The explicit alias keeps a linter from stripping it as unused without
# introducing a partial `__all__` that would understate the rest of the public surface.
from agent_workflows.render_stream import Heartbeat as Heartbeat
from agent_workflows import runner_shutdown, stall_progress
from agent_workflows.verifier_corroboration import (
    AGY_TERMINAL_STATES,
    agy_tool_name,
)

# runnoop Order 02 (`16kep-yed59`): the pure PER-ARTIFACT DISPOSITION renderer, imported from its OWNING
# module and NOT from `oc_runipd`. This module already imports 48 names from that driver and zero flow
# back, so a shared renderer must not become the 49th: the symbol is owned by a third module both
# hosts read, and `tests/test_runner_refork_guard.py` (deleted in `19313eed`; no live guard currently
# covers this) formerly pinned that both see the SAME object. The `as <same-name>` form matches the
# idiom used for every other re-export here and keeps a linter from stripping the binding.
from agent_workflows.run_selection_policy import (
    render_queue_dispositions as render_queue_dispositions,
)

# runnoop Order 03 (`16nix-red33`) E-03: the END-OF-RUN DISPOSITION SUMMARY. Imported from the OWNING module
# directly, never from `oc_runipd`, on exactly the terms the note above states: the oc-to-agy import
# count must not deepen for a symbol a third module owns, and the refork guard pins both hosts to the
# SAME object.
from agent_workflows.run_selection_policy import (
    render_disposition_summary as render_disposition_summary,
)

# rununify 01 (`86vog-wib51`): the rest of the display layer this module used to RE-FORK. `Palette`,
# `_strip_ansi`, `_one_line` and the four ANSI/status constants their bodies close over were
# inline copies here, AST-identical to `render_stream`'s, for exactly the reason `Heartbeat`
# above was: the guard that forbade these copies was written for `oc_runipd` only, so nothing
# noticed when this module grew its own. The constants are imported alongside the functions on
# purpose; keeping identical copies of just the constants would leave the same defect one layer
# down (a change to the palette or the status colors would still not reach `aw agy run`).
# `oc_runipd` imports the same seven names from the same owner (see its `__all__`), so the two
# drivers now bind the SAME objects. The `as <same-name>` form marks the ones this module does
# not call itself as an intentional re-export, so an autoformatter cannot strip them.
# rununify 01 (`86vog-wib51`): identical copies of these two readers lived here and in `oc_runipd`,
# both AST-identical to `selectors`' readers. Both drivers now bind the SAME function,
# `artifact_meta.read_loose_id` (metastore `64mar-tej41`), under the private name their call sites use,
# so a fix reaches both. The alias is deliberately the PERMISSIVE reader, preserving the whitespace
# tolerance these copies had; `selectors`' strict internal readers back `aw find` and are unchanged.
from agent_workflows import artifact_meta as _artifact_meta

from agent_workflows.render_stream import (
    get_active_statusline,
    item_statusline,
    open_or_reuse_statusline,
    print_final_statusline,
    render_run_summary_table,
    install_exit_signal_handler,
    statusline_action_for_item,
    statusline_artifact_kind_for_item,
    # orchprobe (47sav-zer94) E-01/E-02: the ONE refusal record (reason AND remedy), imported from
    # `render_stream` and NEVER from `oc_runipd`, so this shared symbol does not deepen the
    # oc-to-agy coupling that backlog `34saw-rug18` tracks. Same object in both hosts (`tests/test_refusal_surfacing.py`
    # was deleted in `19313eed`; no live guard currently asserts this object-identity property).
    REFUSAL_KEY as REFUSAL_KEY,
    Refusal as Refusal,
    record_integration_refusal as record_integration_refusal,
    record_refusal as record_refusal,
    refusal_of_item as refusal_of_item,
    completed_work_count as completed_work_count,
    execution_index as execution_index,
    # `progdenom`: shared with the oc host and the summary bar, so all three agree.
    dispatchable_work_total as dispatchable_work_total,
    Palette as Palette,
    _strip_ansi as _strip_ansi,
    _one_line as _one_line,
    _ANSI_RESET as _ANSI_RESET,
    _ANSI_CODES as _ANSI_CODES,
    _ANSI_STRIP_RE as _ANSI_STRIP_RE,
    activity_for_item as activity_for_item,
    resolve_item_lifecycle as resolve_item_lifecycle,
    # streamfmt (78jim-foc28) E-06: the SHARED aligned prefix grammar and status glyphs, so the two hosts
    # put their payloads in the same column and a prefix added to the shared table reaches both.
    # Imported, never re-declared, for the same reason `Palette` is (see the note above).
    StreamTracker as StreamTracker,
    format_event_prefix as format_event_prefix,
    _relativize_path as _relativize_path,
    _status_glyph_char as _status_glyph_char,
    strip_system_protocol_prefix as strip_system_protocol_prefix,
)

# runorder (88ruy-joy12) E-07: an intentional RE-EXPORT, in the `as <same-name>` form this module uses for
# every shared object it must expose but does not call itself, so an autoformatter cannot strip it.
# The run-order announcement's WORDING has exactly ONE definition in the package and this driver
# binds that same object; it does NOT own a copy. The announcement itself is emitted through the
# shared `announce_run_order` below, so the two hosts cannot drift the way `Heartbeat` once did.
from agent_workflows.render_stream import (
    format_run_order_announcement as format_run_order_announcement,
)

# terseout `81tiz-kob61` E-04: the ONE concise-reporting contract, embedded in FULL in this driver's
# execution and verifier prompts (the same module the OpenCode driver and the installed
# `AGENTS.md#aw:reporting` section use), so the two drivers cannot drift apart.

# lanectn `10zif-ruz32` (spec `50wuq-buw14` R2.6): the host-neutral lane containment rules, shared with the
# OpenCode driver. This driver CALLS them and holds no second copy of the path projection, the
# collection, or the idempotency (CID-2). Do NOT import them from `oc_runipd`: that would make one
# host the de-facto shared library, which R2.6 forbids.
from agent_workflows import lane_containment

# fullauto Order 01 (62haf-ser76): the `--full-auto` auto-approve gate lives in ONE shared module. This
# driver used to carry its own NEAR-copy of `is_plan_review_approved`/`extract_last_history_entry`
# (docstrings already stripped relative to the oc copies - live evidence of the drift), which meant a
# fix to one driver left `aw agy run --full-auto` broken. Do NOT reintroduce a local copy.
from agent_workflows.plan_readiness import (
    extract_newest_history_entry as extract_newest_history_entry,
)
from agent_workflows.plan_readiness import is_plan_review_approved

# rununify 02 (`46fix-faq80`): the symbols below were defined in THIS module AND in `oc_runipd` with
# bodies PROVEN AST-identical, so each had two definitions and a fix to one silently missed the other.
# They now have exactly ONE definition, in `runner_shared`, and are re-exported here so every call
# site and test in this module keeps working unchanged. NOTE this is a genuine LAYERING improvement
# and not just de-duplication: these names no longer reach this module THROUGH `oc_runipd` (see the
# 40-name import block below, which remains and is tracked as backlog `34saw-rug18`), they come from a
# module that imports neither runner.
#
# `DriverError` is the reason this seam went first: it was defined as two DISTINCT classes, which is
# why the `enforce_dependency_preflight` wrapper below had to TRANSLATE one into the other before
# `main` could catch it. There is now ONE class, and `StallTimeout` below subclasses it, so every
# `except DriverError` in either driver catches either driver's stall.
#
# The `as <same-name>` form marks these as an intentional RE-EXPORT so an autoformatter cannot strip
# the ones this module does not itself call; `ruff` removed 6 such re-exports here on a previous
# change's first attempt and only a symmetry test caught it.
# orchretire-03 (`74son-qip74`) E-04/E-07 EXTENDS this seam with the ACTION DECISION and the ORCHESTRATOR
# DISPATCH OUTCOME. This module previously defined its OWN `determine_action` and had NO `action_for`
# at all, so measured at HEAD `844d195c`: `agy.determine_action('approved')` returned `'execute'` where
# `oc.action_for('orchestrator','approved')` returned `'orchestrate'`, and `aw agy run` would have
# AGENT-EXECUTED an approved orchestrator. Both hosts now bind these SAME objects (spec `95mon-hep29` R-10);
# `tests/test_orchestrator_retirement.py` asserts it by object identity, so a re-forked copy fails.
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

# runverdict (`88qit-gec28`) E-01/E-02: the ONE fail-closed VERIFIER VERDICT MAPPING, imported from
# `runner_shared` and NOT from `oc_runipd`, for the same layering reason the note below gives. THIS HOST
# IS THE MORE EXPOSED ONE: its verifier is gated on `not no_verify` (default ON) and it passes
# `validate=verifier_expected` into `integration_is_earned`, where oc gates on `--validate` (default
# OFF). So the verdict mapping decides integration on THIS host's shipped default.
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

# runverdict-06 (`70woj-kaz56`): WHY there was no verdict to map. Imported from `runner_shared` and NOT from
# `oc_runipd`, for the reason the note below repeats about the drain-time classification: this host's
# import count from that driver is already the layering defect backlog `34saw-rug18` tracks, and
# `tests/test_runner_refork_guard.py::test_the_oc_to_agy_import_count_did_not_increase` (deleted in
# `19313eed`; no live guard currently measures this import count) measured it.
# THIS HOST IS THE ONE THAT MATTERS MOST FOR THESE CODES: agy defaults its verifier ON (`not
# no_verify`) while oc defaults `--validate` OFF, so an absent verdict is agy's shipped path.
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

# runverdict-05 (`14sos-qoq82`): verifier test evidence predicate, extractors and refusal text.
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

# depblock 01 (`50fog-jax22`) E-04: the DRAIN-TIME classification, imported from `runner_shared` and NOT from
# `oc_runipd`. This host already imports 53 names from that driver (AST-measured), and adding to that
# pile would deepen the layering defect backlog `34saw-rug18` owns; `98det-qay16`'s F-11 caught a proposed shared
# predicate that would have created the first runner-to-runner import for exactly this reason. Bound by
# name because the cross-driver symmetry guard requires each driver to CARRY the attribute.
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

# runnoop 49bah-vox50 (E-02/E-04): the ACTION-AWARE SUCCESS BAR. ONE definition in `runner_shared`, bound
# here with the `as <same-name>` form and formerly pinned by object identity in
# `tests/test_runner_refork_guard.py`'s `REFORK_TABLE` (deleted in `19313eed`; no live guard currently
# asserts this object identity). A SECOND COPY IN THIS FILE IS FORBIDDEN: the whole point is that a
# later fix to the bar reaches BOTH drivers, and a copy here is precisely how agy carried a broken
# `dependency_status_detailed` for months.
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

# integpath-02 (`56pah-vup83`): a PURE move, bound by re-export rather than wrapped (its two neighbours
# need this host's `run_checked`/`host_label` and so keep wrappers). The `as <same-name>` form marks
# it as a deliberate re-export so `ruff` does not "clean up" a symbol this module never calls itself.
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

# fixfirst-02 (81vik-han78) E-03: Proposal channel re-exports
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

# qchan-01 (68qag-qum61) E-01, E-02: Question carrier re-exports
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

# rununify 03 (`83seh-wew76`) E-02: the two `DriverError` subclasses, which were defined in BOTH runners with
# identical (empty) bodies and differently-worded docstrings. There is one of each now, so a stall or an
# empty status selection raised through EITHER driver's code path is caught by `except StallTimeout` /
# `except EmptyStatusSelection` in either driver rather than only by the broader `except DriverError`.
from agent_workflows.runner_shared import (
    CorruptRunStateError as CorruptRunStateError,
)
from agent_workflows.runner_shared import (
    EmptyStatusSelection as EmptyStatusSelection,
)
from agent_workflows.runner_shared import (
    HostSpawnError as HostSpawnError,
    StallTimeout as StallTimeout,
)

# rununify 03 (`83seh-wew76`) E-02: host-neutral helpers this module used to define itself.
# `_findings_block_reason` is bound HERE ON PURPOSE as a harmless compatibility re-export so both
# drivers carry the attribute. The historical cross-driver API-symmetry contract asserted by
# `tests/test_review_findings_cascade.py::SharedPredicateTests` (which read this module's source for
# `subject_gating_blocks`) was a source-substring code pin deleted in `19313eed7` that will not return
# under P16; no live test requires this module to carry the attribute, but keeping the re-export
# preserves backward compatibility without reimplementing the severity comparison.
from agent_workflows.runner_shared import (
    _findings_block_reason as _findings_block_reason,
)
from agent_workflows.runner_shared import (
    make_integration_validation_runner as make_integration_validation_runner,
)

# rununify 03 (`83seh-wew76`) E-02/E-03: `build_review_prompt` plus the four symbols whose OBSERVABLE output
# differed between the hosts. TWO OF THESE CHANGE THIS DRIVER'S FILENAMES, which is disclosed at each
# shared definition rather than buried here: `attempt_log_path` now emits oc's
# `-attempt-<n>-verify.jsonl` shape, which REPAIRS this driver's verifier logs being misclassified as
# execute logs by `run_analytics_statistics.verifier_phase_of_log`; and `write_prompt` now treats
# `suffix` as REPLACING the action prefix rather than adding to it, so a suffixed prompt is
# `<NN>-<id6>-verify-attempt-<n>.md` instead of `<NN>-<id6>-exec-verify-attempt-<n>.md`.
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

# rununify 05 (`74gon-boh52`) E-02/E-04: the two symbols whose host definitions genuinely DISAGREED about
# behavior, now defined ONCE in `runner_shared`. `extract_session_id` is the UNION and KEEPS everything
# this host read (`conversation_id` plus the nested `result`/`init` lookup), because that is this host's
# own wire format; oc's reader could not see it, so "oc wins" would have disabled session resume here
# outright. `_SESSION_ID_KEYS` comes with it because it was defined TWICE with different contents.
# `begin_baseline_env` is the baseline declaration this host previously did not send at all.
from agent_workflows.runner_shared import (
    _SESSION_ID_KEYS as _SESSION_ID_KEYS,
)
from agent_workflows.runner_shared import (
    begin_baseline_env as begin_baseline_env,
)
from agent_workflows.runner_shared import (
    extract_session_id as extract_session_id,
)
from agent_workflows.runner_shared import (
    enforce_no_active_runner_conflict as enforce_no_active_runner_conflict,
)
from agent_workflows.runner_shared import (
    format_slated_artifacts_table as format_slated_artifacts_table,
)

# runconcur-01 (`10yan-tas65`) E-01/E-02/E-05: the REPOSITORY-scoped concurrency layer, the twin of the oc
# block. Bound as RE-EXPORTS (object identity holds across both hosts and `runner_shared`, asserted in
# `tests/test_concurrent_driver_guard.py`) rather than as wrappers, because nothing here is
# host-specific: the lock path, the peer query and the serializer are all repository facts. A per-host
# copy would let one host race the other, which is the defect.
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

# retrywire (`71kiv-tin73`) E-07: the TURN-FAILURE CORRECTION layer, the twin of the oc block. Bound from
# `runner_shared` and NOT from `oc_runipd`, so this adds no cross-driver import: the layer is
# host-neutral, and importing it through the peer driver would make agy depend on oc for a rule
# neither host owns.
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

# lanetruth Order 01 (22dup-cut82) E-02: import the SINGLE shared definition of the nested-`aw` pin
# rather than duplicating it here. Both drivers must stay symmetric, and a second copy is exactly
# how the previous inert half-pin came to differ from what it looked like it did. `oc_runipd` does
# not import this module, so there is no import cycle.
# runnerlayer Order 02 (`14kiy-fip96`), backlog `34saw-rug18`: THE DEPENDENCY API, now bound from
# `runner_shared` instead of from the OTHER HOST DRIVER. The objects are unchanged and so is every
# call site; only the module this statement names is different. The long note that used to sit on the
# oc-side import (about `dependency_status_detailed` having been re-forked here for months, and about
# the `as <same-name>` form being load-bearing because `ruff` deleted six of these once) applies
# verbatim and is preserved on the statement below.
# depreview 79boq-raf31 E-03: `dependency_status_detailed` is RE-EXPORTED here, not defined. This
# module used to carry its own copy, and that copy was the reason a dependency fix could reach
# only ONE of this driver's two paths: the dispatch path called the re-exported
# `dependency_status` (whose body resolves `dependency_status_detailed` in OC's globals) while
# the DRAIN path called the local copy. Measured before the deletion:
# `agy.dependency_status_detailed is oc.dependency_status_detailed` -> False. The copy was also
# BROKEN in three ways that the shared implementation is not: it never called `edge_satisfied`;
# it never called `parse_dependency_token`, so it used the raw token as an id6 and reported
# "no plan resolves to this id6 in the repo" for a perfectly valid `executed:<id6>`; and it had
# no `orchestrate` clause, so an orchestrator item bypassed `decide_orchestrator_dispatch` on
# that path. `tests/test_runner_item_dependencies.py`'s `_SHARED_NAMES` pinned this name (deleted
# in `19313eed`; no live guard currently asserts this), so the copy cannot come back silently.
from agent_workflows.runner_shared import (
    DEPENDENCY_FATAL_RULES as DEPENDENCY_FATAL_RULES,
    _artifact_owners as _artifact_owners,
    cascade_dependency_blocked as cascade_dependency_blocked,
    dependency_reasons as dependency_reasons,
    dependency_status as dependency_status,
    dependency_status_detailed as dependency_status_detailed,
    edge_satisfied as edge_satisfied,
    preflight_dependency_findings as preflight_dependency_findings,
)

# runnerlayer Order 02 (`14kiy-fip96`), backlog `34saw-rug18`: THE SUITE CHECK and the EARNED-INTEGRATION
# predicate, now bound from `runner_shared` instead of from the OTHER HOST DRIVER. The objects and
# every call site are unchanged; only the module differs.
#
# THE NOTE THIS REPLACES IS WORTH KEEPING, because it explains why these names had to be reachable on
# BOTH hosts at all: `execute_item_core` resolves them off `driver_module`, so a name missing from one
# host would silently give that host NO suite baseline while the other had one, making an audit's
# answer depend on which runner executed the plan. That is still true; the names are simply no longer
# borrowed from a peer driver to satisfy it.
#
# `parse_suite_summary` EXISTED ONLY BECAUSE OF THIS LAYERING, and its own docstring says so: it was
# created as an injectable reader so `runner_shared` could parse the suite count line WITHOUT importing
# a runner. Re-homing it removes the reason for the injection.
from agent_workflows.runner_shared import (
    SUITE_CHECK_ARGV as SUITE_CHECK_ARGV,
    SuiteCheckResult as SuiteCheckResult,
    extract_suite_failures as extract_suite_failures,
    integration_is_earned as integration_is_earned,
    parse_suite_summary as parse_suite_summary,
    run_suite_check as run_suite_check,
)

# runnerlayer Order 02 (`14kiy-fip96`), backlog `34saw-rug18`: THE NESTED-`aw` TOOL-IDENTITY PIN, bound from
# `runner_shared` instead of from the OTHER HOST DRIVER. The in-tree note this statement used to carry
# said both drivers must stay symmetric and that "a second copy is exactly how the previous inert
# half-pin came to differ from what it looked like it did"; that reasoning is why these are imported
# rather than copied, and it is unchanged. What changed is WHERE the one definition lives.
#
# AND THE ONE DEFINITION REALLY IS ONE NOW, which it was not before. `runner_shared` already carried a
# byte-identical copy of each, so `oc.ToolIdentityError is runner_shared.ToolIdentityError` measured
# FALSE and a tool-identity mismatch raised through the shared path was caught only by the broader
# `except DriverError` which both hosts handle as generic `failed-safely`. The dedicated arm exists to
# label the item `fail-gate` with a named refusal rather than the generic `failed-safely` (spec 76hik-sih74
# 4.1, 87ric-cus70 OQ-02 Option B, backlog 20cab-ger68). Filed as `91qok-tuc80`; oc's duplicate is deleted in the same
# commit, so the `except ToolIdentityError` below now catches a raise from either path.
from agent_workflows.runner_shared import (
    ToolIdentityError,
    assert_child_tool_identity as assert_child_tool_identity,
    pinned_child_env,
    pinned_module_argv,
)

# The durable stop-request record and the cooperative-checkpoint poll (spec `62zek-fof27` R7-R9/R11)
# live in the shared ``runner_stop`` module so both drivers consult ONE mechanism.
from agent_workflows import runner_profiles, runner_shared, runner_stop, suite_cache

# rununify 06 (`27map-vos14`) E-02/E-03: the ONE plan record, its ONE reader, and the readers/constants that
# reader closes over. This module used to define its own `PlanRecord` (identical to oc's except that it
# LACKED `kind`), its own `parse_plan_file`, its own `build_dynamic_manifest` and its own
# `_PLAN_FILENAME_RE`, and it imported the three readers FROM `oc_runipd`; there is now ONE of each and
# the three readers reach this host through `runner_shared`, which drops the oc-to-agy import coupling
# backlog `34saw-rug18` tracks from 56 to 53. `plan_kind_from_file`/`resolve_manifest_kind` are this host's
# former private `_plan_kind` legacy-manifest fallback, now shared so oc has it too (`27map-vos14` OQ-03).
# The full rationale sits at each removed definition's old site further down this file.
from agent_workflows.runner_shared import (
    PlanRecord as PlanRecord,
    _read_from_backlog as _read_from_backlog,
    _read_item_dependencies as _read_item_dependencies,
    _read_kind as _read_kind,
    build_dynamic_manifest as build_dynamic_manifest,
    parse_plan_file as parse_plan_file,
    plan_kind_from_file as plan_kind_from_file,
    resolve_manifest_kind as resolve_manifest_kind,
)

# --- Cross-IPD dependency API (lanetruth-03 / 65buj-xek44): IMPORTED, never re-declared --------------
#
# `oc_runipd` owns ONE definition of each of these and `agy_runipd` binds the SAME objects, so the
# two drivers cannot drift apart the way the deleted `_read_deps` pair did (it was duplicated
# verbatim in both modules and both were equally wrong). `oc_runipd` does NOT import `agy_runipd`, so
# there is no cycle, and the marginal import cost is ~2ms (measured).
#
# The one function that CANNOT be re-exported as-is is `enforce_dependency_preflight`: it raises
# `oc_runipd.DriverError`, which is a DIFFERENT class from this module's `DriverError`, so agy's
# `main` would not catch it and the refusal would surface as an unhandled traceback instead of a
# clean "runagy: ..." exit. This module therefore defines a thin `enforce_dependency_preflight`
# wrapper (further down, next to `PlanRecord`) that delegates and re-raises in THIS module's
# exception type. The rules and their severities remain the shared evaluator's; nothing about the
# policy is duplicated.
# The `as <same-name>` form marks these as an intentional RE-EXPORT, so an autoformatter cannot
# "clean up" the ones this module does not call itself. That is not cosmetic: `ruff` did remove 6 of
# them on the first commit attempt, and the cross-driver symmetry test caught it immediately
# (`test_both_drivers_expose_the_dependency_api` / `test_the_implementation_is_shared_not_copied`).
# Losing them would silently re-open the divergence this change exists to close, because a later fix
# to, say, `edge_satisfied` would then be reachable through only ONE driver.

# THE ONE DEFINITION IS NOW IN `runner_shared`, NOT IN THE OTHER HOST DRIVER (runnerlayer Order 02
# `14kiy-fip96`, backlog `34saw-rug18`). The block below used to read "lives ONCE in `oc_runipd`", which was the
# whole defect: this driver bound the right OBJECT through the wrong MODULE, so a fix reached it only
# by way of a host driver it has no business depending on. The objects and every call site are
# unchanged; only the module these statements name is different.
#
# THE SHUTDOWN REPORTERS MOVED AS ONE CLOSURE WITH THE CLOSE API, because they cannot be split.
# `emit_shutdown_report` and `register_signal_report` share the module-level
# `_SIGNAL_REPORT_STATE`/`_SIGNAL_REPORT_DONE` registry, and `emit_shutdown_report` calls
# `record_unclosed_backlog_items`/`render_unclosed_report`, which call the close evaluator. Splitting
# that graph across two modules would have given the two hosts SEPARATE signal registries, so a SIGINT
# would have reported from whichever half the handler happened to resolve.
from agent_workflows.runner_shared import (
    BacklogCloseVerdict as BacklogCloseVerdict,
    CARRIER_KIND_IPD as CARRIER_KIND_IPD,
    CARRIER_KIND_OTHER as CARRIER_KIND_OTHER,
    emit_shutdown_report as emit_shutdown_report,
    evaluate_backlog_close as evaluate_backlog_close,
    record_unclosed_backlog_items as record_unclosed_backlog_items,
    register_signal_report as register_signal_report,
    render_runs_pointer as render_runs_pointer,
    render_unclosed_report as render_unclosed_report,
    resolve_backlog_item as resolve_backlog_item,
    run_earned_paths as run_earned_paths,
    signal_report_callback as signal_report_callback,
    unclosed_backlog_items as unclosed_backlog_items,
)

# --- bkclose (12mer-tig48): backlog-close + shutdown-report API, IMPORTED, never re-declared -----------
#
# THIS STATEMENT IS GONE, AND ITS ABSENCE IS THE POINT (runnerlayer Order 02 `14kiy-fip96`, backlog
# `34saw-rug18`). It used to import the whole backlog-close and shutdown-report API from `oc_runipd`,
# because that is where those rules were DEFINED, and its own note explained the division of labor by
# saying every rule "lives ONCE in `oc_runipd` and this module binds the SAME objects". That was the
# defect the item tracked: the objects were right and the MODULE was a peer host driver, so a fix
# reached this driver only by way of a program it has no business depending on.
#
# Every one of those names now has ONE definition in `runner_shared` and is bound from there by the
# statement above. The four that need this host's `run_checked` (`close_backlog_item`,
# `commit_backlog_close`, `collect_earned_paths`, `process_backlog_close`) are one-line wrappers
# defined below instead, for the reason recorded at those wrappers.
#
# THE ORIGINAL REASONING STILL APPLIES AND IS KEPT: a duplicated copy is how the deleted `_read_deps`
# pair came to be identically wrong in both drivers, and the `as <same-name>` form is what stops an
# autoformatter stripping a re-export this module does not itself call.

# runorder (88ruy-joy12) E-07: the run-order comparison and its announcement, bound (never copied) for
# the same reason the dependency key above is. `queue_sort_key` was ALREADY shared, so `88ruy-joy12`'s
# ordering change reached this driver automatically; the announcement's SITE (`initialize_run`) and
# the preview's site (`print_status`) are per-driver, which is exactly how `aw agy run` would have
# inherited the reordering with no warning. Binding the same objects closes that.
#
# THE SOURCE MODULE CHANGED, NOT THE BINDING (runnerlayer Order 02 `14kiy-fip96`, backlog `34saw-rug18`): all
# four are now DEFINED ONCE in `runner_shared` instead of in the OTHER host driver, so the objects
# and every call site below are unchanged and only this statement's module differs.
from agent_workflows.runner_shared import (
    announce_run_order as announce_run_order,
    run_order_rationale as run_order_rationale,
    simulate_dispatch_order as simulate_dispatch_order,
    update_execution_order as update_execution_order,
    # THE TRANSITIVE CO-MOVE, and the reason it is here rather than in the dependency block above.
    # `simulate_dispatch_order`, `run_order_rationale` and `dependency_depth` call `queue_sort_key`,
    # `parse_dependency_token` and `dependency_target_id6`, so lifting the run-ordering four WITHOUT
    # these four would have left the shared bodies resolving names that no longer exist in their
    # module: measured, that raised `NameError: name 'queue_sort_key' is not defined` from
    # `runner_shared` on ten tests. A callee closure moves WITH its callers or not at all.
    dependency_depth as dependency_depth,
    dependency_target_id6 as dependency_target_id6,
    parse_dependency_token as parse_dependency_token,
    queue_sort_key as queue_sort_key,
)

# specvis 93gar-yeh27 (E-01/E-02/E-03): the declared-spec-edit visibility surfaces, BOUND rather than
# copied, exactly as `announce_run_order` above is. This driver already reached the START announcement
# through that shared object, so E-01's fix arrived here with NO edit to this module's call sites; what
# is added here is the END-OF-RUN report, whose call sites ARE per-driver (three summary sites each) and
# so must be wired in both. A second copy here is the specific failure the module docstring above
# records for `Heartbeat`.
#
# THE SOURCE MODULE CHANGED, NOT THE BINDING (runnerlayer Order 02 `14kiy-fip96`, backlog `34saw-rug18`). These
# eight names used to be DEFINED in `oc_runipd` and imported from there, which made the OTHER host
# driver a library for this one. They now have ONE definition in `runner_shared` and both drivers bind
# it from there, so the objects are unchanged and every call site below is untouched; only the module
# this statement names is different. `record_item_spec_edits` was unified onto `runner_shared` under
# backlog `76xox-dax68` (plan `56juk-sub85`), so both drivers bind the shared definition directly.
from agent_workflows.runner_shared import (
    SPEC_NOT_FINALIZED as SPEC_NOT_FINALIZED,
    SPEC_RECONCILED as SPEC_RECONCILED,
    SPEC_RECONCILE_REFUSED as SPEC_RECONCILE_REFUSED,
    queue_plan_path as queue_plan_path,
    queue_entry_type as queue_entry_type,
    queue_artifact_path as queue_artifact_path,
    queue_plan_path_for as queue_plan_path_for,
    refuse_undispatchable_typed_entry as refuse_undispatchable_typed_entry,
    queue_with_plan_paths as queue_with_plan_paths,
    record_item_spec_edits as record_item_spec_edits,
    report_driver_committed_reviews as report_driver_committed_reviews,
    report_discarded_user_config as report_discarded_user_config,
    report_discarded_aw_home as report_discarded_aw_home,
    report_red_ci_warning as report_red_ci_warning,
    report_run_spec_edits as report_run_spec_edits,
    spec_edit_record as spec_edit_record,
    spec_edit_summary as spec_edit_summary,
)

# recovone Order 01 (`73rib-qok90`): single-source recovery disposition classification,
# verify-and-continue notice builder, tolerant reconcile disposition, and lane commit subjects.
from agent_workflows.runner_shared import (
    classify_recovery_disposition as classify_recovery_disposition,
    build_verify_and_continue_notice as build_verify_and_continue_notice,
    discover_plans as discover_plans,
    reconcile_disposition as reconcile_disposition,
    RecoveryDisposition as RecoveryDisposition,
    DISPOSITION_FRESH_EXECUTION as DISPOSITION_FRESH_EXECUTION,
    DISPOSITION_UNDETERMINED as DISPOSITION_UNDETERMINED,
    DISPOSITION_VERIFY_AND_CONTINUE as DISPOSITION_VERIFY_AND_CONTINUE,
    _lane_commit_subjects as _lane_commit_subjects,
)
from agent_workflows import agy_models

# `_read_id` is bound by module-level assignment rather than an import alias (96suh-god93 / 29zam-dik85, resolving
# 38suy-hoj73 OQ-02). Once `parse_plan_file` moved to `runner_shared`, this module stopped calling `_read_id`
# directly. Because `agy_runipd` lacks an `__all__` export list (unlike `oc_runipd`), binding it as a
# module-level assignment avoids relying on a suppression directive (which ruff never reports as an unused import).
# The re-export binds the permissive reader `artifact_meta.read_loose_id` (preserving whitespace tolerance).
# Its one live reader in the tree is `tests/test_ipdrunner_runagy_shim.py::AgyParserAndDiscoveryTests::test_read_deps_and_set`,
# which reaches it as `driver._read_id` through `tools/ipdrunner/runagy.py`, a shim that copies
# `vars(agy_runipd)` wholesale into its own globals.
# In addition, cross-host parity of the permissive spellings is pinned by
# `tests/test_runner_shared.py::CrossHostReadIdReExportTests` and `tests/test_runner_shared.py::RunagyShimReadIdReExportTests`.
# For the rule governing deliberate re-exports in host runner modules, see DECISIONS.md D168.
# (Note: _read_status is exposed on neither host; status reading is done via artifact_meta.)
_read_id = _artifact_meta.read_loose_id

# No model is hardcoded in code; default model is dynamically resolved from the
# config file (~/.gemini/antigravity-cli/settings.json) or left to agy host default.
DEFAULT_MODEL: str | None = agy_models.resolve_agy_config_model()
DEFAULT_TIMEOUT = "480m"
# Default stall timeout read from `runner_shared` (99dum-kuh39 / 81mot-vif82 E-04).
DEFAULT_STALL_TIMEOUT = runner_shared.DEFAULT_STALL_TIMEOUT
# 99dum-kuh39 / 81mot-vif82 E-05: Declined to share. Child-reaping timing is per-host policy rather than
# invariant mechanism; each host is free to differ in agent termination grace. While the tuning
# seam in `runner_shared.terminate_process` would technically survive shared initialization,
# keeping separate literals preserves independent policy ownership without coupling the runners.
_SIGINT_GRACE_SECONDS = 5.0
# 99dum-kuh39 / 81mot-vif82 E-05: Declined to share. Per-host policy tuning seam for SIGTERM grace before SIGKILL;
# see note on `_SIGINT_GRACE_SECONDS` above and `runner_shared.terminate_process`.
_SIGTERM_GRACE_SECONDS = 2.0

TERMINAL_STATES = runner_shared.TERMINAL_STATES
TERMINAL_STATES_CANONICAL = runner_shared.TERMINAL_STATES_CANONICAL
TERMINAL_STATUS_ALIASES = runner_shared.TERMINAL_STATUS_ALIASES
canonical_terminal_status = runner_shared.canonical_terminal_status
# rununify 04 (`10mey-yew84`): relocated to `runner_shared` (byte-identical in both hosts);
# re-exported so this module's other call sites are untouched.
SUCCESS_STATES = runner_shared.SUCCESS_STATES
# runnerlayer Order 02 (`14kiy-fip96`), backlog `34saw-rug18`: ONE object, not a second set literal.
# Each host used to declare its own, so the two were EQUAL BUT NOT IDENTICAL and a one-sided
# edit was silent. `tests/test_runner_shared.py::CrossHostSuccessBarEqualityTests` named this
# unification as `34saw-rug18`'s work; see the constant's own note in `runner_shared`.
EXECUTION_SUCCESS_STATES = runner_shared.EXECUTION_SUCCESS_STATES
# laneorphan-01 (`72voq-qan62`) E-10: how long an OPTIONAL lane prompt waits before falling through to the
# automatic content-based decision. Deliberately short: an unattended run must never block on shutdown.
# Read from `runner_shared` (99dum-kuh39 / 81mot-vif82 E-04).
LANE_PROMPT_TIMEOUT = runner_shared.LANE_PROMPT_TIMEOUT

# `_PLAN_FILENAME_RE` is IMPORTED from `runner_shared` (rununify 06 `27map-vos14` E-03), not defined here.
# It was BYTE-IDENTICAL to oc's copy and is closed over only by `parse_plan_file`, which moved to the
# shared module, so it moved with it rather than being injected. A duplicate CONSTANT left behind
# would reproduce the defect one layer down.
#
# NOTE (lanetruth-03 / 65buj-xek44 E-01): there is deliberately NO dependency regex here. See the
# identical note in `oc_runipd`. The canonical field NAME comes from
# `ipd_schema.META_ITEM_DEPENDENCIES` and its GRAMMAR from `ipd_schema.parse_item_dependencies`; the
# dependency API objects below are IMPORTED (never re-declared), so the two drivers cannot drift apart
# again. Re-adding a dependency regex here was guarded by
# `tests/test_runner_item_dependencies.py` (deleted in `19313eed`; no live guard currently asserts this).

# The ANSI SGR codes and the status->color map are IMPORTED from `render_stream` (see the
# import block near the top of this module), not defined here. They used to be byte-identical
# inline copies, which is the same defect `Heartbeat` had: a change to the shared palette or
# to the status colors silently did not reach `aw agy run`. `should_color` (the TTY color
# decision) deliberately stays local to the caller, per the extraction's OQ-01.


# `Palette`, `_strip_ansi` and `_one_line` are IMPORTED from `render_stream` above. They were
# inline copies here, AST-identical to the shared ones, which meant `agy_runipd.Palette` was a
# DIFFERENT CLASS from `render_stream.Palette` even though the two read the same: passing one
# where the other was expected type-checked as a mismatch, and any fix to the shared renderer
# stopped at this module's border.


#: streamfmt (78jim-foc28) E-06: agy's `ACTIVE`/`DONE`/`ERROR` step states mapped onto the status
#: vocabulary `render_stream._status_glyph_char` already understands, so ONE glyph table serves both
#: hosts. `FAILED` is included because `render_agy_event` has always accepted it beside `ERROR`.
#: Plain-language labels for the Antigravity `manage_task` actions, so a background-task check reads
#: as what it does ("checking status of task-303") instead of the raw tool call. An action not listed
#: here keeps the generic `manage_task: <action> <task>` form.
_MANAGE_TASK_PHRASES: dict[str, str] = {
    "status": "checking status of {task}",
    "kill": "stopping {task}",
    "send_input": "sending input to {task}",
    "list": "listing background tasks",
}


_AGY_STATE_TO_STATUS: dict[str, str] = {
    "ACTIVE": "running",
    "DONE": "completed",
    "ERROR": "error",
    "FAILED": "error",
}

#: agy tool name (and, as a fallback, its PARAMETER NAMES) -> shared prefix kind.
#:
#: NAME-BASED AND THEREFORE A HEURISTIC, stated plainly because it cannot be measured: there is not
#: one agy event in this repository's session corpus (measured: zero `"event":"step_update"` lines
#: across all 380 logs; every log is OpenCode), so unlike the oc mapping this table is derived from
#: the tool names the driver's own prompt text and parameter handling reference, not from observed
#: traffic. A tool it does not recognize falls back to its parameter shape and then to its own name
#: as the label, so an unmapped tool still renders in grammar and in column.
_AGY_TOOL_PREFIX_KIND: dict[str, str] = {
    "run_command": "bash",
    "write_to_file": "write",
    "write_file": "write",
    "replace_file_content": "edit",
    "multi_replace_file_content": "edit",
    "edit_file": "edit",
    "view_file": "read",
    "read_file": "read",
    "view_code_item": "read",
    "list_dir": "find",
    "grep_search": "find",
    "codebase_search": "find",
    "find_by_name": "find",
    "glob_file_search": "find",
    "search_web": "find",
}


def agy_prefix_kind(tool_name: str, params: dict[str, Any] | None = None) -> str:
    """Map an agy tool onto a shared prefix kind (E-06).

    Falls back to the PARAMETER SHAPE when the name is unknown (`CommandLine` implies a command,
    `Query`/`Pattern` imply a search), and finally to the tool's own name, which
    `format_event_prefix` renders as `• <name>:` in the same column.
    """
    kind = _AGY_TOOL_PREFIX_KIND.get(tool_name)
    if kind:
        return kind
    params = params or {}
    if "CommandLine" in params or "command" in params or "cmd" in params:
        return "bash"
    if "Query" in params or "Pattern" in params:
        return "find"
    if "Target" in params and "Replacement" in params:
        return "edit"
    if "Content" in params and any(
        k in params
        for k in (
            "Path",
            "path",
            "filePath",
            "file_path",
            "AbsolutePath",
            "TargetFile",
        )
    ):
        return "write"
    return "tool"


def _read_agy_step_transcript(
    conversation_id: str,
    step_index: int | None,
    *,
    tracker: StreamTracker | None = None,
    app_data_dir: Path | None = None,
) -> dict[str, Any] | None:
    """Read a specific step record from Antigravity's transcript.jsonl.

    Returns the step dictionary if found, or None if absent, unreadable, or missing.
    Strictly fail-soft: catches all I/O and JSON errors and never raises.
    """
    if not conversation_id or step_index is None:
        return None

    # Check cache on tracker if available
    cache = getattr(tracker, "_agy_transcript_cache", None)
    if (
        cache is not None
        and getattr(tracker, "_agy_transcript_cid", None) == conversation_id
    ):
        if step_index in cache:
            return cache[step_index]

    try:
        if app_data_dir is None:
            raw_app_data = os.environ.get("ANTIGRAVITY_APP_DATA_DIR") or os.environ.get(
                "GEMINI_CLI_APP_DATA_DIR"
            )
            app_data_dir = (
                Path(raw_app_data)
                if raw_app_data
                else Path.home() / ".gemini" / "antigravity-cli"
            )

        transcript_path = (
            app_data_dir
            / "brain"
            / conversation_id
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        if not transcript_path.exists():
            return None

        offset = 0
        cache = None
        if tracker is not None:
            if getattr(tracker, "_agy_transcript_cid", None) != conversation_id:
                tracker._agy_transcript_cid = conversation_id
                tracker._agy_transcript_cache = {}
                tracker._agy_transcript_offset = 0
            cache = tracker._agy_transcript_cache
            offset = getattr(tracker, "_agy_transcript_offset", 0)

        with transcript_path.open("r", encoding="utf-8", errors="replace") as f:
            if offset > 0:
                f.seek(offset)
            while True:
                line = f.readline()
                if not line:
                    break
                line_str = line.strip()
                if not line_str or not line_str.startswith("{"):
                    continue
                try:
                    obj = json.loads(line_str)
                except Exception:
                    continue
                if isinstance(obj, dict):
                    idx = obj.get("step_index")
                    if idx is not None:
                        if cache is not None:
                            cache[idx] = obj
                        if idx == step_index:
                            if tracker is not None:
                                tracker._agy_transcript_offset = f.tell()
                            return obj
            if tracker is not None:
                tracker._agy_transcript_offset = f.tell()

        if cache is not None and step_index in cache:
            return cache[step_index]
    except Exception:
        pass
    return None


def render_agy_event(
    raw_line: str,
    pal: Palette,
    *,
    verbosity: int = 0,
    use_unicode: bool = True,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
    tracker: StreamTracker | None = None,
    app_data_dir: Path | None = None,
) -> str | None:
    """Translate one raw JSONL event from `agy --output-format stream-json` into a
    concise, colored terminal line.

    streamfmt (78jim-foc28) E-06. Tool lines now use the SHARED aligned prefix grammar
    (`render_stream.format_event_prefix`), so `aw agy run` and `aw oc run` put their payloads in the
    same column and a prefix added to the shared table reaches both hosts.

    WHAT IS NOT REACHABLE HERE, stated rather than claimed away. The agy schema is NOT the OpenCode
    schema: its fields are `event`/`step_update.state`/`step_update.tool_info.parameters` with
    `ACTIVE`/`DONE`/`ERROR` states and parameter names `CommandLine`/`Query`/`AbsolutePath`/
    `TargetFile`/`Pattern`. There is NO `filediff` equivalent and no additions/deletions anywhere, so
    an agy edit line CANNOT carry `(+A, -D)` and does not pretend to; it carries the repo-relative
    path instead of the bare basename it used to show. There is likewise no `todowrite` event, so no
    todo transition is computed. `tracker` accumulates tokens and cost from `step_update.usage`
    events and notes file modifications from `write_to_file` and `replace_file_content`.
    `duration_seconds` IS agy-only and is preserved.

    The new parameters are KEYWORD-ONLY WITH DEFAULTS because `tools/ipdrunner/runagy.py` re-exports
    every module attribute, so an existing two-argument `render_agy_event(line, pal)` call through
    that shim must keep working unchanged.
    """
    line = raw_line.rstrip("\n")
    trunc_ellipsis = "[\u2026]" if use_unicode else "[...]"
    if not line.strip():
        return None
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        if not strip_system_protocol_prefix(line):
            return None
        return pal("  " + _one_line(line, 350, ellipsis=trunc_ellipsis), "dim")

    event_type = event.get("event")
    if event_type == "init":
        init_data = event.get("init") or {}
        model = init_data.get("model", "antigravity")
        conv_id = event.get("conversation_id", "")
        cid_str = f" [session: {conv_id[:8]}...]" if conv_id else ""
        return pal(f"  \u2022 Initialized Antigravity ({model}){cid_str}", "dim")

    if event_type == "result":
        res = event.get("result") or {}
        status = res.get("status", "UNKNOWN")
        if status == "SUCCESS":
            return pal(f"  \u2713 Antigravity turn finished: {status}", "green")
        else:
            err = res.get("error") or status
            return pal(f"  \u2717 Antigravity turn failed: {err}", "red")

    if event_type == "step_update":
        step = event.get("step_update") or {}
        state = str(step.get("state", "")).upper()
        step_type = str(step.get("step_type", ""))

        usage = step.get("usage") or event.get("usage")
        if tracker is not None and isinstance(usage, dict) and state == "DONE":
            inp = int(
                usage.get("input_tokens")
                or usage.get("prompt_tokens")
                or usage.get("input")
                or 0
            )
            out = int(
                usage.get("output_tokens")
                or usage.get("completion_tokens")
                or usage.get("output")
                or 0
            )
            cache_raw = (
                usage.get("cache_read_tokens")
                if "cache_read_tokens" in usage
                else usage.get("cache") or 0
            )
            if isinstance(cache_raw, dict):
                cache_val = int(cache_raw.get("read") or 0) + int(
                    cache_raw.get("write") or 0
                )
            elif isinstance(cache_raw, (int, float)):
                cache_val = int(cache_raw)
            else:
                cache_val = 0
            cost = float(
                step.get("cost") or event.get("cost") or usage.get("cost") or 0.0
            )
            tracker.update(inp=inp, out=out, cache=cache_val, cost=cost)

        if step_type == "tool":
            # Active tool events are suppressed to prevent double output in live streams;
            # the line is rendered once when the tool reaches a terminal state (DONE/ERROR/FAILED).
            if state not in AGY_TERMINAL_STATES:
                return None
            raw_tool_info = step.get("tool_info")
            tool_info = (
                raw_tool_info if isinstance(raw_tool_info, (dict, Mapping)) else {}
            )
            tool_name = agy_tool_name(step) or "tool"
            params = tool_info.get("parameters") or {}
            kind = agy_prefix_kind(str(tool_name), params)
            if tracker is not None and state == "DONE":
                if tool_name in (
                    "write_to_file",
                    "write_file",
                    "replace_file_content",
                    "multi_replace_file_content",
                    "edit_file",
                ) or kind in ("edit", "write"):
                    p = (
                        params.get("TargetFile")
                        or params.get("AbsolutePath")
                        or params.get("Path")
                        or params.get("path")
                        or params.get("filePath")
                        or params.get("file_path")
                        or params.get("File")
                        or params.get("file")
                    )
                    if p:
                        tracker.note_modified_file(
                            _relativize_path(str(p), repo_root, work_dir=work_dir)
                        )
            # streamfmt (78jim-foc28) E-06: the same tier rule the oc renderer applies. A read or a
            # search does not change the repository, so it is suppressed at the default tier and
            # surfaced at `-v`.
            if kind in ("read", "find") and verbosity < 1:
                return None
            cmd = ""
            plain_phrase = False
            if "CommandLine" in params:
                cmd = str(params["CommandLine"])
            elif "command" in params:
                cmd = str(params["command"])
            elif "cmd" in params:
                cmd = str(params["cmd"])
            elif "Query" in params:
                cmd = f"grep {params['Query']}"
            elif any(
                k in params
                for k in (
                    "AbsolutePath",
                    "TargetFile",
                    "Path",
                    "path",
                    "filePath",
                    "file_path",
                    "File",
                    "file",
                )
            ):
                raw_p = (
                    params.get("AbsolutePath")
                    or params.get("TargetFile")
                    or params.get("Path")
                    or params.get("path")
                    or params.get("filePath")
                    or params.get("file_path")
                    or params.get("File")
                    or params.get("file")
                )
                rel = _relativize_path(str(raw_p), repo_root, work_dir=work_dir)
                if kind == "read":
                    start = params.get("StartLine") or params.get("start_line")
                    end = params.get("EndLine") or params.get("end_line")
                    if start is not None and end is not None:
                        rel = f"{rel} (lines {start}-{end})"
                    elif start is not None:
                        rel = f"{rel} (from line {start})"
                cmd = rel
            elif "Pattern" in params:
                cmd = str(params["Pattern"])
            elif tool_name == "manage_task" or "TaskId" in params or "Action" in params:
                action = str(params.get("Action", "")).strip("\"'")
                task_id = str(params.get("TaskId", "")).strip("\"'")
                task_ref = task_id.split("/")[-1] if task_id else ""
                phrase = _MANAGE_TASK_PHRASES.get(action.lower())
                if phrase and (task_ref or action.lower() == "list"):
                    cmd = phrase.format(task=task_ref)
                    plain_phrase = True
                else:
                    parts = [p for p in (action, task_ref) if p]
                    cmd = " ".join(parts)
                if not cmd and "toolSummary" in params:
                    cmd = str(params["toolSummary"]).strip("\"'")
            elif (
                tool_name == "schedule"
                or "DurationSeconds" in params
                or "CronExpression" in params
            ):
                dur = str(params.get("DurationSeconds", "")).strip("\"'")
                cond = str(params.get("TimerCondition", "")).strip("\"'")
                prompt = str(params.get("Prompt", "")).strip("\"'")
                cron = str(params.get("CronExpression", "")).strip("\"'")
                if dur:
                    cond_ref = (
                        f" ({cond.split('/')[-1]})" if cond and cond != "never" else ""
                    )
                    cmd = f"wait {dur}s{cond_ref}"
                    if prompt:
                        cmd += f": {prompt}"
                elif cron:
                    cmd = f"cron {cron}"
                elif prompt:
                    cmd = prompt
                elif "toolSummary" in params:
                    cmd = str(params["toolSummary"]).strip("\"'")
            elif "Url" in params or "url" in params:
                cmd = str(params.get("Url") or params.get("url")).strip("\"'")
            elif "query" in params:
                cmd = str(params["query"]).strip("\"'")
            elif "Recipient" in params:
                recipient = str(params["Recipient"]).strip("\"'").split("/")[-1]
                msg = str(params.get("Message", "")).strip("\"'")
                cmd = f"to {recipient}: {msg}" if recipient else msg
            elif "toolSummary" in params:
                cmd = str(params["toolSummary"]).strip("\"'")
            elif "toolAction" in params:
                cmd = str(params["toolAction"]).strip("\"'")
            elif "Description" in params:
                cmd = str(params["Description"]).strip("\"'")

            # When kind is a recognized class with an aligned prefix (bash, edit, write, read, find),
            # the prefix (e.g. "✎ edit:", "▶ write:", "❯ bash:", "◀ read:", "⌕ find:") already
            # conveys the action class, so drop the redundant tool name (replace_file_content,
            # write_to_file, run_command, view_file, etc.) and show the payload directly.
            # For unmapped/generic tools (kind == "tool"), format as "{tool_name}: {detail}" when
            # detail is present (e.g. "manage_task: status task-12", "schedule: wait 300s").
            # When no informative detail is extractable at default verbosity (and not in an
            # error/failed state), suppress the uninformative bare tool event.
            if kind in ("bash", "edit", "write", "read", "find"):
                summary = (
                    _one_line(cmd, 350, ellipsis=trunc_ellipsis)
                    if cmd
                    else str(tool_name)
                )
            else:
                if cmd and plain_phrase:
                    summary = _one_line(cmd, 350, ellipsis=trunc_ellipsis)
                elif cmd:
                    summary = (
                        f"{tool_name}: {_one_line(cmd, 350, ellipsis=trunc_ellipsis)}"
                    )
                elif verbosity < 1 and _AGY_STATE_TO_STATUS.get(state, "") not in (
                    "error",
                    "failed",
                ):
                    return None
                else:
                    summary = str(tool_name)
            status = _AGY_STATE_TO_STATUS.get(state, "")
            if status in ("error", "failed"):
                prefix_style = "red"
            elif status in ("running", "pending", "in_progress"):
                prefix_style = "yellow"
            else:
                prefix_style = "bold"
            head = (
                format_event_prefix(kind, pal, use_unicode, style=prefix_style)
                + summary
            )
            if state == "DONE":
                # `duration_seconds` is AGY-ONLY (the oc stream has no per-tool duration) and is
                # preserved deliberately.
                dur = step.get("duration_seconds")
                if dur is not None:
                    head += pal(f" ({dur:.2f}s)", "dim")
            if verbosity >= 2 and params:
                # The only extra detail the agy schema affords at `-vv`. There is NO `filediff`
                # equivalent and no diagnostics payload, so the oc renderer's diff hunks and
                # Pyright entries are simply NOT REACHABLE here; the raw parameters are.
                head += "\n" + pal(
                    "      "
                    + _one_line(
                        json.dumps(params, sort_keys=True, default=str),
                        350,
                        ellipsis=trunc_ellipsis,
                    ),
                    "dim",
                )
            return head

        if step_type == "agent_response" and state == "DONE":
            step_idx = step.get("step_index")
            conv_id = step.get("conversation_id") or event.get("conversation_id", "")
            rec = _read_agy_step_transcript(
                conv_id,
                step_idx,
                tracker=tracker,
                app_data_dir=app_data_dir,
            )
            if rec:
                raw_text = rec.get("thinking") or rec.get("content") or ""
                text = strip_system_protocol_prefix(raw_text)
                text = _one_line(text.strip(), limit=None)
                if text:
                    prefix = format_event_prefix(
                        "think", pal, use_unicode, style="cyan"
                    )
                    return f"{prefix}{text}"
            return None

        if step_type == "subagent":
            if state not in AGY_TERMINAL_STATES:
                return None
            subagent = step.get("subagent_info") or {}
            subagents = subagent.get("subagents", [])
            count = len(subagents) if isinstance(subagents, list) else 1
            noun = "child" if count == 1 else "children"
            status = _AGY_STATE_TO_STATUS.get(state, "")
            if status in ("error", "failed"):
                prefix_style = "red"
            elif status in ("running", "pending", "in_progress"):
                prefix_style = "yellow"
            else:
                prefix_style = "bold"
            return (
                format_event_prefix("child", pal, use_unicode, style=prefix_style)
                + f"{count} {noun} {state.lower()}"
            )

    return None


# `StallTimeout` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


# `EmptyStatusSelection` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


class StallWatchdog(runner_shared.StallWatchdog):
    """Watchdog thread that terminates the child process if its stream is quiet for too long.

    hostdedup Order 01 (`54zay-qid96`) E-02: the LOGIC now has one definition, in `runner_shared`. This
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


def run_checked(
    argv: list[str], cwd: Path | None = None, env: dict[str, str] | None = None
) -> str:
    """Run ``argv``, returning stdout, raising `DriverError` on a nonzero exit.

    rununify 02 (`46fix-faq80`) E-05: the IMPLEMENTATION is the single shared
    `runner_shared.run_checked`; this is a one-line wrapper that binds `pinned_child_env`, which
    this module already imports from `oc_runipd` (the pin has ONE definition by design; see the
    lanetruth note on that import). It deliberately keeps the ORIGINAL name and signature, so all
    9 call sites in this module are untouched.

    WHY A WRAPPER AND NOT A THREADED PARAMETER: see the identical note on `oc_runipd.run_checked`.
    """
    return runner_shared.run_checked(argv, cwd, env, env_builder=pinned_child_env)


# rununify 02 (`46fix-faq80`) E-05: three one-line wrappers over the shared git helpers. Their bodies call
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


# fullauto Order 01 (62haf-ser76), OQ-02: the automated-actor provenance for a `--full-auto` clear. See
# `runner_shared.set_plan_approved` for the full rationale.
#
# hostdedup Order 01 (`54zay-qid96`) E-08: READ FROM THE DESCRIPTOR rather than re-spelled as a literal, so
# this name and `AGY_HOST_LABELS.full_auto_actor` CANNOT DISAGREE. The value is unchanged
# (`"aw agy run --full-auto"`). THIS IS THE HOST THE DEFECT WOULD HAVE HIT: `set_plan_approved`'s two
# bodies were byte-identical, so a verbatim lift would have had this host's auto-approvals recorded as
# performed by `aw oc run` in permanent plan history.
FULL_AUTO_ACTOR = runner_shared.AGY_HOST_LABELS.full_auto_actor
# Plan 96bof-waq26 E-02: READ FROM RUNNER_SHARED rather than defined as an independent literal. The actor
# above is host-VARYING and so is descriptor data; the approval message is host-INVARIANT and so is a
# shared constant. Both are references for the same underlying reason: exactly one place each value
# is written.
FULL_AUTO_APPROVAL_MESSAGE = runner_shared.FULL_AUTO_APPROVAL_MESSAGE


def set_plan_approved(
    repo: Path, id6: str, message: str = FULL_AUTO_APPROVAL_MESSAGE
) -> None:
    """Transition a reviewed plan to `auto-approved` via `aw set` - NOT to human `approved`.

    hostdedup Order 01 (`54zay-qid96`) E-02/E-08: now a thin wrapper over the ONE definition in
    `runner_shared`, which holds the full rationale. THE ACTOR IS PASSED AS DATA, through
    `AGY_HOST_LABELS.full_auto_actor`, and this host is precisely the one a naive lift would have
    harmed: the two host bodies were byte-identical, so a verbatim move would have recorded every
    Antigravity auto-approval as performed by `aw oc run` in permanent plan history. This module's
    `FULL_AUTO_ACTOR` reads the same descriptor field and is still asserted by
    `tests/test_agy_runipd_cli.py`.
    """
    return runner_shared.set_plan_approved(
        repo,
        id6,
        message,
        labels=runner_shared.AGY_HOST_LABELS,
        argv_builder=pinned_module_argv,
        run_checked=run_checked,
    )


# rununify 04 (`10mey-yew84`): one-line wrapper over the shared definition. Measured before the lift, the
# shared body returns byte-identically to this host's own copy on every state this host produces; the
# `variant`/`profile` branches it also carries are simply unreached here, because no profile subsystem
# on this host populates those keys.
def driver_actor(state: dict[str, Any]) -> str:
    return runner_shared.driver_actor(state, labels=runner_shared.AGY_HOST_LABELS)


# rununify 05 (`74gon-boh52`) E-04: the `driver_begin` LAUNCHER BODY is now defined ONCE in
# `runner_shared` and this is the one-line wrapper that binds this host's pin helpers (which are
# defined in `oc_runipd` and so cannot move into the shared module; see the shared definition's note
# and the `46fix-faq80` OQ-02 ruling that prescribes injection for exactly this case).
#
# THIS HOST GAINS A CORRECTNESS FEATURE, which is the whole point of adopting oc's version rather than
# keeping this one. The body that used to live here accepted no `isolated` and layered no baseline
# declaration onto the child env, so an ISOLATED `aw agy run` turn asked `aw ipd begin` to gate on the
# MAIN tree's cleanliness while the turn would actually execute in a LANE. That refused unrelated lanes
# over a co-worker's uncommitted edit to a commonly-scoped file. The signature gains the same
# keyword-only `isolated` (default `False`), so the existing three-argument call shape is unaffected.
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


# rununify 04 (`10mey-yew84`): one-line wrapper over the shared definition, binding THIS host's labels.
# The two copies differed ONLY by the `aw oc run` / `aw agy run` string they write into a plan's
# PERMANENT finalize record, which is why the shared version takes no default for it.
def _compute_scope_reconciliation(
    repo: Path, plan_path: Path
) -> runner_shared.ScopeReconciliation:
    return runner_shared.compute_scope_reconciliation(
        repo, plan_path, labels=runner_shared.AGY_HOST_LABELS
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

    hostdedup Order 01 (`54zay-qid96`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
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
        labels=runner_shared.AGY_HOST_LABELS,
        env_builder=pinned_child_env,
        argv_builder=pinned_module_argv,
        run_id=run_id,
    )


# --- driverfin-02 (66saz-vam85): per-run worktree isolation + integrate-back ---------------------------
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
# laneorphan-01 (`72voq-qan62`): the lane name is NO LONGER always `aw/lane/<id6>`. Allocation is now
# idempotent for the same lane identity, so when a leftover lane holds work (or a live process owns
# it) allocation returns an ATTEMPT-SCOPED lane (`aw/lane/<id6>_attemptN`). ALWAYS read
# `handle.branch`/`handle.path`; never reconstruct the name from the id6.


# --- laneorphan-01 (`72voq-qan62`) E-05/E-06/E-09/E-10: lane reclamation on interrupt -------------------
#
# An interrupt must PRESERVE-AND-RECORD, never leak and never destroy. Before this, a CTRL-C left lane
# worktrees and branches behind with no record, and the next run of that Set hard-failed at allocation
# on its own debris.
#
# NO SIGNAL HANDLER IS REGISTERED HERE, deliberately. `runstop` Phase 5 (`13tig-nuq61`, already approved)
# owns installing the SIGINT escalation ladder (spec `62zek-fof27` R12) and the SIGTERM handler (R13) in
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
# 99dum-kuh39 / 81mot-vif82 E-05: Declined to share. `_LANE_PROMPT_DISABLED` is mutable per-process state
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
    """THE lane-reclamation decision, ONE implementation in `runner_shared` (`46yem-jud73` E-03).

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
    """Reclaim lanes allocated to this run at run end (lanegc 26qih-quy95 E-02)."""
    return runner_shared.reclaim_run_lanes(
        repo,
        run_dir,
        state,
        interactive=interactive,
        reason=reason,
    )


# `sync_receipt_into_worktree` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


# integpath-02 (`56pah-vup83`): `build_lane_outcome`, `dirty_tree_overlap` and `integrate_lane_branch` were
# defined HERE AND in `oc_runipd`, and had already drifted. The implementations are now the single
# shared ones in `runner_shared`; what remains is a wrapper at the ORIGINAL name and signature per
# symbol, so no call site in this module changed. See the fuller note at the oc twin.
#
# THE `host_label` BINDING BELOW IS THIS FILE'S WHOLE STAKE IN THE MOVE: the shared function gives it
# no default, and this wrapper is what keeps a merge commit on main reading `integrate(aw agy run)`
# rather than silently claiming the other driver did the integration.


def build_lane_outcome(repo: Path, handle: Any, id6: str) -> Any:
    """Build this host's `orchestrate_isolation.LaneOutcome` for a finalized lane branch.

    integpath-02 (`56pah-vup83`): one-line wrapper over the single shared implementation, binding THIS
    host's `run_checked` (which itself binds `pinned_child_env`).
    """
    return runner_shared.build_lane_outcome(repo, handle, id6, run_checked=run_checked)


# runnerlayer Order 02 (`14kiy-fip96`), backlog `34saw-rug18`: FOUR ONE-LINE WRAPPERS, in the shape `46fix-faq80`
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
        host_label=runner_shared.AGY_HOST_LABELS.command,
    )


def collect_lane_earned_paths(repo: Path, handle: Any) -> list[str]:
    """The repo-relative paths a LANE BRANCH produced (dirtygates-03 `79yuh-rod24` E-03).

    The MIRROR of the oc twin and equally thin: it binds THIS host's `run_checked` and nothing else.
    The implementation and its rationale live once in `runner_shared.collect_lane_earned_paths`, so
    neither host imports it from the other (backlog `34saw-rug18`).
    """
    return runner_shared.collect_lane_earned_paths(
        repo, handle, run_checked=run_checked
    )


# `make_integration_validation_runner` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


def evaluate_clean_base_for_launch(
    repo: Path, *, shared_tree: bool = False
) -> lane_containment.CleanBaseResult:
    """lanectn Order 02 (`43qeb-fip42`) E-05, spec R5.4: is `repo` a complete base for an unattended turn?

    hostdedup Order 01 (`54zay-qid96`): now a thin wrapper over the ONE definition in `runner_shared`. It
    supplies the git invocation and the `--untracked-files=no` scope, while the RULE lives once in
    `lane_containment.evaluate_clean_base`. Re-deciding here what counts as dirty would fork the rule
    (spec R6.1) and let the hosts drift on a containment guarantee (CID-3).

    `shared_tree` is PASSED THROUGH, never interpreted (dirtybase `28wun-bip93` E-03): it selects which true
    refusal sentence the shared rule produces and changes nothing about what counts as dirty.
    """
    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree)


def integrate_lane_branch(
    repo: Path, handle: Any, id6: str, validation_runner: Any
) -> tuple[bool, str, str]:
    """Integrate a verified lane branch back to main behind the REUSED integration gate.

    integpath-02 (`56pah-vup83`): the IMPLEMENTATION is the single shared `runner_shared
    .integrate_lane_branch`, whose docstring carries the full contract (the dirty-tree refusal, the
    gate call, `--ff-only` then the controlled `--no-ff` fallback, the abort that leaves main clean,
    and the three returned `kind` values). This wrapper binds THIS host's `run_checked` and its OWN
    `host_label`.

    dirtygates Order 05 (`51dec-bug42`) E-03/E-06: it now also binds `action_kind="execute"` as a LITERAL,
    exactly as it binds `host_label`, so this wrapper's SIGNATURE is unchanged and the shipped contract
    test asserting each wrapper's kwonly list is EMPTY stays green. The review path uses the sibling
    `integrate_review_lane_branch` below.
    """
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        validation_runner,
        host_label="aw agy run",
        run_checked=run_checked,
        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
    )


def integrate_review_lane_branch(
    repo: Path, handle: Any, id6: str
) -> tuple[bool, str, str]:
    """Integrate a REVIEW lane back to main: one merge, no revalidation (`51dec-bug42` E-03/E-06, OQ-01).

    The agy twin of `oc_runipd.integrate_review_lane_branch`, binding THIS host's `host_label` so a
    review's merge subject on main still reads `integrate(aw agy run): ...`. It takes NO
    `validation_runner`, which is what makes the revalidation skip structural: there is no runner to
    pass because a review produces nothing to revalidate, and a caller therefore cannot supply a
    synthetic validation result through this path even by mistake.
    """
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        None,
        host_label="aw agy run",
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
    """integpath-03 (`23cok-mih99`) E-03/E-04/E-05, forkresid (`96dub-bex43`) E-04: re-attempt THIS host's deferred integrations.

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
    """integpath-04 (`44wux-qiz50`) / 58hop-deg64 (`11cow-wac11`): thin wrapper over runner_shared."""
    return runner_shared._integrate_stranded_lanes(
        run_dir,
        state,
        integrate=integrate_lane_branch,
        suite_check=run_suite_check,
        save_state=save_state,
        process_backlog_close=process_backlog_close,
    )


def run_lock(run_dir: Path):
    """Hold the run's ``driver.lock`` for this driver process.

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for the `platform_lock` acquisition, the ``dup``ed-descriptor ``pid=`` write
    and the observable release (spec `62zek-fof27` R2, IPD `22pik-raj19`). Symmetry with the other host is now BY
    CONSTRUCTION rather than maintained by hand (CID-3).
    """
    return runner_shared.run_lock(run_dir)


def enforce_dependency_preflight(
    repo: Path, plan_paths: list[Path], *, phase: str = "pre-execution"
) -> list[tuple[str, str, str]]:
    """Fail CLOSED on an invalid selected dependency graph BEFORE any host session starts.

    Delegates to the shared implementation. The `except`/re-raise below is now a NO-OP for the case
    it was written for, and it is KEPT DELIBERATELY; see the note inside.
    """
    # THERE IS NO LONGER A RUNNER-TO-RUNNER IMPORT HERE AT ALL (runnerlayer Order 02 `14kiy-fip96`,
    # backlog `34saw-rug18`). This used to read `from agent_workflows.oc_runipd import
    # enforce_dependency_preflight`, and it carried a long note explaining that the SYMBOL-LEVEL
    # spelling was chosen over the module-alias spelling so revgate's substring guard
    # (tests/test_review_findings_cascade.py::test_no_runner_to_runner_import) stayed meaningful for
    # the blanket-dependency case it targets. That guard no longer exists (retired in `d27e5eac8` and
    # `19313eed7`). That note was an accommodation to a coupling that no longer exists: the preflight
    # is DEFINED in `runner_shared` now, so this import crosses no host-to-host boundary and the
    # spelling carries no significance beyond style.
    from agent_workflows.runner_shared import (
        enforce_dependency_preflight as _oc_enforce_dependency_preflight,
    )

    # rununify 02 (`46fix-faq80`) SETTLED THIS WRAPPER'S FATE, and the answer is KEEP, narrowed.
    #
    # It existed because the two drivers defined `DriverError` as two DISTINCT classes, so a refusal
    # raised on the OpenCode side was invisible to `except DriverError` here and surfaced as an
    # unhandled traceback instead of a clean `runagy: ...` exit. There is now ONE class, so the
    # translation is unnecessary and the `except _OcDriverError` half was DELETED with its import.
    #
    # The re-raise stays as a `RuntimeError` guard rather than being removed outright, because
    # removing it is NOT behavior-neutral in one respect worth naming: the old wrapper re-raised the
    # BASE `DriverError`, which DOWNGRADED any subclass (`ToolIdentityError`) and would defeat an
    # `except ToolIdentityError` upstream. Today the shared preflight raises only the base class, so
    # that downgrade is unobservable - but preserving the message-and-exit shape while removing the
    # type-flattening is strictly better than either the old translation or no handler at all.
    try:
        return _oc_enforce_dependency_preflight(repo, plan_paths, phase=phase)
    except DriverError:
        # Already the ONE shared class (or a subclass, whose type is now PRESERVED rather than
        # flattened): `main` catches it and prints its `runagy: ...` message. Nothing to translate.
        raise


# rununify 06 (`27map-vos14`) E-02/E-03: `PlanRecord` and `parse_plan_file` are IMPORTED from
# `runner_shared`, not defined here.
#
# WHAT WAS HERE AND WHY IT IS GONE. This module used to define its OWN `PlanRecord` - identical to oc's
# except that it LACKED oc's `kind` field - and its own `parse_plan_file` to build it. `46fix-faq80` pinned
# that split deliberately and wrote a test forbidding unification, deferring it to "a later child".
# THIS WAS THAT CHILD, and the override is legitimate because the split's premise DISSOLVED: when it
# was pinned this driver had no use for `kind`, and it now imports the shared `action_for`, which READS
# `kind` to detect an orchestrator. So the missing field bought nothing and cost a redundant disk read
# per plan, through the private `_plan_kind` helper that is also gone from the record path.
#
# THE FIELD SET IS oc's, per the Set's standing "oc is preferred" ruling, and it was measured to be a
# strict SUPERSET of this module's, differing in exactly `kind` - so this host LOST NOTHING and GAINED
# the field it was re-reading from disk. The two pins that asserted the split were INVERTED rather than
# deleted (`tests/test_runner_shared.py::DiscoverPlansRecordTypeTests` and the single record-shape
# assertion in `tests/test_orchestrator_retirement.py`), each now citing `27map-vos14`.
# THE THREE READERS COME FROM `runner_shared` NOW, NOT FROM `oc_runipd`. They moved with
# `parse_plan_file`, which closes over them, and the redirection REDUCES the oc-to-agy import coupling
# backlog `34saw-rug18` tracks by three (56 -> 53; the re-measuring test in
# `tests/test_orchestrator_probe_cache.py` was an exact oc-to-agy import-count baseline deleted with that
# file in `19313eed7`, so the count is a historical measurement, not a live assertion). `_read_kind`'s
# old import comment here said the reader had to stay in `oc_runipd` "because moving it means moving
# `_KIND_RE` and the whole front-matter reader family with it, which is `34saw-rug18`'s job"; moving
# `parse_plan_file` required exactly that, so it was done, and `_KIND_RE`/`_PLAN_FILENAME_RE` moved
# too rather than being left as duplicate constants.
# (The import itself is hoisted to the top-of-file shared-import block, per E402.)


# plan `54sat-pec49`: re-export discover_plans from runner_shared; unified parser and record type.
# (The import itself is hoisted to the top-of-file shared-import block, per E402.)


# rununify 02 (`46fix-faq80`) E-08: one-line wrapper over the shared `validate_manifest`, binding
# `parse_dependency_token` (opencode-owned; the token grammar has ONE definition by design).
def validate_manifest(manifest: dict[str, Any]) -> None:
    runner_shared.validate_manifest(
        manifest, parse_dependency_token=parse_dependency_token
    )


# rununify 06 (`27map-vos14`) E-03: `_plan_kind` and `build_dynamic_manifest` are GONE from this module, and
# the two removals are for DIFFERENT reasons, which matters because conflating them would have caused a
# regression.
#
# `build_dynamic_manifest` is now IMPORTED from `runner_shared` (see the import block below). The two
# hosts' versions differed in exactly ONE expression - `'kind': rec.kind` on oc versus
# `'kind': _plan_kind(rec.path)` here - so unifying the record collapsed the symbol for free.
#
# `_plan_kind` HAD TWO CALLERS AND ONLY ONE OF THEM WAS THE RECORD SPLIT. Its docstring described only
# that first one (the `build_dynamic_manifest` line above), and deleting the helper on the strength of
# that docstring would have destroyed the SECOND caller, a LEGACY-MANIFEST FALLBACK in
# `initialize_run` with an entirely independent reason: a hand-written manifest carrying no `kind` key
# made an APPROVED ORCHESTRATOR derive `execute` and be AGENT-EXECUTED, the exact defect
# orchretire-03 (`74son-qip74`) fixed, and no test covered it. So the first caller became `rec.kind` and the
# second was LIFTED to `runner_shared.plan_kind_from_file` / `resolve_manifest_kind` - given to BOTH
# hosts rather than kept here, because oc lacked it entirely and the two hosts therefore DISAGREED
# about a correctness gate in oc's disfavor (`27map-vos14` OQ-03, resolved by the maintainer 2026-09-16).
# `tests/test_rununify_record.py` was deleted in `19313eed`; live guard: `tests/test_orchestrator_kind_derivation.py`.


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

    This is the residue `14kiy-fip96` left behind: it re-homed 64 symbols and deliberately did not take
    this one, and retired plan `22xur-dow57` would have taken it as part of a twelve-symbol lift whose other
    half main had already done differently. Lifted on its own, 2026-09-23.

    THE POSITIONAL SIGNATURE IS PRESERVED, including `types` defaulting to `None`, because shipped
    tests call this with three positional arguments.
    """
    return runner_shared.expand_selectors(
        manifest, selectors, repo, types, labels=runner_shared.AGY_HOST_LABELS
    )


# orchretire-03 (`74son-qip74`) E-04: the local `determine_action` that lived here is DELETED, not kept as a
# wrapper. It was a re-fork of oc's, and the divergence that mattered was not in its body but in what sat
# NEXT to it: oc also had `action_for`, and this module did not, so the two hosts derived different
# actions for the same plan. Both names are now imported from `runner_shared` at the top of this module.


# revsweep 91kat-jer88 E-03: the `--action` vocabulary spec 76hik-sih74 2.1 declares, in PARITY with the oc
# runner. `review` and `plan` are implemented; `execute` is registered for grammar parity and
# refused honestly.
# rununify 04 (`10mey-yew84`): relocated to `runner_shared`; re-exported for existing call sites.
ACTION_CHOICES = runner_shared.ACTION_CHOICES
ACTION_IMPLEMENTED = runner_shared.ACTION_IMPLEMENTED


# rununify 04 (`10mey-yew84`): one-line wrapper over the shared definition. The safety content (spec
# 76hik-sih74 2.6's three refusals) now has ONE implementation; only the `aw agy review` hint is per-host.
# The previous local docstring made two claims that were FALSE and are not carried forward: that
# `--full-auto` "DEFAULTS TO TRUE on this host" (it is False on both, measured) and that the derived
# action comes from `determine_action` (both hosts call `action_for`). See the shared docstring.
def enforce_requested_action(
    requested: str | None,
    items: list[tuple[str, str, str]],
) -> None:
    runner_shared.enforce_requested_action(
        requested, items, labels=runner_shared.AGY_HOST_LABELS
    )


def resolve_agy(explicit_path: str | None) -> str:
    """Return an executable agy path or raise HostSpawnError."""
    if explicit_path:
        cand = Path(explicit_path).expanduser()
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand.resolve())
        discovered = shutil.which(str(explicit_path))
        if discovered:
            return discovered
        raise HostSpawnError(f"The --agy path is not executable: {cand}")
    discovered = shutil.which("agy")
    if discovered:
        return discovered
    raise HostSpawnError(
        "Cannot find 'agy' on PATH. Install Antigravity CLI or pass --agy PATH."
    )


# Default runbook text read from `runner_shared` (99dum-kuh39 / 81mot-vif82 E-04).
DEFAULT_RUNBOOK_TEXT = runner_shared.DEFAULT_RUNBOOK_TEXT


def assert_verification_flags_are_distinct(start_parser: Any) -> None:
    """Prove the two verification spellings did not COLLIDE at parser build (`56hip-xaj94` E-02, F-14).

    THE HAZARD THIS CLOSES, measured rather than imagined. `BooleanOptionalAction` auto-generates a
    `--no-X` for every option string it is given, so registering `--validate` with oc's alias list
    (`--verify`, `--audit`) would generate `--no-verify` and `--no-audit`, which this parser already
    declares. With the default `conflict_handler` that raises at build time and is impossible to
    miss. With `conflict_handler="resolve"` it does something far worse and SILENT: the new action
    STEALS `--no-verify`/`--no-audit`, and the shipped spelling stops meaning what every existing
    invocation and every piece of documentation says it means.

    CHECKED AT THE PARSER, not at a parsed namespace, deliberately. The collision is a property of
    HOW THE PARSER WAS BUILT, so this is the only place it is decidable; a namespace-level check
    cannot distinguish a stolen flag from a hand-constructed `Namespace` that simply omitted the
    attribute, and several shipped tests legitimately build exactly such namespaces.
    """

    by_option: dict[str, str] = {}
    for action in getattr(start_parser, "_actions", []):
        for option in action.option_strings:
            by_option[option] = action.dest
    for option, expected in (
        ("--validate", "validate"),
        ("--no-validate", "validate"),
        ("--no-verify", "no_verify"),
        ("--no-audit", "no_verify"),
    ):
        actual = by_option.get(option)
        if actual != expected:
            raise DriverError(
                f"internal: {option} resolves to dest {actual!r}, expected {expected!r}. The two "
                f"verification spellings have collided, which would silently change what "
                f"--no-verify means on the host whose shipped posture is verification ON"
            )


def verification_flag_tristate(args: argparse.Namespace) -> Optional[bool]:
    """This host's TWO spellings collapsed into ONE tri-state (`56hip-xaj94` E-02).

    `--validate` / `--no-validate` is the tri-state (`True` / `False` / `None`, where `None` means
    the operator said nothing and the runner-profile store decides). `--no-verify` (with its
    `--no-audit` alias) is the SHIPPED spelling every existing invocation and every piece of
    documentation uses, so it is RETAINED unchanged and means exactly `--no-validate`.

    A CONTRADICTORY PAIR IS REFUSED rather than resolved by precedence. Measured: argparse accepts
    `--no-verify --validate` happily, parsing to `validate=True, no_verify=True`, so this check is
    hand-written and not an argparse freebie. Letting either spelling silently win would make a
    verification decision the operator did not make, and BOTH directions of that error are bad: one
    skips a check that was asked for, the other pays for a check that was declined.

    AN ABSENT ATTRIBUTE READS AS "NOT PASSED", which is the safe direction and is not the F-14
    hazard. Absence here means a hand-built `Namespace` (several shipped tests construct partial ones
    on purpose), and treating it as "no flag" leaves the decision to the profile store, whose floor
    on this host is verification ON. The flag-collision hazard is a property of the PARSER and is
    refused there instead, by :func:`assert_verification_flags_are_distinct`.
    """

    validate = getattr(args, "validate", None)
    no_verify = getattr(args, "no_verify", False)
    if bool(no_verify) and validate is True:
        raise runner_shared.RunFlagRefusal(
            "--no-verify (or --no-audit) and --validate contradict each other: one asks to skip "
            "turn-2 verification and the other asks to run it. Pass exactly one; --no-verify is "
            "the same request as --no-validate"
        )
    # 69dax-mus36 E-05: close narrower agy hole on --validate --no-validate using shared predicate
    runner_shared.refuse_contradictory_verification_flags(args)
    if bool(no_verify):
        return False
    return validate


def resolve_verification_decision(
    args: argparse.Namespace,
) -> runner_shared.VerificationDecision:
    """Resolve WHETHER this run verifies, through the ONE shared helper (`56hip-xaj94` E-04).

    A one-line binding, deliberately: the precedence chain lives in
    `runner_shared.resolve_verification_decision` so both hosts consume the same resolution, and
    only the flag-reading and the polarity translation are per host. Passes `args.profile`
    (extracted from a leading `as <profile>` clause in `main()`) so explicit flags, named
    profiles, per-runner defaults, `defaults.validate`, and the `agy` registry row resolve
    through one precedence chain.
    """

    return runner_shared.resolve_verification_decision(
        runner="agy",
        profile=getattr(args, "profile", None),
        validate=verification_flag_tristate(args),
    )


def initialize_run(args: argparse.Namespace) -> Path:
    """Initialize a run, freezing queue items (including "from_backlog") and options via runner_shared.initialize_run_core.

    Freezes queue items with "from_backlog" and runs report_untracked_dirt_at_run_start.
    Evaluates __file__ in the runner module so driver identity attributes to this host.
    """
    # Resolve the Antigravity launch profile (model + verification decision) once here, at the
    # pre-durable seam BEFORE any run directory is created, so unknown or wrong-runner profiles
    # fail closed with exit 2 and cost nothing durable.
    cli_model = getattr(args, "model", None)
    try:
        cfg = runner_profiles.load()
        resolved = runner_profiles.resolve(
            cfg,
            runner="agy",
            profile=getattr(args, "profile", None),
            model=cli_model,
            validate=verification_flag_tristate(args),
        )
    except runner_profiles.RunnerProfileError as exc:
        raise DriverError(f"runner profile: {exc}") from exc
    config_model, model_source = agy_models.resolve_agy_default_model()
    if cli_model:
        effective_model = cli_model
        explicit_model: str | None = cli_model
        effective_source = "cli-argument"
    elif resolved.model:
        effective_model = resolved.model
        explicit_model = resolved.model
        effective_source = "runner-profile"
    else:
        effective_model = config_model
        explicit_model = None
        effective_source = model_source

    raw_review_effort = getattr(args, "review_effort", None)
    host_options = {
        "agy_executable": getattr(args, "agy_executable", None)
        or getattr(args, "agy", None),
        "model": effective_model,
        "explicit_model": explicit_model,
        "effort": getattr(args, "effort", None),
        **(
            {"review_effort": raw_review_effort}
            if raw_review_effort is not None
            else {}
        ),
        "timeout": getattr(args, "timeout", DEFAULT_TIMEOUT),
        "new_session": getattr(args, "new_session", False),
        "dangerously_skip_permissions": getattr(
            args, "dangerously_skip_permissions", True
        ),
        "no_verify": not bool(resolved.validate),
        runner_shared.COST_ATTRIBUTION_KEY: runner_shared.cost_attribution_record(
            host="agy",
            model=effective_model,
            model_source=effective_source,
            resolve_card=False,
        ),
    }

    return runner_shared.initialize_run_core(
        args,
        host="agy",
        driver_path=Path(__file__),
        host_options=host_options,
        labels=runner_shared.AGY_HOST_LABELS,
        turn_ceiling_seconds=lane_containment.driver_bound_for_host(
            lane_containment.parse_host_ceiling_seconds(host_options["timeout"])
        ),
        expand_selectors_fn=expand_selectors,
        enforce_dependency_preflight_fn=enforce_dependency_preflight,
        # depclosure 01 (`67kox-kak36`): the closure asks THIS host's satisfaction predicate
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


# rununify 04 (`10mey-yew84`): one-line wrapper over the shared report renderer. THREE OBSERVABLE CHANGES
# to this host's report land here and are deliberate: the verify column header becomes `Verify`, its
# cell is no longer BACKTICKED, and its empty placeholder is an empty cell rather than `N/A`. The
# backtick removal was a BUG FIX: historically `run_viewer.load_run_summary` took the verification
# column verbatim while `run_viewer.format_step_line` compared it to bare `verified`, so this host
# emitting `verified` in backticks meant it never rendered the `[verified]` badge. `run_viewer.load_run_summary`
# now normalizes every cell so backticks no longer break the badge, but emitting it bare remains the
# clean canonical form. No `render_launch_identity` is bound: this host has no profile subsystem, so
# the `- Launch:` line would read `profile=(none recorded)` forever (plan `10mey-yew84` OQ-01).
def write_report(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.write_report(run_dir, state, labels=runner_shared.AGY_HOST_LABELS)


# rununify 02 (`46fix-faq80`) E-06: one-line wrapper over the shared `save_state`, binding THIS driver's
# `write_report`. `write_report` is class (c) DIVERGED (the two drivers render different reports), so
# importing one into shared code would silently give BOTH drivers that one's format. Keeping the
# original name and signature is what leaves this module's 30 `save_state` call sites untouched.
def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.save_state(run_dir, state, write_report=write_report)


# `_SESSION_ID_KEYS` and `extract_session_id` are now defined ONCE in `runner_shared` and imported
# above (rununify 05 `74gon-boh52`). THE UNION KEPT EVERYTHING THIS HOST READ -- all four keys including
# `conversation_id`, plus the nested `result`/`init` lookup -- because that is this host's own wire
# format and oc's reader could not see it. WHAT CHANGED HERE is the return DISCIPLINE: this body
# returned the FIRST non-empty hit, and the shared reader adopts oc's whole-file scan with a
# `ses_`-prefix preference, so a log carrying a `conversation_id` EARLY and a `ses_` value LATER now
# resolves to the `ses_` value. That is decision `06-74gon-boh52-D1`, it occurred in 0 of 627 real logs, and
# `tests/test_runner_shared.py::SessionIdPrecedenceTests` (replacing `tests/test_rununify_conflicts.py`,
# deleted in `19313eed`) pins it. The dead `fallback` local this body carried (initialized to None, returned at the
# end, unreachable because every assigning branch returned first) is gone.


# `_findings_block_reason` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


# NEITHER `dependency_status` NOR `dependency_status_detailed` IS DEFINED HERE. Both are RE-EXPORTED
# from `oc_runipd` in the import block above, so both drivers bind the SAME objects and the runtime
# satisfaction semantics exist exactly ONCE (`tests/test_runner_item_dependencies.py::test_the_implementation_is_shared_not_copied`,
# whose `_SHARED_NAMES` list named both, was deleted in `19313eed`; no live guard currently asserts this).
#
# THE HISTORY IS WHY THIS COMMENT IS EMPHATIC, because the same defect recurred here twice. The merge
# of revgate 98det-qay16 and 65buj-xek44 briefly produced BOTH a re-export and a local copy of
# `dependency_status`; that copy went. The `_detailed` sibling's copy SURVIVED that cleanup because
# `_SHARED_NAMES` never listed it, so the guard passed over a live divergence for months: this
# driver's DISPATCH path called the re-exported `dependency_status` (which resolves `_detailed` in
# OC's globals) while its DRAIN path called the local copy, and the copy could not even parse a typed
# `executed:<id6>` token. depreview 79boq-raf31 E-03 deleted it and E-04 closed the guard hole. `plan_bucket`
# is byte-identical between the two modules and `resolve_plan_path` differs only in formatting
# (verified), so the imported implementations behave identically here.


# `build_review_prompt` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


def build_isolation_notice(lane_root: Path | None) -> str:
    """The WORK HERE block for an isolated turn, or "" for a main-checkout turn.

    lanectn `10zif-ruz32` E-05: this used to delegate to `oc_runipd.build_isolation_notice`, which made the
    OPENCODE driver the de-facto shared library for a host-neutral rule - exactly what spec `50wuq-buw14`
    R2.6 forbids. Neither host owns the other's text.

    hostdedup Order 01 (`54zay-qid96`): now a thin wrapper over `runner_shared`, which is where the one
    definition lives; that definition in turn calls the host-neutral `lane_containment.isolation_notice`.
    Both hosts therefore reach the same body through the same seam.
    """
    return runner_shared.build_isolation_notice(lane_root)


# recovone (`73rib-qok90`) E-06: recovery routing is defined in `runner_shared`.
# `classify_recovery_disposition` and `build_verify_and_continue_notice` are re-exported
# directly from `runner_shared` above. `route_recovery_turn` wraps the shared implementation
# with this host's `save_state` injected.
def route_recovery_turn(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    recovery: bool,
) -> RecoveryDisposition | None:
    """Route a recovery turn using the shared implementation, injecting agy's `save_state`."""
    return runner_shared.route_recovery_turn(
        run_dir, state, item, recovery, save_state=save_state
    )


# rununify 04 (`10mey-yew84`): one-line wrappers over the shared prompt builders. THE INSTRUCTION TEXT
# THIS HOST'S AGENT RECEIVES CHANGED, deliberately and by the maintainer's ruling (plan `10mey-yew84`
# OQ-03), and it is the most consequential thing in this commit. This host's agents are now told, as
# the OpenCode host's already were, to preserve partial work through a nonterminal checkpoint or an
# attributable isolated branch, to leave checkouts they do not own safe for later turns, and never to
# claim executed unless the real terminal state supports it. The verifier prompt also gains the
# "Never push" prohibition it previously LACKED ENTIRELY while instructing the agent to commit.
def build_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
    recovery: bool,
    lane_root: Path | None = None,
    routing: Any = None,
) -> str:
    return runner_shared.build_prompt(
        item,
        state,
        run_dir,
        plan_path,
        recovery,
        lane_root,
        routing,
        labels=runner_shared.AGY_HOST_LABELS,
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

    ``audit`` / ``diff_basis`` are forwarded directly to ``runner_shared.build_verifier_prompt``
    (``reverify-02``, ``52hoh-kes43``) so standalone audits and in-run verifier turns share one
    definition. Both default to the in-run values, keeping in-run output byte-identical.
    """
    return runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=runner_shared.AGY_HOST_LABELS,
        audit=audit,
        diff_basis=diff_basis,
    )


# `write_prompt` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


# `attempt_log_path` is now defined ONCE in `runner_shared` and imported above (rununify 03 `83seh-wew76`).


def terminate_process(process: subprocess.Popen) -> None:
    """Reap this host's child agent process and its process group without leaving orphans.

    hostdedup Order 01 (`54zay-qid96`) E-03: now a thin wrapper over the ONE definition in
    ``runner_shared``, which in turn delegates to the SINGLE shared reaper in ``runner_shutdown``
    (spec `62zek-fof27` R5 forbids a second implementation; orchestrator CID-1 makes the check repo-wide
    for exactly that reason).

    THE MODULE-LEVEL GRACE CONSTANTS ARE STILL READ HERE, AT CALL TIME, AND PASSED THROUGH, so a test
    that tunes them on THIS module still takes effect.
    """

    runner_shared.terminate_process(
        process,
        sigint_grace=_SIGINT_GRACE_SECONDS,
        sigterm_grace=_SIGTERM_GRACE_SECONDS,
    )


def _budget_breach_recorder(
    run_dir: Path,
    item: dict[str, Any],
    request: runner_stop.StopRequest,
    checkpoint_observer: runner_stop.CheckpointObserver,
) -> Callable[[], None]:
    """Build the callback `BudgetBreachWatch` invokes when the wind-down deadline passes.

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for why this RECORDS the breach and deliberately does not escalate
    (runstop 37ker-yiy32 E-04, spec R11/A7).
    """
    return runner_shared._budget_breach_recorder(
        run_dir, item, request, checkpoint_observer
    )


def _escalation_recorder(
    run_dir: Path, item: dict[str, Any]
) -> Callable[[int, int, str], None]:
    """Build the callback `EscalationWatch` invokes when it PERFORMS an escalation (13tig-nuq61 E-06).

    hostdedup Order 01 (`54zay-qid96`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full rationale (spec R11 records the escalation, R23 forbids claiming work not
    done). THE LABELS ARE PASSED AS DATA: the shared body reports the escalation to the operator with a
    driver command, and that command must name THIS host. Before the lift each host body called its own
    `_detect_driver_command`, which IS the labels binding, so a shared call would have named one host
    for all of them.
    """
    return runner_shared._escalation_recorder(
        run_dir, item, labels=runner_shared.AGY_HOST_LABELS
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

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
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


_SANDBOXED_WRITE_REJECTION_RE = re.compile(
    r"(?:declaring permissions:\s*)?cortex tool write_to_file:.*?"
    r"(\S+)\s+is not a valid artifact path;\s*artifacts must be in\s+(\S+)"
)


def _is_sandboxed_repo_write_rejection(error: str, root: Path) -> Path | None:
    """Return the rejected workspace path if ``error`` is a benign sandboxed write_to_file rejection.

    Antigravity sandboxes ``write_to_file`` to its internal brain directory and rejects paths
    targeting the active workspace. When the agent writes the file inside the workspace (for
    example via ``run_command``) and also calls ``write_to_file``, Antigravity can emit a
    terminal non-SUCCESS ``result`` payload even though the intended file exists on disk.

    To be classified as benign:
    1. ``error`` must match :data:`_SANDBOXED_WRITE_REJECTION_RE`.
    2. The resolved target path must lie strictly inside ``root`` (active workspace).
    3. The target path must exist on disk.
    """
    if not error:
        return None
    match = _SANDBOXED_WRITE_REJECTION_RE.search(error)
    if not match:
        return None
    raw_path_str = match.group(1).strip()
    raw_path = Path(raw_path_str)
    root_resolved = root.resolve()
    target_path = raw_path if raw_path.is_absolute() else (root / raw_path)
    try:
        target_resolved = target_path.resolve()
    except (OSError, RuntimeError):
        return None

    try:
        rel = target_resolved.relative_to(root_resolved)
    except ValueError:
        return None
    if not rel.parts:
        return None

    if not target_resolved.exists():
        return None

    return target_resolved


def run_agy_turn(
    state: dict[str, Any],
    run_dir: Path,
    item: dict[str, Any],
    prompt_path: Path,
    attempt_no: int,
    session_id: str | None,
    use_continue: bool,
    log_suffix: str = "",
    label_suffix: str = "",
    work_dir: str | None = None,
    tracker: StreamTracker | None = None,
    # runanalytics Order 04 (`94zat-fuk31`) E-02/E-04: the invocation's PHASE, the exact mirror of the oc
    # twin's parameter. Stated by the call site, never inferred from `log_suffix` (a presentation
    # detail) - see `oc_runipd.run_opencode` for the full reason. Defaulted, so no existing call site
    # or test changes.
    telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
) -> tuple[int, str | None, Path, list[str]]:
    options = state.get("options", {})
    agy_bin = resolve_agy(options.get("agy_executable") or options.get("agy"))
    prompt_text = prompt_path.read_text(encoding="utf-8")
    timeout = options.get("timeout", DEFAULT_TIMEOUT)
    # driverfin-02 (66saz-vam85): when isolated, Antigravity runs with its cwd set to the worktree so it
    # edits/commits only there. Defaults to the main repo.
    agent_dir = work_dir or state["repo"]

    argv = [
        agy_bin,
        "-p",
        prompt_text,
        "--output-format",
        "stream-json",
        "--print-timeout",
        str(timeout),
    ]

    if options.get("dangerously_skip_permissions", True):
        argv.append("--dangerously-skip-permissions")
    for add_dir in options.get("add_dirs") or ():
        argv.extend(["--add-dir", str(add_dir)])

    model_flag = options.get("explicit_model")
    if model_flag is None and "explicit_model" not in options:
        model_flag = options.get("model")
    if model_flag:
        argv.extend(["--model", model_flag])
    is_review = item.get("action") == "review"
    effective_effort = (
        options.get("review_effort")
        if (is_review and options.get("review_effort"))
        else options.get("effort")
    )
    if effective_effort:
        argv.extend(["--effort", effective_effort])

    # lanesess (87yak-hif96): mirror oc_runipd.run_opencode. An isolated worktree turn must NEVER pass
    # `--continue`, which attaches to whatever foreign conversation was most recently active on the
    # host (such as the operator's interactive chat or a concurrent driver), hijacking that session
    # and producing silent no-op turns in the isolated lane. Explicit `session_id` (e.g. a review
    # sweep lane's own session or an answer-resume session) is still honored via `--conversation`.
    isolated_turn = bool(work_dir)
    if session_id:
        argv.extend(["--conversation", session_id])
    elif use_continue and not isolated_turn:
        argv.append("--continue")

    output_mode = options.get("output_mode", "clean")
    # streamfmt (78jim-foc28) E-06: read from the FROZEN run options, the same path `output_mode` takes.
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

    # lanefinal (49niq-guv71) / wtiso-03 (49tov-xit60) E-06, the MIRROR of the oc twin: mark an ISOLATED lane
    # turn as the managed WORKER role so an in-lane `aw ipd begin/finalize` refuses with
    # AW-LIFECYCLE-ROLE-001 rather than forking a second receipt the driver cannot see. Same
    # `work_dir` key, same single env construction via the shared `pinned_child_env` - the two host
    # drivers must not drift on an authority rule. See the oc twin for the full rationale and for the
    # honest limit (an environment selector, not a hardened boundary).
    from agent_workflows import git_commit_helper as _gch
    from agent_workflows import ipd_lifecycle

    child_env = pinned_child_env()
    runner_shared.scrub_driver_restart_env(child_env)
    # 41cik-yiq94: mirror of the oc twin. Strip inherited PWD/OLDPWD so the child agent and its shells
    # resolve their working directory from the OS cwd (`agent_dir`) rather than the driver's main
    # checkout.
    child_env.pop("PWD", None)
    child_env.pop("OLDPWD", None)
    self_finalize = options.get("self_finalize", True)
    if work_dir and self_finalize:
        child_env[ipd_lifecycle.EXECUTION_ROLE_ENV] = ipd_lifecycle.ROLE_WORKER
    else:
        child_env.pop(ipd_lifecycle.EXECUTION_ROLE_ENV, None)

    # trailread (15goj-neb82) E-05: mirror of the oc twin (oc_runipd.run_opencode). Export live
    # run and item ids to the agent turn so `aw commit` can stamp AW-Run and AW-Item trailers.
    # Set for both isolated and non-isolated turns. Always overwrite or pop, never inherit.
    # Unvalidated at the write side: reporting what the live run actually calls itself belongs
    # here, while validation lives at the read side in `work_cmd`.
    if state.get("run_id"):
        child_env[_gch.RUN_ID_ENV] = str(state["run_id"])
    else:
        child_env.pop(_gch.RUN_ID_ENV, None)
    if item.get("id6"):
        child_env[_gch.ITEM_ID6_ENV] = str(item["id6"])
    else:
        child_env.pop(_gch.ITEM_ID6_ENV, None)

    # agentident (64var-nep99) E-04: mirror of the oc twin (oc_runipd.run_opencode). Export
    # GIT_COMMITTER_NAME, GIT_COMMITTER_EMAIL, AW_AGENT_MODEL, and AW_RUNNER into the agent turn's
    # child env so both `aw commit` and any direct `git commit` inside the turn carry the agent
    # committer identity and runner label.
    _gch.export_agent_child_env(
        child_env,
        Path(agent_dir),
        runner=_gch.RUNNER_AGY_RUN,
        model=model_flag or options.get("model"),
    )

    # userconfig (33doc-muj44) E-04: contain agent writes to user config via per-turn sandbox.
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
    popen_kwargs["env"] = child_env

    # lanectn Order 03 (`39ror-suw71`) E-06, spec R4.1a/R4.1b/R4.1c: the SANCTIONED ASYMMETRY with the oc
    # twin, recorded rather than left to be inferred from an absence.
    #
    # NO PERMISSION POLICY DOCUMENT IS SUPPLIED HERE, AND THAT IS NOT AN OMISSION. This host has NO
    # DENIAL POSTURE, permanently and by design (R4.1): `--dangerously-skip-permissions` is appended
    # above and its option DEFAULTS TO TRUE, because the only alternative
    # (`--no-dangerously-skip-permissions`) requires INTERACTIVE permissions an unattended turn has no
    # answerer for, and running without it was measured to fail or deadlock repeatedly. That is a
    # DECIDED CONSTRAINT this spec adopts (R4.1c), not a defect it tolerates, and R4.1b puts closing
    # it out of scope. Do NOT "harden" it: `tests/test_agy_skip_permissions_default.py` is the live
    # guard asserting this default, and running without it remains unsupported by design.
    #
    # CONSEQUENCE, which is why R4.1a requires it be RECORDED and not glossed: on this host the host
    # layer contributes NOTHING to containment, so the guarantee rests ENTIRELY on R1 (the prompt
    # names nothing outside the lane) and R4.4 (the driver bounds below). Those are load-bearing here
    # rather than defence-in-depth. No artifact may describe this host as "denied"; the shared
    # constructor emits `no-denial-posture` and names the layers that DO apply, so a call site cannot
    # get the wording wrong.
    if work_dir:
        lane_containment.record_host_posture(
            run_dir,
            item,
            attempt_no,
            lane_containment.antigravity_posture_record(),
            # NO observation argument, and its absence is MEANINGFUL rather than an oversight: there
            # is no denial policy on this host to observe, so R4.2 has nothing to verify here. The
            # oc twin passes one because it does.
        )

    stall_timeout = options.get("stall_timeout", DEFAULT_STALL_TIMEOUT)

    queue = state.get("queue", [])
    # `progdenom`: DISPATCHABLE WORK, not queue length, so this host's live progress display matches
    # the oc twin and the summary bar. `len` counted Set members that arrived already `executed` and
    # entries frozen `reviewed` awaiting approval, neither of which a run can dispatch.
    total_items = dispatchable_work_total(queue) or 1
    # Settled entries, not run-order position: an item resumed after later items finished must not
    # read `0/N` beside a non-zero ok tally.
    current_idx = completed_work_count(item, state)

    is_tty = bool(getattr(sys.stdout, "isatty", None) and sys.stdout.isatty())

    run_start_mono = state.get("_invocation_start_mono")
    if run_start_mono is None:
        run_start_mono = time.monotonic()

    if tracker is not None:
        tracker.begin_turn()

    # runanalytics Order 04 (`94zat-fuk31`) E-04: per-invocation telemetry, THE MIRROR of the oc twin.
    #
    # THE SHAPE IS IDENTICAL BECAUSE THE SEAM IS ONE OBJECT, not because two files were kept in
    # step by inspection. Both hosts call `runner_shared.turn_telemetry`, so the event fields and
    # the phase semantics cannot drift; the only difference is the `host` label, which is the ONE
    # value that legitimately differs (compare the sanctioned host-parameterized asymmetries already
    # recorded above). This driver's single agent-launch `Popen` is immediately below, inside
    # `run_agy_turn`, with two callers: the executor and the verifier.
    telemetry_identity = runner_shared.telemetry_identity(
        run_id=str(state.get("run_id") or ""),
        item=item,
        attempt_no=attempt_no,
        phase=telemetry_phase,
        host="agy",
    )
    try:
        with (
            runner_shared.turn_telemetry(
                run_dir,
                telemetry_identity,
                repo=state.get("repo"),
                extra_context={"model": options.get("model")},
            ),
            log_path.open("w", encoding="utf-8") as log,
        ):
            # Track the child so a clean shutdown at ANY layer can reap it even when this frame is
            # gone (spec `62zek-fof27` R1: no descendant left alive or reparented to init).
            process = runner_shutdown.track_child(
                subprocess.Popen(argv, **popen_kwargs)
            )
            if process.stdout is None:
                terminate_process(process)
                raise DriverError("Failed to open child agy stdout stream")

            # stallfp: Observe transcript and task log updates when background tasks are active.
            # When background tasks run (e.g. pytest in background or schedule timers), the root
            # agent goes idle and reactive wakeups emit steps directly to transcript.jsonl with
            # stdout staying silent. The observer polls transcript.jsonl and task-*.log files
            # so active background work keeps the watchdog alive.
            observer = stall_progress.AgyTranscriptProgressObserver(
                conversation_id=session_id,
                session_log_path=log_path,
            )
            suite_observer = stall_progress.SuiteHeartbeatObserver(
                state.get("run_id"), item.get("id6")
            )
            watchdog = StallWatchdog(
                process,
                timeout=stall_timeout,
                progress_checker=runner_shared.any_progress(
                    observer.poll, suite_observer.poll
                ),
            )

            def _task_progress() -> None:
                watchdog.touch()
                source = getattr(observer, "last_progress_source", "task") or "task"
                active_sl = get_active_statusline()
                if active_sl is not None:
                    active_sl.touch(source)

            poll_interval = (
                min(1.0, max(0.05, stall_timeout / 4.0)) if stall_timeout else 1.0
            )
            poller = stall_progress.ProgressPoller(
                observer, touch_callbacks=(_task_progress,), interval=poll_interval
            )
            # runstop 37ker-yiy32 (level 3): the OBSERVED safe-checkpoint tracker. NOTE the detector: agy's
            # completion signal is `step_update` with `state == "DONE"`, NOT oc's `tool_use` +
            # `part.state.status == "completed"`. The two drivers share the SEMANTICS through one helper
            # module (orchestrator CID-3) while each reads its OWN schema; assuming one schema across
            # both would make this silently never fire here.
            checkpoint_observer = runner_stop.CheckpointObserver(
                detector=runner_stop.is_agy_safe_checkpoint
            )
            breach_watch: runner_stop.BudgetBreachWatch | None = None
            # runstop 77jas-ceg78 (level 4, E-01): the out-of-band observer, identical in purpose and shape to
            # the `oc_runipd` one (orchestrator CID-3). `for raw_line in process.stdout` BLOCKS, so an
            # in-loop poll alone would make "immediately" mean "whenever the child next speaks".
            forced: dict[str, Any] = {}

            def _note_force(level: int, requester: str) -> None:
                """Record the level-4 request and INTERRUPT the turn through the SHARED reaper.

                Reaping here is what unblocks the main thread's blocking read on a silent child (the
                `StallWatchdog._run` precedent). It goes through `runner_shutdown.clean_shutdown`, the ONE
                shared routine and its ONE process-group escalation (spec R5): never a bare kill.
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
            # runstop 13tig-nuq61 (E-06, spec R11/A7): ENFORCE the wind-down budget Phase 3 only RECORDED. The
            # exact counterpart of the `oc_runipd` site. Armed for the WHOLE turn (not only once a
            # level-3 stop is seen) so a level-1/2 wind-down deadline expiring during this turn is also
            # bounded, and out-of-band because `for raw_line in process.stdout` BLOCKS on a silent child.
            # It only RAISES the durable level; the escalated level is honored by the existing poll,
            # `force_watch`, and the ONE shared `clean_shutdown` (spec R5).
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
                    prior_completed_index=checkpoint_observer.last_checkpoint_index,
                    prior_completed_label=checkpoint_observer.last_checkpoint_label,
                )

            # lanectn Order 03 (`39ror-suw71`) E-04/E-06, spec R4.4/R4.4a/R4.4d: the SAME host-neutral bounds
            # the oc twin arms, wired here rather than reimplemented (spec R2.6 forbids a second copy).
            # Armed for EVERY unattended turn, isolated or not (R4.4a).
            #
            # R4.4d, THE OVERLAP THIS HOST HAS AND THE OC HOST DOES NOT. Antigravity ALREADY enforces a
            # per-turn ceiling: `DEFAULT_TIMEOUT` is "480m" and is passed to the child as
            # `--print-timeout`, so the HOST kills the turn at nominally 8 hours - numerically identical
            # to `MAX_TURN_TIMEOUT`'s default. Two timers with the same value and different owners is
            # precisely the duplication that leaves a post-mortem unable to say which one killed a turn.
            # RESOLUTION, spec option (ii): the DRIVER bound is deliberately OFFSET to fire FIRST (see
            # `lane_containment.driver_bound_for_host`), so a termination is attributable to the driver,
            # which RECORDS WHICH BOUND FIRED, rather than to an opaque host timeout. WHICH IS EXPECTED
            # TO WIN: the driver's. The host's `--print-timeout` remains the BACKSTOP for the case where
            # the driver's own supervision thread dies.
            turn_bounds = lane_containment.TurnBoundWatch(
                reap=lane_containment.bound_expiry_reaper(process, run_dir, item),
                is_alive=lambda: process.poll() is None,
                max_turn_timeout=lane_containment.driver_bound_for_host(
                    # PARSED, not passed raw: `--print-timeout` is written `"240m"`, so reading it as bare
                    # seconds would pull the driver ceiling to 4 MINUTES and kill every turn.
                    lane_containment.parse_host_ceiling_seconds(timeout)
                ),
            )

            # lanectn Order 04 (`63tes-sec10`) E-06, spec R3.1/R3.2/R3.5: the missing-input
            # REPORT-AND-REFUSE cycle, WIRED rather than reimplemented (spec R2.6 forbids a second copy,
            # CID-3 makes a rule present in one driver only a DEFECT). The observer object, the reject
            # rules, and the record SHAPE are identical to the oc twin's because both construct the SAME
            # host-neutral class; only this construction line is per-host.
            #
            # NO SANCTIONED ASYMMETRY HERE, unlike R4.1's permission posture: a worker on this host
            # reports a missing input exactly as it does on the other, so the cycle is genuinely uniform.
            missing_input = lane_containment.MissingInputObserver(state["repo"])

            # reaskscore Order 02 (`16dat-zez82`) E-02/E-03: the per-turn observer for THE HOST'S OWN
            # TRUNCATION ADMISSION, constructed here beside `MissingInputObserver` for the same reason and
            # fed at the same every-line seam below.
            #
            # THE ASYMMETRY IS DELIBERATE AND MUST NOT BE "FIXED" BY COPYING IT TO THE OC LAUNCHER. Only
            # the agy CLI emits these lines; opencode emits nothing resembling them, so an oc-side copy
            # could never fire. The CLASSIFIER is host-neutral and shared (spec R2.6,
            # `lane_containment.classify_host_turn_line`); only this construction and the feed are per-host.
            # See `16dat-zez82` OQ-02/OQ-05, which record that judgement so a reviewer can challenge it.
            host_truncation = lane_containment.HostTruncationObserver()
            last_result_payload: dict[str, Any] | None = None

            try:
                # `escalation_watch` (runstop 13tig-nuq61) joins the turn's scope for the same reason
                # `force_watch` does: it must be armed for exactly the turn's lifetime, no longer.
                # `turn_bounds` (lanectn 39ror-suw71) joins it too: `__enter__` starts `MAX_TURN_TIMEOUT`'s
                # clock, so entering here means it measures from child start.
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
                            item, telemetry_phase=telemetry_phase
                        ),
                        runner="agy",
                        model=options.get("model"),
                        variant=options.get("variant"),
                        run_dir=run_dir,
                        state=state,
                    ) as statusline,
                    watchdog,
                    poller,
                    force_watch,
                    escalation_watch,
                    turn_bounds,
                ):
                    for raw_line in process.stdout:
                        log.write(raw_line)
                        log.flush()
                        statusline.touch("stdout")
                        watchdog.touch()
                        observer.note_stdout_line(raw_line)
                        # runstop 82say-nef23: the IN-TURN cooperative checkpoint (spec `62zek-fof27` R7); the
                        # exact counterpart of the `oc_runipd` site. Side-effect free: it REPORTS the
                        # requested level, and acting on a level belongs to the later phases.
                        level = runner_stop.poll_stop(run_dir)
                        # lanectn 63tes-sec10 E-06: the exact counterpart of the `oc_runipd` site, at the SAME
                        # relative point (immediately after the poll) and independent of `output_mode`, so
                        # the two hosts cannot drift on WHEN a report is noticed (CID-3).
                        missing_input.note_line(raw_line, run_dir, item, attempt_no)
                        # reaskscore 16dat-zez82 E-03: the host's truncation admission, observed HERE for
                        # EVERY raw line and independently of `output_mode`. NOT inside the rendering
                        # branches below: a signal parsed inside one is silently inert under `raw` and
                        # `quiet`, which is a mistake this very loop already records having made and
                        # fixed (see the `63tes-sec10` note above and the `37ker-yiy32` note below). Observing
                        # only: `note_line` never raises, blocks, or terminates.
                        host_truncation.note_line(raw_line)
                        try:
                            parsed_event = json.loads(raw_line)
                        except (ValueError, TypeError):
                            parsed_event = None
                        if (
                            isinstance(parsed_event, dict)
                            and parsed_event.get("event") == "result"
                            and isinstance(parsed_event.get("result"), dict)
                        ):
                            last_result_payload = parsed_event["result"]
                        # runstop 77jas-ceg78 (level 4, spec R7/A2): checked FIRST and BEFORE the line is
                        # classified, because level 4 must NOT wait for a checkpoint. The counterpart of
                        # the `oc_runipd` site (orchestrator CID-3: identical semantics on both hosts).
                        if level is not None and level >= runner_stop.LEVEL_NOW_FORCE:
                            _note_force(
                                level,
                                (lambda r: r.requester if r is not None else "unknown")(
                                    runner_stop.read_stop_request(run_dir)
                                ),
                            )
                        _raise_if_forced()
                        # runstop 37ker-yiy32 (level 3, spec R10/A3): stop the TURN at the next OBSERVED safe
                        # checkpoint. Parsed here, for EVERY line, independently of `output_mode` - not in
                        # the `clean` branch below via `render_agy_event`, which would make the feature
                        # silently inert under `raw` and `quiet`.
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
                                # runstop 37ker-yiy32 (E-04, spec R11): the BOUNDED wait, armed out-of-band
                                # because `for raw_line in process.stdout` BLOCKS on a silent child and
                                # so can never notice a deadline itself. R10 stands: the checkpoint is
                                # still defined only by an observed event; this is the GIVE-UP bound.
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
                        if checkpoint_observer.observe(raw_line):
                            raise runner_stop.StopAtCheckpoint(checkpoint_observer)

                        display_repo_root = state.get("repo") or agent_dir
                        if output_mode == "raw":
                            sys.stdout.write(raw_line)
                            sys.stdout.flush()
                            if tracker is not None:
                                render_agy_event(
                                    raw_line,
                                    pal,
                                    verbosity=verbosity,
                                    repo_root=display_repo_root,
                                    work_dir=work_dir,
                                    tracker=tracker,
                                )
                        elif output_mode == "clean":
                            rendered = render_agy_event(
                                raw_line,
                                pal,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                                tracker=tracker,
                            )
                            if rendered is not None:
                                statusline.write_event(rendered)
                        elif tracker is not None:
                            render_agy_event(
                                raw_line,
                                pal,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                                tracker=tracker,
                            )
                    # runstop 77jas-ceg78 (level 4): the stream also ENDS when `force_watch` reaped a silent
                    # child (that reap is what unblocks the read at all), so re-check here rather than
                    # falling through to a normal `process.wait()` and reporting an ordinary exit code.
                    _raise_if_forced()
            except BaseException:
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)
                # runstop 37ker-yiy32: route the stop through the SHARED reaper (spec R5), not a local
                # `terminate_process`. The child is a one-shot subprocess with no cooperative stop
                # channel, so stopping it IS termination at an observation-chosen instant; levels 3 and 4
                # share that mechanism and differ only in timing.
                #
                # runstop 77jas-ceg78 (level 4): the SAME endpoint, deliberately. Spec 62zek-fof27 section 3 states
                # the only difference between levels 3 and 4 is outcome CERTAINTY, not cleanliness.
                report = runner_shutdown.clean_shutdown(process, run_dir=run_dir)
                if not report.all_satisfied:
                    print(report.render(), file=sys.stderr)
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                if watchdog.stalled:
                    timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                    stalled_session_id = extract_session_id(log_path) or session_id
                    raise StallTimeout(
                        f"Antigravity child turn stalled: no output for {timeout_val}s",
                        session_id=stalled_session_id,
                    ) from None
                raise
            finally:
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)
                # reaskscore 16dat-zez82 E-04: RECORD the host's truncation durably, so a turn the host cut is
                # distinguishable afterwards from one that finished rather than only in scrollback.
                #
                # IN THE `finally` ON PURPOSE: the loop above leaves by five paths (normal exhaustion,
                # `StopNowForce`, `StopAtCheckpoint`, `StallTimeout`, `KeyboardInterrupt`), and a host that
                # truncated the work did so whichever one was taken.
                #
                # IT CHANGES NO FATE. `record_host_truncation` writes `attempt["host_truncation"]` and one
                # `host-truncated-turn` event and touches NEITHER `exit_code`, `disposition`, nor
                # `item["status"]`: this plan produces the SIGNAL and `86cun-tej34` decides what to do with it.
                #
                # WHY IT WRITES THROUGH `item["attempts"][-1]` RATHER THAN RETURNING THE RECORD. This
                # launcher's return is a FIXED 4-tuple whose shape is TYPED in
                # `runner_shared.execute_item_core`'s `spawn_executor`/`spawn_verifier` parameters and
                # SHARED with the oc twin, so widening it would edit a cross-host contract. `item` is
                # already a parameter here, and `execute_item_core` appends this turn's attempt to
                # `item["attempts"]` BEFORE it spawns, so `[-1]` IS this attempt; the `save_state` calls
                # that follow the spawn's return persist the mutation with no new call site.
                #
                # THE ASYMMETRY IS REAL AND IS STATED RATHER THAN HIDDEN. `run_agy_turn` did NO state
                # writing at all before this (zero `save_state`, zero `append_jsonl`, zero `item[...]`
                # assignments), so this adds a responsibility to a launcher that had none, and the oc twin
                # will NOT have it. That is accepted because only the agy CLI emits these lines and an
                # oc-side copy could never fire - so do NOT "fix" the asymmetry by copying this write into
                # the oc launcher. The host-neutral alternative is to own the observer in
                # `execute_item_core`, which `16dat-zez82` OQ-05 records for a plan that declares that file.
                if host_truncation.truncated:
                    with contextlib.suppress(Exception):
                        lane_containment.record_host_truncation(
                            run_dir, item, attempt_no, host_truncation
                        )
                    # ONE short warning, at the time, because a turn whose work was killed is something
                    # the operator should see now rather than discover in a post-mortem.
                    with contextlib.suppress(Exception):
                        print(
                            pal(
                                f"  ! IPD {item.get('id6', '')} turn TRUNCATED BY ITS HOST: "
                                f"{host_truncation.describe()}",
                                "yellow",
                            ),
                            file=sys.stderr,
                        )

            if watchdog.stalled:
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                stalled_session_id = extract_session_id(log_path) or session_id
                raise StallTimeout(
                    f"Antigravity child turn stalled: no output for {timeout_val}s",
                    session_id=stalled_session_id,
                )

            rc = process.wait()
            log.flush()
            with contextlib.suppress(OSError):
                os.fsync(log.fileno())
            if rc == 0 and last_result_payload is not None:
                result_status = str(last_result_payload.get("status", "") or "").strip()
                if result_status and result_status != "SUCCESS":
                    result_error = str(
                        last_result_payload.get("error", "") or ""
                    ).strip()
                    workspace_root = Path(agent_dir)
                    rejected_file = _is_sandboxed_repo_write_rejection(
                        result_error, workspace_root
                    )
                    if rejected_file is not None:
                        try:
                            rel = rejected_file.relative_to(
                                workspace_root.resolve()
                            ).as_posix()
                        except ValueError:
                            rel = rejected_file.as_posix()
                        print(
                            pal(
                                f"  ! IPD {item.get('id6', '')} warning: downgraded benign "
                                f"sandboxed write_to_file rejection on workspace path '{rel}' "
                                "to SUCCESS (file exists on disk).",
                                "yellow",
                            ),
                            file=sys.stderr,
                            flush=True,
                        )
                    else:
                        detail = result_error or f"inspect {log_path}"
                        print(
                            pal(
                                f"  ! IPD {item.get('id6', '')} Antigravity terminal result "
                                f"failed (status={result_status}, exit=0): {detail}",
                                "red",
                            ),
                            file=sys.stderr,
                            flush=True,
                        )
                        rc = 1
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

    captured_conv_id = extract_session_id(log_path) or session_id
    if captured_conv_id:
        init_model: str | None = None
        try:
            if log_path.is_file():
                with log_path.open("r", encoding="utf-8") as f:
                    first_line = f.readline()
                if first_line:
                    ev = json.loads(first_line)
                    if isinstance(ev, dict) and ev.get("event") == "init":
                        init_data = ev.get("init")
                        if isinstance(init_data, dict):
                            raw_model = init_data.get("model")
                            if (
                                raw_model
                                and isinstance(raw_model, str)
                                and raw_model.strip()
                                and raw_model.strip() != "antigravity"
                            ):
                                init_model = raw_model.strip()
        except Exception:
            init_model = None
        _INIT_MODEL_ECHO[captured_conv_id] = init_model

    return rc, captured_conv_id, log_path, argv


# attmodel (97tov-sop49) E-03/E-04: Module-level map caching model echo from turn's init event.
# Keys are captured conversation IDs; values are model string or None.
_INIT_MODEL_ECHO: dict[str, str | None] = {}
HOST_MODEL_SOURCE_INIT = "init-event-echo"


def observe_host_model(
    session_id: str,
    *,
    options: Mapping[str, Any] | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, Any] | None:
    """Bounded, memory-backed observation of the Antigravity host model echo.

    Consumes the model echo captured from the attempt log's `init` event during
    `run_agy_turn`. The returned `host_model_source` is 'init-event-echo'.

    This value is the host's echo of the `--model` argument rather than an
    independent observation, it is absent for a flagless turn, and it does
    prove host acceptance because a bogus model is rejected before any `init`
    event is emitted.
    """
    try:
        model = _INIT_MODEL_ECHO.pop(session_id, None)
        if model and isinstance(model, str) and model.strip():
            return {
                "host_model": model.strip(),
                "host_model_provider": "",
                "host_model_source": HOST_MODEL_SOURCE_INIT,
            }
        return None
    except Exception:
        return None


def execute_item(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    recovery: bool,
    tracker: StreamTracker | None = None,
) -> None:
    """Execute a single queue item via runner_shared.execute_item_core.

    Verification is governed by state options and not no_verify.
    """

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
            # 70xod-wod58 / D176: an `Attended: required` plan at a terminal runs in an INTERACTIVE
            # session with the maintainer, then the normal post-turn path scores and lands it.
            opts = state.get("options") or {}
            return runner_shared.run_attended_turn(
                state,
                run_dir,
                item,
                prompt_path,
                attempt_no,
                work_dir=work_dir,
                host="agy",
                binary=opts.get("agy_executable") or opts.get("agy") or "agy",
                model=opts.get("explicit_model") or opts.get("model"),
                variant=opts.get("effort"),
                extra_env={
                    "AW_RUN_ID": str(state.get("run_id") or ""),
                    "AW_ITEM_ID6": str(item.get("id6") or ""),
                },
            )
        return run_agy_turn(
            state,
            run_dir,
            item,
            prompt_path,
            attempt_no,
            session_id=session_id,
            use_continue=use_continue,
            log_suffix="",
            label_suffix="",
            work_dir=work_dir,
            tracker=tracker,
        )

    def _spawn_verifier(
        v_prompt_file: Path,
        current_plan_path: Path,
        work_dir: Path | None,
        tracker: Any,
        attempt_no: int,
    ) -> tuple[int, str | None, Path, list[str]]:
        return run_agy_turn(
            state,
            run_dir,
            item,
            v_prompt_file,
            attempt_no,
            session_id=None,
            use_continue=False,
            log_suffix="verify",
            label_suffix="verification",
            work_dir=work_dir,
            tracker=tracker,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )

    pal = Palette(should_color(sys.stdout))
    with item_statusline(
        run_dir,
        state,
        item,
        pal=pal,
        tracker=tracker,
        runner="agy",
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery,
            host_labels=runner_shared.AGY_HOST_LABELS,
            spawn_executor=_spawn_executor,
            spawn_verifier=_spawn_verifier,
            raw_launcher=run_agy_turn,
            run_suite_check=run_suite_check,
            process_backlog_close=process_backlog_close,
            driver_module=sys.modules[__name__],
            tracker=tracker,
        )


# runrecon-02 (`45gaj-raq34`) E-01: one-line wrapper over the shared `reconcile_interrupted`, the exact
# counterpart of the `oc_runipd` wrapper, binding THIS driver's `save_state`. The shared body took THIS
# host's tolerant `item.get("configured_file", "")` form, because the oc form raised `KeyError` past an
# `except DriverError` that does not catch it and so abandoned a whole crashed queue on one malformed
# item. `save_state` is injected (class (c) DIVERGED `write_report`; `46fix-faq80` OQ-02 wrapper ruling).
def reconcile_interrupted(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.reconcile_interrupted(run_dir, state, save_state=save_state)


def requeue_interrupted(run_dir: Path, state: dict[str, Any]) -> list[str]:
    """Re-queue items left `interrupted` so resume retries in recovery mode.

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale, including why the INDETERMINATE refusal must live in the requeue itself
    rather than beside it (runstop 77jas-ceg78 E-04, spec R19, orchestrator CID-4).
    """
    return runner_shared.requeue_interrupted(run_dir, state)


def _observe_between_turn_stop(
    run_dir: Path,
    level: int | None,
    current_setid: str | None,
    existing: runner_stop.WindDown | None,
) -> runner_stop.WindDown | None:
    """Turn a polled stop LEVEL into a level-1/2 wind-down, capturing the set boundary ONCE.

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for freezing the captured `setid` at first observation and for leaving
    levels 3 and 4 to later phases (runstop 35rur-kez78).
    """
    return runner_shared._observe_between_turn_stop(
        run_dir, level, current_setid, existing
    )


def _record_deliberate_stop(
    run_dir: Path, state: dict[str, Any], wind_down: runner_stop.WindDown
) -> None:
    """Append the DELIBERATE-stop ledger event (spec R21) and leave un-run items `queued`.

    hostdedup Order 01 (`54zay-qid96`) E-02: a thin wrapper over the ONE definition in `runner_shared`, which
    holds the full rationale for using the established `events.jsonl` channel and for inventing no
    per-item status (runstop 35rur-kez78, spec R20/R21).
    """
    return runner_shared._record_deliberate_stop(run_dir, state, wind_down)


def run_queue(
    run_dir: Path,
    retry_incomplete: bool = False,
    output_mode: str | None = None,
    verbosity: int | None = None,
    *,
    replace: Any = None,
    package_root: Path | str | None = None,
    invocation_start_mono: float | None = None,
) -> int:
    state = load_state(run_dir)
    # bkclose (12mer-tig48) E-06, symmetric with `oc_runipd`: publish the live ledger for the shutdown
    # report BEFORE any turn starts. NO `signal.signal` registration: it is owned by `runstop` Phase 5
    # (`13tig-nuq61`) and guarded by four executed plans (see the ownership note in `oc_runipd`).
    register_signal_report(run_dir, state)
    # streamfmt (78jim-foc28) E-06, the MIRROR of the oc twin: both display options are written through
    # ONE `save_state`, because that call site count is pinned per runner by
    # `tests/test_runner_shared.py::WrapperTests::test_no_call_site_was_rewritten`. `None` means the
    # operator did not pass the flag, so the frozen value stands.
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
            # runstop 77jas-ceg78 (E-04, spec R19): `--retry-incomplete` is the SECOND route into the
            # requeue and would otherwise re-run a force-interrupted item that `requeue_interrupted`
            # just refused, since its status set includes `interrupted`. Gated on the SAME predicate so
            # the two routes cannot disagree (kept symmetric with `oc_runipd`).
            if runner_stop.is_indeterminate(item):
                continue
            # artdispatch 66cad-wek13 (E-08): exclude a skip entry from requeue so a correctly skipped item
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
                # driverfin-03 (82nuk-gez99): a fail-closed integration outcome is retryable once the base
                # is clean / the conflict is resolved on the preserved lane branch.
                "integration-blocked",
                "merge-conflict",
                # integpath-03 (`23cok-mih99`): a DEFERRED integration can outlive its run (an interrupt or
                # a crash between the deferral and the next loop iteration), and it is by definition
                # non-terminal, so a resume must be able to pick it up. Listed here rather than left to
                # the ladder alone because the ladder only runs inside a live dispatch loop.
                "integration-deferred",
                # `22yeh-vuq95` renamed all four. BOTH vocabularies are listed because this set is matched
                # against a status read from a DURABLE run directory: the pre-rename spellings keep an
                # already-stranded item recoverable, and the canonical ones cover every new run.
                "merge-needs-human",
                "merge-refused",
                "merge-retry",
                "merge-unchecked",
            }:
                # integpath-04 (`44wux-qiz50`) E-03/E-04, symmetric with `oc_runipd`: REMEMBER the status
                # being overwritten, because the integration pass must follow the indeterminate refusal
                # below and by then `item["status"]` no longer says the item was `integration-blocked`.
                # The pass selects on durable lane facts plus this recorded prior disposition, and
                # E-04's hold-back restores exactly this value rather than inventing one.
                runner_shared.remark_attended_on_requeue(item)
                runner_shared._archive_prior_stopped(item)
                item["requeue_from_status"] = item["status"]
                item["status"] = "queued"
                item["recovery_next"] = True
        save_state(run_dir, state)

    # runstop 77jas-ceg78 (E-04, spec R19/A6): REFUSE the resume outright when the queue still holds an
    # indeterminate item, exiting NONZERO and naming the item, its state, and the reconciliation
    # required. Kept symmetric with `oc_runipd.run_queue` (orchestrator CID-3).
    refusal_rc = runner_shared.refuse_unresolved_indeterminate_resume(
        run_dir,
        state,
        host_cmd="aw agy run",
        save_state=save_state,
        write_report=write_report,
    )
    if refusal_rc is not None:
        return refusal_rc

    # integpath-04 (`44wux-qiz50`) E-03/E-04, symmetric with `oc_runipd.run_queue` (CID-3): MERGE
    # ALREADY-VERIFIED LANES INSTEAD OF RE-DISPATCHING THEM.
    #
    # PLACEMENT, stated exactly because it is the substance: AFTER the indeterminate refusal above (that
    # refusal `return 1`s before anything starts, and main must not be mutated during a resume the
    # driver is about to decline) and BEFORE the dispatch loop below (once an item is dispatched its
    # lane has already been attempt-scoped into a second branch and the finished one abandoned). The
    # requeue above dispatches nothing, so this is still strictly before any turn; what it does mean is
    # that the pass selects on durable lane facts and `requeue_from_status`, not on `status`.
    #
    # No second lock (this is inside `locked_run` already), no flag, and it cannot abort the resume.
    #
    # NO STATE RELOAD AND NO `register_signal_report` REFRESH HERE, for the reason the oc twin records:
    # the pass mutates THIS `state` dict and persists it, so the in-memory view is already current and
    # the published reporter reference is the same object; a reload would also add a sixth
    # `register_signal_report` site to a function whose five are pinned as a measured invariant.
    _integrate_stranded_lanes(run_dir, state)

    tracker = StreamTracker()
    tracker.seed_from_state(state)
    state["_tracker"] = tracker
    if invocation_start_mono is None:
        invocation_start_mono = time.monotonic()
    state["_invocation_start_mono"] = invocation_start_mono

    # runstop 35rur-kez78: the observed level-1/2 wind-down and the set in flight, kept symmetric with
    # `oc_runipd.run_queue` (orchestrator CID-3).
    wind_down: runner_stop.WindDown | None = None
    current_setid: str | None = None
    previous_id6: str | None = None
    integration_progressed = False
    # Recorded EXACTLY ONCE, whichever boundary the loop exits at (kept symmetric with `oc_runipd`).
    stop_recorded = False
    # runstop 37ker-yiy32: True once a level-3 stop cut the running TURN at an observed safe checkpoint
    # (level 3 stops INSIDE a turn, unlike levels 1-2), so the deliberate-stop exit contract applies.
    rounds_used = int(state.get("question_rounds_used", 0))
    stopped_at_checkpoint = False
    while True:
        # runstop 82say-nef23: the BETWEEN-ITEM cooperative checkpoint (spec `62zek-fof27` R7), the exact
        # counterpart of the `oc_runipd` site. runstop 35rur-kez78 acts on it for level 1
        # (stop-after-call, R20/A1) and level 2 (stop-after-set, R20/A4).
        level = runner_stop.poll_stop(run_dir)
        state = load_state(run_dir)
        state["_invocation_start_mono"] = invocation_start_mono
        # bkclose (12mer-tig48) E-06: `state` is REBOUND on every reload, so refresh the handler's
        # published reference or a signal would report from a pre-turn snapshot.
        register_signal_report(run_dir, state)
        wind_down = _observe_between_turn_stop(run_dir, level, current_setid, wind_down)
        if runner_shared.restart_on_new_code_if_needed(
            run_dir,
            state,
            host_labels=runner_shared.AGY_HOST_LABELS,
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
        # qchan-10 (48jup-fez64) E-03: ensure receiver is running or take over if holder exited
        with contextlib.suppress(Exception):
            from agent_workflows.notify import telegram as notify_telegram

            notify_telegram.ensure_receiver(
                run_dir, repo=Path(state.get("repo") or Path.cwd())
            )
        from agent_workflows import question_inbox

        with contextlib.suppress(Exception):
            question_inbox.ingest_answers_file(run_dir, state)
        # qchan-04 (86das-vup34) E-01: consume answers at dispatch checkpoints before cascade and selection
        if runner_shared.consume_answers(run_dir, state):
            save_state(run_dir, state)
            state = load_state(run_dir)
            register_signal_report(run_dir, state)
        # qchan-09 (47qut-giz22) E-03: dispatch notifications for parked questions and acknowledgements
        with contextlib.suppress(Exception):
            from agent_workflows.notify import core as notify_core

            notify_core.dispatch_checkpoint(
                run_dir, state, Path(state.get("repo") or Path.cwd())
            )
        # 65buj-xek44 E-04 (symmetric with oc_runipd): cascade FIRST, so an item whose prerequisite
        # reached a non-success terminal state is marked `dependency-blocked` (transitively) instead
        # of stalling the queue, while independent items keep running.
        if cascade_dependency_blocked(
            state,
            run_dir,
            recovery_hint=runner_shared.AGY_HOST_LABELS.dependency_block_recovery,
        ):
            save_state(run_dir, state)
            state = load_state(run_dir)
        # integpath-03 (`23cok-mih99`) E-03: RUNG 1, the exact counterpart of the `oc_runipd` site. Re-attempt
        # every DEFERRED integration at the top of the loop, where it costs nothing: the loop already
        # reloads state and already cascades, so the previous item's completion IS the retry trigger.
        # Ordered AFTER the cascade for the same reason as on the oc host: `integration-deferred` is not
        # terminal, so the cascade spares a deferred item's dependents, and an integration landing here
        # promotes the item BEFORE selection asks what depends on it.
        deferred_before = {
            it.get("id6") for it in runner_shared.deferred_integration_items(state)
        }
        if deferred_before:
            retry_deferred_integrations(run_dir, state)
            save_state(run_dir, state)
            state = load_state(run_dir)
            # rununify Order 08 (`14cuf-wip63`) E-03: REFRESH the shutdown reporter's published
            # reference, because the line above REBOUND `state` to a fresh dict. Without this, a
            # SIGINT arriving after a deferred integration re-attempt reports the PRE-reload
            # snapshot: the item shows as still `integration-deferred` when it has in fact just
            # integrated. `oc_runipd.run_queue`'s counterpart has always had this call
            # and states the invariant in the comment above its first `register_signal_report(run_dir, state)`
            # call: "`register_signal_report` is called again after each state reload so the report
            # never runs off a stale snapshot". This host omitted it at BOTH ladder reload points;
            # that omission was a DEFECT, not a host difference, and no test covered it.
            register_signal_report(run_dir, state)
            if any(
                it.get("id6") in deferred_before and it.get("status") == "executed"
                for it in state.get("queue", [])
            ):
                integration_progressed = True
        runner_shared.update_awaiting_upstream(state)
        queued = [item for item in state["queue"] if item["status"] == "queued"]
        if not queued and not runner_shared.deferred_integration_items(state):
            # runstop 35rur-kez78 (E-03, OQ-01): the FINAL-set boundary. A level-2 stop on the last set
            # drains the queue and leaves HERE, so the deliberate stop must still be recorded (spec
            # R21) or it would be indistinguishable from an ordinary finish.
            if wind_down is not None and not stop_recorded:
                _record_deliberate_stop(run_dir, state, wind_down)
                stop_recorded = True
            drain_act = runner_shared.drain_parked_questions(
                run_dir,
                state,
                labels=runner_shared.AGY_HOST_LABELS,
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
        # 65buj-xek44 E-04: DECLARED EDGES are authoritative; Set/Order only breaks ties among nodes that
        # are ALREADY ready (spec 76hik-sih74 5.4 rules 3-5).
        # qchan-04 (86das-vup34) E-02: dispatch_sort_key prioritizes answered items ahead of not-yet-started items
        by_id = {entry["id6"]: entry for entry in state["queue"]}
        for item in sorted(
            queued, key=lambda it: runner_shared.dispatch_sort_key(it, by_id)
        ):
            satisfied, _ = dependency_status(item, state)
            if satisfied:
                runnable = item
                break
        # runstop 35rur-kez78: consent to START only, never a reordering. Out-of-boundary items stay
        # `queued` (spec R22), which for level 2 can mean ending with runnable work outstanding.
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
            # runstop 35rur-kez78: during a wind-down the remainder is `queued` because the OPERATOR
            # stopped, not because its dependencies are unmet; relabelling it `dependency-blocked`
            # would be a fabricated disposition (spec R22).
            if wind_down is not None:
                if not stop_recorded:
                    _record_deliberate_stop(run_dir, state, wind_down)
                    stop_recorded = True
                break
            # integpath-03 (`23cok-mih99`) E-04/E-05: RUNGS 2 AND 3, the exact counterpart of the `oc_runipd`
            # site, with `runnable is None` as the trigger because that condition already means "there
            # is nothing else I could dispatch instead" - covering both the last-item case and the
            # all-deferred case a last-item test would miss. The bounded poll and the timeout-bounded,
            # TTY-suppressed ask are the SHARED ladder's; `ask=True` is safe unconditionally because it
            # resolves `is_interactive_run` itself. Per OQ-03 any item still deferred afterwards is
            # resolved to terminal with its lane preserved: a run must not end on a non-disposition.
            if runner_shared.deferred_integration_items(state):
                retry_deferred_integrations(run_dir, state, poll=True, ask=True)
                save_state(run_dir, state)
                state = load_state(run_dir)
                # rununify Order 08 (`14cuf-wip63`) E-03: the SECOND of the two ladder reloads this host
                # was missing, matching the `register_signal_report` call after
                # `retry_deferred_integrations(run_dir, state, poll=True, ask=True)` in
                # `oc_runipd.run_queue`. Rungs 2/3 can BLOCK for a long time (a
                # bounded poll plus a timeout-bounded ask), so this is precisely the window in which
                # an operator is most likely to interrupt, and reporting a pre-reload snapshot here
                # would describe the run as it was before the poll rather than as it is.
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
                # 83zir-fec33 verify fix: a BETWEEN-TURN stop (levels 1-2) is honored by the loop's own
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
                labels=runner_shared.AGY_HOST_LABELS,
                rounds_used=rounds_used,
                save_state=save_state,
                append_jsonl=append_jsonl,
            )
            if drain_act == "continue":
                rounds_used += 1
                state = load_state(run_dir)
                continue
            # depblock 01 (`50fog-jax22`) E-02/E-04: CLASSIFY BEFORE LABELLING, through the SAME shared
            # predicate `oc_runipd`'s counterpart arm calls. This host owns its own `run_queue` and so
            # its own copy of this loop, which is exactly why the classification itself must live in
            # `runner_shared`: a fix to the rule reaches both hosts, and neither can quietly re-fork it.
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
                    # WRITE NO STATUS: the item stays `queued` for the next invocation, and the record
                    # plus event keep it from exiting the run silently statusless.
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
                # revgate Order 03 (98det-qay16) E-04: ADDITIVE companion keys; the flat
                # `unsatisfied_dependencies` list[str] keeps its exact shape for existing consumers.
                item["unsatisfied_dependency_reasons"] = why
                item["dependency_block_recovery"] = (
                    runner_shared.AGY_HOST_LABELS.dependency_block_recovery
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
                            runner_shared.AGY_HOST_LABELS.dependency_block_recovery
                        ),
                        # depblock 01 (`50fog-jax22`): the classification that justified the terminal label.
                        "block_class": verdict.verdict,
                        "block_detail": verdict.detail,
                    },
                )
            save_state(run_dir, state)
            runner_shared.report_parked_drain_summary(run_dir, state)
            break

        recovery = bool(runnable.pop("recovery_next", False))
        update_execution_order(state, runnable)
        # orchretire-03 (`74son-qip74`) E-07: THE DISPATCH BRANCH THAT ACTS ON `orchestrate`, which sharing the
        # DECIDER (E-04) does not accomplish on its own. Verified at HEAD `844d195c`: the token
        # `orchestrate` appeared nowhere in this module outside the unrelated `orchestrate_isolation`
        # import, `execute_item` derived only `is_review = action == "review"`, and this loop called
        # `execute_item` UNCONDITIONALLY. So without this branch `aw agy run` spends a full agent turn
        # AUTHORING against an approved orchestrator whose coordination role the runner has superseded --
        # and every object-identity parity test on the decider still PASSES, because the decider was never
        # the missing piece. Proven by sabotage: removing this branch fails the agy dispatch tests while
        # the decider-identity assertion keeps passing.
        #
        # The OUTCOME is the SAME shared function `oc_runipd` calls, never a second copy: `74son-qip74`'s gate
        # forbids forking the retire/reconsider/terminate logic into this module; no live guard asserts
        # this anti-re-fork discipline (`tests/test_runner_refork_guard.py` was deleted in `19313eed`).
        if runnable.get("action") == "orchestrate":
            runner_shared.record_startup_first_execution(
                run_dir,
                state,
                save_state=save_state,
                append_jsonl_fn=append_jsonl,
            )
            dispatch_orchestrator_item(
                Path(state["repo"]),
                run_dir,
                state,
                runnable,
                actor=driver_actor(state),
                terminal_states=TERMINAL_STATES,
                success_states=EXECUTION_SUCCESS_STATES,
                recovery_hint=runner_shared.AGY_HOST_LABELS.dependency_block_recovery,
                host="agy",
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
        # runstop 35rur-kez78: the set now in flight, recorded BEFORE the turn so a stop requested during
        # it is observed at the next checkpoint with this set already captured.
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
            # 87ric-cus70 OQ-02 Option B, backlog 20cab-ger68, plan 56sez-hen74: a tool-identity mismatch fails ONLY
            # the item (fail-gate with named refusal `tool-identity-mismatch`) instead of aborting the
            # whole run. Must precede the generic item-local `except DriverError` below
            # (ToolIdentityError subclasses DriverError) so the dedicated handler labels the item
            # `fail-gate` rather than `failed-safely`. Independent items continue. Mirrors oc_runipd.
            runner_shared.fail_item_on_tool_identity(
                run_dir,
                state,
                runnable,
                exc,
                save_state=save_state,
                append_jsonl=append_jsonl,
                host_labels=runner_shared.AGY_HOST_LABELS,
            )
            with contextlib.suppress(Exception):
                from agent_workflows import tab_status as _tab_status

                _tab_status.refresh_active_failure(state)
        except KeyboardInterrupt:
            # laneorphan-01 (`72voq-qan62`) E-05: PRESERVE-AND-RECORD before the interrupt propagates,
            # so the run does not leak lanes (which wedged the next run at allocation) and does not
            # destroy any lane holding work. Wired into this EXISTING teardown path; NO signal handler
            # is registered here (`runstop` Phase 5 `13tig-nuq61` owns SIGINT/SIGTERM registration).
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
            # runstop 77jas-ceg78 (E-01/E-03, spec A2): the current TURN was interrupted IMMEDIATELY, so the
            # RUN stops here. The item is already recorded as INDETERMINATE and the child reaped
            # through the shared `clean_shutdown`; remaining items keep `queued` (spec R22), and
            # nothing is marked executed, complete, or successful on this path.
            stopped_at_checkpoint = True
            state = load_state(run_dir)
            break
        except runner_stop.StopAtCheckpoint:
            # runstop 37ker-yiy32 (E-02, spec A3): the current TURN stopped at an observed safe checkpoint,
            # so the RUN stops here. The item is already recorded with KNOWN certainty and the child
            # reaped through `clean_shutdown`; remaining queued items are left `queued` (spec R22).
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
            # reaskscore-03 (`86cun-tej34`) E-04/E-06: the EXACT MIRROR of the oc seam. A turn that provably
            # attempted nothing is re-dispatched once within the frozen `--retry-budget` instead of
            # taking its whole Set down with a terminal `partial`.
            #
            # INSIDE the dispatch loop and on the `try`'s `else`, so it runs when and only when
            # `execute_item` RETURNED; and BEFORE the next iteration's `cascade_dependency_blocked`,
            # which is what makes the retry able to rescue the siblings at all. The pre-loop
            # `--retry-incomplete` block carries the requeue SHAPE but is the wrong PLACE: it inspects
            # statuses left by a previous invocation and never sees an in-run turn. See the longer note
            # at the oc call site.
            runner_shared.handle_zero_work_retry(
                repo=Path(state["repo"]),
                run_dir=run_dir,
                state=state,
                item=runnable,
                host_labels=runner_shared.AGY_HOST_LABELS,
                save_state=save_state,
                append_jsonl=append_jsonl,
            )

    state = load_state(run_dir)
    # dirtygates Order 05 (`51dec-bug42`) E-11/E-06: RETIRE THE REVIEW SWEEP LANE, once, HERE - the mirror of
    # the oc twin. Coordinator-owned because ONE tree serves every review of the run, so a per-item
    # teardown would destroy the lane the next review needs; and this also closes the gap finding F-12
    # measured, that `teardown_isolation_worktree`'s sole call site per host is gated on
    # `driver_finalize`'s return code, which a review never produces. It CLASSIFIES BEFORE DESTROYING
    # through the shared spec-R5.5 gate, so a stranded review's lane is PRESERVED with its work.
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
            driver_label="antigravity",
            use_unicode=should_unicode(sys.stdout),
        )
    )
    in_queue_id6s = [
        str(it["id6"])
        for it in state.get("queue", [])
        if isinstance(it, dict) and it.get("id6")
    ]
    # specvis 93gar-yeh27 E-03: the PRIMARY end-of-run site for this host, from the SAME shared
    # `report_run_spec_edits` the OpenCode driver calls. The report's computation and wording are
    # defined once (in `oc_runipd`/`render_stream`); only the SITE is per-driver.
    report_run_spec_edits(state)
    report_driver_committed_reviews(state)
    report_discarded_user_config(run_dir)
    report_discarded_aw_home(run_dir)
    # runnoop Order 03 (`16nix-red33`) E-03: THE CLOSING DISPOSITION SUMMARY, the exact mirror of the oc
    # twin and printed UNCONDITIONALLY, including for a run that acted on nothing - the case that
    # previously closed with a sentence reading as a failed launch beneath a table saying COMPLETED.
    # Unconditional follows `announce_run_order`'s established precedent; the block sits at the END and
    # is self-contained (this plan's OQ-01) because readers pipe runner output through `tail`. Placed
    # BEFORE the continuity footer, since that footer is session plumbing rather than the answer to
    # "what did this run do?". The wording and the remedy table come from the pure
    # `run_selection_policy` module, imported DIRECTLY by this host, and `refusal_of_item` is
    # `orchprobe` `47sav-zer94`'s ONE reader, so a recorded refusal's own remedy is SOURCED, not copied.
    for _summary_line in render_disposition_summary(
        state.get("queue", []),
        refusal_reader=refusal_of_item,
        in_queue_id6s=in_queue_id6s,
    ):
        print(_summary_line)
    if state.get("lanes_summary"):
        print(state["lanes_summary"])
    hint = render_continuation_hint(state, run_dir)
    print(hint)
    report_red_ci_warning(state)
    from agent_workflows import review_basis as _review_basis

    _review_basis.report_stale_bases(
        state.get("repo") or Path.cwd(),
        host="agy",
        run_id=str(state.get("run_id") or ""),
    )
    state["_summary_table_printed"] = True
    # bkclose (12mer-tig48) E-06/E-07: the NORMAL-exit half, through the SAME idempotent shared routine the
    # signal handlers use, so the two paths cannot drift and whichever fires first suppresses the
    # other. Ledger BEFORE print (an uncatchable kill still leaves the answer on disk).
    register_signal_report(run_dir, state)
    emit_shutdown_report()
    run_options = state.get("options") or {}
    print_final_statusline(
        state,
        run_dir,
        tracker=tracker,
        pal=pal,
        runner="agy",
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
    # runstop 35rur-kez78 (E-05): the same deliberate-stop exit contract as `oc_runipd` (spec A1/A4 need
    # 0; the plain predicate returns 1 because a stop leaves items `queued`). Statuses are never
    # rewritten to manufacture the 0, and a run item that genuinely failed still exits nonzero.
    # runstop 37ker-yiy32: a level-3 stop is equally DELIBERATE and takes the same contract. Its own item
    # is `interrupted`, not a success state, so the run still exits nonzero for it - deliberately;
    # only items the stop never STARTED are excused, exactly as for levels 1-2.
    #
    # runnoop 49bah-vox50 (E-02): the SAME action-aware bar as `oc_runipd`, through the SAME shared
    # projection, so the two hosts cannot disagree about whether a run succeeded. See the longer note
    # at the OpenCode site and the call-site classification at `runner_shared.SUCCESS_STATES`: a
    # `reviewed`-but-unapproved EXECUTE item is never dispatched and must not exit 0, while a
    # `reviewed` REVIEW item still must. No status is rewritten and `queued` passes through verbatim.
    #
    # 21put-nem55/38tom-dom94: wire the exit code to spec 76hik-sih74 5.6's run aggregate via `runner_shared.run_exit_code`.
    # `run_evidence.aggregate_run_exit` now decides the run's exit code from the higher-fidelity
    # `aggregated_run_items` projection, preserving the deliberate-stop concession and action-aware
    # success bar while making exit 3 reachable when a human gate stopped the run.
    return runner_shared.run_exit_code(
        state["queue"],
        stopped=wind_down is not None or stopped_at_checkpoint,
        state=state,
    )


def locked_run(run_dir: Path):
    """Hold the run lock AND guarantee the shared clean shutdown when the scope ends.

    hostdedup Order 01 (`54zay-qid96`) E-02/E-03: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full rationale for why this layer -- and not a per-turn launch handler -- is the
    only scope that can satisfy all four clean-shutdown invariants (spec `62zek-fof27` R1-R4, R6, R23).
    Symmetry with the other host is now BY CONSTRUCTION rather than maintained by hand (CID-3).
    """
    return runner_shared.locked_run(run_dir)


# rununify 04 (`10mey-yew84`): one-line wrappers over the shared definitions. This host's THREE argv
# subcommand spellings (`run`, `runipd`, `runagy`) are DATA in `AGY_HOST_LABELS`, so none is lost.
def _detect_driver_command() -> str:
    return runner_shared.detect_driver_command(labels=runner_shared.AGY_HOST_LABELS)


def render_continuation_hint(
    state: dict[str, Any],
    run_dir: Path,
    driver_cmd: str | None = None,
) -> str:
    return runner_shared.render_continuation_hint(
        state, run_dir, driver_cmd, labels=runner_shared.AGY_HOST_LABELS
    )


def _add_output_mode_flags(
    sub_parser: argparse.ArgumentParser,
    verbosity_default: int | None = 0,
) -> None:
    """A THIN WRAPPER over the ONE definition in `runner_shared`, supplying THIS host's help text.

    The agy twin of the oc wrapper (`hostdedup` residue, 2026-09-23). `aw agy run -v` and
    `aw oc run -v` parse identically because they now share the body; the `-vv` sentence stays
    host-specific because this host's second tier shows raw tool parameters where oc's shows diff
    hunks, and `runner_shared.add_output_mode_flags` requires `verbose_help` for exactly that reason.
    """
    runner_shared.add_output_mode_flags(
        sub_parser,
        verbosity_default=verbosity_default,
        verbose_help=(
            "Increase live stream detail: -v also shows reads and searches, -vv also shows raw "
            "tool parameters. Ignored under --raw/--quiet."
        ),
    )


# rununify 02 (`46fix-faq80`) E-06: one-line wrapper over the shared `print_status`, supplying THIS host's
# label. `print_status` is the ONE symbol of the 34 that was not AST-identical across the runners: the
# two bodies were identical EXCEPT for the literal `driver_label="antigravity"`. So the host string is a
# parameter and each driver binds its own; the rendered output is byte-identical to before.
def print_status(run_dir: Path) -> None:
    runner_shared.print_status(run_dir, driver_label="antigravity")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="runagy",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""Autonomous Antigravity (agy) driver for Implementation Plan Documents (IPDs).

Drives pre-execution plan reviews for to-review IPDs, full non-interactive
execution for approved IPDs, and clean-session skeptical self-validation,
persisting durable run state, session logs, prompts, decisions, and outcomes
under `.aw/records/runs/<run-id>/`.

SELECTOR TYPES:
  - id6:      6-character unique ID (e.g. '20kok-nis49', '76fow-gej87')
  - setid:    IPD Set identifier (e.g. 'ipdrunner', 'execset')
  - filename: Path or filename of an IPD file (e.g. '.aw/records/plans/pending/...ipd.md')
  - reviews:  Every IPD whose next legal action is review, swept in one shared session
              and one shared isolated worktree (so the sweep never writes to the shared
              checkout; each review lands as one merge).
              Spelled 'reviews', 'review', or 'to-review'. Selects IPDs only; specs and
              backlog items are not reachable by any selector yet. Matching nothing is a
              success and exits 0, because a repository with nothing awaiting review is
              the healthy state. 'aw agy review' is the spelled form of this sweep.
              A COMPLETE 'draft' is in this sweep only with --allow-drafts (the draft
              admission gate); an INCOMPLETE draft is never admitted, by any flag.
  - all:      All actionable pending IPDs in the repository

EXAMPLE, the review sweep (the most frequent invocation):
  runagy reviews

AUTOMATIC STATUS ROUTING:
  - to-review: Runs Antigravity with `/plan-review <plan_path>`.
  - approved:  Executes the plan step-by-step according to the execution runbook,
               followed by independent verification in a clean session.

RED-CI GATE:
  A prominent warning banner is printed at run start and again at run end when
  the saved checkup record shows CI has not passed in `ci_checkup_interval_commits`
  commits, unless every queued item belongs to an exempt Set (`ci_red_exempt_sets`).
  An explicit reason can also be supplied via `--allow-red-ci "<why>"`.
""",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    # stopdisc (`89zex-cox55`) E-04: the mirror of the oc twin, which carries the full note. The run-level
    # help named no way to stop a run; this POINTS AT the shared `stop` verb instead of restating its
    # per-level help (P8), and the text is `runner_stop`'s so both hosts say the same thing.
    _stopping_note = runner_stop.stop_run_help_note(_detect_driver_command())

    # start
    start = sub.add_parser(
        "start",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Create a run and execute its queue (default)",
        description="Create a durable queue of IPDs and execute or review them. "
        "Artifact selector flags narrow the expanded selection, --type selects the "
        "artifact type, and --with-dependencies may add prerequisites outside the filter.\n\n"
        + _stopping_note,
    )
    start.add_argument(
        "selectors",
        nargs="+",
        help="Target plan selectors: ID6, Set ID, IPD filename, 'reviews' (alias "
        "'review'/'to-review'; every IPD whose next legal action is review, IPDs only), "
        "or 'all'",
    )
    start.add_argument(
        "--repo", default=".", help="Target Git repository root (default: .)"
    )
    start.add_argument(
        "--manifest", default=None, help="Optional pre-baked manifest JSON path"
    )
    start.add_argument(
        "--runbook", default=None, help="Optional driver runbook markdown path"
    )
    start.add_argument(
        "--run-id",
        help="Explicit unique run ID (default: auto-generated timestamped ID)",
    )
    start.add_argument(
        "--agy",
        "--agy-executable",
        dest="agy_executable",
        help="Path to agy executable",
    )
    start.add_argument(
        "--model",
        default=None,
        help="Antigravity model (default: from ~/.gemini/antigravity-cli/settings.json or agy host default)",
    )
    start.add_argument("--effort", help="Reasoning effort (low|medium|high)")
    start.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Reasoning effort used ONLY for review turns (low|medium|high). Overrides --effort on review items while keeping execute turns unchanged",
    )
    start.add_argument(
        "--timeout",
        default=DEFAULT_TIMEOUT,
        help=f"Timeout per turn (default: {DEFAULT_TIMEOUT})",
    )
    start.add_argument(
        "--session", help="Resume or bind a specific Antigravity conversation ID"
    )
    start.add_argument(
        "--new-session", action="store_true", help="Force fresh session for each Set"
    )
    start.add_argument(
        "--dangerously-skip-permissions",
        "--dangerous",
        dest="dangerously_skip_permissions",
        action="store_true",
        default=True,
        help="Auto-approve all tool permission requests in agy (default: True)",
    )
    start.add_argument(
        "--no-dangerously-skip-permissions",
        dest="dangerously_skip_permissions",
        action="store_false",
        help="Require interactive tool permissions in agy",
    )
    start.add_argument(
        "--no-verify",
        "--no-audit",
        dest="no_verify",
        action=runner_shared.RecordingStoreTrueAction,
        help="Skip turn-2 clean-session skeptical validation",
    )
    # hostdefault-02 (`56hip-xaj94`) E-02: the TRI-STATE surface, so this host can express "let the
    # stored per-model choice decide" as well as "verify" / "do not verify". `default=None` is the
    # load-bearing part: it is what distinguishes SILENCE (fall through to the profile store) from
    # an explicit `--no-validate`, and it matches oc's `resume` parser, which already ships
    # `default=None` for exactly this reason.
    #
    # REGISTERED BARE, WITH NO ALIASES, DELIBERATELY. oc spells this flag
    # `("--validate", "--verify", "--audit")`, and `BooleanOptionalAction` auto-generates a `--no-X`
    # for EVERY option string, so copying that alias list here would also generate `--no-verify` and
    # `--no-audit`, which THIS parser already declares directly above. Measured: that raises
    # `argparse.ArgumentError: conflicting option strings: --no-verify, --no-audit` at
    # `build_parser()` time, killing every `aw agy` invocation. `conflict_handler="resolve"` is
    # worse, not a fix: the new action would silently STEAL `--no-verify`/`--no-audit`, after which
    # `args.no_verify` does not exist at all and the freeze site below reads `False`
    # unconditionally, i.e. verification silently OFF by default on the host whose whole posture is
    # verification ON.
    start.add_argument(
        "--validate",
        dest="validate",
        action=runner_shared.RecordingBooleanOptionalAction,
        default=None,
        help="Run (or skip) the turn-2 independent clean-session verification. Omit to use the "
        "runner-profile store's per-model choice, which on this host defaults to verifying. "
        "`--no-verify` remains an accepted alias for `--no-validate`",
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
        "--prepare-only",
        action="store_true",
        help="Create and display the durable queue without launching Antigravity",
    )
    # revsweep 91kat-jer88 E-03: the flag `aw agy review` expands to (spec 76hik-sih74 2.1). It NARROWS, never
    # widens: `--action review` refuses any selected item whose next legal action is not review,
    # BEFORE the queue is frozen, so the word "review" can never execute a plan. `plan` is also
    # implemented (for approved specs, implementing specs with uncited non-deferred TRACE IDs, or
    # open backlog items) and `execute` (for approved, auto-approved, or reusable IPDs and their
    # orchestrators).
    start.add_argument(
        "--action",
        choices=ACTION_CHOICES,
        default=None,
        help="Require a specific action for every selected item. 'review', 'plan', and 'execute' "
        "are implemented. 'review' refuses the run if any selected item's next legal action is not "
        "review, so it can never execute a plan (this is what 'aw agy review' expands to). 'plan' "
        "refuses the run if any selected item's next legal action is not plan (approved specs, "
        "implementing specs with uncited non-deferred TRACE IDs, or open backlog items). 'execute' "
        "refuses the run if any selected item's next legal action is not execute or orchestrate.",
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
        help=f"Timeout in seconds with no output from child agent before terminating (default: {DEFAULT_STALL_TIMEOUT}; 0 to disable)",
    )
    # runflags-01 (`59reh-rip26`) E-01..E-07: spec `76hik-sih74` 2.1's EIGHT policy flags, from the SHARED table.
    # E-07 (maintainer ruling 2026-09-04) NORMALIZES `--full-auto` to default `False` here: this host
    # declared `default=True`, so `aw agy run <selector>` auto-cleared a `reviewed` plan with an
    # approving `- Readiness:` and executed it with NO flag passed, while the opencode host required
    # opting IN. Two hosts disagreeing about whether execution is opt-in or opt-out is the divergence
    # the `rununify` Set exists to remove, and this one defaulted to the LESS safe direction.
    runner_shared.register_run_policy_flags(start)
    runner_shared.add_add_dir_flag(start)
    from agent_workflows import selectors as _selectors

    _selectors.add_selector_args(start, include_types=False)
    runner_shared.add_run_label_flags(start)
    start.add_argument(
        "--agent",
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit aw.agent/v1 JSONL run-start / refusal records on stdout",
    )
    start.add_argument(
        "--max-items-per-session",
        type=int,
        default=4,
        metavar="N",
        help="Maximum consecutive non-isolated turns per session before starting a fresh session (default: 4; 0 to disable rotation)",
    )
    _add_output_mode_flags(start)

    # resume
    resume = sub.add_parser(
        "resume",
        # stopdisc (`89zex-cox55`) E-04 / DECISION 03-89zex-cox55-D3: `RawDescriptionHelpFormatter` ADDED here,
        # the mirror of the oc twin. `start` above always had it; `resume` did not, and argparse's
        # default formatter reflows a description, so the stopping paragraph would collapse onto one
        # line with its indented command inlined. Behavior-neutral for parsing.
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
        "--agy",
        "--agy-executable",
        dest="agy_executable",
        help="Path to agy executable",
    )
    resume.add_argument(
        "--model",
        default=None,
        help="Override Antigravity model for resumed turns (clears incompatible saved sessions)",
    )
    resume.add_argument(
        "--effort",
        default=None,
        help="Override reasoning effort (low|medium|high) for resumed turns",
    )
    resume.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Override reasoning effort (low|medium|high) used ONLY for resumed review turns",
    )
    resume.add_argument(
        "--session", help="Override or attach Antigravity session ID for resuming turns"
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
            "inspecting git/lane state so resume can requeue it (repeatable; spec 62zek-fof27 R19)"
        ),
    )
    resume.add_argument(
        "--stall-timeout",
        type=float,
        default=None,
        help="Override timeout in seconds with no output from child agent",
    )
    # runflags-01 (`59reh-rip26`) E-06: the same eight flags on `resume`, all `default=None` (the shipped
    # `--full-auto` pattern), so an OMITTED flag cannot clobber the frozen value. The opencode twin
    # carries the full note.
    runner_shared.register_run_policy_flags(resume, resume=True)
    resume.add_argument(
        "--agent",
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit aw.agent/v1 JSONL refusal records on stdout",
    )
    resume.add_argument(
        "--max-items-per-session",
        type=int,
        default=None,
        metavar="N",
        help="Override maximum consecutive non-isolated turns per session before starting a fresh session",
    )
    _add_output_mode_flags(resume, verbosity_default=None)

    # status
    status = sub.add_parser(
        "status",
        help="Show status of an existing run",
        description="Inspect queue positions, attempt counts, actions, and statuses for a run.",
    )
    status.add_argument("run_id", help="Run ID or state directory path")
    status.add_argument("--repo", default=".", help="Target Git repository root")
    status.add_argument("--json", action="store_true", help="Output status as JSON")

    # report
    report = sub.add_parser(
        "report",
        help="Regenerate and print execution report path",
        description="Rebuild execution-report.md from latest state and print its file path.",
    )
    report.add_argument("run_id", help="Run ID or state directory path")
    report.add_argument("--repo", default=".", help="Target Git repository root")

    # runstop 13tig-nuq61 (E-03, spec R14/R15): the OUT-OF-BAND stop verb, through the SHARED declaration
    # so `aw agy run stop` is the SAME verb as `aw oc run stop` (orchestrator CID-3) rather than a
    # second copy that could drift. Declared on THIS parser (where `start` lives), not on `cli.py`'s
    # `agy` group, which forwards `argparse.REMAINDER` verbatim to this `main`.
    runner_stop.add_stop_parser(sub, command=_detect_driver_command())

    # integpath-04 (`44wux-qiz50`) E-02: the OUT-OF-BAND `integrate` verb, through the SHARED declaration
    # so `aw agy run integrate` is the SAME verb as `aw oc run integrate` (orchestrator CID-3) rather
    # than a second copy that could drift. Declared on THIS parser (where `start` lives), not on
    # `cli.py`'s `agy` group, which forwards `argparse.REMAINDER` verbatim to this `main`.
    runner_shared.add_integrate_parser(sub, command=_detect_driver_command())

    # reverify-01 (`35zuz-baj30`) E-05: the OUT-OF-BAND `audit` verb, DECLARED here through the same shared
    # helper so the two hosts keep registering the same subparser set (`tests/test_rununify_build_parser.py`
    # was deleted in `19313eed`; no live guard currently asserts this), and so `aw agy run audit --help`
    # documents the verb identically to `aw oc run audit --help`. Both hosts delegate execution to
    # `runner_shared.handle_audit_command` (`reverify-02`, `52hoh-kes43`).
    runner_shared.add_audit_parser(sub, command=_detect_driver_command())

    # hostdefault-02 (`56hip-xaj94`) E-02: prove the two verification spellings did not collide while this
    # parser was being built. Checked HERE because the hazard is a property of the registration
    # (a `--validate` alias list, or `conflict_handler="resolve"`, can silently steal `--no-verify`
    # and change what it means), and this is the only point at which that is decidable.
    assert_verification_flags_are_distinct(start)

    return parser


def handle_integrate_command(args: argparse.Namespace) -> int:
    """Execute the `integrate` verb: re-attempt integration for one verified lane, NO agent turn.

    Thin wrapper over runner_shared.handle_integrate_command (58hop-deg64 `11cow-wac11`).
    """
    return runner_shared.handle_integrate_command(
        args, integrate=integrate_lane_branch, suite_check=run_suite_check
    )


def _audit_launch_options(args: argparse.Namespace) -> dict[str, Any]:
    """Resolve launch options for an Antigravity audit turn (`reverify-02`, `52hoh-kes43`).

    Best-effort loads ``runner_profiles`` for ``runner="agy"``. When the resolved executor profile
    names ``verify_with``, resolves that target for ``runner="agy"`` inside its own
    ``RunnerProfileError`` guard so a cross-runner ``defaults.verify_with`` or ``roles["verify"]``
    (for example an ``"oc"`` profile) falls back cleanly to the ``"agy"`` default profile instead of
    failing or discarding it. Falls back to ``agy_models.resolve_agy_default_model()`` when no
    profile supplies a model, and never injects ``"explicit_model": None`` so ``run_agy_turn``
    honors ``options["model"]``.
    """
    executor: runner_profiles.ResolvedLaunch | None = None
    verifier: runner_profiles.ResolvedLaunch | None = None
    try:
        cfg = runner_profiles.load()
        executor = runner_profiles.resolve(cfg, runner="agy", profile=None)
        if executor.verify_with:
            try:
                verifier = runner_profiles.resolve(
                    cfg, runner="agy", profile=executor.verify_with
                )
            except runner_profiles.RunnerProfileError:
                verifier = None
    except Exception:
        executor = None
        verifier = None

    model: str | None = None
    if verifier is not None and verifier.model is not None:
        model = verifier.model
    elif executor is not None and executor.model is not None:
        model = executor.model
    else:
        default_model, _model_source = agy_models.resolve_agy_default_model()
        model = default_model

    profile_variant: str | None = None
    if verifier is not None and verifier.variant is not None:
        profile_variant = verifier.variant
    elif executor is not None and executor.variant is not None:
        profile_variant = executor.variant

    effort: str | None = profile_variant or getattr(args, "effort", None) or None

    options: dict[str, Any] = {"auto": True}
    agy_exec = getattr(args, "agy_executable", None) or getattr(args, "agy", None)
    if agy_exec:
        options["agy_executable"] = agy_exec
    if model is not None:
        options["model"] = model
    if effort is not None:
        options["effort"] = effort
    if profile_variant is not None:
        options["variant"] = profile_variant
    return options


def handle_audit_command(args: argparse.Namespace) -> int:
    """Execute the `audit` verb: ONE fresh-session independent opinion on an already-executed plan.

    Thin wrapper over :func:`runner_shared.handle_audit_command` (`reverify-02`, `52hoh-kes43`),
    binding Antigravity's labels, resolved audit launch options, and fresh-session turn launcher.
    """

    def _launch_audit_turn(
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        plan_path: Path,
        prompt_path: Path,
        work_dir: str | None,
    ) -> tuple[int, str | None, Path, list[str]]:
        del plan_path  # run_agy_turn reads the rendered prompt_path directly
        return run_agy_turn(
            state,
            run_dir,
            item,
            prompt_path,
            1,
            session_id=None,
            use_continue=False,
            log_suffix="audit",
            label_suffix="audit",
            work_dir=work_dir,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )

    return runner_shared.handle_audit_command(
        args,
        labels=runner_shared.AGY_HOST_LABELS,
        options=_audit_launch_options(args),
        launch_audit_turn=_launch_audit_turn,
        mint_run_dir=runner_shared.mint_run_dir,
        build_prompt_fn=build_verifier_prompt,
        allocate_worktree_fn=runner_shared.allocate_isolation_worktree,
    )


def handle_stop_command(args: argparse.Namespace) -> int:
    """Execute the `stop` verb: resolve the run, then apply the SHARED decision (spec R14/R17).

    hostdedup Order 01 (`54zay-qid96`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`.
    This host supplies its OWN `resolve_run_dir` and its OWN labels; the labels matter because the stop
    record names the operator-facing driver command, and before the lift this body called
    `_detect_driver_command`, which IS the labels binding.
    """
    return runner_shared.handle_stop_command(
        args,
        labels=runner_shared.AGY_HOST_LABELS,
        resolve_run_dir_fn=resolve_run_dir,
    )


def install_stop_triggers(run_dir: Path) -> dict[str, str]:
    """Install the SIGINT ladder and the SIGTERM handler for THIS run (runstop 13tig-nuq61, spec R12/R13).

    hostdedup Order 01 (`54zay-qid96`) E-02/E-08: a thin wrapper over the ONE definition in `runner_shared`,
    which holds the full contract for the three-step Ctrl-C ladder, the SIGTERM replacement, and why
    the handler only RECORDS and never reaps. The labels are this host's own because the stop request
    names the operator-facing driver command.
    """
    return runner_shared.install_stop_triggers(
        run_dir, labels=runner_shared.AGY_HOST_LABELS
    )


def main(argv: list[str] | None = None) -> int:
    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start(
        require_restart_env=True
    )
    if argv is None:
        argv = sys.argv[1:]
    from agent_workflows import term as _term_stdio

    _term_stdio.ensure_encodable_stdio()

    # THE IMPLICIT-START SHIM. Any first token NOT in this set is treated as a selector and gets
    # `start` prepended. runstop 13tig-nuq61 (E-03): `"stop"` MUST be listed here. This shim lives in
    # `main()` and NOT in `build_parser()`, so adding the `stop` subparser alone does not cover it -
    # `stop <run-id> --now` would be rewritten to `start stop <run-id> --now`, i.e. it would LAUNCH a
    # run with the literal selector `stop`. That is a silent misfire in the exact opposite direction
    # of the operator's intent. Behavioral coverage asserting bare `stop` and `audit` are not rewritten
    # into `start` is driven through `main()` in `tests/test_runner_bare_verb_shim.py` (backlog `65poq-tut90`).
    #
    # streamfmt (78jim-foc28) E-06 / OQ-02 (resolved): `"-v"` and `"--version"` USED TO BE LISTED HERE and
    # were REMOVED, in lockstep with the oc twin. `-v` now means `--verbose`, and while it sat in this
    # set a LEADING `-v` was treated as a subcommand and never prefixed with `start`. The removed
    # `--version` entry guarded a flag NEITHER driver registers. THE TWO DRIVERS' SETS MUST STILL STAY
    # IDENTICAL and every hazardous verb MUST still be listed. The structural guard that read this set
    # from source (`tests/test_runner_stop_triggers.py`) was a code pin deleted in `19313eed7` that will
    # not return under P16; lockstep of non-hazardous set tokens remains held by review.
    # integpath-04 (`44wux-qiz50`) E-02: `"integrate"` MUST be listed here for the SAME reason `stop` must -
    # an unregistered first token becomes `start <token>`, so `integrate <id6>` would LAUNCH A RUN with
    # `integrate` as a selector. Added in lockstep with the oc twin. Bare `integrate` is driven through
    # `main` in `tests/test_agy_runipd_cli.py`, while bare `stop` and `audit` are driven through `main`
    # in `tests/test_runner_bare_verb_shim.py`.
    # reverify-01 (`35zuz-baj30`) E-05: `"audit"` MUST be listed here for the SAME measured reason `stop` and
    # `integrate` must, and it must match the oc copy token for token. An unregistered first token is
    # rewritten into `start <token>`, so `audit <id6>` would LAUNCH A RUN with `audit` as a selector.
    # Bare `stop` and `audit` are driven through `main()` in `tests/test_runner_bare_verb_shim.py` (backlog `65poq-tut90`).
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
    profile_request: str | None = None
    if argv and (argv[0] not in subcommands or argv[0] == "start"):
        try:
            argv, profile_request = runner_shared.extract_profile_clause(
                argv, host_cmd="aw agy run"
            )
        except runner_shared.ProfileClauseError as exc:
            print(f"runipd: {exc}", file=sys.stderr)
            return 2

    if argv and argv[0] not in subcommands:
        argv = ["start"] + argv
    elif not argv and profile_request is not None:
        argv = ["start"]

    parser = build_parser()
    args = parser.parse_args(argv)

    if profile_request is not None or not getattr(args, "profile", None):
        setattr(args, "profile", profile_request)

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
    # runstop 13tig-nuq61 (E-01/E-02): the SIGINT ladder and the SIGTERM handler are installed per-run,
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
                host="agy",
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
            # runstop 13tig-nuq61 (E-03/E-04): out-of-band, deliberately BEFORE any run-lock or state
            # mutation. It never starts a run and never creates the run directory.
            return handle_stop_command(args)
        if args.command == "integrate":
            # integpath-04 (`44wux-qiz50`) E-02: out-of-band like `stop`, before any run-lock or state
            # mutation. No run directory, no agent turn; it refuses a lane a LIVE process owns exactly
            # because it holds no run lock.
            return handle_integrate_command(args)
        if args.command == "audit":
            # reverify-02 (`52hoh-kes43`): out-of-band independent audit on an already-executed plan,
            # delegating through `runner_shared.handle_audit_command` (shared with OpenCode).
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
                                run_dir, cmd="agy run", exit_code=0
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
                            run_dir, cmd="agy run", exit_code=rc
                        )
                        return rc
                    run_dir = initialize_run(args)
                    print(f"Run ID: {run_dir.name}")
                    print(f"State directory: {run_dir}")
                    if args.prepare_only:
                        print_status(run_dir)
                        report_red_ci_warning(run_dir)
                        return 0
                    # runstop 13tig-nuq61: armed only now, because a handler needs the run dir to record into.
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
        # streamfmt (78jim-foc28) E-06: `None` on `resume` when the flag was omitted, so an omitted `-v`
        # does not clobber the frozen tier.
        verbosity = getattr(args, "verbosity", None)

        if args.command == "status":
            if getattr(args, "json", False):
                state = load_state(run_dir)
                print(json.dumps(state, indent=2, sort_keys=True))
                # bkclose (12mer-tig48) E-07: NO pointer line for machine-readable output; `--json` must
                # stay parseable. Symmetric with `oc_runipd`.
                return 0
            print_status(run_dir)
            print(render_runs_pointer(load_state(run_dir)))
            return 0

        if args.command == "report":
            state = load_state(run_dir)
            write_report(run_dir, state)
            print(run_dir / "execution-report.md")
            return 0

        if args.command == "resume":
            # runflags-01 (`59reh-rip26`) E-06, symmetric with `oc_runipd`: refuse the flag spec `76hik-sih74` Section 2.1
            # freezes (`--retry-budget`) before any state is loaded, then apply the flags the operator
            # actually PASSED while leaving the omitted ones frozen. The shared helper SUBSUMES the
            # hand-written `--full-auto` block that was here, preserving its shipped
            # overwrite-when-passed behavior exactly.
            runner_shared.refuse_frozen_flags_on_resume(args)
            runner_shared.validate_resume_model_override(args)
            with runner_shared.track_startup_timings(
                invocation_kind="resume",
                start_mono=script_start_mono,
                start_wall=invocation_start_wall,
            ):
                try:
                    state = load_state(run_dir)
                    if runner_shared.reset_driver_restart_loop_state_on_manual_resume(
                        state
                    ):
                        save_state(run_dir, state)
                    if runner_shared.apply_run_policy_flags_on_resume(state, args):
                        save_state(run_dir, state)
                    switched, switch_notice = (
                        runner_shared.apply_resume_host_and_model_switch(
                            state,
                            args,
                            target_host="agy",
                            target_labels=runner_shared.AGY_HOST_LABELS,
                            driver_path=Path(__file__),
                            default_model_resolver=agy_models.resolve_agy_default_model,
                            default_host_options={
                                "agy_executable": getattr(args, "agy_executable", None),
                                "timeout": DEFAULT_TIMEOUT,
                                "new_session": False,
                                "dangerously_skip_permissions": True,
                                "no_verify": True,
                            },
                        )
                    )
                    if switched:
                        save_state(run_dir, state)
                        if switch_notice:
                            print(f"runagy: {switch_notice}", file=sys.stderr)
                    if getattr(args, "stall_timeout", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["stall_timeout"] = (
                            args.stall_timeout
                        )
                        save_state(run_dir, state)
                    if getattr(args, "review_effort", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["review_effort"] = (
                            args.review_effort
                        )
                        save_state(run_dir, state)
                    if getattr(args, "max_items_per_session", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["max_items_per_session"] = (
                            args.max_items_per_session
                        )
                        save_state(run_dir, state)
                    if getattr(args, "agy_executable", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["agy_executable"] = (
                            args.agy_executable
                        )
                        save_state(run_dir, state)
                    if getattr(args, "session", None):
                        state = load_state(run_dir)
                        state["session_id"] = args.session
                        state.setdefault("options", {})["session"] = args.session
                        for s in state.get("set_sessions", {}):
                            state["set_sessions"][s] = args.session
                        save_state(run_dir, state)
                    # runstop 13tig-nuq61: a resumed run is just as interruptible as a fresh one.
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
                            driver_label="antigravity",
                            use_unicode=should_unicode(sys.stdout),
                        )
                    )
                    # specvis 93gar-yeh27 E-03: interrupt/SIGTERM path, wired and LABELLED
                    # possibly-incomplete (OQ-01), symmetric with `oc_runipd`.
                    report_run_spec_edits(state, partial=True)
                    hint = render_continuation_hint(state, run_dir)
                    print(hint)
            except Exception:
                pass
        # bkclose (12mer-tig48) E-05/E-06/E-07: the shutdown report on the SIGNAL paths, emitted
        # through the funnel that ALREADY exists rather than a `signal.signal` registration this
        # plan may not make (see the ownership note on `signal_report_callback`). BOTH signals
        # arrive here: CPython raises `KeyboardInterrupt` for SIGINT, and executed plan `62wed-ruq88`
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
        # stopdisc (`89zex-cox55`) E-03: the exact counterpart of the oc twin, which carries the full note.
        # In brief: this is where an operator learns what just happened and it named no gentler option;
        # the sentence sits AFTER the branch because it is true on both exits and leaves each existing
        # message byte-identical; it is future-tense because this handler cannot know which R12 path or
        # ladder rung produced the exit; and it is NOT a prompt, because Ctrl-C is taken by an operator
        # who wants out. The text itself is `runner_stop`'s, so both hosts say the same thing.
        print(
            runner_stop.stop_interrupt_hint(_detect_driver_command()),
            file=sys.stderr,
        )
        _mark_killed_tab_status()
        return 143 if is_sigterm else 130
    except EmptyStatusSelection:
        # revsweep 91kat-jer88 E-04, spec 76hik-sih74 2.4a property 3: an empty STATUS sweep is the HEALTHY
        # state, so it reports plainly on stdout and exits 0. Ordered BEFORE the generic
        # `except DriverError` because it is a subclass; a misspelled id6 raises the plain
        # `DriverError` below and still exits 2. Nothing was created: this raises out of
        # `expand_selectors`, which runs before the run directory is made.
        print("Nothing awaiting review; no run started.")
        return 0
    except CorruptRunStateError as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(
                exc, cmd="agy run", run_dir=run_dir
            )
        print(f"runagy: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except DriverError as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(exc, cmd="agy run")
        elif run_dir and (run_dir / "state.json").is_file():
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
                            driver_label="antigravity",
                            use_unicode=should_unicode(sys.stdout),
                        )
                    )
                    # specvis 93gar-yeh27 E-03: the DriverError path, wired and labelled (OQ-01).
                    report_run_spec_edits(state, partial=True)
                    hint = render_continuation_hint(state, run_dir)
                    print(hint)
                    report_red_ci_warning(state)
            except Exception:
                pass
        print(f"runagy: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except Exception as exc:
        _mark_killed_tab_status()
        return runner_shared.handle_unexpected_runner_failure(
            exc,
            prefix="runagy",
            cmd="agy run",
            driver_label="antigravity",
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
        prog="aw agy prompt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Run an ad-hoc prompt turn through Antigravity with live streaming output, "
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
        help="Continue an existing Antigravity conversation/session ID.",
    )
    parser.add_argument(
        "-c",
        "--continue",
        dest="use_continue",
        action="store_true",
        default=False,
        help="Continue the most recent Antigravity conversation.",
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
        help="Named Antigravity launch profile from runner-profiles.json.",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="Antigravity model identifier (overrides any profile model).",
    )
    parser.add_argument(
        "--effort",
        default=None,
        metavar="EFFORT",
        help="Reasoning effort (low|medium|high).",
    )
    parser.add_argument(
        "--agy",
        "--agy-executable",
        dest="agy_executable",
        default=None,
        metavar="PATH",
        help="Path to agy executable.",
    )
    parser.add_argument(
        "--dangerously-skip-permissions",
        dest="dangerously_skip_permissions",
        action="store_true",
        default=True,
        help="Auto-approve tool permission requests in agy (default: True).",
    )
    parser.add_argument(
        "--no-dangerously-skip-permissions",
        dest="dangerously_skip_permissions",
        action="store_false",
        help="Require interactive tool permissions in agy.",
    )
    parser.add_argument(
        "--timeout",
        default=DEFAULT_TIMEOUT,
        metavar="DURATION",
        help=f"Per-turn timeout duration (default: {DEFAULT_TIMEOUT}; e.g. 480m, 120s, 300).",
    )
    parser.add_argument(
        "--stall-timeout",
        dest="stall_timeout",
        type=float,
        default=DEFAULT_STALL_TIMEOUT,
        metavar="SECONDS",
        help=f"Seconds without stream output before stalling (default: {DEFAULT_STALL_TIMEOUT}).",
    )
    runner_shared.add_add_dir_flag(parser)
    runner_shared.add_adhoc_prompt_audit_flags(parser)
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
        has_prompt_input = args.prompt is not None or args.file is not None
        runner_shared.validate_adhoc_prompt_options(
            session_id=args.session,
            use_continue=bool(args.use_continue),
            isolate_worktree=bool(args.isolate_worktree),
            audit=bool(args.audit),
            audit_only=bool(args.audit_only),
            has_prompt_input=has_prompt_input,
        )
        if (
            args.timeout is not None
            and lane_containment.parse_host_ceiling_seconds(args.timeout) is None
        ):
            raise DriverError(
                f"Invalid --timeout duration: {args.timeout!r} (expected e.g. 480m, 120s, 300)."
            )
        add_dirs = runner_shared.normalize_add_dirs(args.add_dirs)
        if args.audit_only:
            prompt_text = ""
        else:
            prompt_text = runner_shared.resolve_adhoc_prompt_text(
                args.prompt, args.file
            )
        try:
            cfg = runner_profiles.load()
            resolved = runner_profiles.resolve(
                cfg,
                runner="agy",
                profile=args.profile,
                model=args.model,
            )
        except runner_profiles.RunnerProfileError as exc:
            raise DriverError(f"runner profile: {exc}") from exc
    except DriverError as exc:
        print(f"agy prompt: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    if resolved.model is not None:
        effective_model: str | None = resolved.model
        explicit_model: str | None = resolved.model
    else:
        config_model, _model_source = agy_models.resolve_agy_default_model()
        effective_model = config_model
        explicit_model = None

    from agent_workflows import tab_status as _tab_status

    options: dict[str, Any] = {
        "agy_executable": args.agy_executable,
        "model": effective_model,
        "explicit_model": explicit_model,
        "effort": args.effort,
        "timeout": args.timeout,
        "stall_timeout": args.stall_timeout,
        "dangerously_skip_permissions": bool(args.dangerously_skip_permissions),
        "output_mode": args.output_mode,
        "verbosity": args.verbosity or 0,
        "title_style": args.title_style or _tab_status.get_title_style_override(),
        "add_dirs": add_dirs,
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
        return run_agy_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=attempt_no,
            session_id=session_id,
            use_continue=use_continue,
            log_suffix=suffix,
            label_suffix=suffix or "prompt",
            work_dir=work_dir,
            tracker=tracker,
        )

    install_exit_signal_handler()
    return runner_shared.run_adhoc_prompt_turn(
        repo=Path(args.repo),
        host_labels=runner_shared.AGY_HOST_LABELS,
        options=options,
        prompt_text=prompt_text,
        spawn_turn_fn=_spawn_turn,
        session_id=args.session,
        use_continue=bool(args.use_continue),
        isolate_worktree=bool(args.isolate_worktree),
        audit=bool(args.audit),
        audit_only=bool(args.audit_only),
        write_report_fn=write_report,
    )


if __name__ == "__main__":
    raise SystemExit(main())
