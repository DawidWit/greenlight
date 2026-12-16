# Implementing

Do the tasks of the current slice yourself, in order. Do not start one subagent per task.

## Workspace

- From a ticket or description: if the checkout has uncommitted changes that are not part of this task, do not touch them. Run `git fetch origin`, then create a `git worktree` outside the repository: `git worktree add -b <branch> <path outside the repository> origin/<base-branch>`. Work there. The plan file stays in the main checkout; use its absolute path.
- After the PR of a slice is open, remove its worktree with `git worktree remove <path>`. The branch stays on the remote.
- From existing changes: work on the current branch, with the user's changes. If those changes are on the default branch, create the slice branch from it first (`git switch -c <branch>` keeps the changes).

In the "From existing changes" mode, stage 5 means: fix weak code that the diff relies on, and add tests for changed behavior that has none.

## Each task

If the repository has no test command, ask through the Human Decision Gate whether to add a test setup or to continue without tests. Do not decide this yourself.

1. Write the failing test from the plan.
2. Run it. It must fail for the reason the plan gives. If it passes, the test is wrong: fix the test.
3. Write the code.
4. Run the test. It must pass. Run the rest of the suite for the files you touched.
5. Break the code on purpose, one break at a time. Make one break for each behavior the PR body will promise, and one for each condition, guard, early return, reset and cleanup that the task added or changed: remove it, invert it, drop the handler, return a fixed value. For each break, at least one test must fail. If none fails, add a test, or change the test data or the assertion: choose values that only the correct code produces (two ids instead of one, `true` instead of the default `false`). Then restore the code. If no test can observe a break, write `not testable: <why>` for it in the publish summary.

Do not commit. Changes stay uncommitted until the explicit yes.

## Best implementation

Write the best implementation you can, not the first one that passes. When you see a better design than the plan has, use it and update the plan.

Before you add a helper, a type, a constant, a test utility or a mock, search the repository for one that already does the same job, and import it. Do not write a second one, also when the code next to yours has its own copy. If you find none, do it the way the code next to yours does it. A new pattern needs a reason in the PR body.

An option that changes a default (a query or request option, a flag, a timeout, a retry count) needs a reason of its own. That the code next to yours sets it is not a reason. Set the option only when the ticket, a repository rule, a comment, a test or the commit that added it gives the reason, and the reason is true for your code too. If you find no reason, keep the default. Then add one line to the "Later" list in the plan file: the file and the option that has no reason.

## Weak code the task relies on

When the new code calls, extends or copies a fragment that is badly written, fix that fragment in this slice and keep its meaning:

1. Write a test that pins the current behavior of the fragment. Run it. It must pass before you change anything.
2. Rewrite the fragment. The pinning test must still pass.
3. If the current behavior is clearly a bug, do not fix it silently. Ask through the Human Decision Gate.

If this fix alone exceeds the size target, make it its own earlier slice (see [slicing.md](slicing.md)).

## Weak code the task does not rely on

Do not change it. Add one line to the "Later" list in the plan file: the file and what to improve.
