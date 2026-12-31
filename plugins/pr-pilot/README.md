# pr-pilot

Fix your GitHub PR review comments with a small team of AI agents, without losing control.

## What it does

- **`/pr-pilot:prs`**: shows your open PRs, with review state, unresolved comments and checks.
- **`/pr-pilot:pr-fix <PR>`**: reads every unresolved comment and sorts it (bug, nit, design, done, unclear). For each bug or nit:
  1. a **coder** agent fixes it in a separate copy of the repo (your folder is not touched);
  2. a **tester** agent writes a focused test and runs your test suite;
  3. a **senior reviewer** agent checks the fix.
  This repeats for up to 3 rounds, then it commits **as you**, one commit per comment.
- **It shows you everything first:** commits, diff and every reply draft. Push, replies and resolving threads happen only after you say yes.
- **Design questions are never "fixed".** You get a draft reply to edit.

## Safety locks (a hook, so the AI cannot skip them)

- No `Co-Authored-By: Claude` or "Generated with Claude" in commits, PR text or replies.
- No force push, no push to main/master, no deleting remote branches.
- No merging PRs.

These locks apply in every Claude Code session while the plugin is enabled.

## Example

```
> /pr-pilot:pr-fix 42

12 comments: 3 bug, 2 nit, 5 design, 2 done. Fixing 5 now.
✓ #1 handle empty input in parser       a1b2c3d (1 round)
✓ #2 retry around batch insert          e4f5a6b (2 rounds)
✗ #5 needs you: tests fail on timezone
...
Push 4 commits to feature/login, post 9 replies and resolve 6 threads?
> yes, but change reply 3 to "Keeping it as is, see the design doc"
```

## Install

```
/plugin marketplace add venkatesh-dexur/claude-plugins
/plugin install pr-pilot@dexur-plugins
```
Or from a terminal: `claude plugin marketplace add venkatesh-dexur/claude-plugins && claude plugin install pr-pilot@dexur-plugins`.

Needs: `gh` CLI logged in (`gh auth login`), `git` with your name and email set, `python3`.

Update later: `claude plugin marketplace update dexur-plugins && claude plugin update pr-pilot@dexur-plugins`.

## Files

```
agents/   pr-triage, pr-coder, pr-tester, pr-senior-reviewer
skills/   prs, pr-fix
hooks/    guard.py (the safety locks) + hooks.json
scripts/  pr_threads.py (GitHub: list PRs, threads, reply, resolve)
tests/    python3 -m unittest discover -s tests
```
