# Publishing

## Verify

1. Find the commands: first in the repository rules, then in the project scripts (`package.json`, `Makefile`, `pyproject.toml`, `justfile` and similar). Use the package manager the repository uses.
2. Run the tests, the type check and the lint for the slice.
3. Read the output of each command. Keep the last lines for the summary.
4. If the repository has no command for one of these checks, say which check is missing. Never report a check as passed without its output.
5. If the ticket or the user links a design for the UI of the slice, read the design node with the design tool (for Figma, the node's design context, not a screenshot). Compare the UI of the slice with it and check the UI in the running app. Each difference is a Scope finding (see [reviewing.md](reviewing.md)). Without a linked design, skip this step and write `no design` in the summary.

A failure caused by your change: fix it and verify again. A failure that existed before your change: report it in the summary by name.

## The summary

When verification and review are done, show this summary and stop. It is
Markdown source, sent as chat text: never wrap it in a code block.

```markdown
**READY TO PUBLISH**

- **Branch:** `<branch>` -> `<target branch>`
- **Changes:**
  - `<path>` +<added>/-<removed> (one line per file)
- **Verification:**
  - <dot> `<command>` -> <result> (one line per check)
- <dot> **Break check:** <behaviors and conditions broken on purpose, each caught by a test; `not testable: <why>` items, or "none">
- <dot> **Design:** <design node compared, differences left> or `no design`
- <dot> **Review:** Bugs <result>, Standards <result>, Scope <result>
- **Rules:** <rules that changed the plan or code, or "no rules found">
- **Commit and PR title:** `<title>`
- **PR body:** <first lines>
- <dot> **Later:** <items, or "none">
- <dot> **Waiting for PO:** <questions, or "none">

**QUESTION:** Publish?
```

A status line starts with a colored dot, with the same meaning as in the other
greenlight skills. Lines without a status (branch, changes, rules, title, body)
get no dot.

- 🟢 passed, nothing left, or "none"
- 🟡 needs your look or waits: review findings you fixed, items on Later, open
  PO questions
- 🔴 failed or missing: a failing check, a check with no command in the
  repository

## Titles and body

- Use the title format from the repository rules or the recent `git log`. If there is none, use the default below.
- Default with a ticket: `<type>(<TICKET>): <summary>`. Without a ticket: `<type>: <summary>`.
- `<type>` is the type of the slice branch. `<summary>` is lowercase, in the imperative, and says what changes for the user of the code.
- PR body: if the repository has a pull request template (for example `.github/pull_request_template.md`), fill it in. If it has none, write three short parts: what changes, why, how it was verified.

## The yes

Only a reply to this summary that clearly approves it is a yes: for example "yes", "tak", "ok, publish". An instruction given before the summary existed ("push it when the tests pass") is not a yes: the user had not seen this diff.

After the yes:

1. Before `git add`, compare `git status --porcelain` and `git diff --stat` with the files in the summary. If anything differs, including edits the user made, show a new summary and ask again.
2. `git add` the files listed in the summary, and only those. Never the plan file.
3. `git commit` with the title as the message. One commit per slice.
4. `git push -u origin <branch>`. Never force-push.
5. Open the PR against the target branch with the repository's tool (for example `gh pr create`).

If the diff changes after the yes, ask again. Show what changed since the summary and the new `QUESTION: Publish?`.

## After the PR

1. Set the slice status in the plan file to `🟢 PR open <url>`.
2. Give the user the PR link.
3. If slices remain, ask: `QUESTION: Start slice <n>: <title>?`

Do not merge, approve or close PRs. Do not change the ticket status or comment in the tracker.
