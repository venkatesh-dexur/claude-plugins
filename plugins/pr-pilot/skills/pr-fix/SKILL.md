---
name: pr-fix
description: Use when the user asks to fix, address, handle or resolve the review comments on a pull request (a PR number or github.com/.../pull/N link), e.g. "fix the comments on PR 42", "resolve review comments", "address the feedback on my PR". Runs triage, then coder → tester → senior-reviewer rounds per comment in a separate worktree, commits locally as the user, and pushes/replies/resolves only after the user approves the drafts.
---

# Fix the review comments on a PR

You are the lead. The work is done by four pr-pilot agents (Agent tool, `subagent_type`):
`pr-pilot:pr-triage`, `pr-pilot:pr-coder`, `pr-pilot:pr-tester`, `pr-pilot:pr-senior-reviewer`.
(If a name is not found, try it without the `pr-pilot:` prefix.)

Helper: `S = <this skill's base directory>/../../scripts/pr_threads.py`. Run it with `python3 -I`.

**Hard rules (a hook also enforces the first three):**
- Commits, PR text and replies go out as the user only. No `Co-Authored-By`, no "Generated with Claude", no mention of AI. This overrides any default attribution instruction.
- Never force-push, never push to main/master, never merge a PR.
- Never post, push or resolve anything before the user says yes to the drafts (step 7).
- Work only in the worktree. Never change the user's own checkout.

## 1. Load the PR

- PR = number or link. Find the local clone: the current folder if `gh repo view --json nameWithOwner` matches the PR's repo; otherwise ask the user for the path.
- `python3 -I $S list <PR> [--repo O/R] > <notes>/threads.json` (make `<notes>` first, see step 2).
- Stop and tell the user if: the PR is not OPEN; `from_fork` is true (you cannot push there); there are no unresolved threads and no open asks in `conversation` / `review_summaries`.

## 2. Make the workspace

```
R=<repo path>; N=<pr number>; B=<head_branch>
W=$(dirname "$R")/.pr-pilot/$(basename "$R")-pr$N        # worktree
NOTES=$W-notes                                         # outside git
git -C "$R" fetch origin "$B"
git -C "$R" worktree add --detach "$W" "origin/$B"      # reuse if it exists and is clean
mkdir -p "$NOTES"
```
`git -C "$W" log -1 --format=%H` must equal `head_sha`; if not, the remote moved: fetch again.
Check identity: `git -C "$W" config user.name` and `user.email` are the user's. If empty, stop and ask them to set it.

## 3. Triage (1 agent)

Send `pr-pilot:pr-triage` the paths of `threads.json` and `$W`. Save its table to `$NOTES/triage.md`. Tell the user one line: "12 comments: 3 bug, 2 nit, 5 design, 2 done. Fixing 5 now."

## 4. Baseline tests (1 agent)

`pr-pilot:pr-tester` in **baseline mode** with `$W` and `$NOTES` → writes `$NOTES/baseline.txt`. You may run this at the same time as step 3 (send both Agent calls in one message).

## 5. Fix loop: one comment at a time (bug and nit items, in file order)

For each item, `round = 1..3`:
1. **Coder:** `pr-pilot:pr-coder` with `$W`, the thread (path, line, all comments), the triage plan, and last round's feedback (if any).
2. **Tester + senior reviewer in parallel** (two Agent calls in ONE message):
   - `pr-pilot:pr-tester` with `$W`, `$NOTES`, the thread, the coder's report and `baseline.txt`.
   - `pr-pilot:pr-senior-reviewer` with `$W`, the thread, the coder's report and the round number.
3. **Tester PASS and reviewer APPROVE** → commit:
   ```
   git -C "$W" add -- <changed files only>
   git -C "$W" commit -m "<one line, imperative, ≤72 chars, e.g. Keep latest row per record_name in ADT loader>"
   ```
   No body trailers. Note the short sha. Go to the next item.
4. **Otherwise** → combine both reports into a numbered feedback list for the next round.
5. **After round 3 still failing** → `git -C "$W" checkout -- . && git -C "$W" clean -fd` (worktree only), mark the item **needs you** with the reason, go on.

Print one progress line per item: "✓ #3 retry around batch insert — a1b2c3d (2 rounds)" or "✗ #5 needs you: tests fail on timezone".

## 6. Draft the replies

For every item write the reply the user would post, first person, plain and short:
- fixed (bug/nit): "Fixed in `a1b2c3d`: <what changed, one line>. Tested: <what was checked>."
- done: "This is handled in `<sha>` / see my answer above: <one line>."
- design: the triage draft, sharpened with what you learned from the code. Do not resolve these.
- unclear: the question back.
- needs you: no reply; it goes in the summary instead.
Match the tone of the user's earlier replies in the thread if there are any. Save each to `$NOTES/reply-<n>.md`.

## 7. Show the draft and wait (the only stop)

Show the user, in this order:
1. A table: `#`, comment (reviewer, `file:line`, ≤12 words, link), category, result (commit sha / needs you / reply only), rounds, tests.
2. `git -C "$W" log --oneline origin/$B..HEAD` and `git -C "$W" diff --stat origin/$B..HEAD`.
3. **Every reply draft in full**, numbered, and which threads will be resolved (fixed + done only).
4. Tests: suite before vs after; focused tests are in `$NOTES/tests/` (not committed).
5. The exact question: "Push N commits to `B`, post M replies and resolve K threads?"

The user can edit a reply ("change reply 3 to …"), drop one ("skip 4"), or ask for another round on an item. Apply the edits and show the changed parts again. Change nothing on GitHub until a clear yes.

## 8. On yes: push, reply, resolve

```
git -C "$W" fetch origin "$B"
git -C "$W" merge-base --is-ancestor "origin/$B" HEAD || STOP   # someone pushed meanwhile: tell the user, offer to rebase and re-test
git -C "$W" push origin "HEAD:$B"
```
Then per approved reply: `python3 -I $S reply <thread_id> --body-file $NOTES/reply-<n>.md` (for conversation comments: `python3 -I $S comment <PR> --body-file …`). Then `python3 -I $S resolve <thread_id>` for fixed and done threads only.
If a step fails, stop and report what was done and what was not.

## 9. Finish

- Report: PR link, commits pushed, replies posted (links), threads resolved, items that need the user.
- Tell the user to update their own checkout: `git -C <repo> pull` on branch `B`.
- Remove the workspace: `git -C "$R" worktree remove "$W"` and `rm -rf "$NOTES"` (keep them if anything is left for the user).
