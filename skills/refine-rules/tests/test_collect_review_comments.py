import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "collect_review_comments.py"
)
SPEC = importlib.util.spec_from_file_location("collect_review_comments", SCRIPT_PATH)
collect = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(collect)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
INSIDE = "2026-11-20T10:00:00Z"
BEFORE = "2026-10-20T10:00:00Z"


class RecordingRunner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.commands = []

    def __call__(self, command, *, cwd=None):
        self.commands.append((command, cwd))
        if not self.responses:
            raise AssertionError(f"Unexpected command: {command}")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def user(login, kind="User"):
    return {"login": login, "type": kind}


def inline(number, login, body, created=INSIDE, reply_to=None, kind="User"):
    return {
        "user": user(login, kind),
        "body": body,
        "path": "src/a.ts",
        "line": None,
        "original_line": 12,
        "html_url": f"https://github.com/acme/shop/pull/{number}#discussion_r1",
        "pull_request_url": f"https://api.github.com/repos/acme/shop/pulls/{number}",
        "created_at": created,
        "in_reply_to_id": reply_to,
    }


def conversation(number, login, body, created=INSIDE, path="pull"):
    return {
        "user": user(login),
        "body": body,
        "html_url": f"https://github.com/acme/shop/{path}/{number}#issuecomment-1",
        "created_at": created,
    }


def review(login, body, submitted=INSIDE):
    return {
        "user": user(login),
        "body": body,
        "state": "COMMENTED",
        "html_url": "https://github.com/acme/shop/pull/7#pullrequestreview-1",
        "submitted_at": submitted,
    }


