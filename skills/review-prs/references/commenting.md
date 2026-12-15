# Commenting

## Comment text

Each comment is short, in plain technical English: what is wrong, why, and the
fix when it is obvious. One or two sentences. No greeting, no praise, no "nit".
Follow the repository's rules about review comments when it has them.

## Where each comment goes

Before the second question, check every picked comment against the hunks of
`git diff origin/<baseRefName>...<headRefOid>` for its file:

- A new or unchanged line inside a hunk: inline, `"side": "RIGHT"`, with the
  line number in the new file.
- A deleted line inside a hunk: inline, `"side": "LEFT"`, with the line number
  in the old file.
- A range of lines inside one hunk: add `start_line` (and `start_side`) for
  the first line, `line` for the last.
- Any line outside the hunks: it cannot be inline, because GitHub rejects the
  whole review. It goes in the review body as `<path>:<line> - <text>`.

## The second question

Show the exact texts of the picked errors, sent as chat text. It is Markdown
source: never wrap it in a code block. Keep the numbers from the list, and mark
each comment that goes in the review body.

```markdown
**Comments to post**

**#<number>**

<n>. `<path>:<line>`

> <exact comment text>

<n>. `<path>:<line>` (in the review body, outside the diff)

> <exact comment text>

**QUESTION:** Post these comments?

**Recommendation:** 1 - the texts match the list

1. Yes
2. Change: <number and what to change>
3. No
```

- `Yes`: publish below.
- `Change`: rewrite that comment, show all texts again, ask again.
- `No`: post nothing.

## Publish

Only after a yes to the second question. All comments of one PR go out
together as one review with event=COMMENT, so its author gets one
notification. Never split the comments of one PR into several reviews. When
several PRs get comments, the script pauses 20 to 60 seconds between two PRs,
so the reviews do not all appear at the same moment.

1. Write the plan to a JSON file, PRs in list order, comments in number order.
   A comment outside the diff gets `"outside_diff": true` and goes in that
   review's body as `<path>:<line> - <text>`.

   ```json
   {
     "reviews": [
       {
         "repository": "<owner/repo>",
         "number": <number>,
         "commit_id": "<headRefOid>",
         "comments": [
           { "path": "<path>", "line": <line>, "side": "RIGHT", "body": "<text>" },
           { "path": "<path>", "line": <old line>, "side": "LEFT", "body": "<text>" },
           { "path": "<path>", "line": <line>, "outside_diff": true, "body": "<text>" }
         ]
       }
     ]
   }
   ```

2. Run the script. It takes about half a minute per PR after the first, so
   run it in the background when the harness allows it, and wait for it to
   finish:

   ```text
   python3 <skill-directory>/scripts/post_review_comments.py --input <plan-file>
   ```

   For each PR it first checks that the head is still `commit_id`. If the head
   moved, it posts nothing to that PR: review the PR again and show its list
   again. A rejected review (for example HTTP 422) posts nothing to that PR;
   the other PRs still post. Do not retry with changed lines without showing
   the texts again.

3. After the script ends, show one line per PR from its output, for example
   `#270: 2 comments posted - <review url>`, plus every error.

## Approve

Approve a PR only when the user's own message names it by number and says to
approve it, for example "approve #2894" or "daj approve na #2894". A request
without a PR number ("approve it", "approve all") gets one question that names
each PR, and the approve waits for the answer. Never offer Approve, and never
approve a PR from an earlier message or an earlier run.

1. Check that the PR head is still the `headRefOid` you reviewed. If it moved,
   do not approve: review the PR again and show its list again.
2. Approve with no text:

   ```text
   gh pr review <number> --repo <owner/repo> --approve
   ```

3. Show one line, for example `#2894: approved - <PR url>`.

## Never

Never request changes, merge or close pull requests, resolve threads, request
reviews, push to the author's branch, or re-run CI. When the user asks for
Request changes, answer in one line that it is their click, with the PR link,
and post only the comments.
