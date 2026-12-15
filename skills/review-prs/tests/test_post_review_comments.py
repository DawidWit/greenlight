import importlib.util
import json
import unittest
from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "post_review_comments.py"
)
SPEC = importlib.util.spec_from_file_location("post_review_comments", SCRIPT_PATH)
post = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(post)


class FakeGh:
    def __init__(self, heads, failing_posts=()):
        self.heads = heads
        self.failing_posts = set(failing_posts)
        self.calls = []
        self.posts = 0

    def __call__(self, command, *, stdin=None):
        self.calls.append((command, stdin))
        if command[:3] == ["gh", "pr", "view"]:
            return self.heads[command[3]] + "\n"
        self.posts += 1
        if self.posts in self.failing_posts:
            raise post.PostError("HTTP 422: line could not be resolved")
        return json.dumps({"html_url": f"https://example.test/review/{self.posts}"})


class FakeClock:
    def __init__(self):
        self.pauses = []

    def sleep(self, seconds):
        self.pauses.append(seconds)


def payloads(gh):
    return [json.loads(stdin) for command, stdin in gh.calls if stdin is not None]


def plan(*reviews):
    return {"reviews": list(reviews)}


def review(number, comments, head="h1", repository="acme/shop"):
    return {
        "repository": repository,
        "number": number,
        "commit_id": head,
        "comments": comments,
    }


INLINE = {"path": "src/a.ts", "line": 10, "side": "RIGHT", "body": "Fix a."}
DELETED = {"path": "src/b.ts", "line": 4, "side": "LEFT", "body": "Fix b."}
OUTSIDE = {"path": "src/c.ts", "line": 55, "outside_diff": True, "body": "Fix c."}


class PostTests(unittest.TestCase):
    def run_plan(self, data, gh):
        clock = FakeClock()
        result = post.post_plan(
            data, gh=gh, sleep=clock.sleep, pause=lambda: 30
        )
        return result, clock

    def test_posts_all_comments_of_a_pr_as_one_comment_review(self):
        gh = FakeGh({"7": "h1"})

        result, _ = self.run_plan(plan(review(7, [INLINE, DELETED])), gh)

        sent = payloads(gh)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["event"], "COMMENT")
        self.assertEqual(sent[0]["commit_id"], "h1")
        self.assertEqual(sent[0]["body"], "")
        self.assertEqual(
            [comment["body"] for comment in sent[0]["comments"]], ["Fix a.", "Fix b."]
        )
        self.assertEqual(sent[0]["comments"][1]["side"], "LEFT")
        self.assertEqual(result[0]["posted"], ["https://example.test/review/1"])
        post_command = gh.calls[1][0]
        self.assertIn("repos/acme/shop/pulls/7/reviews", post_command)

    def test_comments_outside_the_diff_go_in_the_review_body(self):
        second_outside = {**OUTSIDE, "line": 70, "body": "Fix d."}
        gh = FakeGh({"7": "h1"})

        self.run_plan(plan(review(7, [INLINE, OUTSIDE, second_outside])), gh)

        payload = payloads(gh)[0]
        self.assertEqual(
            payload["body"], "src/c.ts:55 - Fix c.\n\nsrc/c.ts:70 - Fix d."
        )
        self.assertEqual(
            [comment["body"] for comment in payload["comments"]], ["Fix a."]
        )
        self.assertNotIn("outside_diff", payload["comments"][0])

    def test_review_with_only_outside_comments_has_no_inline_list(self):
        gh = FakeGh({"7": "h1"})

        self.run_plan(plan(review(7, [OUTSIDE])), gh)

        payload = payloads(gh)[0]
        self.assertEqual(payload["body"], "src/c.ts:55 - Fix c.")
        self.assertNotIn("comments", payload)

    def test_range_comment_keeps_its_start_line(self):
        ranged = {**INLINE, "start_line": 8, "start_side": "RIGHT"}
        gh = FakeGh({"7": "h1"})

        self.run_plan(plan(review(7, [ranged])), gh)

        comment = payloads(gh)[0]["comments"][0]
        self.assertEqual((comment["start_line"], comment["line"]), (8, 10))

    def test_pause_only_between_prs_and_not_before_the_first(self):
        gh = FakeGh({"7": "h1", "8": "h2", "9": "h3"})

        _, clock = self.run_plan(
            plan(
                review(7, [INLINE, DELETED]),
                review(8, [OUTSIDE], head="h2"),
                review(9, [INLINE, OUTSIDE], head="h3"),
            ),
            gh,
        )

        self.assertEqual(clock.pauses, [30, 30])

    def test_no_pause_after_a_pr_that_posted_nothing(self):
        gh = FakeGh({"7": "other", "8": "h2"})

        _, clock = self.run_plan(
            plan(review(7, [INLINE]), review(8, [INLINE], head="h2")), gh
        )

        self.assertEqual(clock.pauses, [])

    def test_moved_head_skips_that_pr(self):
        gh = FakeGh({"7": "other", "8": "h2"})

        result, _ = self.run_plan(
            plan(review(7, [INLINE]), review(8, [INLINE], head="h2")), gh
        )

        self.assertEqual(result[0]["posted"], [])
        self.assertIn("head moved", result[0]["error"])
        self.assertEqual(len(result[1]["posted"]), 1)

    def test_failed_post_stops_only_that_pr(self):
        gh = FakeGh({"7": "h1", "8": "h2"}, failing_posts={1})

        result, _ = self.run_plan(
            plan(review(7, [INLINE, DELETED]), review(8, [INLINE], head="h2")),
            gh,
        )

        self.assertIn("422", result[0]["error"])
        self.assertEqual(result[0]["posted"], [])
        self.assertEqual(len(result[1]["posted"]), 1)
        self.assertEqual(len(payloads(gh)), 2)

    def test_default_pause_is_between_20_and_60_seconds(self):
        values = {post.default_pause() for _ in range(200)}

        self.assertTrue(all(20 <= value <= 60 for value in values))
        self.assertGreater(len(values), 1)


if __name__ == "__main__":
    unittest.main()
