# install-dev-tools

Sets up the owner's development environment on a new machine (`install-dev-tools.sh`), holds the
global `claude/CLAUDE.md`, and holds the standards for all repos (`docs/repo-standards.md`), the
cloud readiness standard (`docs/cloud-readiness.md`) with its audit script (`cloud/`), and the
starter files for new repos (`starter/`; its CLAUDE.md is a template, not instructions for here).

## Landing work

Follow the dev workflow in `docs/repo-standards.md`: feature branch, PR with `gh api`, merge on
green. **Merge level: auto.** When every check run on the PR's head commit concluded `success`,
merge with this exact command, as its own command:
`gh api -X PUT repos/TylerGarrisonSmith/install-dev-tools/pulls/<n>/merge -f merge_method=merge -f sha=<tested sha>`

## Checks

`python3 -m unittest discover -s tests` and `python3 -I cloud/cloud_audit.py .` (CI runs both,
plus `bash -n` on the shell scripts).
