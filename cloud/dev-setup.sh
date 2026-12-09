#!/bin/bash
# Setup script for the `dev` cloud environment (claude.ai/code -> environment -> Setup script).
# Paste this one line there, so this file stays the only copy:
#   curl -fsSL https://raw.githubusercontent.com/TylerGarrisonSmith/install-dev-tools/main/cloud/dev-setup.sh | bash
#
# Runs as root before Claude Code starts; the result is cached about 7 days. It must exit 0, so
# a failed step prints a warning and the session starts without it. No secrets here: anyone who
# uses the environment can read its setup script.

SRC=https://raw.githubusercontent.com/TylerGarrisonSmith/install-dev-tools/main

# The owner's global instructions, the same file install-dev-tools.sh copies on a laptop.
mkdir -p "$HOME/.claude"
if curl -fsSL "$SRC/claude/CLAUDE.md" -o "$HOME/.claude/CLAUDE.md.tmp"; then
  mv "$HOME/.claude/CLAUDE.md.tmp" "$HOME/.claude/CLAUDE.md"
  echo "dev-setup: wrote $HOME/.claude/CLAUDE.md"
else
  rm -f "$HOME/.claude/CLAUDE.md.tmp"
  echo "dev-setup: WARNING could not fetch claude/CLAUDE.md; global instructions are missing"
fi

exit 0
