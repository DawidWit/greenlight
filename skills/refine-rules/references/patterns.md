# Patterns

A pattern is a group of review comments of the same kind: they ask for the
same change for the same reason, in any wording and on any code.

## What counts

- At least 2 comments of the same kind.
- From different reviewers, or from one reviewer in two different pull
  requests by different authors. The user's own comments count too.
- One thread counts once: replies (`reply: true`) never add an occurrence.
- A comment that quotes an existing rule is evidence that the rule is broken.

## What to leave out

- Comments from bots (already removed by the script).
- Praise, thanks, questions, and one-off fixes ("rename this variable").
- Taste with no reason given.
- What tools already enforce: formatting, type errors, lint rules that are on.
- A pattern whose comments are all `rejected`. It comes back only when it has
  a comment that is not a reply and not `rejected`.

## The kind of proposal

| Situation                                                 | Proposal                                              |
| --------------------------------------------------------- | ----------------------------------------------------- |
| No rule covers the pattern                                | 🟡 new rule, in the existing file about that topic    |
| A rule covers it and is still broken                      | Run the clarity test ([clarity.md](clarity.md))       |
| - the rule is unclear                                     | 🟡 clarification that keeps its meaning               |
| - the rule is clear and the installed linter can check it | 🔴 linter rule                                        |
| - the rule is clear and no installed linter can check it  | 🟡 clarification with a Bad/Good example              |
| The comments contradict a rule                            | 🔴 changes the meaning, with the comments as evidence |

When a rule covers the pattern, run the application test from
[clarity.md](clarity.md) on that rule before you choose between a clarification
and a linter rule. A Bad/Good example alone does not prove that a rule is clear;
only the test does. Before you propose a linter rule, count the current
violations on the default branch.

A rule is broken only by comments created after the commit that added the rule
(`git -C <repository-path> log -1 --format=%cI -S '<one line of the rule>'
origin/<default-branch> -- <rule file>`). With fewer than 2 such comments, make
no proposal about that rule.

A good rule is:

- generalizable: it applies across the codebase, not to one pull request;
- missing: no rule says it yet;
- non-obvious: it would surprise a new contributor;
- actionable: it can be written as a clear do and don't.

## Rejected proposals

Call `reject` right after the first answer, for every proposal the user does
not pick.

A from reviews proposal is remembered by all its comment URLs:

```text
python3 <skill-directory>/scripts/collect_review_comments.py reject --path <repository-path> --comment <url> [--comment <url> ...]
```

A clarity proposal is remembered by the key of its finding. Print the key with
the rule text on standard input, then reject it:

```text
python3 <skill-directory>/scripts/collect_review_comments.py rule-key --file <rule file> --kind <dead-reference|contradiction|duplicate|unclear>
python3 <skill-directory>/scripts/collect_review_comments.py reject --path <repository-path> --rule-key <key>
```

`<rule file>` is the path from the repository root, for example
`.rulesync/rules/rules-react.md`. For a contradiction or a duplicate, use the
rule that the proposal changes or removes. A changed rule text gives a new key.
