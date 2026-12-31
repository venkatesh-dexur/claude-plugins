#!/usr/bin/env python3
"""pr-pilot safety lock (PreToolUse hook on Bash). Claude cannot skip it.

Blocks (exit code 2, reason on stderr):
  1. AI attribution in commits, PR text or replies (Co-Authored-By: Claude, "Generated with Claude", anthropic noreply)
  2. force push, and deleting a remote branch
  3. pushing to main / master
  4. merging a pull request
Everything else passes (exit 0).
"""
import json
import os
import re
import shlex
import subprocess
import sys

ATTRIBUTION = re.compile(
    r"co-authored-by:[^\n]*(claude|anthropic)"
    r"|generated (with|by) \[?claude"
    r"|noreply@anthropic\.com"
    r"|🤖 generated",
    re.IGNORECASE,
)
PROTECTED = {"main", "master"}
FILE_FLAG = re.compile(r"(?:^|\s)(?:-F|--file|--body-file)(?:\s+|=)(\"[^\"]+\"|'[^']+'|\S+)")


def block(reason):
    print(f"pr-pilot blocked this command: {reason}", file=sys.stderr)
    sys.exit(2)


def segments(command):
    """Split a shell line into simple commands (good enough for checks)."""
    return [s.strip() for s in re.split(r"&&|\|\||;|\n|\|", command) if s.strip()]


def tokens(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def referenced_files_text(command, cwd):
    text = ""
    for raw in FILE_FLAG.findall(command):
        path = os.path.expanduser(raw.strip("\"'"))
        if path == "-":
            continue
        path = path if os.path.isabs(path) else os.path.join(cwd, path)
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                text += "\n" + f.read(200_000)
        except OSError:
            pass
    return text


def writes_text(command):
    return bool(re.search(
        r"\bgit\b[^\n]*\bcommit\b|\bgh\s+(pr|issue|api)\b|pr_threads\.py\s+(reply|comment)",
        command))


def current_branch(repo_dir):
    try:
        out = subprocess.run(["git", "-C", repo_dir, "symbolic-ref", "--short", "-q", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip()
    except Exception:
        return ""


def check_push(tok, cwd):
    i = tok.index("push")
    repo_dir = cwd
    if "-C" in tok[:i]:
        repo_dir = os.path.join(cwd, tok[tok.index("-C") + 1])
    args = tok[i + 1:]
    flags = [a for a in args if a.startswith("-")]
    if any(f in ("-f", "--force", "--force-with-lease", "--force-if-includes", "--mirror")
           or f.startswith("--force") for f in flags):
        block("force push is not allowed")
    if any(f in ("-d", "--delete") for f in flags):
        block("deleting a remote branch is not allowed")
    positional = [a for a in args if not a.startswith("-")]
    refspecs = positional[1:]  # first positional is the remote
    for ref in refspecs:
        if ref.startswith("+"):
            block("force push (+refspec) is not allowed")
        if ref.startswith(":"):
            block("deleting a remote branch is not allowed")
        dest = ref.split(":")[-1].replace("refs/heads/", "")
        if dest in PROTECTED or (dest == "HEAD" and current_branch(repo_dir) in PROTECTED):
            block(f"pushing to {dest} is not allowed; push to the PR branch")
    if not refspecs and current_branch(repo_dir) in PROTECTED:
        block("you are on main/master; push to the PR branch instead")


def main():
    try:
        event = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if event.get("tool_name") != "Bash":
        sys.exit(0)
    command = (event.get("tool_input") or {}).get("command", "")
    cwd = event.get("cwd") or os.getcwd()

    if writes_text(command):
        if ATTRIBUTION.search(command + referenced_files_text(command, cwd)):
            block("remove the AI attribution line (Co-Authored-By / Generated with Claude); "
                  "commits and replies go out as the user only")

    for seg in segments(command):
        tok = tokens(seg)
        if not tok:
            continue
        if "git" in tok and "push" in tok:
            check_push(tok, cwd)
        if tok[:3] == ["gh", "pr", "merge"]:
            block("merging pull requests is not allowed; the user merges")
        if tok[:2] == ["gh", "api"] and (re.search(r"/pulls/\d+/merge\b", seg) or "mergePullRequest" in seg):
            block("merging pull requests is not allowed; the user merges")
    sys.exit(0)


if __name__ == "__main__":
    main()
