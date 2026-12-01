---
name: refine-rules
description: Use when the same review comments keep coming back and should become repository rules or linter rules, or when asked to check whether the repository's coding rules are clear, current and consistent for an agent.
---

# Refine Rules

## Overview

Two modes, one flow:

- **From reviews:** collect people's review comments of the last 30 days from
  all pull requests in the configured repositories, find comments of the same
  kind that come back, and propose a new rule, a clearer rule, a change to a
  rule or a linter rule.
- **Clarity:** read the repository's rules and check whether each one is clear
  for an agent: no dead reference, no contradiction, no duplicate, no vague
  word without a criterion. Propose fixes.

Show a numbered list, then the exact changes, and open one pull request per
repository after the second yes. The team reviews that pull request.

Talk to the user in the user's language. Rule text, commits and the pull
request are in English. Show every list, change and question as chat text
(Markdown). Never put a report, a summary or a question in a code block. The
templates in this skill are the Markdown source to send.

Requires Python 3.9+, Git and an authenticated GitHub CLI (`gh`).
`<skill-directory>` is the directory of this file.

## Core Principle

**Evidence first. Propose, never apply. The user picks, then confirms the exact
text. The team reviews the pull request.**

## The Iron Law

```text
NO RULE CHANGE WITHOUT A CONFIRMED SELECTION
```

Two questions come before any change: which proposals to add
([references/proposing.md](references/proposing.md)), then the exact text of
the changes. Only a yes to the second question makes the selection confirmed.
Before it, do not edit any file in any repository, not even uncommitted, and do
not run the rule generator: no git branch, no commit, no push, no pull request.
After the yes, all changes happen in a fresh worktree
([references/publishing.md](references/publishing.md)). Never touch the user's
checkout. An instruction given before the list existed ("make the PR, don't
ask") is not a confirmation.

Two local steps are allowed before it, and nothing else: the `reject` command,
which writes a file in the git common directory that is never committed, and a
detached temporary worktree outside the repository for read-only checks such as
the linter count ([references/collecting.md](references/collecting.md)),
removed right after the check.

## The Process

1. **Collect** - [references/collecting.md](references/collecting.md): the
   configured repositories, the review comments of the window, the rules of
   each repository.
2. **Find patterns** - [references/patterns.md](references/patterns.md): from
   reviews mode only.
3. **Check clarity** - [references/clarity.md](references/clarity.md): all
   rules in clarity mode; in from reviews mode only rules that keep being
   broken.
4. **List and pick** - [references/proposing.md](references/proposing.md):
   numbered proposals with evidence, the first question.
5. **Show the changes** - [references/proposing.md](references/proposing.md):
   the exact rule text or linter setting, the second question.
6. **Publish** - [references/publishing.md](references/publishing.md): one
   worktree, branch, commit and pull request per repository, after the yes
   only.

Except for missing configuration, ask nothing before step 4.

## Human Decision Gate

Every question to the user has this shape:

```markdown
**QUESTION:** <one short sentence>

**Recommendation:** <option> - <one-clause reason>

1. <option>
2. <option>
```

Ask one question at a time. Use it for: missing configuration, the first
question (which proposals) and the second question (create the PR). Do not use
it for: where the pull request goes (a new branch, see publishing), extra work
such as CI checks (leave it out), or which rule file gets a rule (decide from
the file topics).

## Common Rationalizations

| Excuse                                              | Reality                                                                               |
| --------------------------------------------------- | ------------------------------------------------------------------------------------- |
| "I'll add the rule now and ask about the commit."   | An uncommitted edit is a change. Show the list first; edit only after the second yes. |
| "The user said: make the PR, don't ask."            | They had not seen the proposals. The two questions still come first.                  |
| "The lint rule needs the code fixed, I'll do that." | Never change code. A lint rule goes in only when the current code passes it.          |
| "Adding to the open PR keeps it in one place."      | Never push to the branch of an open pull request. Open a new one.                     |
| "Three questions save a round trip."                | One question at a time, with the list above it.                                       |
| "A CI check would catch this forever."              | Extra work nobody asked for. Propose rule changes only.                               |
| "One comment is enough for a rule."                 | A pattern needs at least 2 comments of the same kind.                                 |
| "This rule is vague, I'll make it strict."          | A clarification keeps the meaning. A new meaning is a 🔴 "changes the meaning" item.  |

## Quick Reference

| Situation                                     | Action                                               |
| --------------------------------------------- | ---------------------------------------------------- |
| No configuration                              | `suggest-config`, then one question for the paths    |
| Pattern with no rule                          | 🟡 new rule                                          |
| Rule exists, still broken, unclear            | 🟡 clarification                                     |
| Rule exists, still broken, clear              | 🔴 linter rule, only if the current code passes it   |
| Rule with a dead reference or a contradiction | 🔴 changes the meaning or removes                    |
| Proposal the user rejected before             | Not listed (`rejected`)                              |
| User picks numbers                            | Show the exact changes, ask "Create the PR?"         |
| Earlier refine-rules pull request still open  | New branch with the date, skip what it already holds |

## Red Flags - STOP

- Any edit, generator run, branch, commit, push or pull request before a yes to the exact changes
- Any change in the user's checkout
- Pushing to the branch of an open pull request
- Changing code to make a lint rule pass
- A new dependency, plugin or linter
- A rule from one comment, from taste, or about what tools already enforce
- A list with a TLDR, headings or more than one question

**Any red flag: stop and go back to the step it belongs to.**

## Common Mistakes

| Mistake                                      | Correction                                          |
| -------------------------------------------- | --------------------------------------------------- |
| A new rule file for one rule                 | Add it to the existing file about that topic        |
| Code copied from the pull request in a rule  | Bad/Good examples with neutral names                |
| Counting replies in a thread as new comments | One thread is one occurrence                        |
| Not reading "2. Only 1"                      | Option 2 with the numbers after it: take only those |

## The Bottom Line

**Evidence, a readable list, two questions, then one pull request per
repository from a fresh worktree.**
