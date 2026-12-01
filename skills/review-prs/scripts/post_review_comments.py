#!/usr/bin/env python3
"""Post confirmed review comments one at a time, with a pause between posts.

Run it only after the user confirmed the exact comment texts. Each comment
becomes its own review with event COMMENT, so the comments do not all appear
at the same moment.
"""

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path


MIN_PAUSE_SECONDS = 20
MAX_PAUSE_SECONDS = 60


class PostError(RuntimeError):
    """Raised when GitHub CLI fails."""


def run_gh(command, *, stdin=None):
    """Run a gh command and return stdout, raising PostError on failure."""
    completed = subprocess.run(
        command, input=stdin, check=False, capture_output=True, text=True
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise PostError(detail or f"Command failed: {' '.join(command)}")
    return completed.stdout


def default_pause():
    """Return a pause length in seconds between two posts."""
    return random.uniform(MIN_PAUSE_SECONDS, MAX_PAUSE_SECONDS)


def build_payload(commit_id, comment):
    """Build one COMMENT review for one comment."""
    if comment.get("outside_diff"):
        return {
            "commit_id": commit_id,
            "event": "COMMENT",
            "body": f"{comment['path']}:{comment['line']} - {comment['body']}",
        }
    inline = {
        key: comment[key]
        for key in ("path", "line", "side", "start_line", "start_side", "body")
        if key in comment
    }
    return {
        "commit_id": commit_id,
        "event": "COMMENT",
        "body": "",
        "comments": [inline],
    }


def _current_head(repository, number, gh):
    return gh(
        [
            "gh",
            "pr",
            "view",
            str(number),
            "--repo",
            repository,
            "--json",
            "headRefOid",
            "--jq",
            ".headRefOid",
        ]
    ).strip()


def post_plan(plan, *, gh=run_gh, sleep=time.sleep, pause=default_pause):
    """Post every comment of the plan; return one result per PR."""
    results = []
    posted_any = False
    for review in plan["reviews"]:
        repository = review["repository"]
        number = review["number"]
        result = {"repository": repository, "number": number, "posted": []}
        results.append(result)
        try:
            head = _current_head(repository, number, gh)
        except PostError as error:
            result["error"] = str(error)
            continue
        if head != review["commit_id"]:
            result["error"] = (
                f"head moved from {review['commit_id']} to {head}; "
                "review the PR again"
            )
            continue
        for comment in review["comments"]:
            if posted_any:
                sleep(pause())
            payload = build_payload(review["commit_id"], comment)
            try:
                response = gh(
                    [
                        "gh",
                        "api",
                        "-X",
                        "POST",
                        f"repos/{repository}/pulls/{number}/reviews",
                        "--input",
                        "-",
                    ],
                    stdin=json.dumps(payload),
                )
            except PostError as error:
                result["error"] = str(error)
                break
            posted_any = True
            result["posted"].append(json.loads(response).get("html_url"))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Post confirmed review comments one at a time as COMMENT reviews, "
            f"with a {MIN_PAUSE_SECONDS}-{MAX_PAUSE_SECONDS} second pause "
            "between posts."
        )
    )
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args(argv)
    plan = json.loads(args.input.read_text(encoding="utf-8"))
    json.dump(post_plan(plan), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
