"""Verification tests for Set instrdiscovery Order 02 rule inventory (57wej-riz80).

Validates ``tests/fixtures/instrdiscovery/rule_inventory.json`` and
``tests/fixtures/instrdiscovery/rule_inventory.md`` against the frozen baseline
``tests/fixtures/instrdiscovery/baseline_control.json``, shipped workflow/template
destinations, backlog ``40web-nos22`` R1/R2 task families, and the 8,192-byte
managed-block budget.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import reporting_contract

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_CONTROL_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)
RULE_INVENTORY_JSON_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "rule_inventory.json"
)
RULE_INVENTORY_MD_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "rule_inventory.md"
)
TEMPLATES_DIR = REPO_ROOT / ".aw" / "system" / "workflows" / "templates"

VALID_SOURCE_SURFACES = frozenset(
    {"aw:pointer", "aw:reporting", "command_shims", "runner_prompts"}
)
VALID_TASK_FAMILIES = frozenset(
    {
        "any_assignment",
        "concurrent_work",
        "user_decision",
        "inspect_status",
        "write_or_review_plan",
        "execute_or_verify",
        "publish_or_release",
    }
)
VALID_ENTRY_ACTIONS = frozenset(
    {"keep_in_entry", "trigger_and_relocate", "deduplicate_remove"}
)
VALID_AGENTS_OWNERS = frozenset(
    {"28nah-roh83", "86jey-zop17", "11juh-hev88", "44zaw-pav94"}
)
NON_AGENTS_OWNER = "96goy-cit76"
VALID_OWNING_CHILDREN = VALID_AGENTS_OWNERS | {NON_AGENTS_OWNER}

REQUIRED_RULE_FIELDS = frozenset(
    {
        "id",
        "source_surface",
        "source_subsection",
        "conditional",
        "task_family",
        "summary",
        "applicable_tasks",
        "latest_safe_point",
        "entry_action",
        "trigger_phrase",
        "max_orientation_lookups",
        "destination_path_aw",
        "destination_path_legacy",
        "duplicate_of",
        "conflict_resolution",
        "software_enforcement",
        "owning_child_id6",
        "target_entry_bytes",
        "verification_test",
    }
)

# Installed target README paths backed by packaged templates under
# .aw/system/workflows/templates/ (mirrors agent_workflows/engine.py).
TEMPLATE_BACKED_AW_READMES = {
    ".aw/records/README.md": "agents-README.md",
    ".aw/records/plans/README.md": "plans-README.md",
    ".aw/records/research/README.md": "agents-docs-research-README.md",
    ".aw/records/walkthroughs/README.md": "agents-docs-walkthroughs-README.md",
    ".aw/records/specs/README.md": "agents-docs-specs-README.md",
    ".aw/records/prompts/README.md": "prompts-README.md",
    ".aw/inbox/README.md": "aw-inbox-README.md",
}
TEMPLATE_BACKED_LEGACY_READMES = {
    ".agents/README.md": "agents-legacy-README.md",
    ".agents/plans/README.md": "plans-README.md",
    ".agents/docs/research/README.md": "agents-docs-research-README.md",
    ".agents/docs/walkthroughs/README.md": "agents-docs-walkthroughs-README.md",
    ".agents/docs/specs/README.md": "agents-docs-specs-README.md",
    ".agents/prompts/README.md": "prompts-README.md",
}

EM_DASH = "\u2014"
EN_DASH = "\u2013"
RULE_ID_RE = re.compile(r"^RULE-\d{2,}$")


def _load_baseline() -> dict[str, Any]:
    return json.loads(BASELINE_CONTROL_PATH.read_text(encoding="utf-8"))


def _load_inventory() -> dict[str, Any]:
    return json.loads(RULE_INVENTORY_JSON_PATH.read_text(encoding="utf-8"))


@pytest.mark.core
def test_rule_inventory_covers_all_baseline_subsections_and_surfaces() -> None:
    """Every aw, legacy, companion subsection, preamble, and aw:reporting is covered."""
    baseline = _load_baseline()
    inventory = _load_inventory()
    rules = inventory["rules"]
    assert len(rules) > 0

    seen_ids: set[str] = set()
    for rule in rules:
        missing_fields = REQUIRED_RULE_FIELDS - set(rule.keys())
        assert not missing_fields, f"{rule.get('id')} missing fields: {missing_fields}"
        rid = rule["id"]
        assert isinstance(rid, str) and RULE_ID_RE.match(rid), f"Bad rule id: {rid!r}"
        assert rid not in seen_ids, f"Duplicate rule id: {rid}"
        seen_ids.add(rid)
        assert rule["source_surface"] in VALID_SOURCE_SURFACES
        assert isinstance(rule["source_subsection"], str) and rule["source_subsection"]
        assert isinstance(rule["conditional"], bool)
        assert rule["task_family"] in VALID_TASK_FAMILIES
        assert rule["entry_action"] in VALID_ENTRY_ACTIONS
        assert isinstance(rule["summary"], str) and rule["summary"].strip()
        assert isinstance(rule["applicable_tasks"], list) and rule["applicable_tasks"]
        assert (
            isinstance(rule["software_enforcement"], str)
            and rule["software_enforcement"]
        )
        assert isinstance(rule["verification_test"], str) and rule["verification_test"]

    surfaces_present = {r["source_surface"] for r in rules}
    assert surfaces_present == VALID_SOURCE_SURFACES

    pointer_rules = [r for r in rules if r["source_surface"] == "aw:pointer"]
    covered_pointer_subsections = {r["source_subsection"] for r in pointer_rules}

    aw_block = baseline["managed_blocks"]["aw"]
    expected_aw_headings = {aw_block["pointer_preamble"]["heading"]} | {
        s["heading"] for s in aw_block["pointer_subsections"]
    }
    assert expected_aw_headings <= covered_pointer_subsections

    companion_block = baseline["managed_blocks"]["aw_companion"]
    expected_companion_headings = {
        s["heading"] for s in companion_block["pointer_subsections"]
    }
    assert expected_companion_headings <= covered_pointer_subsections
    companion_only = expected_companion_headings - expected_aw_headings
    assert len(companion_only) == 1
    companion_heading = next(iter(companion_only))
    companion_rules = [
        r for r in pointer_rules if r["source_subsection"] == companion_heading
    ]
    assert companion_rules and all(r["conditional"] is True for r in companion_rules)

    legacy_block = baseline["managed_blocks"]["legacy"]
    expected_legacy_headings = {
        s["heading"] for s in legacy_block["pointer_subsections"]
    }
    assert expected_legacy_headings <= covered_pointer_subsections

    reporting_rules = [r for r in rules if r["source_surface"] == "aw:reporting"]
    assert reporting_rules
    assert any(
        r["source_subsection"] == reporting_contract.REPORTING_SECTION_TITLE
        for r in reporting_rules
    )

    # Reconcile baseline subsection byte totals against frozen baseline_control.json.
    expected_aw_bytes = {
        aw_block["pointer_preamble"]["heading"]: aw_block["pointer_preamble"]["bytes"]
    }
    for sub in aw_block["pointer_subsections"]:
        expected_aw_bytes[sub["heading"]] = sub["bytes"]
    for heading, expected_bytes in expected_aw_bytes.items():
        actual_bytes = sum(
            int(r["baseline_entry_bytes_aw"])
            for r in pointer_rules
            if r["source_subsection"] == heading
        )
        assert actual_bytes == expected_bytes, (
            f"Baseline byte mismatch for {heading!r}: "
            f"inventory={actual_bytes} vs baseline={expected_bytes}"
        )


@pytest.mark.core
def test_relocated_destinations_owners_and_task_families_resolve() -> None:
    """Every trigger_and_relocate destination is packaged and resolvable in aw and legacy."""
    inventory = _load_inventory()
    rules = inventory["rules"]

    covered_families: set[str] = set()
    walk_cases_seen: set[str] = set()

    for rule in rules:
        rid = rule["id"]
        covered_families.add(rule["task_family"])
        for task_desc in rule["applicable_tasks"]:
            for match in re.findall(r"\bW(?:10|[1-9])\b", task_desc):
                walk_cases_seen.add(match)

        owner = rule["owning_child_id6"]
        assert owner in VALID_OWNING_CHILDREN, f"{rid} invalid owner: {owner}"
        if rule["source_surface"] in {"command_shims", "runner_prompts"}:
            assert (
                owner == NON_AGENTS_OWNER
            ), f"{rid} ({rule['source_surface']}) must be owned by {NON_AGENTS_OWNER}"
        else:
            assert (
                owner in VALID_AGENTS_OWNERS
            ), f"{rid} ({rule['source_surface']}) must be owned by one of {sorted(VALID_AGENTS_OWNERS)}"

        if rule["entry_action"] == "trigger_and_relocate":
            dest_aw = rule["destination_path_aw"]
            dest_legacy = rule["destination_path_legacy"]
            assert (
                isinstance(dest_aw, str) and dest_aw
            ), f"{rid} missing destination_path_aw"
            assert (
                isinstance(dest_legacy, str) and dest_legacy
            ), f"{rid} missing destination_path_legacy"

            # AW destination must be packaged under .aw/system/, generated .aw/AGENT_QUICKSTART.md,
            # or a target README backed by a template under .aw/system/workflows/templates/.
            if dest_aw.startswith(".aw/system/"):
                assert (
                    REPO_ROOT / dest_aw
                ).is_file(), f"{rid} destination_path_aw does not exist: {dest_aw}"
            elif dest_aw == ".aw/AGENT_QUICKSTART.md":
                assert (
                    REPO_ROOT / dest_aw
                ).is_file(), f"{rid} destination_path_aw does not exist: {dest_aw}"
            elif dest_aw in TEMPLATE_BACKED_AW_READMES:
                tmpl_file = TEMPLATES_DIR / TEMPLATE_BACKED_AW_READMES[dest_aw]
                assert (
                    tmpl_file.is_file()
                ), f"{rid} backing template missing for {dest_aw}: {tmpl_file}"
            else:
                pytest.fail(
                    f"{rid} destination_path_aw is not a shipped destination: {dest_aw!r}"
                )

            # Legacy destination must live under .agents/workflows/ or .agents/ and map to
            # a real packaged workflow file or template.
            assert dest_legacy.startswith(
                ".agents/workflows/"
            ) or dest_legacy.startswith(
                ".agents/"
            ), f"{rid} invalid destination_path_legacy prefix: {dest_legacy!r}"
            if dest_legacy.startswith(".agents/workflows/"):
                rel_wf = dest_legacy[len(".agents/workflows/") :]
                source_wf = REPO_ROOT / ".aw" / "system" / "workflows" / rel_wf
                assert (
                    source_wf.is_file()
                ), f"{rid} legacy workflow target has no packaged source: {dest_legacy}"
            elif dest_legacy in TEMPLATE_BACKED_LEGACY_READMES:
                tmpl_file = TEMPLATES_DIR / TEMPLATE_BACKED_LEGACY_READMES[dest_legacy]
                assert (
                    tmpl_file.is_file()
                ), f"{rid} backing template missing for {dest_legacy}: {tmpl_file}"
            else:
                pytest.fail(
                    f"{rid} destination_path_legacy is not a shipped legacy destination: {dest_legacy!r}"
                )

    assert covered_families == VALID_TASK_FAMILIES
    assert walk_cases_seen == {f"W{i}" for i in range(1, 11)}


@pytest.mark.core
def test_triggers_duplicate_chains_and_8kib_budget_constraints() -> None:
    """Triggers are non-empty, duplicate chains are acyclic, and default aw:block <= 8,192 B."""
    baseline = _load_baseline()
    inventory = _load_inventory()
    rules = inventory["rules"]
    by_id = {r["id"]: r for r in rules}

    for rule in rules:
        rid = rule["id"]
        action = rule["entry_action"]
        lookups = rule["max_orientation_lookups"]
        assert (
            isinstance(lookups, int) and 0 <= lookups <= 2
        ), f"{rid} max_orientation_lookups out of range: {lookups}"

        target_bytes = rule["target_entry_bytes"]
        assert isinstance(target_bytes, int) and target_bytes >= 0

        if action in {"keep_in_entry", "trigger_and_relocate"}:
            assert (
                isinstance(rule["trigger_phrase"], str)
                and rule["trigger_phrase"].strip()
            ), f"{rid} ({action}) must have a non-empty trigger_phrase"
            assert (
                isinstance(rule["latest_safe_point"], str)
                and rule["latest_safe_point"].strip()
            ), f"{rid} ({action}) must have a non-empty latest_safe_point"
        elif action == "deduplicate_remove":
            assert (
                target_bytes == 0
            ), f"{rid} deduplicate_remove must have target_entry_bytes == 0"
            assert (
                rule["duplicate_of"] is not None
            ), f"{rid} deduplicate_remove must reference primary rule in duplicate_of"

        if rule["conditional"] is True:
            assert (
                target_bytes == 0
            ), f"{rid} conditional rule must have target_entry_bytes == 0"
        if rule["source_surface"] in {"command_shims", "runner_prompts"}:
            assert (
                target_bytes == 0
            ), f"{rid} non-AGENTS.md sibling surface must have target_entry_bytes == 0"

        # Verify duplicate_of chains are acyclic and terminate at a valid primary rule.
        visited: set[str] = {rid}
        cur = rule["duplicate_of"]
        while cur is not None:
            assert cur in by_id, f"{rid} duplicate_of references unknown rule {cur!r}"
            assert cur not in visited, f"Cycle in duplicate_of involving {rid} -> {cur}"
            visited.add(cur)
            parent = by_id[cur]
            assert (
                parent["entry_action"] != "deduplicate_remove"
            ), f"{rid} duplicate_of points to removed rule {cur}"
            cur = parent["duplicate_of"]

    # Budget math: aw:pointer (preamble + non-conditional subsections) + aw:reporting + markers <= 8,192 B.
    pointer_target_bytes = sum(
        r["target_entry_bytes"]
        for r in rules
        if r["source_surface"] == "aw:pointer" and not r["conditional"]
    )
    reporting_target_bytes = sum(
        r["target_entry_bytes"] for r in rules if r["source_surface"] == "aw:reporting"
    )
    expected_reporting_bytes = len(reporting_contract.contract_text().encode("utf-8"))
    assert reporting_target_bytes == expected_reporting_bytes == 2482

    marker_overhead = baseline["managed_blocks"]["aw"][
        "marker_overhead_vs_contract_text_bytes"
    ]
    assert marker_overhead == 79
    total_budgeted_aw_block = (
        pointer_target_bytes + reporting_target_bytes + marker_overhead
    )
    assert total_budgeted_aw_block <= 8192
    assert total_budgeted_aw_block == inventory["budget"]["budgeted_aw_block_bytes"]
    assert pointer_target_bytes == inventory["budget"]["budgeted_aw_pointer_bytes"]

    # Verify trajectory endpoints and representative project visibility under 32,768 B.
    trajectory = inventory["trajectory"]
    assert (
        trajectory[0]["resulting_aw_block_bytes"]
        == baseline["managed_blocks"]["aw"]["block_bytes"]
    )
    assert trajectory[-1]["resulting_aw_block_bytes"] == total_budgeted_aw_block
    for stage in trajectory[1:]:
        assert stage["bytes_removed_aw"] >= stage["minimum_plan_reduction_bytes_aw"]

    aw_user_bytes = baseline["agents_md_measurements"]["raw"][
        "user_bytes_outside_block"
    ]
    assert total_budgeted_aw_block + aw_user_bytes < 32768
    veraclavis_user_bytes = inventory["representative_projects"][
        "synthetic_veraclavis"
    ]["user_bytes_outside_block"]
    assert total_budgeted_aw_block + veraclavis_user_bytes < 32768


@pytest.mark.core
def test_rule_inventory_markdown_matches_json_and_has_no_dashes() -> None:
    """rule_inventory.md aligns with rule_inventory.json on IDs, owners, and byte budget."""
    inventory = _load_inventory()
    md_text = RULE_INVENTORY_MD_PATH.read_text(encoding="utf-8")

    assert EM_DASH not in md_text, "rule_inventory.md must not contain em dashes"
    assert EN_DASH not in md_text, "rule_inventory.md must not contain en dashes"
    assert "```mermaid" in md_text

    for rule in inventory["rules"]:
        assert rule["id"] in md_text, f"{rule['id']} missing from rule_inventory.md"

    for owner in VALID_OWNING_CHILDREN:
        assert owner in md_text, f"Owning child {owner} missing from rule_inventory.md"

    for num in (
        f"{inventory['budget']['baseline_aw_block_bytes']:,}",
        f"{inventory['budget']['budgeted_aw_pointer_bytes']:,}",
        f"{inventory['budget']['budgeted_aw_reporting_bytes']:,}",
        f"{inventory['budget']['budgeted_aw_block_bytes']:,}",
        "8,192",
        "32,768",
    ):
        assert (
            num in md_text
        ), f"Expected budget figure {num} missing from rule_inventory.md"
