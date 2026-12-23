import base64
import os
import re
from .connectors import http_json
from .guardrails import unsafe, redact

CREATE_ISSUE = re.compile(r"^(?:please\s+)?create jira issue in ([A-Z][A-Z0-9]{1,19}):\s*(.{1,200})$", re.I)

def parse_action(question):
    match = CREATE_ISSUE.fullmatch(question.strip())
    if not match or unsafe(question):
        return None
    project, summary = match.groups()
    return {"kind": "jira_create_issue", "project": project.upper(), "summary": redact(summary)}

def execute_action(action, mode):
    if mode == "demo":
        return {"message": "Demo approval recorded. A simulated Jira issue was created.", "key": "DEMO-NEW"}
    if os.getenv("JIRA_ENABLE_WRITES") != "true":
        raise PermissionError("Jira write access is disabled.")
    base = os.environ["JIRA_BASE_URL"].rstrip("/")
    credentials = base64.b64encode((os.environ["JIRA_EMAIL"] + ":" + os.environ["JIRA_API_TOKEN"]).encode()).decode()
    headers = {"Authorization": "Basic " + credentials, "Content-Type": "application/json"}
    issue = http_json(base + "/rest/api/3/issue", headers, {
        "fields": {"project": {"key": action["project"]}, "summary": action["summary"], "issuetype": {"name": "Task"}}
    })
    key = issue["key"]
    return {"message": "Jira issue created.", "key": key, "url": base + "/browse/" + key}
