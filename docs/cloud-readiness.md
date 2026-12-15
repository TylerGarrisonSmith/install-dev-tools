# Cloud readiness standard

How the owner's repos work in Anthropic-hosted Claude Code cloud sessions: claude.ai/code, the
phone's Code tab, `claude --cloud`, and cloud scheduled tasks (routines). A cloud session is
another machine: it starts from a fresh clone of the repo on an Ubuntu VM, and nothing from the
laptop's `~/.claude/` is there unless the environment's setup script puts it there.

Decided with the owner on 2026-12-09. The research behind it, with sources from the Claude Code
docs (code.claude.com/docs/en/cloud-environments and neighbours), is in the assistant repo:
`hq/tech/notes/cloud-session-readiness/report.md`.

Repos in scope: `assistant`, `data-pipelines`, `workout-app`. This repo holds the standard.

## Environments

Two cloud environments on claude.ai (claude.ai/code -> environment settings):

| Environment | Used by | Setup script | Network |
|---|---|---|---|
| `assistant` | the assistant repo and its routines | none | Full (owner's choice, 2026-12-14); network secret for the budget-events host |
| `dev` | data-pipelines, workout-app | `curl -fsSL https://raw.githubusercontent.com/TylerGarrisonSmith/install-dev-tools/main/cloud/dev-setup.sh \| bash` | Full (owner's choice, 2026-12-14) |

- `dev` installs the global `claude/CLAUDE.md` from this repo, so a code session on the phone
  follows the same rules as on the laptop. Edit `claude/CLAUDE.md` here; both pick it up (the
  cloud within about 7 days, when the environment cache is rebuilt).
- `assistant` has no setup script on purpose: only the assistant's own CLAUDE.md applies, so the
  routines can't be pulled off course by rules written for code work.
- `assistant` reads inbox, calendar and Notion text with full network access, so its guard against
  instructions hidden in that text is the assistant's CLAUDE.md rule that such text is data, not
  instructions, plus the server-side blocks in rule 8.
- Never put a secret in a setup script or an environment variable: anyone who uses the
  environment can read them. Use a network secret (the proxy adds the header).

## Rules for every repo

1. **Everything Claude needs is committed**: CLAUDE.md, `.claude/skills/`, `.claude/agents/`,
   `.claude/commands/`, `.claude/settings.json`, `.mcp.json`. Nothing that matters lives only in
   `~/.claude/`, `.claude/settings.local.json`, `CLAUDE.local.md` or auto memory: none of those
   reach the cloud. A rule learned in auto memory that should hold everywhere goes into CLAUDE.md.
2. **No machine-local paths or imports** in instructions, skills, hooks or `.mcp.json`: no `~/…`,
   `/home/…`, `@~/…`, sibling checkouts. Hooks use `"$CLAUDE_PROJECT_DIR"`.
3. **Plugins**: every plugin enabled on the laptop (`claude/plugins.txt`) is also enabled at
   claude.ai/customize/plugins. Repo settings can't bring a marketplace into the cloud, so no repo
   uses `extraKnownMarketplaces`; third-party skills a repo depends on are vendored into
   `.claude/skills/` with their license and pinned commit.
4. **Checks run in a bare VM or skip loudly.** Tools come from the image (Python 3.13, uv, Node,
   Java, Go, git, gh, jq, and `gcloud`/`bq` binaries) or a SessionStart hook gated on
   `CLAUDE_CODE_REMOTE=true` with matcher `startup|resume` and a hash guard. There are no Google
   credentials and no `firebase` login in the cloud: `gcloud` and `bq` are installed but can't
   reach anything, so anything needing them is local-only and says so.
5. **CLAUDE.md has a "Cloud sessions" section**: what's missing there, what replaces it (the
   BigQuery connector's `execute_sql_readonly` for reads), and what is local-only.
6. **GitHub through `gh api` (REST) only.** The cloud's GitHub proxy rejects GraphQL, so `gh pr`
   and `gh issue` fail.
7. **Hosts outside the default allowlist** a repo needs are listed in its cloud section, so they
   can be allowed if an environment is ever limited (both are Full today).
8. **Deny rules are not a security boundary.** Repo permission rules apply only in a one-repo
   session (not multi-repo sessions or project threads), so anything dangerous is also blocked on
   the server: connector tools set to Blocked on claude.ai (BigQuery `execute_sql` and
   `cancel_job` are), read-only service accounts.
9. **Routines that use connectors** have each connector tool approved on the routine and are run
   once unattended, reading the transcript: a run shows Succeeded even when tools were missing.

## Dev workflow (data-pipelines, workout-app, this repo)

1. Work on a feature branch. Cloud sessions push their own `claude/…` branch on their own; that
   is allowed. Never push to `main`.
2. Open a PR with `gh api repos/<owner>/<repo>/pulls -f title=… -f head=<branch> -f base=main -f body=…`.
3. Wait for the repo's checks (below). When every check run on the PR's head commit has
   concluded `success`, the PR lands by the repo's merge level (next section). A failing, pending
   or missing check means no merge. A repo with no checks gets checks before it gets this
   workflow.
4. GitHub deletes the branch on merge ("Automatically delete head branches" is on in every repo).

### Merge levels

Each dev repo has a merge level, chosen by how much a merge to `main` can break. Its CLAUDE.md
says `Merge level: auto` or `Merge level: owner`, and its `.claude/settings.json` enforces it:

| Level | `.claude/settings.json` | What happens on green |
|---|---|---|
| **auto** | allows the exact merge command | Claude merges: `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=<repo's method> -f sha=<tested sha>` (`sha` pins the merge to the commit CI tested) |
| **owner** | denies `Bash(gh api *pulls/*/merge*)` and pushes to `main` | Claude sends the owner the PR link and says it's green; the owner merges in the GitHub app |

- Use **owner** where a merge deploys something that is hard to undo; **auto** where a bad
  merge is cheap to revert. An auto repo can list in its CLAUDE.md the changes that still wait
  for the owner's OK (workout-app and data-pipelines do).
- **owner** is a deny rule, not just a missing allow rule: in auto mode a missing allow rule
  doesn't guarantee a prompt, a deny rule holds in every mode.
- A repo with neither rule prompts on every merge; `cloud_audit.py` warns when the declared level
  and the rules disagree. Setting a repo's level, or moving it to auto, is the owner's decision.
- Repo rules don't apply in multi-repo sessions (rule 8): there the CLAUDE.md line is the only
  guard.

**GitHub does not enforce any of this.** The owner's account is on GitHub Free, which allows no
rulesets or branch protection on private repos, so nothing on GitHub stops a push to `main` or a
merge with red CI. The rules above are followed by Claude, not enforced. Upgrading to GitHub Pro
would let a ruleset on `main` require the checks; the owner decided against it (2026-12-09).

Checks per repo (the CI jobs a merge waits for):

| Repo | Workflow | Checks | Merge level |
|---|---|---|---|
| data-pipelines | `.github/workflows/pr.yml` | `check` (uv sync, ruff, pytest, `dp validate`, `dp docs --check`, `dbt parse`); `dbt-unit-tests` when it runs | auto, with exceptions in its CLAUDE.md (messages to people, raw data, runtime accounts and secrets, workflows): a merge redeploys the Cloud Run jobs and can rerun dbt |
| workout-app | `.github/workflows/deploy.yml` | `test` (on the PR; `deploy` runs only after the merge to `main`) | auto (its CLAUDE.md lists the changes that still wait for the owner) |
| install-dev-tools | `.github/workflows/checks.yml` | `check` (shell syntax, audit tests, self-audit) | auto |

**assistant is the exception**: it is hq/ and memory filing, not code. Commits go straight to
`main` after `git pull --rebase`, as its CLAUDE.md says.

## Facts from a real session (2026-12-10, `assistant` environment)

- Runs as `root`, `HOME=/root`, repo at `/home/user/<repo>`, clock UTC (`TZ` unset).
- Python 3.13 in the image; uv downloads other versions (a repo's `.python-version`).
- WebFetch obeys the environment's allowlist, like Bash (`ENOTFOUND` for a blocked host).
- Connector tool names have no `claude_ai_` prefix in the cloud (`mcp__BigQuery_data-pipelines__…`,
  `mcp__Google_Calendar__…`, `mcp__Notion__…`); locally they do (`mcp__claude_ai_…`). Permission
  rules must use the name of the surface they're meant for.
- A connector tool set to Blocked on claude.ai isn't offered in the session at all.
- The claude.ai account's personal preferences (Settings > Your Claude > Instructions) are
  injected into the session's system prompt as `<user_preferences>`, so they reach Claude Code
  in the cloud. Keep them compatible with the repos' CLAUDE.md files.

## Checking a repo

- **Static**: `python3 -I cloud/cloud_audit.py <repo>` reads tracked files only and exits 1 on any
  FAIL (outside imports, repo marketplaces, hooks with home paths, no commits). WARN and INFO
  lines are things to look at, not failures. Tests: `python3 -m unittest discover -s tests`.
- **Real**: after any change to an environment, start one cloud session on a repo that uses it and
  ask it to run `/context` and every command in the repo's checks, and to list its skills and MCP
  tools. Pass = checks green or skipped with a reason, `~/.claude/CLAUDE.md` loaded in `dev` (and
  not in `assistant`), repo skills listed.
