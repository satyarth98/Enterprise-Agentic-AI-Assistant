import os
import secrets
from pathlib import Path
from flask import Flask, jsonify, render_template, request, session
from .agent import Agent
from .actions import execute_action
from .config import DATABASE, MODE
from .connectors import enabled_sources
from .llm import available
from .memory import Memory
from .observability import enabled as langsmith_enabled

def create_app(database=DATABASE, mode=MODE):
    if mode not in {"demo", "live"}:
        raise ValueError("DATA_MODE must be demo or live")
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=32 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    secret = os.getenv("SESSION_SECRET")
    if not secret:
        path = Path(database).parent / ".session_key"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            try:
                with path.open("x") as key_file:
                    key_file.write(secrets.token_hex(32))
                path.chmod(0o600)
            except FileExistsError:
                pass
        secret = path.read_text().strip()
    app.secret_key = secret
    memory = Memory(database)
    agent = Agent(memory, mode)

    def session_id():
        if "assistant_id" not in session:
            session["assistant_id"] = secrets.token_urlsafe(24)
        return session["assistant_id"]

    @app.get("/")
    def index():
        session_id()
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        return jsonify({"mode": mode, "sources": enabled_sources(mode), "llm": available(), "langsmith": langsmith_enabled()})

    @app.post("/api/chat")
    def chat():
        payload = request.get_json(silent=True) or {}
        question = payload.get("question") if isinstance(payload, dict) else None
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            return jsonify({"error": "Provide a question of 1–4,000 characters."}), 400
        return jsonify(agent.ask(session_id(), question))

    @app.post("/api/approvals/<approval_id>")
    def approve(approval_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not isinstance(payload.get("approved"), bool):
            return jsonify({"error": "Provide explicit approval or rejection."}), 400
        action = memory.claim_action(session_id(), approval_id, payload["approved"])
        if action is None:
            return jsonify({"error": "The approval is unavailable or already processed."}), 409
        if not payload["approved"]:
            return jsonify({"message": "Action cancelled."})
        try:
            result = execute_action(action, mode)
            memory.action_outcome(approval_id, "completed", result)
            return jsonify(result)
        except PermissionError:
            result = {"error": "Jira write access is disabled."}
            memory.action_outcome(approval_id, "rejected", result)
            return jsonify(result), 403
        except Exception:
            result = {"error": "Action failed or its outcome is unknown. Check Jira before attempting again."}
            memory.action_outcome(approval_id, "failed", result)
            return jsonify(result), 502

    @app.get("/api/metrics")
    def metrics():
        return jsonify(memory.metrics(session_id()))

    @app.get("/api/memory")
    def context():
        return jsonify(memory.context(session_id()))

    return app
