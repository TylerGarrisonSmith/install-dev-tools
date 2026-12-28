#!/usr/bin/env python3
"""Static cloud-session readiness audit for one repository (read-only).

Usage: python3 -I cloud_audit.py <repo-path>
Exit 1 if any FAIL, else 0. Checks only what is visible in the repo; the cloud
environment (setup script, allowlist, secrets) lives on claude.ai and can't be checked here.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

# Default allowlist suffixes (code.claude.com/docs/en/cloud-environments#default-allowed-domains), abridged.
ALLOWED = (
    "anthropic.com claude.ai claude.com github.com githubusercontent.com gitlab.com bitbucket.org "
    "docker.io docker.com gcr.io ghcr.io googleapis.com cloud.google.com accounts.google.com "
    "gcloud.google.com amazonaws.com npmjs.org npmjs.com yarnpkg.com jsr.io pypi.org pythonhosted.org "
    "pypa.io rubygems.org crates.io rust-lang.org rustup.rs golang.org pkg.go.dev maven.org gradle.org "
    "ubuntu.com launchpad.net nodejs.org json-schema.org schemastore.org modelcontextprotocol.io "
    "hashicorp.com anaconda.org anaconda.com apache.org microsoft.com azure.com"
).split()
NO_CLOUD_CREDENTIALS = ["gcloud", "bq", "firebase", "terraform", "aws", "az", "kubectl", "dbtf"]

out: list[tuple[str, str]] = []


def add(level: str, msg: str) -> None:
    out.append((level, msg))


def tracked(repo: Path) -> set[str]:
    r = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True)
    return set(r.stdout.split()) if r.returncode == 0 else set()


MERGE_RULE = re.compile(r"\bgh api\b.*pulls/.*merge")
LEVEL = re.compile(r"merge level:[\s*`]*(auto|owner)\b", re.IGNORECASE)


def check_merge_level(repo: Path, files: set[str]) -> None:
    """The level CLAUDE.md declares must be the one .claude/settings.json enforces:
    auto = an allow rule for the merge command, owner = a deny rule for it."""
    declared = None
    for f in ("CLAUDE.md", ".claude/CLAUDE.md"):
        if f in files:
            m = LEVEL.search((repo / f).read_text(errors="replace"))
            if m:
                declared = m.group(1).lower()
                break
    perms: dict = {}
    if ".claude/settings.json" in files:
        try:
            perms = json.loads((repo / ".claude/settings.json").read_text()).get("permissions") or {}
        except json.JSONDecodeError:
            pass
    allows = any(MERGE_RULE.search(r) for r in perms.get("allow") or [])
    denies = any(MERGE_RULE.search(r) for r in perms.get("deny") or [])
    if allows and denies:
        add("WARN", "merge command is both allowed and denied in .claude/settings.json (deny wins: level owner)")
    if declared is None:
        if allows or denies:
            add("WARN", "settings.json has a merge rule but CLAUDE.md declares no merge level (`Merge level: auto|owner`)")
    elif declared == "auto" and not allows:
        add("WARN", "merge level auto: .claude/settings.json has no allow rule for the merge command, so every merge prompts")
    elif declared == "owner" and not denies:
        add("WARN", "merge level owner: .claude/settings.json has no deny rule for the merge command (a missing allow rule doesn't stop auto mode)")


ON_KEY = re.compile(r"""^(?:on|'on'|"on")\s*:(.*)$""")
PR_EVENT = re.compile(r"""(?<![\w-])pull_request(?![\w-])""")


def runs_on_pull_request(workflow: str) -> bool:
    """True if the workflow's top-level `on:` names pull_request (scalar, list or mapping).
    A line scan, not a YAML parser: the audit uses only the standard library."""
    in_on = False
    indent = None  # of the events directly under `on:`
    for raw in workflow.splitlines():
        line = re.sub(r"(^|\s)#.*", "", raw).rstrip()
        if not line:
            continue
        m = ON_KEY.match(line)
        if m:
            in_on, indent = True, None
            if PR_EVENT.search(m.group(1)):
                return True
        elif in_on:
            depth = len(line) - len(line.lstrip())
            if depth == 0 and line[0] not in "-]}":
                in_on = False
                continue
            indent = depth if indent is None else indent
            if depth == indent and PR_EVENT.search(line.split(":")[0]):
                return True
    return False


def check_pr_workflow(repo: Path, files: set[str]) -> None:
    workflows = [f for f in files if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", f)]
    if not any(runs_on_pull_request((repo / f).read_text(errors="replace")) for f in workflows):
        add("WARN", "no GitHub Actions workflow runs on pull_request: PRs have no checks, so nothing may merge "
            "(docs/repo-standards.md; expected only where commits go straight to main)")


def main(repo: Path) -> int:
    files = tracked(repo)
    if not files:
        add("FAIL", "no tracked files (no commits?): a cloud session clones only what is committed")
    instr = [f for f in files if f.endswith("CLAUDE.md") or f == "AGENTS.md"
             or (f.startswith(".claude/") and f.endswith(".md"))]
    if not any(f in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md") for f in files):
        add("WARN", "no root CLAUDE.md/AGENTS.md committed")

    for f in sorted(instr):
        text = (repo / f).read_text(errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(r"(?<![\w.])(~/|/home/\w|/Users/\w|[A-Z]:\\\\)", line):
                add("WARN", f"{f}:{n}: machine-local path: {line.strip()[:110]}")
            for m in re.finditer(r"(?<![\w`])@(~?/[^\s`]+|\.\./[^\s`]+)", line):
                add("FAIL", f"{f}:{n}: @import outside the repo ({m.group(1)}) won't exist in the cloud")
            if re.search(r"\bgh (pr|issue|project)\b", line):
                add("WARN", f"{f}:{n}: `gh pr/issue` use GraphQL, which the cloud GitHub proxy rejects; use `gh api` REST")
            for tool in NO_CLOUD_CREDENTIALS:
                if re.search(rf"(^|[\s`(]){tool} [a-z-]", line):
                    add("INFO", f"{f}:{n}: `{tool}` has no credentials in the cloud (gcloud/bq are installed; the others aren't)")
                    break
            for url in re.findall(r"https?://[^\s)`'\"<>]+", line):
                host = urlparse(url).hostname or ""
                if host and not any(host == a or host.endswith("." + a) for a in ALLOWED):
                    add("INFO", f"{f}:{n}: {host} is not on the default allowlist (Limited network)")

    for local in ("CLAUDE.local.md", ".claude/settings.local.json"):
        if (repo / local).exists() and local not in files:
            add("WARN", f"{local} exists but isn't committed: its contents never reach a cloud session")

    sp = repo / ".claude/settings.json"
    if ".claude/settings.json" in files:
        try:
            s = json.loads(sp.read_text())
        except json.JSONDecodeError as e:
            add("FAIL", f".claude/settings.json is not valid JSON: {e}")
            s = {}
        if s.get("extraKnownMarketplaces"):
            add("FAIL", "extraKnownMarketplaces: cloud sessions don't add repo-declared marketplaces; vendor skills into .claude/skills/ or enable on claude.ai")
        if s.get("enabledPlugins"):
            add("WARN", "enabledPlugins: plugin may be missing in the cloud unless enabled on your claude.ai account")
        for k in ("NODE_EXTRA_CA_CERTS", "CLAUDE_CODE_CLIENT_CERT", "CLAUDE_CODE_CLIENT_KEY"):
            if k in (s.get("env") or {}):
                add("WARN", f"env.{k} is ignored in cloud sessions")
        for ev, groups in (s.get("hooks") or {}).items():
            for g in groups:
                for h in g.get("hooks", []):
                    cmd = h.get("command", "")
                    if re.search(r"(~/|/home/|/Users/)", cmd):
                        add("FAIL", f"hook {ev}: machine-local path in command: {cmd[:100]}")
                    if ev == "SessionStart" and "CLAUDE_CODE_REMOTE" not in cmd:
                        add("INFO", f"hook SessionStart runs locally and in the cloud (not gated on CLAUDE_CODE_REMOTE): {cmd[:80]}")
        if (s.get("permissions") or {}).get("deny"):
            add("INFO", "deny rules apply only in one-repo cloud sessions, not multi-repo sessions or project threads; back them with server-side controls")
    check_merge_level(repo, files)
    if files:
        check_pr_workflow(repo, files)

    if (repo / ".claude/settings.local.json").exists():
        try:
            loc = json.loads((repo / ".claude/settings.local.json").read_text())
            committed: set[str] = set()
            if ".claude/settings.json" in files:
                try:
                    committed = set((json.loads(sp.read_text()).get("permissions") or {}).get("deny") or [])
                except json.JSONDecodeError:
                    pass
            only_local = [r for r in (loc.get("permissions") or {}).get("deny") or [] if r not in committed]
            if only_local:
                add("WARN", "deny rules live only in settings.local.json (no guardrail in the cloud): "
                    + ", ".join(only_local[:5]) + (" …" if len(only_local) > 5 else ""))
        except json.JSONDecodeError:
            pass

    if ".mcp.json" in files:
        m = json.loads((repo / ".mcp.json").read_text()).get("mcpServers", {})
        for name, cfg in m.items():
            if re.search(r"(~/|/home/|/Users/)", json.dumps(cfg)):
                add("FAIL", f".mcp.json {name}: machine-local path")
            add("INFO", f".mcp.json {name}: loads in one-repo sessions only, not project threads")

    for level, msg in out:
        print(f"{level:4} {msg}")
    print(f"-- {sum(l == 'FAIL' for l, _ in out)} FAIL, {sum(l == 'WARN' for l, _ in out)} WARN, "
          f"{sum(l == 'INFO' for l, _ in out)} INFO")
    return 1 if any(l == "FAIL" for l, _ in out) else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
