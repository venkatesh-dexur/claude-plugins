# pr-pilot design (approved 2026-12-31)

**Why:** review comments take hours to fix, test and answer, and the replies and commits must look like the author's own work.

**Goals:** see my PRs; fix bug and nit comments with coder → tester → senior-reviewer rounds (max 3); one local commit per comment as the user; draft every reply; push, reply and resolve after one yes; share with the team via a one-line install.

**Non-goals:** merging PRs; answering design questions automatically; CI setup.

**Anti-goals:** an AI co-author line anywhere; changes to the user's own checkout; anything posted without approval.

**Approaches considered:**
- A. Autonomous locally, one approval before anything leaves the laptop. **Chosen.**
- B. Fully automatic. Rejected: replies and pushes are visible to teammates.
- C. Prepare only and hand over commands. Rejected: too slow.

Also considered: a bare MCP tool. Rejected because it can't carry agents, skills or hooks. The GitHub MCP connector was failing, so the plugin uses the `gh` CLI instead.

**How:**
- Plugin = 2 skills, 4 agents, 1 PreToolUse hook and 1 helper script.
- Worktree in `../.pr-pilot/<repo>-pr<N>`, detached at `origin/<branch>`.
- Pushes `HEAD:<branch>` without force.
- Threads are read, replied to and resolved through the GitHub GraphQL API (`addPullRequestReviewThreadReply`, `resolveReviewThread`).
- Focused tests stay out of the commit, in the notes folder.

**Builder's calls:**
- The tester and senior reviewer run in parallel.
- Comments are handled one at a time, so each gets its own commit.
- The triage agent leans toward "design" when unsure.
- Locks apply in all sessions while the plugin is enabled.
