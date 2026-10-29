# IssueRadar

IssueRadar monitors selected GitHub repositories for newly observed open issues and sends Telegram alerts. It also heuristically checks claim-like comments and explicit references from open pull requests.

Initial repositories:
- `rapid7/metasploit-framework`
- `fortra/impacket`
- `SpecterOps/BloodHound`
- `mitmproxy/mitmproxy`

> Availability checks are best-effort. An unassigned issue with no matching PR is not guaranteed to be unclaimed. The project never auto-claims issues or posts comments.

## Features

- GitHub REST API polling (15-minute schedule in GitHub Actions).
- Telegram alerts for newly observed issues.
- SQLite deduplication in local mode.
- Heuristic comment scanning for phrases such as “I'll work on this” and “please assign me”.
- Open-PR matching using explicit issue references in PR title/body/branch.
- Authenticated requests and rate-limit-aware backoff.
- GitHub Actions workflow for hosted execution.

## Local setup (Linux)

```bash
git clone https://github.com/YOUR_USERNAME/IssueRadar.git
cd IssueRadar
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with a GitHub token and Telegram credentials. Keep `.env` private; never commit it.

Load the variables and run:

```bash
set -a
source .env
set +a
python run_once.py
```

Run it again to check for new issues. SQLite state is stored in `data/issueradar.sqlite3`.

### Run every 15 minutes locally with systemd

Create `~/.config/systemd/user/issueradar.service`:

```ini
[Unit]
Description=IssueRadar GitHub issue monitor

[Service]
Type=oneshot
WorkingDirectory=%h/path/to/IssueRadar
EnvironmentFile=%h/path/to/IssueRadar/.env
ExecStart=%h/path/to/IssueRadar/.venv/bin/python run_once.py
```

Create `~/.config/systemd/user/issueradar.timer`:

```ini
[Unit]
Description=Run IssueRadar every 15 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=15min
Persistent=true

[Install]
WantedBy=timers.target
```

Enable it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now issueradar.timer
systemctl --user list-timers issueradar.timer
journalctl --user -u issueradar.service -f
```

Keep the machine powered on and connected for local scheduling.

## Telegram setup

1. Open Telegram and message `@BotFather`.
2. Run `/newbot` and follow its prompts.
3. Copy the bot token into `TELEGRAM_BOT_TOKEN`.
4. Open your new bot and send it `/start`.
5. Obtain your numeric chat ID using `https://api.telegram.org/bot<TOKEN>/getUpdates` after sending `/start`.
6. Set `TELEGRAM_CHAT_ID` in `.env`.
7. Test by running `python run_once.py`.

Treat the bot token like a password. Do not publish it or include it in screenshots or commits.

## GitHub token

Create a fine-grained personal access token with access to public repositories and read-only access sufficient for Issues and Pull requests metadata. Do not grant write permissions: IssueRadar only reads repository data. Set it as `GITHUB_TOKEN`.

Authenticated GitHub REST requests have a higher primary rate limit than unauthenticated requests. IssueRadar handles 403/429 responses with delay/backoff, but you should still avoid adding excessive repositories or polling more frequently than needed.

## GitHub Actions setup

1. Create a new GitHub repository and push this project.
2. In the repository, open **Settings → Secrets and variables → Actions**.
3. Add repository secrets:
   - `ISSUERADAR_GITHUB_TOKEN`
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
4. Add a repository variable named `GITHUB_REPOS`, e.g.:
   `rapid7/metasploit-framework,fortra/impacket,SpecterOps/BloodHound,mitmproxy/mitmproxy`
5. Enable Actions and run **Actions → IssueRadar → Run workflow** once.

### Persistence in GitHub Actions

The workflow restores and saves the SQLite database using GitHub Actions cache. This is convenient for a personal prototype, but caches can be evicted and are not a transactional database. If the cache is unavailable, the monitor may re-baseline and miss a notification or duplicate one. For stronger guarantees, run the local SQLite version on an always-on host or move state to a durable database/object store. Do not commit tokens or private state to the repository.

## How the detection works and its limits

- New issue: an issue number not already present in local SQLite.
- Claim comment: matches a small list of common phrases. It can miss paraphrases and may flag unrelated comments.
- Existing PR: searches open PR title, body, and branch for explicit references such as `#123` or `issues/123`. It cannot reliably detect an unrelated PR that fixes the same bug without referencing the issue.
- Initial run: records existing open issues as a baseline and does not alert on all of them.
- Follow-up scans: checks the latest 30 tracked issues per repository for claim-like comments and matching open PRs.
- Closed issues disappear from the open issue listing; this starter does not send closure alerts.
- API failures are logged. Telegram delivery failures are logged and retried on a later run only when the alert was not marked sent.

Always manually inspect the issue, recent comments, repository PRs, branches, and contribution guidelines before starting work. Consider commenting with a proposed approach and asking maintainers before spending substantial time.

## Development

```bash
python -m compileall issueradar run_once.py
python run_once.py
```

Potential next improvements:
- GitHub webhooks for near-real-time events.
- Durable state for GitHub Actions.
- Smarter semantic duplicate detection.
- Configurable label/language filters and scoring.
- Unit tests and structured logs.
