import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = ROOT / "SKILL.md"
REFERENCES = ("collecting", "patterns", "clarity", "proposing", "publishing")
HEADINGS = (
    "## Overview",
    "## Core Principle",
    "## The Iron Law",
    "## The Process",
    "## Human Decision Gate",
    "## Common Rationalizations",
    "## Quick Reference",
    "## Red Flags - STOP",
    "## Common Mistakes",
    "## The Bottom Line",
)
IRON_LAW = "NO RULE CHANGE WITHOUT A CONFIRMED SELECTION"
MAX_SKILL_LINES = 200


def normalize(text):
    return " ".join(text.split())


def reference_path(name):
    return ROOT / "references" / (name + ".md")


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw_skill = SKILL_PATH.read_text(encoding="utf-8")
        cls.skill = normalize(cls.raw_skill)
        texts = [
            reference_path(name).read_text(encoding="utf-8")
            for name in REFERENCES
            if reference_path(name).exists()
        ]
        cls.all_text = normalize("\n".join([cls.raw_skill] + texts))

    def assert_phrases(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.all_text)

    def test_frontmatter_is_portable_and_discoverable(self):
        self.assertTrue(self.raw_skill.startswith("---\n"))
        frontmatter = self.raw_skill.split("---", 2)[1]
        self.assertRegex(frontmatter, r"(?m)^name: refine-rules$")
        description = re.search(r"(?m)^description: (.+)$", frontmatter)
        self.assertIsNotNone(description)
        self.assertTrue(description.group(1).startswith("Use when "))
        self.assertLessEqual(len(description.group(1)), 1024)
        self.assertNotIn("$ARGUMENTS", self.raw_skill)

    def test_uses_greenlight_heading_order(self):
        positions = [self.raw_skill.find(heading) for heading in HEADINGS]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_contains_exact_iron_law(self):
        self.assertIn(IRON_LAW, self.skill)

    def test_confirmation_precedes_git(self):
        self.assertRegex(self.skill, r"(?is)the iron law.*?confirmed.*?git")

    def test_every_reference_exists_and_is_linked(self):
        for name in REFERENCES:
            with self.subTest(reference=name):
                self.assertTrue(reference_path(name).is_file())
                self.assertIn("references/" + name + ".md", self.skill)

    def test_messages_are_chat_text_not_code_blocks(self):
        self.assertIn(
            "Never put a report, a summary or a question in a code block.",
            self.skill,
        )

    def test_forbidden_actions(self):
        self.assert_phrases(
            (
                "Never merge pull requests, comment on the pull requests the "
                "comments come from, edit the user's private files, or change "
                "code that breaks a rule.",
                "Never touch the user's checkout.",
            )
        )

    def test_pattern_rules(self):
        self.assert_phrases(("at least 2", "two different pull requests", "bots"))

    def test_broken_rule_gets_the_application_test(self):
        self.assert_phrases(
            (
                "before you choose between a clarification and a linter rule",
                "A Bad/Good example alone does not prove that a rule is clear",
            )
        )

    def test_rejected_proposals_come_back_only_with_new_evidence(self):
        self.assert_phrases(
            (
                "not a reply and not `rejected`",
                "`rule-key`",
                "whose key is in `rejected.rules`",
                "collect --skip-comments",
            )
        )

    def test_iron_law_names_its_local_exceptions(self):
        self.assert_phrases(
            (
                "Call `reject` right after the first answer",
                "`No` changes nothing and remembers nothing",
                "a detached temporary worktree outside the repository",
            )
        )

    def test_open_pull_requests_are_checked_before_the_list(self):
        self.assert_phrases(
            (
                "`open_rule_prs`",
                "gh pr diff",
                "Never check out an existing branch",
            )
        )

    def test_linter_count_and_install(self):
        self.assert_phrases(
            (
                "Linter rule left out",
                "Install the locked dependencies in the worktree",
                "this is not a new dependency",
            )
        )

    def test_old_comments_do_not_prove_a_rule_is_broken(self):
        self.assert_phrases(("created after the commit that added the rule",))

    def test_clarity_rules(self):
        self.assert_phrases(("two fresh subagents", "at most 15", "dead reference"))

    def test_list_contract(self):
        self.assert_phrases(
            (
                "🔴",
                "🟡",
                "changes the meaning",
                "removes",
                "Which proposals should I add?",
                "Create the PR?",
            )
        )

    def test_linter_rules(self):
        self.assert_phrases(("Do not add dependencies", "current code"))

    def test_publishing_rules(self):
        self.assert_phrases(
            (
                ".rulesync",
                "never push to the branch of an open pull request",
                "rejected.json",
            )
        )

    def test_is_concise(self):
        self.assertLessEqual(len(self.raw_skill.splitlines()), MAX_SKILL_LINES)
        self.assertNotIn("TODO", self.raw_skill)


if __name__ == "__main__":
    unittest.main()
