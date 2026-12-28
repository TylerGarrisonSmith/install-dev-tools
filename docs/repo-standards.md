# Repo standards

The rules every repo of the owner's follows, new ones included: how changes land, what checks are
for, and who merges. Running in cloud sessions has its own standard:
[cloud-readiness.md](cloud-readiness.md).

Where a rule belongs:

- **How Claude works in every repo**: `claude/CLAUDE.md` here, which sessions load.
- **How repos are set up and changes land**: this file.
- **What is true of one repo** (its checks, merge level, exceptions): that repo's CLAUDE.md. It
  doesn't copy the shared rules, so a shared rule changes in one place.

A new repo starts from [`starter/`](../starter/README.md).

## Dev workflow (every repo except `assistant`)

1. Work on a feature branch. Cloud sessions push their own `claude/…` branch on their own; that
   is allowed. Never push to `main`.
2. Open a PR with `gh api repos/<owner>/<repo>/pulls -f title=… -f head=<branch> -f base=main -f body=…`.
3. Wait for the repo's checks (below). When every check run on the PR's head commit has
   concluded `success`, the PR lands by the repo's merge level (next section). A failing, pending
   or missing check means no merge. A repo with no checks gets checks before it gets this
   workflow.
4. GitHub deletes the branch on merge ("Automatically delete head branches" is on in every repo).

## Merge levels

Each repo has a merge level, chosen by how much a merge to `main` can break. Its CLAUDE.md
says `Merge level: auto` or `Merge level: owner`, and its `.claude/settings.json` backs it up:

| Level | `.claude/settings.json` | What happens on green |
|---|---|---|
| **auto** | allows the exact merge command | Claude merges: `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=<repo's method> -f sha=<tested sha>` (`sha` pins the merge to the commit CI tested) |
| **owner** | denies `Bash(gh api *pulls/*/merge*)` and pushes to `main` | Claude sends the owner the PR link and says it's green; the owner merges in the GitHub app |

- Use **owner** where a merge deploys something that is hard to undo; **auto** where a bad
  merge is cheap to revert. An auto repo can list in its CLAUDE.md the changes that still wait
  for the owner's OK (workout-app and data-pipelines do).
- **owner** is a deny rule, not just a missing allow rule: in auto mode a missing allow rule
  doesn't guarantee a prompt, a deny rule holds in every mode.
- On the laptop, a repo with neither rule prompts on every merge; `cloud_audit.py` warns when the declared level
  and the rules disagree. Setting a repo's level, or moving it to auto, is the owner's decision.
- Repo rules don't apply in multi-repo sessions
  ([cloud rule 8](cloud-readiness.md#rules-for-every-repo)): there the CLAUDE.md line is the only
  guard.
- In cloud sessions allow rules don't load, whatever the number of repos, so there the CLAUDE.md
  line and the exact merge command next to it do that work. The allow rule only helps on the
  laptop. The owner level's deny rule does load in a one-repo cloud session.

**GitHub does not enforce any of this.** The owner's account is on GitHub Free, which allows no
rulesets or branch protection on private repos, so nothing on GitHub stops a push to `main` or a
merge with red CI. The rules above are followed by Claude, not enforced. Upgrading to GitHub Pro
would let a ruleset on `main` require the checks; the owner decided against it (2026-12-09).

## Checks per repo

The CI jobs a merge waits for. A new repo adds its row here:

| Repo | Workflow | Checks | Merge level |
|---|---|---|---|
| data-pipelines | `.github/workflows/pr.yml` | `check` (uv sync, ruff, pytest, `dp validate`, `dp docs --check`, `dbt parse`); `dbt-unit-tests` when it runs | auto, with exceptions in its CLAUDE.md (messages to people, raw data, runtime accounts and secrets, workflows): a merge redeploys the Cloud Run jobs and can rerun dbt |
| workout-app | `.github/workflows/deploy.yml` | `test` (on the PR; `deploy` runs only after the merge to `main`) | auto (its CLAUDE.md lists the changes that still wait for the owner) |
| install-dev-tools | `.github/workflows/checks.yml` | `check` (shell syntax, audit tests, self-audit) | auto |

## Exceptions

**assistant is the exception**: it is hq/ and memory filing, not code. Commits go straight to
`main` after `git pull --rebase`, as its CLAUDE.md says.
