# Starting a new repo

The rules are in [docs/repo-standards.md](../docs/repo-standards.md). These files hold only what
differs per repo, and their CI stays red until they are filled in.

1. Copy `CLAUDE.md` and `.github/` to the root of the new repo (not this README).
2. Fill in every `FILL-IN` in `CLAUDE.md`. The owner picks the merge level. Don't copy shared
   rules into it.
3. In `.github/workflows/checks.yml`, replace the placeholder step with the repo's real checks.
   Keep the job name `check`.
4. Add `.claude/settings.json` with the rules for the merge level
   ([Merge levels](../docs/repo-standards.md#merge-levels)): **auto** allows the merge command,
   **owner** denies it. For auto, also put the exact merge command in `CLAUDE.md`, because allow
   rules don't load in cloud sessions.
5. On GitHub, turn on "Automatically delete head branches".
6. Open the first PR and see `check` run and pass on it.
7. Add the repo's row to [Checks per repo](../docs/repo-standards.md#checks-per-repo).
8. From this repo, run `python3 -I cloud/cloud_audit.py <path to the new repo>` and fix every FAIL
   and WARN.
