"""Tests for cloud/cloud_audit.py, run as a command against throwaway git repos.

python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cloud" / "cloud_audit.py"


def make_repo(root: Path, files: dict[str, str], commit: bool = True) -> Path:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if commit and files:
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "init"], check=True)
    return root


def audit(repo: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(repo)], capture_output=True, text=True)
    return r.returncode, r.stdout


class CloudAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_clean_repo_passes(self) -> None:
        code, out = audit(make_repo(self.root, {
            "CLAUDE.md": "# Rules\nRun `uv run pytest`.\n", ".github/workflows/checks.yml": "on: pull_request\n"}))
        self.assertEqual(code, 0, out)
        self.assertIn("0 FAIL, 0 WARN", out)

    def test_repo_without_commits_fails(self) -> None:
        code, out = audit(make_repo(self.root, {"CLAUDE.md": "x\n"}, commit=False))
        self.assertEqual(code, 1)
        self.assertIn("no tracked files", out)

    def test_import_outside_repo_fails(self) -> None:
        code, out = audit(make_repo(self.root, {"CLAUDE.md": "See @~/notes/rules.md\n"}))
        self.assertEqual(code, 1)
        self.assertIn("@import outside the repo", out)

    def test_repo_marketplace_fails(self) -> None:
        settings = json.dumps({"extraKnownMarketplaces": {"m": {"source": {"source": "github", "repo": "o/r"}}}})
        code, out = audit(make_repo(self.root, {"CLAUDE.md": "x\n", ".claude/settings.json": settings}))
        self.assertEqual(code, 1)
        self.assertIn("extraKnownMarketplaces", out)

    def test_hook_with_home_path_fails(self) -> None:
        hook = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "bash ~/x.sh"}]}]}}
        code, out = audit(make_repo(self.root, {"CLAUDE.md": "x\n", ".claude/settings.json": json.dumps(hook)}))
        self.assertEqual(code, 1)
        self.assertIn("machine-local path in command", out)

    def test_gh_pr_warns_without_failing(self) -> None:
        code, out = audit(make_repo(self.root, {"CLAUDE.md": "Open it with gh pr create.\n"}))
        self.assertEqual(code, 0)
        self.assertIn("WARN", out)
        self.assertIn("GraphQL", out)

    def test_deny_rules_only_in_local_settings_warn(self) -> None:
        repo = make_repo(self.root, {"CLAUDE.md": "x\n"})
        (repo / ".claude").mkdir()
        (repo / ".claude/settings.local.json").write_text(json.dumps({"permissions": {"deny": ["Bash(bq rm*)"]}}))
        code, out = audit(repo)
        self.assertEqual(code, 0)
        self.assertIn("deny rules live only in settings.local.json", out)

    def test_local_deny_rules_also_committed_do_not_warn(self) -> None:
        perms = json.dumps({"permissions": {"deny": ["Bash(bq rm*)"]}})
        repo = make_repo(self.root, {"CLAUDE.md": "x\n", ".claude/settings.json": perms})
        (repo / ".claude/settings.local.json").write_text(perms)
        code, out = audit(repo)
        self.assertEqual(code, 0)
        self.assertNotIn("deny rules live only in settings.local.json", out)

    def test_local_deny_rule_missing_from_committed_warns(self) -> None:
        committed = json.dumps({"permissions": {"deny": ["Bash(bq rm*)"]}})
        repo = make_repo(self.root, {"CLAUDE.md": "x\n", ".claude/settings.json": committed})
        local = json.dumps({"permissions": {"deny": ["Bash(bq rm*)", "Bash(gcloud * deploy*)"]}})
        (repo / ".claude/settings.local.json").write_text(local)
        code, out = audit(repo)
        self.assertIn("Bash(gcloud * deploy*)", out)


    # Merge levels: CLAUDE.md declares one; .claude/settings.json enforces it.
    MERGE = "Bash(gh api -X PUT repos/o/r/pulls/*/merge *)"

    def merge_audit(self, claude_md: str, allow=(), deny=()) -> str:
        perms = json.dumps({"permissions": {"allow": list(allow), "deny": list(deny)}})
        return audit(make_repo(self.root, {"CLAUDE.md": claude_md, ".claude/settings.json": perms}))[1]

    def test_auto_level_with_allow_rule_is_quiet(self) -> None:
        out = self.merge_audit("Merge level: auto\n", allow=[self.MERGE])
        self.assertNotIn("merge level", out.lower())

    def test_owner_level_with_deny_rule_is_quiet(self) -> None:
        out = self.merge_audit("**Merge level: owner**\n", deny=["Bash(gh api *pulls/*/merge*)"])
        self.assertNotIn("merge level", out.lower())

    def test_owner_level_without_deny_rule_warns(self) -> None:
        out = self.merge_audit("Merge level: owner\n")
        self.assertIn("WARN", out)
        self.assertIn("merge level owner", out.lower())

    def test_auto_level_without_allow_rule_warns(self) -> None:
        out = self.merge_audit("Merge level: auto\n")
        self.assertIn("merge level auto", out.lower())

    def test_merge_rule_without_declared_level_warns(self) -> None:
        out = self.merge_audit("x\n", allow=[self.MERGE])
        self.assertIn("no merge level", out.lower())

    def test_allow_and_deny_merge_rules_warn(self) -> None:
        out = self.merge_audit("Merge level: auto\n", allow=[self.MERGE], deny=["Bash(gh api *pulls/*/merge*)"])
        self.assertIn("deny wins", out.lower())

    def test_repo_without_merge_rules_or_level_is_quiet(self) -> None:
        out = self.merge_audit("x\n")
        self.assertNotIn("merge level", out.lower())

    # A repo whose PRs get no checks can't merge anything.
    NO_PR = "no GitHub Actions workflow runs on pull_request"

    def workflow_audit(self, text: str, path: str = ".github/workflows/checks.yml") -> str:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = audit(make_repo(Path(tmp) / "repo", {"CLAUDE.md": "x\n", path: text}))
        self.assertEqual(code, 0, out)
        return out

    def test_pull_request_workflow_is_quiet(self) -> None:
        for text in (
            "on: pull_request\n",
            "on: [push, pull_request]\n",
            "on:\n  - push\n  - pull_request\n",
            "on:\n- pull_request\njobs: {}\n",
            "on:\n  push:\n    branches: [main]\n\n  # PRs\n  pull_request:\n    branches: [main]\n",
            "'on':\n  pull_request: {}\n",
            "on: [\n  push,\n  pull_request\n]\n",
        ):
            with self.subTest(text):
                self.assertNotIn(self.NO_PR, self.workflow_audit(text))

    def test_workflows_without_pull_request_warn(self) -> None:
        for text in (
            "on: push\n",
            "on:\n  pull_request_target:\n",
            "on: push  # not pull_request\n",
            "on:\n  push:\n    branches: [pull_request]\n",
            "on: push\njobs:\n  a:\n    if: github.event_name == 'pull_request'\n",
        ):
            with self.subTest(text):
                self.assertIn(self.NO_PR, self.workflow_audit(text))

    def test_repo_without_workflows_warns(self) -> None:
        self.assertIn(self.NO_PR, self.workflow_audit("x\n", "README.md"))

    def test_workflow_outside_the_workflows_folder_warns(self) -> None:
        self.assertIn(self.NO_PR, self.workflow_audit("on: pull_request\n", "starter/.github/workflows/checks.yml"))


class StarterTest(unittest.TestCase):
    """The starter's guard step must stay red until CLAUDE.md is filled in."""

    STARTER = SCRIPT.parent.parent / "starter"

    def run_steps(self, claude_md: str) -> list[int]:
        """Exit code of each `run: |` step in the starter workflow."""
        text = (self.STARTER / ".github/workflows/checks.yml").read_text()
        blocks = re.findall(r"^( +)run: \|\n((?:\1  .*\n|\n)+)", text, re.MULTILINE)
        self.assertEqual(len(blocks), 2)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "CLAUDE.md").write_text(claude_md)
            return [subprocess.run(["bash", "-e", "-c", textwrap.dedent(body)], cwd=tmp, capture_output=True).returncode
                    for _, body in blocks]

    def test_unfitted_starter_fails_every_step(self) -> None:
        self.assertEqual(self.run_steps((self.STARTER / "CLAUDE.md").read_text()), [1, 1])

    def test_filled_in_claude_md_still_needs_real_checks(self) -> None:
        self.assertEqual(self.run_steps("# app\n\nMerge level: owner\n"), [0, 1])


if __name__ == "__main__":
    unittest.main()
