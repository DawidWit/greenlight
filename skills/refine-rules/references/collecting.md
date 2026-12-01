# Collecting

## Configuration

Run `python3 <skill-directory>/scripts/collect_review_comments.py show-config`.

If there is no configuration, run `collect_review_comments.py suggest-config`.
It prints the repository paths configured for other greenlight skills. Ask one
question with those paths as the recommendation, then save the answer with
`collect_review_comments.py configure <path> [<path> ...]`.

## Review comments, open pull requests and rejected proposals

The script only reads from GitHub. Save its output to a file in a temporary
directory outside the repositories and read it one repository at a time:

```text
python3 <skill-directory>/scripts/collect_review_comments.py collect --days 30 > <output-file>
```

In clarity mode, run `collect --skip-comments` instead: it reads only the open
pull requests and the rejected proposals. Use a longer window only when the
user asks for it.

For each repository the JSON has:

- `comments`, each with `kind`, `pr`, `pr_author`, `author`, `path`, `line`,
  `body`, `url`, `created_at`, `reply` and `rejected` (the user rejected a
  proposal built on it before); comments from bots are already left out;
- `rejected`, with the rejected comment URLs (`comments`) and rule keys
  (`rules`);
- `open_rule_prs`, the open pull requests of earlier runs (their branch name
  contains `rules-from-reviews`);
- `error` when the repository failed. Say so in one line and go on with the
  others.

For each pull request in `open_rule_prs`, read its changes with
`gh pr diff <number> --repo <owner/repo>` before the list, and leave out every
proposal it already holds.

## The rules of each repository

Read the rules where the repository keeps them:

- `.rulesync/rules/*.md` when `.rulesync/` exists (the source; generated files
  such as `CLAUDE.md` or `.claude/rules/` come from it);
- otherwise `.claude/rules/`, `CLAUDE.md`, `AGENTS.md`, `.cursor/rules/`,
  `.github/copilot-instructions.md`, `CONTRIBUTING.md`, and the files they point
  to.

Read the linter configuration too (for example `eslintConfig` in
`package.json`, `.eslintrc*`, `eslint.config.*`), and the installed linter
plugins in `package.json`.

Read the rules from `origin/<default branch>` (`git -C <repository-path> show
origin/<branch>:<path>` after `git fetch origin`), not from the user's working
tree, which can hold unrelated changes. Never touch the user's checkout.

## Read-only checks

The linter count and the application test need the code of the default
branch. Use a detached temporary worktree outside the repository:

```text
git -C <repository-path> worktree add --detach <temporary-path> origin/<default-branch>
```

Install the locked dependencies there when the check needs them (for example
`pnpm install --frozen-lockfile`). Run the linter with the new setting from a
temporary config file outside the repository or a command-line option (for
example ESLint `--rule`), never by editing a file. Count the problems, then run
`git -C <repository-path> worktree remove --force <temporary-path>`.
