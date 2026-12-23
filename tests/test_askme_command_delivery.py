"""Tests for askme command delivery, shims, pointer prose, and installer integration.

Requirements from IPD 97yew-pic96 (E-07):
(a) render both hosts' askme shims from real manifest for both layouts and assert they
    reference the same workflow body, carry the manifest's arg-hint, carry no deprecation
    notice, while another command's shim still does;
(b) assert agents_pointer_prose for both layouts names the layout's askme/askme.md;
(c) run the installer into a temporary repo and assert both askme.md shims are installed
    and that AGENTS.md contains contract_text() verbatim and the askme path;
(d) re-run the installer and assert the askme shims are unchanged and not reported as
    customized (no [preserved] tag and no 'has manual modifications' warning for them).
"""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import engine, manifest, reporting_contract
from tests.support import SOURCE_WORKFLOWS, init_repo


class AskmeCommandDeliveryTests(unittest.TestCase):
    """Test suite for askme command delivery, shims, pointer prose, and installer."""

    def test_askme_shims_rendered_from_manifest(self):
        """(a) Render both hosts' askme shims from real manifest for both layouts."""
        manifest = engine.parse_manifest(SOURCE_WORKFLOWS)
        wfs = {w.command: w for w in manifest}
        self.assertIn("askme", wfs)
        self.assertIn("handoff", wfs)
        askme_wf = wfs["askme"]
        handoff_wf = wfs["handoff"]

        for layout in ("aw", "legacy"):
            with self.subTest(layout=layout):
                opencode_shim = engine.shim_body(
                    "askme", askme_wf, "opencode", target_layout=layout
                )
                claude_shim = engine.shim_body(
                    "askme", askme_wf, "claude", target_layout=layout
                )

                # Reference same workflow body
                self.assertIn(f"@{askme_wf.body}", opencode_shim)
                self.assertIn(f"@{askme_wf.body}", claude_shim)

                # Carry manifest's arg-hint
                self.assertIn(askme_wf.arg_hint, opencode_shim)
                self.assertIn(askme_wf.arg_hint, claude_shim)

                # Carry neither a deprecation notice nor a supported-alias notice
                for shim in (opencode_shim, claude_shim):
                    self.assertNotIn("Deprecation notice", shim)
                    self.assertNotIn("Supported alias", shim)

                # Another command's shim carries no deprecation notice either
                handoff_opencode = engine.shim_body(
                    "handoff", handoff_wf, "opencode", target_layout=layout
                )
                handoff_claude = engine.shim_body(
                    "handoff", handoff_wf, "claude", target_layout=layout
                )
                self.assertNotIn("Deprecation notice", handoff_opencode)
                self.assertNotIn("Deprecation notice", handoff_claude)

                # Neither askme shim is reported as customized
                self.assertFalse(engine.is_stale_shim_customized(opencode_shim))
                self.assertFalse(engine.is_stale_shim_customized(claude_shim))

    def test_agents_pointer_prose_names_askme(self):
        """(b) Assert agents_pointer_prose for both layouts requires askme/askme.md proactively."""
        for layout, expected_path in (
            ("aw", ".aw/system/workflows/askme/askme.md"),
            ("legacy", ".agents/workflows/askme/askme.md"),
        ):
            with self.subTest(layout=layout):
                prose = engine.agents_pointer_prose(layout)
                self.assertIn(expected_path, prose)
                self.assertNotIn("keep it screen-sized", prose)
                self.assertNotIn("single authority", prose)
                self.assertIn("commands, never answers", prose)
                self.assertIn("even if you already applied it", prose)
                self.assertIn(
                    f"`{expected_path}` is the mandatory shared procedure whenever you ask the human a substantive project question",
                    prose,
                )
                self.assertIn("The user must not have to invoke `/aw-askme`", prose)
                self.assertIn(f"read and follow `{expected_path}`", prose)
                self.assertIn(
                    "Preserve explicit user instructions and existing authorization",
                    prose,
                )
                self.assertIn(
                    "do not add unnecessary permission or confirmation questions for work the user already authorized",
                    prose,
                )

    @pytest.mark.slow
    def test_installer_delivers_and_preserves_askme_shims(self):
        """(c) Run installer and assert askme shims and reporting contract in AGENTS.md;
        (d) re-run installer and assert askme shims unchanged and not customized.
        """
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            # First install
            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            # (c) Assert both askme.md shims are installed
            opencode_shim = repo / ".opencode" / "commands" / "aw-askme.md"
            claude_shim = repo / ".claude" / "commands" / "aw-askme.md"
            self.assertTrue(opencode_shim.is_file(), "OpenCode askme shim must exist")
            self.assertTrue(claude_shim.is_file(), "Claude askme shim must exist")

            opencode_text1 = opencode_shim.read_text(encoding="utf-8")
            claude_text1 = claude_shim.read_text(encoding="utf-8")
            self.assertNotIn("Supported alias", opencode_text1)
            self.assertNotIn("Supported alias", claude_text1)
            self.assertFalse((repo / ".opencode" / "commands" / "askme.md").exists())
            self.assertFalse((repo / ".claude" / "commands" / "askme.md").exists())
            self.assertNotIn("Deprecation notice", opencode_text1)
            self.assertNotIn("Deprecation notice", claude_text1)

            # Assert AGENTS.md contains contract_text() verbatim and the askme path
            agents_md = repo / "AGENTS.md"
            self.assertTrue(agents_md.is_file(), "AGENTS.md must exist")
            agents_text = agents_md.read_text(encoding="utf-8")
            self.assertIn(
                reporting_contract.contract_text(),
                agents_text,
                "AGENTS.md must contain contract_text() verbatim",
            )
            self.assertIn(
                ".aw/system/workflows/askme/askme.md",
                agents_text,
                "AGENTS.md must contain the modern askme workflow path",
            )
            self.assertIn(
                "`.aw/system/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question",
                agents_text,
                "AGENTS.md must mandate proactive askme use",
            )
            self.assertIn(
                "The user must not have to invoke `/aw-askme`",
                agents_text,
                "AGENTS.md must state the user need not invoke /aw-askme",
            )
            self.assertIn(
                "Preserve explicit user instructions and existing authorization",
                agents_text,
                "AGENTS.md must preserve existing authorization",
            )
            self.assertIn(
                "commands, never answers",
                agents_text,
                "AGENTS.md must treat /aw-askme phrases as commands, never answers",
            )
            self.assertIn(
                "even if you already applied it",
                agents_text,
                "AGENTS.md must re-apply askme even if already applied",
            )
            self.assertNotIn(
                "single authority",
                agents_text,
                "AGENTS.md must not retain the retired duplicate askme block",
            )

            # Assert installed workflow body contains mandatory proactive, concrete-example,
            # explanation-request, and "commands, never answers" rules
            installed_askme_body = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(
                installed_askme_body.is_file(),
                "Installed askme workflow body must exist",
            )
            askme_text1 = installed_askme_body.read_text(encoding="utf-8")
            askme_words1 = " ".join(askme_text1.split())
            self.assertIn(
                "commands, never answers",
                askme_text1,
                "Installed askme workflow body must contain commands, never answers rule",
            )
            self.assertIn(
                "`/aw-askme` is the mandatory shared procedure whenever you ask the human a substantive project question",
                askme_words1,
                "Installed askme workflow body must state mandatory proactive use",
            )
            self.assertIn(
                "even when the user did not invoke `/aw-askme`",
                askme_words1,
                "Installed askme workflow body must apply without explicit user invocation",
            )
            self.assertIn(
                "Include a concrete example whenever the distinction between options or behaviors is otherwise hard to understand.",
                askme_words1,
                "Installed askme workflow body must include the concrete-example rule",
            )
            self.assertIn(
                "A request for explanation (such as asking what a term means or how two options differ) is not a decision or consent",
                askme_words1,
                "Installed askme workflow body must treat explanation requests as non-decisions",
            )
            self.assertIn(
                "do not repeat the option list in surrounding prose or preview choices the tool already renders",
                askme_words1,
                "Installed askme workflow body must forbid repeating rendered choices",
            )
            self.assertIn(
                "Optional prose may precede a prompt, but only for one question at a time and only as a supplement.",
                askme_words1,
                "Installed askme workflow body must limit optional preceding prose",
            )
            self.assertIn(
                "Omit chronology, filenames, or quotes unless they are essential for the decision.",
                askme_words1,
                "Installed askme workflow body must omit non-essential chronology, filenames, or quotes",
            )

            # (d) Re-run the installer
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                res2 = engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )
            out2 = buf2.getvalue()

            # Assert askme shims, AGENTS.md, and askme.md body are unchanged on idempotent re-install
            self.assertEqual(
                opencode_shim.read_text(encoding="utf-8"),
                opencode_text1,
                "OpenCode askme shim should be unchanged on re-install",
            )
            self.assertEqual(
                claude_shim.read_text(encoding="utf-8"),
                claude_text1,
                "Claude askme shim should be unchanged on re-install",
            )
            self.assertEqual(
                agents_md.read_text(encoding="utf-8"),
                agents_text,
                "AGENTS.md should be unchanged on re-install",
            )
            self.assertEqual(
                installed_askme_body.read_text(encoding="utf-8"),
                askme_text1,
                "Installed askme workflow body should be unchanged on re-install",
            )

            # Assert not reported as customized (no [preserved] tag and no manual modifications warning)
            skipped = res2.get("skipped", [])
            for item in skipped:
                if "askme.md" in item or "AGENTS.md" in item:
                    self.assertNotIn(
                        "[preserved]",
                        item,
                        f"Managed askme/AGENTS file should not be skipped as [preserved]: {item}",
                    )

            self.assertNotIn(
                "Warning: .opencode/commands/aw-askme.md has manual modifications", out2
            )
            self.assertNotIn(
                "Warning: .claude/commands/aw-askme.md has manual modifications", out2
            )
            self.assertNotIn("has manual modifications", out2)

    @pytest.mark.slow
    def test_installer_upgrades_pre_change_agents_pointer_and_askme_body(self):
        """Assert consent-case-1 upgrade refreshes pre-change AGENTS.md#aw:pointer and askme.md cleanly."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            agents_md = repo / "AGENTS.md"
            manifest_path = manifest.resolve_manifest_path(repo)
            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )

            # Seed pre-change AGENTS.md#aw:pointer with matching manifest hash (consent case 1)
            pre_change_pointer = (
                "## Agent workflows\n\n"
                "### Guidelines for Antigravity & Other Agents\n"
                'When the user says "use /askme", read and apply `.aw/system/workflows/askme/askme.md`.\n\n'
                "### Ask self-contained questions\n"
                "When you ask a human a decision through an interactive prompt, put the ENTIRE question set inside the prompt itself.\n"
            )
            parsed = engine.parse_aw_block(agents_md.read_text(encoding="utf-8"))
            self.assertTrue(parsed.found, "Initial AGENTS.md must have an aw:block")
            seeded_sections = [
                engine.AwSection(
                    slug=sec.slug,
                    lines=(
                        pre_change_pointer.splitlines()
                        if sec.slug == "pointer"
                        else sec.body.splitlines()
                    ),
                )
                for sec in parsed.sections
            ]
            rendered_block = engine.render_aw_block(seeded_sections).rstrip("\n")
            pieces = []
            if parsed.before.strip("\n"):
                pieces.append(parsed.before.rstrip("\n"))
            pieces.append(rendered_block)
            if parsed.after.strip("\n"):
                pieces.append(parsed.after.lstrip("\n").rstrip("\n"))
            seeded_agents = "\n\n".join(pieces) + "\n"
            agents_md.write_text(seeded_agents, encoding="utf-8")

            parsed_seeded = engine.parse_aw_block(seeded_agents)
            seeded_pointer_sec = next(
                s for s in parsed_seeded.sections if s.slug == "pointer"
            )
            m = manifest.load(manifest_path)
            m.record(
                "AGENTS.md#aw:pointer",
                seeded_pointer_sec.body,
                kind="section",
                host="",
                logical_id="pointer",
            )
            manifest.save(m, manifest_path)

            # Seed pre-change askme.md body
            pre_change_askme = (
                "# Workflow: askme\n\n"
                "## Recognize the request\n\n"
                "Use this workflow when the user invokes `/askme`.\n\n"
                "## Ask and wait\n\n"
                "A complaint or clarification request is not a decision.\n"
            )
            installed_askme.write_text(pre_change_askme, encoding="utf-8")

            # Sanity-check pre-change state lacks the new mandatory proactive rules
            self.assertNotIn(
                "mandatory shared procedure",
                agents_md.read_text(encoding="utf-8"),
            )
            self.assertNotIn(
                "mandatory shared procedure",
                installed_askme.read_text(encoding="utf-8"),
            )

            # Run upgrade install
            upgrade_buf = io.StringIO()
            with redirect_stdout(upgrade_buf):
                upgrade_res = engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )
            upgrade_out = upgrade_buf.getvalue()

            upgraded_agents = agents_md.read_text(encoding="utf-8")
            upgraded_askme_words = " ".join(
                installed_askme.read_text(encoding="utf-8").split()
            )

            self.assertIn(
                "`.aw/system/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question",
                upgraded_agents,
            )
            self.assertIn(
                "The user must not have to invoke `/aw-askme`", upgraded_agents
            )
            self.assertIn(
                "Preserve explicit user instructions and existing authorization",
                upgraded_agents,
            )
            self.assertIn("commands, never answers", upgraded_agents)
            self.assertIn("even if you already applied it", upgraded_agents)
            self.assertNotIn("single authority", upgraded_agents)
            self.assertIn(
                "`/aw-askme` is the mandatory shared procedure whenever you ask the human a substantive project question",
                upgraded_askme_words,
            )
            self.assertIn(
                "even when the user did not invoke `/aw-askme`",
                upgraded_askme_words,
            )
            self.assertIn(
                "Include a concrete example whenever the distinction between options or behaviors is otherwise hard to understand.",
                upgraded_askme_words,
            )
            self.assertIn(
                "A request for explanation (such as asking what a term means or how two options differ) is not a decision or consent",
                upgraded_askme_words,
            )

            self.assertNotIn("has manual modifications", upgrade_out)
            for item in upgrade_res.get("skipped", []):
                if "askme.md" in item or "AGENTS.md" in item:
                    self.assertNotIn("[preserved]", item)

            # Manifest pointer hash is updated to match the upgraded AGENTS.md#aw:pointer
            m_after = manifest.load(manifest_path)
            parsed_after = engine.parse_aw_block(upgraded_agents)
            pointer_after = next(
                s for s in parsed_after.sections if s.slug == "pointer"
            )
            self.assertEqual(
                m_after.recorded_hash("AGENTS.md#aw:pointer"),
                manifest.hash_content(pointer_after.body),
            )

    @pytest.mark.slow
    def test_installer_delivers_askme_no_scan_rule(self):
        """Assert installer delivers askme.md with no-scan rule and without replaced authorship sentence."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(
                installed_askme.is_file(),
                "Installed askme workflow body must exist",
            )
            installed_text = installed_askme.read_text(encoding="utf-8")
            installed_words = " ".join(installed_text.split())

            # Conversation-only source of (a)
            self.assertIn(
                "whose edits appear in this conversation's own tool calls",
                installed_words,
            )
            self.assertIn(
                "establish them from the conversation, not by searching",
                installed_words,
            )

            # Prohibition on aw attention and recursive search of (b)
            self.assertIn("aw attention", installed_words)
            self.assertIn("aw find", installed_words)
            self.assertIn("grep -r", installed_words)

            # Empty-scope stop of (c)
            self.assertIn(
                "stop without asking a question",
                installed_words,
            )
            self.assertIn(
                "list the three ways to point `/aw-askme` at a subject",
                installed_words,
            )

            # Replaced git log authorship sentence of (e) is absent
            self.assertNotIn(
                "In a shared checkout, confirm authorship before treating a record or question as yours",
                installed_words,
            )

            # Item 4 specifically does not contain the replaced authorship sentence
            self.assertIn("4. **Use the current conversation.**", installed_text)
            item_4_text = installed_text.split("4. **Use the current conversation.**")[
                1
            ].split("\n\n")[0]
            self.assertNotIn(
                "`git log` and the record's `- Author:` line settle it",
                item_4_text,
            )

    @pytest.mark.slow
    def test_installer_delivers_askme_recorded_answers_and_premise_rules(self):
        """Assert installer delivers askme.md with answer recording rules and premise check."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(
                installed_askme.is_file(),
                "Installed askme workflow body must exist",
            )
            installed_text = installed_askme.read_text(encoding="utf-8")
            installed_words = " ".join(installed_text.split())

            # E-01: No reason was given phrase
            self.assertIn("No reason was given.", installed_text)
            self.assertIn(
                "Choosing an option is not giving a reason",
                installed_words,
            )

            # E-02: Append shape including via /askme
            self.assertIn("via /askme", installed_text)
            self.assertIn(
                '<existing text> RESOLVED <YYYY-MM-DD> by <the user | evidence> via /askme: <decision>. <reason as given, or "No reason was given.">',
                installed_text,
            )
            self.assertIn(
                "When the field is empty, write the `RESOLVED ...` text alone.",
                installed_words,
            )

            # E-03: Premise-check rule
            self.assertIn(
                "never repeat an unchecked premise",
                installed_words,
            )
            self.assertIn(
                "check it against the repository",
                installed_words,
            )

    @pytest.mark.slow
    def test_installer_delivers_askme_write_before_ask_rule(self):
        """Assert installer delivers askme.md with write-each-answer-before-next-question rule in ## Ask and wait."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(
                installed_askme.is_file(),
                "Installed askme workflow body must exist",
            )
            installed_text = installed_askme.read_text(encoding="utf-8")
            start_idx = installed_text.find("## Ask and wait")
            self.assertNotEqual(start_idx, -1, "## Ask and wait heading must exist")
            end_idx = installed_text.find("\n## ", start_idx + len("## Ask and wait"))
            section = (
                installed_text[start_idx:end_idx]
                if end_idx != -1
                else installed_text[start_idx:]
            )
            self.assertIn(
                "Write each definite answer to its record before you compose or ask the next question.",
                section,
            )

    @pytest.mark.slow
    def test_installer_delivers_askme_refuses_code_comments_as_decision_rules(self):
        """Assert installer delivers askme.md with approved decision rule definition and comment refusal."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(
                installed_askme.is_file(),
                "Installed askme workflow body must exist",
            )
            installed_text = installed_askme.read_text(encoding="utf-8")
            installed_words = " ".join(installed_text.split())

            # Four sources of an approved decision rule
            self.assertIn("DECISIONS.md", installed_words)
            self.assertIn("has not been superseded", installed_words)
            self.assertIn("approved or implemented spec", installed_words)
            self.assertIn(
                "earlier open question that a human resolved", installed_words
            )
            self.assertIn(
                'one an agent resolved "by evidence" is not a rule',
                installed_words,
            )
            self.assertIn("decision the user gave in this session", installed_words)

            # Statement that code comment or default is not a rule
            self.assertIn(
                "A code comment or docstring, a function's default argument, the way the code currently behaves, and consistency with another command are evidence",
                installed_words,
            )
            self.assertIn(
                "they never answer a `Blocking: yes` question on their own",
                installed_words,
            )

            # Reconciled explicit-request paragraph
            self.assertIn(
                "Do not use this classification to ignore an explicit request to ask or rewrite a question.",
                installed_words,
            )
            self.assertIn(
                "If the user asked you to ask or rewrite a specific question, do so.",
                installed_words,
            )
            self.assertIn(
                "If an approved decision rule (as defined above) already settles it, say which rule and what it decides, and ask whether the user wants to reopen it.",
                installed_words,
            )
            self.assertIn(
                "If only evidence that is not a rule bears on it, ask the question and give that evidence in it.",
                installed_words,
            )

            # Noninteractive sentence
            self.assertIn(
                '"Evidence" here means an approved decision rule as defined above; a code comment or default is not one, so a `Blocking: yes` question it would answer stays open.',
                installed_words,
            )

            # Old contradictory sentence is removed
            self.assertNotIn(
                "explain the answer and its basis instead of asking the user to decide it again",
                installed_text,
            )

    @pytest.mark.slow
    def test_installer_delivers_askme_ste100_and_runner_format_separation(self):
        """Assert installer delivers askme.md with ASD-STE100, naive-user restatement, R-08 rules, and aw oq instructions."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")

            with redirect_stdout(io.StringIO()):
                engine.install_into_repo(
                    repo, SOURCE_WORKFLOWS, yes=True, no_color=True
                )

            installed_askme = (
                repo / ".aw" / "system" / "workflows" / "askme" / "askme.md"
            )
            self.assertTrue(installed_askme.is_file())
            installed_words = " ".join(
                installed_askme.read_text(encoding="utf-8").split()
            )
            self.assertIn("ASD-STE100", installed_words)
            self.assertIn(
                "increases clarity without introducing jargon", installed_words
            )
            self.assertIn("Restate briefly what the artifact is", installed_words)
            self.assertIn("aw.question/v2", installed_words)
            self.assertIn(
                "Live interactive agents must not emit the runner's box-drawing prompt format",
                installed_words,
            )
            self.assertIn("never repeat an unchecked premise", installed_words)
            self.assertIn("can reasonably be measured", installed_words)
            self.assertIn(
                "A complaint or clarification request is not a decision.",
                installed_words,
            )
            self.assertIn("aw oq add", installed_words)
            self.assertIn("aw oq resolve", installed_words)
            self.assertIn("aw oq revise", installed_words)
            self.assertIn("aw oq defer", installed_words)
            self.assertIn("aw migrate questions", installed_words)
            self.assertIn('"No reason was given."', installed_words)


if __name__ == "__main__":
    unittest.main()
