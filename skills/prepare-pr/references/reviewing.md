# Reviewing

Adapted from `review` in [mattpocock/skills](https://github.com/mattpocock/skills) (MIT). See THIRD_PARTY_NOTICES.md.

Review the code you wrote for the slice after verification passes and before
the publish summary. The author has blind spots, so a reviewer that did not
write the code does the review.

## The diff

Nothing is committed yet, so review the working tree against the base of the
slice:

- `git diff <base-branch>` for tracked files
- `git status --porcelain` for new files, which you read in full

## Three axes

Review on three separate axes. A change can pass one and fail another.

- **Bugs:** does the code work? Logic, edge cases, async and races, security,
  data loss, performance, error handling. Each finding names the case that
  breaks. A case the ticket does not settle is a question for the PO, not a
  bug. Before you judge the diff, answer each check with evidence (the command
  you ran and what it showed):
  - who imports each shared file the diff changes (`git grep` for its path),
    and what changes for them
  - where else the same query key or cache entry is read or written, and what
    that code sees now
  - boundary values of the data the change shows, counts or sends: `''`, only
    spaces, `null`, `0`, exactly the limit, the limit plus one
  - when the slice adds interactive UI: what a screen reader announces (the
    number of items, loading and error states, focus after an action)
- **Standards:** does the diff obey the repository rules found in
  [rules-check.md](rules-check.md)? Cite the rule (file and rule) for each
  finding. Skip what tooling enforces.
- **Scope:** does the diff do what the current slice must deliver? Use the
  slice in the plan file and the ticket or the user's description. Report:
  - requirements of the slice that are missing or partial
  - behavior nobody asked for (fixes to weak code the task relies on are
    allowed)
  - requirements that look done but are wrong
  - differences from the linked design (see [publishing.md](publishing.md))

Parts of the ticket that belong to other slices are not findings.

## Who reviews

If subagents are available, run the three axes in parallel, one fresh
subagent each, so the reviewer did not write the code. Give each one the diff
commands, the rule files or the slice requirements, a limit of 400 words, and
these lines: "Read only. Do not edit files, commit or push. Report findings
with path, line, the problem and the evidence." Give the Bugs reviewer the
checks above.

Without subagents, do each axis as a separate pass over the diff after the
implementation is done, in the order Bugs, Standards, Scope, and read the diff
as if someone else wrote it.

## After the review

Change nothing after the review until the user picks what to fix. The scope of
the task can differ between the ticket and the PR on purpose, so the user
decides on every finding.

With no findings, go to the publish summary. Otherwise show the findings as one
numbered list, sent as chat text in the user's language (Markdown source,
never in a code block), and ask one question:

```markdown
**Review: <n> findings**

1. 🔴 `<path>:<line>` (Bugs)
   - **Error:** <one short sentence>
   - **Why:** <the case that breaks>
2. 🟡 `<path>:<line>` (Standards)
   - **Error:** <one short sentence>
   - **Why:** <file and rule>
3. 🟡 `<path>:<line>` (Scope)
   - **Ticket:** <what the ticket or the slice asks for>
   - **Code:** <what the code does instead>

**QUESTION:** Which findings should I fix?

**Recommendation:** <option> - <one-clause reason>

1. All
2. Only: <numbers>
3. None
```

- Fix only the picked findings. A bug fix starts with a test that fails, as
  in [implementing.md](implementing.md), and changes the least code that
  makes its failing test pass, with the patterns the code already has. Run
  verification again.
- A finding that asks for behavior the ticket and the slice do not state (a
  refresh, a retry, a new state, a new option) is not a fix: write it for the
  PO or add it to Later.
- A difference from the linked design is a Scope finding: fix it, or write it
  for the PO when the design and the ticket disagree. Never only a note in
  the PR body.
- A Scope finding the user does not pick stays as it is. If it changes what
  the ticket promised, offer a message for the PO (see
  [asking.md](asking.md)).
- Report the three axes in the publish summary: the number of findings, what
  you fixed and what the user left as it is.
