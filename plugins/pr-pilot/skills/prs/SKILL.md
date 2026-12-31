---
name: prs
description: Use when the user asks to see their pull requests ("my PRs", "show my PRs", "what needs my attention on GitHub", "which PRs have review comments"). Lists open PRs with review state, checks and unresolved comment counts. Read-only.
---

# My pull requests

The helper script is `scripts/pr_threads.py` in this plugin: two folders up from this skill's base directory (`<base>/../../scripts/pr_threads.py`).

1. Run `python3 -I <script> mine`. It needs the `gh` CLI logged in; if it says not logged in, tell the user to run `! gh auth login`.
2. Show a table, most urgent first (changes requested, then unresolved comments, then failing checks, then the rest):

| PR | Title | Review | Unresolved | Checks | Updated |
|---|---|---|---|---|---|

   - PR as a markdown link `[repo#number](url)`; mark drafts.
   - Updated as "3 days ago".
3. Under the table, one line per PR that needs action, e.g. "#1362: 4 unresolved comments → `/pr-pilot:pr-fix 1362`".

Change nothing.
