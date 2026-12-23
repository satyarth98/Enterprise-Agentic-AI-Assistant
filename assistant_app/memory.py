import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .config import DATABASE

class Memory:
    def __init__(self, path=DATABASE):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, session TEXT, question TEXT,
                answer TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY, session TEXT, fact TEXT,
                UNIQUE(session, fact)
            );
            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY, session TEXT, action TEXT, status TEXT,
                result TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS traces (
                id INTEGER PRIMARY KEY, session TEXT, payload TEXT,
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def context(self, session):
        with self.connect() as db:
            facts = db.execute("SELECT fact FROM facts WHERE session=? ORDER BY id DESC LIMIT 10", (session,)).fetchall()
            history = db.execute("SELECT question, answer FROM history WHERE session=? ORDER BY id DESC LIMIT 4", (session,)).fetchall()
        return {"facts": [row["fact"] for row in facts], "recent": [dict(row) for row in reversed(history)]}

    def remember(self, session, fact):
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO facts(session, fact) VALUES(?,?)", (session, fact))

    def save(self, session, question, response):
        with self.connect() as db:
            db.execute("INSERT INTO history(session, question, answer) VALUES(?,?,?)", (session, question, response["answer"]))
            db.execute("INSERT INTO traces(session, payload) VALUES(?,?)", (session, json.dumps(response["metrics"])))

    def prepare_action(self, session, action):
        import secrets
        approval_id = secrets.token_urlsafe(24)
        with self.connect() as db:
            db.execute("INSERT INTO approvals(id, session, action, status) VALUES(?,?,?,?)",
                       (approval_id, session, json.dumps(action), "pending"))
        return approval_id

    def claim_action(self, session, approval_id, approved):
        with self.connect() as db:
            status = "executing" if approved else "rejected"
            updated = db.execute("UPDATE approvals SET status=? WHERE id=? AND session=? AND status='pending'",
                                 (status, approval_id, session))
            if not updated.rowcount:
                return None
            row = db.execute("SELECT action FROM approvals WHERE id=?", (approval_id,)).fetchone()
        return json.loads(row["action"])

    def action_outcome(self, approval_id, status, result):
        with self.connect() as db:
            db.execute("UPDATE approvals SET status=?, result=? WHERE id=?",
                       (status, json.dumps(result), approval_id))

    def metrics(self, session):
        with self.connect() as db:
            rows = db.execute("SELECT payload, created FROM traces WHERE session=? ORDER BY id DESC LIMIT 100", (session,)).fetchall()
        return [{"created": row["created"], **json.loads(row["payload"])} for row in rows]
