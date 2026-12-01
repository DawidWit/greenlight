# Publishing

Only after a yes to "Create the PR?". One pull request per repository.

## Branch

Use the branch naming from the repository rules or the recent `git log`, with
`rules-from-reviews` in the name; default
`docs/rules-from-reviews-<YYYY-MM-DD>`. If the branch exists locally or on
`origin` (`git -C <repository-path> ls-remote --heads origin <branch>`), add a
suffix (`-2`, `-3`). Never check out an existing branch, and never push to the
branch of an open pull request. The proposals an open pull request already holds
were left out before the list ([collecting.md](collecting.md)).

## Workspace

Never touch the user's checkout. Work in a fresh worktree on the default
branch:

```text
git -C <repository-path> fetch origin
git -C <repository-path> worktree add -b <branch> <worktree-path> origin/<default-branch>
```

Put `<worktree-path>` outside the repository. Install the locked dependencies
in the worktree before you run the generator or the linter (for example
`pnpm install --frozen-lockfile`); this is not a new dependency. Remove the
worktree after the pull request is open
(`git -C <repository-path> worktree remove <worktree-path>`).

## Where the change goes

- `.rulesync/` exists: edit `.rulesync/rules/<file>.md`, then run the
  repository's generator and its check from the package scripts (for example
  `pnpm rules:gen` and `pnpm rules:check`). Commit the source and the
  generated files.
- Otherwise: edit `.claude/rules/<file>.md`, or `CLAUDE.md` / `AGENTS.md`.
- A new rule goes into the existing file about that topic, in its style.

## Linter rules

Only turn on or configure a rule that the installed linter or its installed
plugins already have. Do not add dependencies, plugins, custom rules or a new
linter. Run the linter on the current code with the new setting before you
commit; if it reports a problem, drop the linter change and tell the user the
count. Never change code to make it pass.

## Commit and pull request

- One commit. Title from the repository convention or the recent `git log`;
  default `docs: add rules from review comments`.
- `git push -u origin <branch>`, never force.
- `gh pr create` with a body in English: each change, why, and the links to
  the comments or the evidence it comes from.
- Show one line per repository: `<owner/repo>: <n> changes - <PR url>`.

## Never

Never merge pull requests, comment on the pull requests the comments come
from, edit the user's private files, or change code that breaks a rule.

The rejected proposals live in `rejected.json` in the git common directory of
each repository. That file is local and never goes into a commit.
