import hashlib
import re
from datetime import datetime, timezone, timedelta

from .github_api import GitHubAPI
from .store import Store
from .telegram import send_telegram
from .config import repositories

CLAIM_RE = re.compile(
    r"\b(i(?:'| a)m taking this|i(?:'| a)m working on this|"
    r"i(?:'| a)ll work on this|i(?:'| a)ll take this|"
    r"working on this|working on it|please assign me|"
    r"can you assign me|assign this to me|i can take this|"
    r"i(?:'| a)m looking into this|i(?:'| a)ll investigate)\b",
    re.IGNORECASE,
)

def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def fingerprint(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()

def pr_mentions_issue(pr, number):
    text = " ".join([
        pr.get("title", ""),
        pr.get("body") or "",
        pr.get("head", {}).get("ref", ""),
    ])
    # Conservative matching: explicit #number, owner/repo#number, or closing keywords.
    return bool(re.search(rf"(?<!\w)(?:#|issues/){number}\b", text, re.I))

def claim_comments(api, repo, number):
    claims = []
    try:
        comments = api.comments(repo, number)
    except Exception as exc:
        print(f"Could not inspect comments for {repo}#{number}: {exc}")
        return claims
    for comment in comments:
        body = comment.get("body") or ""
        if CLAIM_RE.search(body):
            claims.append({
                "user": (comment.get("user") or {}).get("login", "unknown"),
                "url": comment.get("html_url", ""),
                "excerpt": " ".join(body.split())[:240],
            })
    return claims

def format_new_issue(repo, issue, prs, claims):
    number = issue["number"]
    matched_prs = [p for p in prs if pr_mentions_issue(p, number)]
    lines = [
        f"🆕 IssueRadar: new issue in {repo}",
        f"#{number} — {issue['title']}",
        issue["html_url"],
        f"Created: {issue['created_at']}",
        f"Assignee: {(issue.get('assignee') or {}).get('login', 'none')}",
        f"Labels: {', '.join(x['name'] for x in issue.get('labels', [])) or 'none'}",
    ]
    if matched_prs:
        lines.append("⚠️ Possible related open PR(s):")
        lines.extend(f"• {p['html_url']} — {p['title']}" for p in matched_prs[:3])
    else:
        lines.append("Open PR reference check: no explicit matching reference found.")
    if claims:
        lines.append("⚠️ Possible claim comments (heuristic; review manually):")
        lines.extend(f"• @{c['user']}: {c['excerpt']} ({c['url']})" for c in claims[:3])
    else:
        lines.append("Claim-comment scan: no matching phrase found.")
    lines.append("Before starting: recheck comments, branches, PRs, and contribution guidelines.")
    return "\n".join(lines)

def run():
    api = GitHubAPI()
    store = Store()
    repos = repositories()
    print(f"IssueRadar scanning {len(repos)} repositories at {now_iso()}")

    for repo in repos:
        try:
            issues = api.open_issues(repo)
            prs = api.open_pulls(repo)
        except Exception as exc:
            print(f"[ERROR] {repo}: {exc}")
            continue

        # On first run per repository, establish a baseline without flooding Telegram.
        first_run = not store.repo_initialized(repo)
        new_items = []
        for issue in issues:
            if not store.is_seen(repo, issue["number"]):
                store.mark_seen(repo, issue)
                new_items.append(issue)

        if first_run:
            store.mark_repo_initialized(repo, now_iso())
            print(f"[BASELINE] {repo}: recorded {len(new_items)} existing open issues; no alerts.")
            continue

        for issue in new_items:
            claims = claim_comments(api, repo, issue["number"])
            message = format_new_issue(repo, issue, prs, claims)
            fp = fingerprint("new_issue", repo, issue["number"])
            if not store.alert_sent(fp):
                try:
                    send_telegram(message)
                    store.mark_alert_sent(fp, now_iso())
                except Exception as exc:
                    print(f"[ERROR] Telegram alert for {repo}#{issue['number']}: {exc}")

        # Re-check recent tracked issues for newly opened PRs or claim comments.
        # Keep the per-cycle API budget bounded: latest 30 tracked issues per repo.
        for number, title, url, created_at in store.watched_recent(repo, limit=30):
            try:
                issue_comments = api.comments(repo, number)
                claims = []
                for c in issue_comments:
                    body = c.get("body") or ""
                    if CLAIM_RE.search(body):
                        claims.append(c)
                matching_prs = [p for p in prs if pr_mentions_issue(p, number)]
                if claims:
                    latest = claims[-1]
                    fp = fingerprint("claim", repo, number, latest.get("id"))
                    if not store.alert_sent(fp):
                        user = (latest.get("user") or {}).get("login", "unknown")
                        msg = (f"👀 IssueRadar: possible claim on {repo}#{number}\n"
                               f"{title}\n{url}\nComment by @{user}: "
                               f"{' '.join((latest.get('body') or '').split())[:240]}\n"
                               f"{latest.get('html_url', '')}\nReview manually; phrase matching can be wrong.")
                        send_telegram(msg)
                        store.mark_alert_sent(fp, now_iso())
                for pr in matching_prs:
                    fp = fingerprint("pr", repo, number, pr["number"])
                    if not store.alert_sent(fp):
                        send_telegram(
                            f"🔀 IssueRadar: possible related open PR for {repo}#{number}\n"
                            f"{title}\n{url}\nPR: {pr['title']}\n{pr['html_url']}"
                        )
                        store.mark_alert_sent(fp, now_iso())
                store.mark_checked(repo, number, now_iso())
            except Exception as exc:
                print(f"[WARN] Follow-up check failed for {repo}#{number}: {exc}")

if __name__ == "__main__":
    run()
