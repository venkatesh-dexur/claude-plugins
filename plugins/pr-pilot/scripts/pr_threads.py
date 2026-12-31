#!/usr/bin/env python3
"""pr-pilot GitHub helper. Uses the `gh` CLI (must be logged in).

  pr_threads.py mine                         your open PRs, with review state and unresolved counts
  pr_threads.py list PR [--repo O/R] [--all]  PR info + unresolved review threads + conversation comments (JSON)
  pr_threads.py reply THREAD_ID --body-file F reply inside a review thread
  pr_threads.py resolve THREAD_ID             mark a review thread resolved
  pr_threads.py comment PR --body-file F [--repo O/R]  post a normal PR comment

PR can be a number or a full https://github.com/OWNER/REPO/pull/N link.
"""
import argparse
import json
import re
import subprocess
import sys


def gh(args, input_text=None):
    result = subprocess.run(["gh", *args], input=input_text, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def graphql(query, **variables):
    args = ["api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        flag = "-F" if isinstance(value, int) else "-f"
        args += [flag, f"{key}={value}"]
    data = json.loads(gh(args))
    if data.get("errors"):
        sys.exit("GitHub error: " + "; ".join(e.get("message", "") for e in data["errors"]))
    return data["data"]


def parse_pr(pr, repo):
    match = re.match(r"https?://github\.com/([^/]+/[^/]+)/pull/(\d+)", pr)
    if match:
        return match.group(1), int(match.group(2))
    if not repo:
        repo = gh(["repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"]).strip()
    return repo, int(pr)


MINE = """
query {
  search(query: "is:pr is:open author:@me archived:false", type: ISSUE, first: 30) {
    nodes { ... on PullRequest {
      number title url isDraft updatedAt headRefName baseRefName reviewDecision mergeable
      repository { nameWithOwner }
      reviewThreads(first: 100) { nodes { isResolved } }
      commits(last: 1) { nodes { commit { statusCheckRollup { state } } } }
    } }
  }
}"""


def cmd_mine(_):
    rows = []
    for pr in graphql(MINE)["search"]["nodes"]:
        if not pr:
            continue
        threads = pr["reviewThreads"]["nodes"]
        rollup = (pr["commits"]["nodes"] or [{}])[0].get("commit", {}).get("statusCheckRollup") or {}
        rows.append({
            "repo": pr["repository"]["nameWithOwner"],
            "number": pr["number"],
            "title": pr["title"],
            "url": pr["url"],
            "draft": pr["isDraft"],
            "branch": pr["headRefName"],
            "base": pr["baseRefName"],
            "review": pr["reviewDecision"] or "NONE",
            "mergeable": pr["mergeable"],
            "checks": rollup.get("state", "NONE"),
            "unresolved": sum(1 for t in threads if not t["isResolved"]),
            "updated": pr["updatedAt"],
        })
    print(json.dumps(rows, indent=2))


PR_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number title url state isCrossRepository headRefName headRefOid baseRefName
      author { login }
      reviewThreads(first: 100) { nodes {
        id isResolved isOutdated path line originalLine
        comments(first: 50) { nodes { author { login } body url createdAt diffHunk } }
      } }
      reviews(first: 50) { nodes { author { login } state body url } }
      comments(first: 100) { nodes { id author { login } body url createdAt } }
    }
  }
}"""


def cmd_list(args):
    repo, number = parse_pr(args.pr, args.repo)
    owner, name = repo.split("/")
    pr = graphql(PR_QUERY, owner=owner, name=name, number=number)["repository"]["pullRequest"]
    me = pr["author"]["login"]
    threads = []
    for t in pr["reviewThreads"]["nodes"]:
        if t["isResolved"] and not args.all:
            continue
        comments = t["comments"]["nodes"]
        threads.append({
            "thread_id": t["id"],
            "resolved": t["isResolved"],
            "outdated": t["isOutdated"],
            "path": t["path"],
            "line": t["line"] or t["originalLine"],
            "diff_hunk": comments[0]["diffHunk"][-1200:] if comments else "",
            "comments": [{"author": c["author"]["login"] if c["author"] else "ghost",
                          "body": c["body"], "url": c["url"], "at": c["createdAt"]} for c in comments],
            "last_word_by_author": bool(comments) and (comments[-1]["author"] or {}).get("login") == me,
        })
    reviews = [{"author": r["author"]["login"] if r["author"] else "ghost", "state": r["state"],
                "body": r["body"], "url": r["url"]}
               for r in pr["reviews"]["nodes"] if r["body"].strip()]
    conversation = [{"comment_id": c["id"], "author": c["author"]["login"] if c["author"] else "ghost",
                     "body": c["body"], "url": c["url"], "at": c["createdAt"]}
                    for c in pr["comments"]["nodes"]]
    print(json.dumps({
        "repo": repo, "number": pr["number"], "title": pr["title"], "url": pr["url"],
        "state": pr["state"], "author": me, "from_fork": pr["isCrossRepository"],
        "head_branch": pr["headRefName"], "head_sha": pr["headRefOid"], "base_branch": pr["baseRefName"],
        "threads": threads, "review_summaries": reviews, "conversation": conversation,
    }, indent=2))


def read_body(path):
    with open(path, encoding="utf-8") as f:
        body = f.read().strip()
    if not body:
        sys.exit("empty reply body")
    return body


def cmd_reply(args):
    q = """mutation($id: ID!, $body: String!) {
      addPullRequestReviewThreadReply(input: {pullRequestReviewThreadId: $id, body: $body}) { comment { url } } }"""
    data = graphql(q, id=args.thread_id, body=read_body(args.body_file))
    print(data["addPullRequestReviewThreadReply"]["comment"]["url"])


def cmd_resolve(args):
    q = """mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }"""
    data = graphql(q, id=args.thread_id)
    print("resolved" if data["resolveReviewThread"]["thread"]["isResolved"] else "not resolved")


def cmd_comment(args):
    repo, number = parse_pr(args.pr, args.repo)
    print(gh(["pr", "comment", str(number), "--repo", repo, "--body-file", args.body_file]).strip())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mine").set_defaults(fn=cmd_mine)
    s = sub.add_parser("list"); s.add_argument("pr"); s.add_argument("--repo"); s.add_argument("--all", action="store_true"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("reply"); s.add_argument("thread_id"); s.add_argument("--body-file", required=True); s.set_defaults(fn=cmd_reply)
    s = sub.add_parser("resolve"); s.add_argument("thread_id"); s.set_defaults(fn=cmd_resolve)
    s = sub.add_parser("comment"); s.add_argument("pr"); s.add_argument("--repo"); s.add_argument("--body-file", required=True); s.set_defaults(fn=cmd_comment)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
