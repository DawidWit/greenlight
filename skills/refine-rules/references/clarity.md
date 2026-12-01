# Clarity

Check whether each rule is clear for an agent. One rule is one bullet or one
section in a rule file.

## Static checks (all rules)

- **Dead reference:** a file, directory, function, type, script or command the
  rule names does not exist in the repository. Check with `git ls-files`,
  `git grep` and the scripts in the package manifest. Evidence: what is
  missing and where it went, if you can find it.
- **Contradiction:** two rules ask for opposite things. Evidence: both rules.
- **Duplicate:** two rules say the same thing in different files.
- **Vague word without a criterion:** "prefer", "where appropriate", "small",
  "clean", with no measure and no Bad/Good example.

## Application test (code-checkable rules)

A rule is code-checkable when it has a Bad/Good example or names a code
construct. Test at most 15 such rules in one run: first the rules that review
comments show as broken, then the others. Test more only when the user asks.

1. Pick 2-3 real code fragments from the default branch that the rule could
   apply to (`git grep` for the construct in the read-only worktree from
   [collecting.md](collecting.md)), including one borderline case.
2. Give two fresh subagents the same rule text and the same fragments. Each
   answers for every fragment: breaks the rule, follows it, or "cannot tell"
   with the reason. Tell them: "Read only. Do not edit files."
3. The rule is unclear when the two answers differ for any fragment, or when
   either says "cannot tell". The evidence is that fragment and both answers.

## Result

| Finding                                  | Proposal                                       |
| ---------------------------------------- | ---------------------------------------------- |
| Dead reference                           | 🔴 changes the meaning, or 🔴 removes the rule |
| Contradiction                            | 🔴 changes the meaning of one rule             |
| Duplicate                                | 🟡 removes one copy, keeps the clearer one     |
| Vague word, or a failed application test | 🟡 clarification that keeps the meaning        |

A clear rule gets no proposal.

## Rejected findings

Before the list, print the key of each finding with `rule-key`
([patterns.md](patterns.md)) and leave out a finding whose key is in
`rejected.rules`.
