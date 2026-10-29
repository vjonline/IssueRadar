import sqlite3
from pathlib import Path

class Store:
    def __init__(self, path="data/issueradar.sqlite3"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS seen_issues (
                repo TEXT NOT NULL,
                issue_number INTEGER NOT NULL,
                issue_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_checked TEXT,
                PRIMARY KEY(repo, issue_number)
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS sent_alerts (
                fingerprint TEXT PRIMARY KEY,
                sent_at TEXT NOT NULL
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS repo_baselines (
                repo TEXT PRIMARY KEY,
                initialized_at TEXT NOT NULL
            )
        """)
        self.db.commit()

    def repo_initialized(self, repo):
        return self.db.execute(
            "SELECT 1 FROM repo_baselines WHERE repo=?", (repo,)
        ).fetchone() is not None

    def mark_repo_initialized(self, repo, timestamp):
        self.db.execute(
            "INSERT OR IGNORE INTO repo_baselines VALUES (?, ?)",
            (repo, timestamp),
        )
        self.db.commit()

    def is_seen(self, repo, number):
        return self.db.execute(
            "SELECT 1 FROM seen_issues WHERE repo=? AND issue_number=?",
            (repo, number),
        ).fetchone() is not None

    def mark_seen(self, repo, issue):
        self.db.execute("""
            INSERT OR IGNORE INTO seen_issues
            (repo, issue_number, issue_id, title, url, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (repo, issue["number"], issue["id"], issue["title"],
              issue["html_url"], issue["created_at"]))
        self.db.commit()

    def watched_recent(self, repo, days=14, limit=30):
        # Recent tracked issues are revisited for claim/PR status changes.
        return self.db.execute("""
            SELECT issue_number, title, url, created_at
            FROM seen_issues WHERE repo=?
            ORDER BY created_at DESC LIMIT ?
        """, (repo, limit)).fetchall()

    def mark_checked(self, repo, number, timestamp):
        self.db.execute("""
            UPDATE seen_issues SET last_checked=?
            WHERE repo=? AND issue_number=?
        """, (timestamp, repo, number))
        self.db.commit()

    def alert_sent(self, fingerprint):
        return self.db.execute(
            "SELECT 1 FROM sent_alerts WHERE fingerprint=?", (fingerprint,)
        ).fetchone() is not None

    def mark_alert_sent(self, fingerprint, timestamp):
        self.db.execute(
            "INSERT OR IGNORE INTO sent_alerts VALUES (?, ?)",
            (fingerprint, timestamp),
        )
        self.db.commit()
