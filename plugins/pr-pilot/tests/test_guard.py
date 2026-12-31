"""Tests for hooks/guard.py. Run: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

GUARD = os.path.join(os.path.dirname(__file__), "..", "hooks", "guard.py")


def run(command, cwd=None, tool="Bash"):
    event = {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd or tempfile.gettempdir()}
    r = subprocess.run([sys.executable, GUARD], input=json.dumps(event), capture_output=True, text=True)
    return r.returncode


class Attribution(unittest.TestCase):
    def test_blocks_claude_coauthor_in_commit(self):
        cmd = 'git commit -m "Fix null check\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"'
        self.assertEqual(run(cmd), 2)

    def test_blocks_heredoc_commit(self):
        cmd = "git commit -m \"$(cat <<'EOF'\nFix it\n\nCo-authored-by: Claude <noreply@anthropic.com>\nEOF\n)\""
        self.assertEqual(run(cmd), 2)

    def test_blocks_generated_with_claude_in_pr_body(self):
        self.assertEqual(run('gh pr create --title x --body "Done\n\n🤖 Generated with [Claude Code](https://claude.com)"'), 2)

    def test_blocks_attribution_inside_body_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("Fixed in abc123.\n\nGenerated with Claude Code")
        try:
            self.assertEqual(run(f"python3 pr_threads.py reply PRRT_1 --body-file {f.name}"), 2)
            self.assertEqual(run(f"git commit -F {f.name}"), 2)
        finally:
            os.unlink(f.name)

    def test_allows_normal_commit_and_reply(self):
        self.assertEqual(run('git -C /tmp/wt commit -m "Address review: keep latest record per record_name"'), 0)
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("Fixed in abc123: the retry now wraps the batch insert.")
        try:
            self.assertEqual(run(f"python3 pr_threads.py reply PRRT_1 --body-file {f.name}"), 0)
        finally:
            os.unlink(f.name)

    def test_ignores_word_claude_outside_writes(self):
        self.assertEqual(run("grep -r 'Co-Authored-By: Claude' ."), 0)


class Push(unittest.TestCase):
    def test_blocks_force(self):
        for cmd in ["git push -f origin HEAD:feat", "git push --force origin feat",
                    "git push --force-with-lease origin feat", "git push origin +HEAD:feat"]:
            self.assertEqual(run(cmd), 2, cmd)

    def test_blocks_main(self):
        for cmd in ["git push origin main", "git push origin HEAD:main", "git push origin HEAD:refs/heads/master",
                    "cd x && git push origin main"]:
            self.assertEqual(run(cmd), 2, cmd)

    def test_blocks_delete(self):
        self.assertEqual(run("git push origin --delete feat"), 2)
        self.assertEqual(run("git push origin :feat"), 2)

    def test_allows_pr_branch(self):
        self.assertEqual(run("git -C /tmp/wt push origin HEAD:ingestion/main-loader-fix"), 0)
        self.assertEqual(run("git push origin HEAD:feature/x"), 0)

    def test_blocks_bare_push_on_main(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", "-b", "main", d], check=True)
            self.assertEqual(run("git push", cwd=d), 2)
            subprocess.run(["git", "-C", d, "checkout", "-q", "-b", "feat"], check=True)
            self.assertEqual(run("git push", cwd=d), 0)


class Merge(unittest.TestCase):
    def test_blocks_merge(self):
        self.assertEqual(run("gh pr merge 1463 --squash"), 2)
        self.assertEqual(run("gh api -X PUT repos/o/r/pulls/12/merge"), 2)

    def test_allows_git_merge_of_main_into_branch(self):
        self.assertEqual(run("git merge origin/main"), 0)


class Other(unittest.TestCase):
    def test_non_bash_passes(self):
        self.assertEqual(run("git push --force", tool="Read"), 0)


if __name__ == "__main__":
    unittest.main()
