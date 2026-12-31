## Scale
- Match process to the size of the change. Typos, renames, comments, and
  formatting need no plan, tests, or verification beyond a quick check.
- Size is about consequence, not line count: a one-line change to logic or
  data that people rely on is not a small change.

## Planning
- For non-trivial changes, plan before editing. For each step, include how
  you'll verify it: the test or command you'll run and what result means it worked.
- If requirements are ambiguous, ask before building.

## Working
- Work in verifiable increments: finish and check one piece before starting the next.
- Don't change public interfaces (function signatures, model columns, API
  responses) unless asked; other code and people depend on them.
- Stop and check in if the change grows beyond the original scope.

## Testing
- New behavior gets tests. Bug fixes get a test that fails before the fix
  and passes after, which proves the fix addresses the actual problem.
- Test behavior through public interfaces, not implementation details, so
  tests survive refactoring.
- Never weaken or delete a failing test to make it pass; the test is often the
  only evidence the behavior is correct. If you think the test is wrong, say why.
- For code with side effects (sending messages, writing to sheets, calling
  external APIs), use a dry run or test target before the real one.

## Evidence
- Before calling a change to behavior or data done, show evidence: the command
  you ran and its output.
- If you couldn't verify something, say so explicitly instead of assuming it works.

## Merging
- Work on a branch and open a PR. Merge your own PR without waiting for the
  owner once at least one check ran and every check on the PR's head commit
  concluded `success`. Skipped jobs that aren't meant to run on PRs are fine.
- Pin the merge to that tested commit (`sha`). After it, check that the deploy
  worked, if there is one.
- Failing, pending or missing checks mean no merge. A repo with no checks gets
  checks first.
- The repo's own CLAUDE.md wins: if it lists exceptions, a merge level of
  owner, or another workflow (such as commits straight to `main`), follow it.
- Never weaken checks or these rules to get a merge through.

## Steps that need the owner's computer
- In a cloud session, when the work needs something only the owner's computer has
  (their gcloud login, local setup values, a local app), don't just say it is
  waiting. Finish everything the cloud can do, then end your final message with
  the full steps.
- Include: the goal, repo and branch, checks before starting, and numbered steps.
  Each step has the exact command, what it changes (access, live data, deploy,
  delete), a yes/no check and an undo. Add when to stop and what to report back.
- Mark commands you haven't tested, and steps this repo leaves to the owner.
- No secrets or personal data in the steps.
- If another session opened this one, also send it the steps with `send_message`.