class SharedHelperTests(unittest.TestCase):
    def test_parses_github_remotes(self):
        self.assertEqual(
            collect.parse_github_remote("git@github.com:acme/shop.git"), "acme/shop"
        )
        with self.assertRaises(collect.ConfigurationError):
            collect.parse_github_remote("git@gitlab.com:acme/shop.git")

    def test_default_config_path_uses_its_own_directory(self):
        path = collect.default_config_path(
            environ={"XDG_CONFIG_HOME": "/tmp/config"}, platform="linux"
        )

        self.assertEqual(path, Path("/tmp/config/refine-rules/repositories.json"))

    def test_save_and_load_config_round_trip(self):
        config = {
            "version": 1,
            "repositories": [{"path": "/tmp/shop", "repository": "acme/shop"}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "repositories.json")
            collect.save_config(path, config)

            self.assertEqual(collect.load_config(path), config)

    def test_suggest_paths_prefers_review_prs_then_apply_pr_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            environ = {"XDG_CONFIG_HOME": directory}
            for skill, paths in (
                ("review-prs", ["/repos/a", "/repos/b"]),
                ("apply-pr-reviews", ["/repos/b", "/repos/c"]),
            ):
                collect.save_config(
                    collect.sibling_config_path(skill, environ=environ, platform="linux"),
                    {
                        "version": 1,
                        "repositories": [
                            {"path": path, "repository": "acme/" + path[-1]}
                            for path in paths
                        ],
                    },
                )

            self.assertEqual(
                collect.suggest_paths(environ=environ, platform="linux"),
                ["/repos/a", "/repos/b", "/repos/c"],
            )


class FilterTests(unittest.TestCase):
    def test_is_bot_covers_type_and_login_patterns(self):
        self.assertTrue(collect.is_bot(user("github-actions[bot]", "Bot")))
        self.assertTrue(collect.is_bot(user("app/renovate")))
        self.assertTrue(collect.is_bot(user("dependabot[bot]")))
        self.assertFalse(collect.is_bot(user("ola")))

    def test_window_start_is_days_before_now(self):
        self.assertEqual(
            collect.window_start(NOW, 30),
            datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
        )


class CollectRepositoryTests(unittest.TestCase):
    def run_collect(self, responses):
        runner = RecordingRunner(responses)
        result = collect.collect_repository(
            {"path": "/tmp/shop", "repository": "acme/shop"},
            days=30,
            now=NOW,
            runner=runner,
        )
        return result, runner

    def test_collect_repository_builds_one_shape_for_all_kinds(self):
        result, runner = self.run_collect(
            [
                json.dumps(
                    [
                        [
                            inline(7, "varanthir", "Add a cleanup."),
                            inline(7, "ola", "Done.", reply_to=11),
                            inline(7, "github-actions[bot]", "Lint", kind="Bot"),
                        ]
                    ]
                ),
                json.dumps([[conversation(7, "pdybcio90", "Please split this.")]]),
                json.dumps([{"number": 7, "author": {"login": "ola"}}]),
                json.dumps([[review("marek", "Missing tests for the empty list.")]]),
            ]
        )

        comments = result["comments"]
        self.assertEqual(
            [(item["kind"], item["author"], item["reply"]) for item in comments],
            [
                ("inline", "varanthir", False),
                ("inline", "ola", True),
                ("conversation", "pdybcio90", False),
                ("review", "marek", False),
            ],
        )
        first = comments[0]
        self.assertEqual(first["pr"], 7)
        self.assertEqual(first["pr_author"], "ola")
        self.assertEqual((first["path"], first["line"]), ("src/a.ts", 12))
        inline_command = runner.commands[0][0]
        self.assertIn("since=2026-11-01T12:00:00Z", " ".join(inline_command))
        pr_list = runner.commands[2][0]
        self.assertIn("updated:>=2026-11-01", pr_list)

    def test_comments_written_before_the_window_are_dropped(self):
        result, _ = self.run_collect(
            [
                json.dumps([[inline(7, "varanthir", "Old one.", created=BEFORE)]]),
                json.dumps([[conversation(7, "ola", "Old.", created=BEFORE)]]),
                json.dumps([]),
            ]
        )

        self.assertEqual(result["comments"], [])

    def test_conversation_comments_keep_only_pull_requests(self):
        result, _ = self.run_collect(
            [
                json.dumps([[]]),
                json.dumps(
                    [
                        [
                            conversation(7, "ola", "On a PR."),
                            conversation(8, "ola", "On an issue.", path="issues"),
                        ]
                    ]
                ),
                json.dumps([{"number": 7, "author": {"login": "ola"}}]),
                json.dumps([[]]),
            ]
        )

        self.assertEqual([item["pr"] for item in result["comments"]], [7])

    def test_empty_review_bodies_and_old_reviews_are_dropped(self):
        result, _ = self.run_collect(
            [
                json.dumps([[]]),
                json.dumps([[]]),
                json.dumps([{"number": 7, "author": {"login": "ola"}}]),
                json.dumps(
                    [
                        [
                            review("marek", "  "),
                            review("marek", "Too old.", submitted=BEFORE),
                            review("varanthir", "Real one."),
                        ]
                    ]
                ),
            ]
        )

        self.assertEqual([item["body"] for item in result["comments"]], ["Real one."])


EMPTY_REJECTED = {"comments": [], "rules": []}


def git_repository(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


def write_config(path, repositories):
    collect.save_config(
        path,
        {
            "version": 1,
            "repositories": [
                {"path": str(repository_path), "repository": name}
                for repository_path, name in repositories
            ],
        },
    )


def open_pr(number, branch):
    return {
        "number": number,
        "url": f"https://github.com/acme/shop/pull/{number}",
        "headRefName": branch,
    }


class RejectedTests(unittest.TestCase):
    def test_rejected_comments_and_rule_keys_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            git_repository(directory)

            self.assertEqual(collect.load_rejected(directory), EMPTY_REJECTED)
            collect.remember_rejected(directory, comments=["u1", "u2"])
            collect.remember_rejected(directory, comments=["u2"], rules=["rule:k"])
            collect.remember_rejected(directory, rules=["rule:k"])

            self.assertEqual(
                collect.load_rejected(directory),
                {"comments": ["u1", "u2"], "rules": ["rule:k"]},
            )
            self.assertTrue(
                collect.rejected_path(directory).as_posix().endswith(
                    ".git/refine-rules/rejected.json"
                )
            )

    def test_rejected_file_with_a_wrong_shape_is_an_error(self):
        for content in ('["rule:k"]', "not json", '{"comments": [1], "rules": []}'):
            with self.subTest(content=content):
                with tempfile.TemporaryDirectory() as directory:
                    git_repository(directory)
                    path = collect.rejected_path(directory)
                    path.parent.mkdir(parents=True)
                    path.write_text(content, encoding="utf-8")

                    with self.assertRaises(collect.CollectError):
                        collect.load_rejected(directory)

    def test_rule_key_ignores_line_wraps_and_names_the_kind(self):
        wrapped = collect.rule_key(
            ".rulesync/rules/rules-react.md",
            "unclear",
            "- Prefer  small\n  components.\n",
        )
        flat = collect.rule_key(
            ".rulesync/rules/rules-react.md", "unclear", "- Prefer small components."
        )
        other_kind = collect.rule_key(
            ".rulesync/rules/rules-react.md", "duplicate", "- Prefer small components."
        )

        self.assertEqual(wrapped, flat)
        self.assertNotEqual(flat, other_kind)
        prefix = "rule:unclear:.rulesync/rules/rules-react.md:"
        self.assertTrue(flat.startswith(prefix))
        self.assertRegex(flat[len(prefix):], r"^[0-9a-f]{12}$")

    def test_rule_key_rejects_an_unknown_kind(self):
        with self.assertRaises(collect.CollectError):
            collect.rule_key("rules.md", "taste", "Text.")


class CollectFromConfigTests(unittest.TestCase):
    def test_one_repository_error_does_not_stop_the_others(self):
        with tempfile.TemporaryDirectory() as directory:
            first = git_repository(Path(directory, "first"))
            second = git_repository(Path(directory, "second"))
            config_path = Path(directory, "repositories.json")
            write_config(config_path, [(first, "acme/first"), (second, "acme/second")])
            runner = RecordingRunner(
                [
                    collect.ExternalCommandError("first is inaccessible"),
                    json.dumps([]),
                    json.dumps([[]]),
                    json.dumps([[]]),
                    json.dumps([]),
                ]
            )

            result = collect.collect_from_config(
                config_path, days=30, now=NOW, runner=runner
            )

        self.assertEqual(result["since"], "2026-11-01T12:00:00Z")
        first_result, second_result = result["repositories"]
        self.assertEqual(first_result["error"], "first is inaccessible")
        self.assertEqual(second_result["comments"], [])
        self.assertEqual(second_result["rejected"], EMPTY_REJECTED)
        self.assertEqual(second_result["open_rule_prs"], [])

    def test_a_broken_path_or_rejected_file_does_not_stop_the_others(self):
        with tempfile.TemporaryDirectory() as directory:
            not_git = Path(directory, "not-git")
            not_git.mkdir()
            corrupt = git_repository(Path(directory, "corrupt"))
            path = collect.rejected_path(corrupt)
            path.parent.mkdir(parents=True)
            path.write_text("not json", encoding="utf-8")
            healthy = git_repository(Path(directory, "healthy"))
            config_path = Path(directory, "repositories.json")
            write_config(
                config_path,
                [(not_git, "acme/a"), (corrupt, "acme/b"), (healthy, "acme/c")],
            )
            runner = RecordingRunner(
                [json.dumps([]), json.dumps([[]]), json.dumps([[]]), json.dumps([])]
            )

            result = collect.collect_from_config(
                config_path, days=30, now=NOW, runner=runner
            )

        broken_path, broken_file, ok = result["repositories"]
        self.assertIn("error", broken_path)
        self.assertIn("error", broken_file)
        self.assertNotIn("error", ok)

    def test_comments_of_a_rejected_pattern_are_marked(self):
        with tempfile.TemporaryDirectory() as directory:
            shop = git_repository(Path(directory, "shop"))
            rejected_url = inline(7, "varanthir", "Add a cleanup.")["html_url"]
            collect.remember_rejected(shop, comments=[rejected_url])
            config_path = Path(directory, "repositories.json")
            write_config(config_path, [(shop, "acme/shop")])
            runner = RecordingRunner(
                [
                    json.dumps([]),
                    json.dumps(
                        [
                            [
                                inline(7, "varanthir", "Add a cleanup."),
                                inline(8, "pdybcio90", "Missing cleanup."),
                            ]
                        ]
                    ),
                    json.dumps([[]]),
                    json.dumps([]),
                ]
            )

            result = collect.collect_from_config(
                config_path, days=30, now=NOW, runner=runner
            )

        comments = result["repositories"][0]["comments"]
        self.assertEqual(
            [(item["pr"], item["rejected"]) for item in comments],
            [(7, True), (8, False)],
        )

    def test_open_rule_prs_keep_only_rules_from_reviews_branches(self):
        with tempfile.TemporaryDirectory() as directory:
            shop = git_repository(Path(directory, "shop"))
            config_path = Path(directory, "repositories.json")
            write_config(config_path, [(shop, "acme/shop")])
            runner = RecordingRunner(
                [
                    json.dumps(
                        [
                            open_pr(320, "docs/rules-from-reviews-2026-11-10"),
                            open_pr(321, "fix/SHOP-1-rules"),
                        ]
                    )
                ]
            )

            result = collect.collect_from_config(
                config_path, days=30, now=NOW, runner=runner, skip_comments=True
            )

        repository = result["repositories"][0]
        self.assertEqual(
            repository["open_rule_prs"],
            [open_pr(320, "docs/rules-from-reviews-2026-11-10")],
        )
        self.assertEqual(repository["comments"], [])
        command = runner.commands[0][0]
        self.assertEqual(command[:3], ["gh", "pr", "list"])
        self.assertIn("open", command)
        self.assertEqual(len(runner.commands), 1)


class CommandLineTests(unittest.TestCase):
    def run_main(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            collect.main(argv)
        return json.loads(output.getvalue())

    def test_reject_takes_a_path_comments_and_rule_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            git_repository(directory)

            result = self.run_main(
                [
                    "reject",
                    "--path",
                    directory,
                    "--comment",
                    "u1",
                    "--comment",
                    "u2",
                    "--rule-key",
                    "rule:unclear:a.md:0123456789ab",
                ]
            )

        self.assertEqual(
            result["rejected"],
            {"comments": ["u1", "u2"], "rules": ["rule:unclear:a.md:0123456789ab"]},
        )

    def test_rule_key_reads_the_rule_text_from_stdin(self):
        original = collect.sys.stdin
        collect.sys.stdin = io.StringIO("Prefer small\ncomponents.\n")
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                collect.main(["rule-key", "--file", "a.md", "--kind", "unclear"])
        finally:
            collect.sys.stdin = original

        self.assertEqual(
            json.loads(output.getvalue())["key"],
            collect.rule_key("a.md", "unclear", "Prefer small components."),
        )


if __name__ == "__main__":
    unittest.main()
