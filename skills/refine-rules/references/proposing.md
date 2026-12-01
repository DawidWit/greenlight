# Proposing

## The list

The whole message is this template, filled in, in the user's language, sent as
chat text (Markdown source, never in a code block). One numbering for all
repositories. The question is always last, once.

```markdown
**<owner/repo>**

1. 🟡 New rule → `<rule file>`
   - **Pattern:** <one short sentence>
   - **Evidence:** <n> comments (<reviewers>): <links>
2. 🔴 Linter rule → `<linter config file>`
   - **Pattern:** <one short sentence>
   - **Evidence:** <n> comments despite `<rule file>`; the current code passes it
3. 🔴 Changes the meaning → `<rule file>`
   - **Rule:** "<current text, short>"
   - **Evidence:** <the dead reference, the contradiction or the fragment where the test split>

**QUESTION:** Which proposals should I add?

**Recommendation:** <option> - <one-clause reason>

1. All
2. Only: <numbers>
3. None
```

A linter rule the current code breaks is not a proposal. Keep the text rule as
it is and show one line without a number under the repository's items:
`Linter rule left out → <rule file>: <pattern>; the current code has <n> problems`.

The kinds are: new rule, clarification, linter rule, changes the meaning,
removes. 🟡 marks a new rule or a clarification; 🔴 marks a linter rule, a rule
that changes the meaning or removes a rule. With no proposals, say so in one
line and ask nothing.

An answer like "2. Only 1" means option 2 with proposal 1: take only the
numbers after it. Call `reject` right after the first answer for every proposal
the user does not pick ([patterns.md](patterns.md)).

## The changes

For the picked proposals, show the exact change, sent as chat text:

- a rule: the target file and section, and the full new text in the style of
  that file (Bad/Good examples with neutral names such as `items`, `value`,
  `UserCard`; never code copied from the pull requests);
- a clarification or a change of meaning: the old text and the new text;
- a removal: the text that goes away;
- a linter rule: the exact setting to add and the result of running the
  linter with it on the default branch in the read-only worktree
  ([collecting.md](collecting.md)); it must be 0 problems.

Then ask:

```markdown
**QUESTION:** Create the PR?

**Recommendation:** 1 - the changes match the list

1. Yes
2. Change: <number and what to change>
3. No
```

`Change` → rewrite, show all changes again, ask again. `No` changes nothing and
remembers nothing: the picked proposals can come back in the next run.
