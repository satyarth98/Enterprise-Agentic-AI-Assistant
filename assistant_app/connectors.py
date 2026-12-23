import base64
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from .models import Evidence

def http_json(url, headers=None, data=None, method=None):
    request = Request(url, headers={"Accept": "application/json", **(headers or {})},
                      data=json.dumps(data).encode() if data is not None else None, method=method)
    with urlopen(request, timeout=15) as response:
        return json.load(response)

DEMO = [
    Evidence("gmail-1", "Gmail", "Project X — quarterly roadmap", "Project X aims to launch in two new markets this quarter. Leadership prioritizes security review and customer onboarding.", "demo:gmail-1", "2026-12-01"),
    Evidence("gmail-2", "Gmail", "Project X — vendor escalation", "Vendor API integration is delayed by two weeks. The team identified a risk to the launch date due to unresolved vendor access.", "demo:gmail-2", "2026-12-16"),
    Evidence("notion-1", "Notion", "Project X — sprint planning", "The engineering team committed to 12 quarterly tasks. Eight are complete, three are in progress, and one is blocked. Security testing is underway.", "demo:notion-1", "2026-12-18"),
    Evidence("notion-2", "Notion", "Project X — risk register", "Risk: the vendor integration may affect onboarding. Mitigation: build a mock service and parallelize integration tests.", "demo:notion-2", "2026-12-19"),
    Evidence("jira-1", "Jira", "Project X / PX-42: Vendor credentials blocked", "The integration task is blocked pending vendor credentials. The original deadline moved from December 15 to December 29.", "demo:jira-1", "2026-12-18"),
    Evidence("jira-2", "Jira", "Project X / PX-56: Security test suite", "Security regression tests passed. The remaining penetration test is due December 27, moved from December 22.", "demo:jira-2", "2026-12-20"),
    Evidence("jira-3", "Jira", "Project X / PX-61: Customer onboarding", "Onboarding screens are complete. The release depends on vendor integration and final security approval.", "demo:jira-3", "2026-12-21"),
]

def terms(query):
    return set(re.findall(r"[a-z0-9]+", query.lower())) - {"the", "and", "what", "are", "for", "this", "with", "from", "about", "in", "to", "of", "a", "is", "on", "me", "please", "summarize"}

def rank(items, query, limit=8):
    words = terms(query)
    return sorted((item for item in items if words & terms(item.title + " " + item.text)),
                  key=lambda item: len(words & terms(item.title + " " + item.text)), reverse=True)[:limit]

def gmail(query):
    token = os.environ["GMAIL_ACCESS_TOKEN"]
    headers = {"Authorization": f"Bearer {token}"}
    api = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    result = http_json(api + "?" + urlencode({"q": query, "maxResults": 8}), headers)
    evidence = []
    for item in result.get("messages", []):
        message = http_json(f"{api}/{item['id']}?format=metadata&metadataHeaders=Subject&metadataHeaders=Date", headers)
        title = next((h["value"] for h in message["payload"]["headers"] if h["name"].lower() == "subject"), "Email")
        evidence.append(Evidence("gmail-" + item["id"], "Gmail", title, message.get("snippet", ""), "https://mail.google.com/mail/u/0/#all/" + item["id"]))
    return evidence

def notion(query):
    token = os.environ["NOTION_TOKEN"]
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28", "Content-Type": "application/json"}
    data = http_json("https://api.notion.com/v1/search", headers, {"query": query, "page_size": 8})
    evidence = []
    for page in data.get("results", []):
        if page.get("object") != "page":
            continue
        title = next((p.get("title", []) for p in page.get("properties", {}).values() if p.get("type") == "title"), [])
        title = "".join(t.get("plain_text", "") for t in title) or "Notion page"
        blocks = http_json("https://api.notion.com/v1/blocks/" + page["id"] + "/children?page_size=100", headers)
        content = "\n".join("".join(t.get("plain_text", "") for t in block.get(block.get("type", ""), {}).get("rich_text", [])) for block in blocks.get("results", []))
        evidence.append(Evidence("notion-" + page["id"], "Notion", title, content[:12000], page.get("url", ""), page.get("last_edited_time", "")))
    return evidence

def jira(query):
    base = os.environ["JIRA_BASE_URL"].rstrip("/")
    credentials = base64.b64encode((os.environ["JIRA_EMAIL"] + ":" + os.environ["JIRA_API_TOKEN"]).encode()).decode()
    headers = {"Authorization": "Basic " + credentials, "Content-Type": "application/json"}
    escaped = query.replace("\\", "\\\\").replace('"', '\\"')
    result = http_json(base + "/rest/api/3/search/jql", headers, {
        "jql": f'text ~ "{escaped}" ORDER BY updated DESC', "maxResults": 8,
        "fields": ["summary", "description", "status", "updated", "duedate"]})
    return [Evidence("jira-" + item["key"], "Jira", item["key"] + ": " + item["fields"]["summary"],
                     json.dumps(item["fields"], ensure_ascii=False)[:12000], base + "/browse/" + item["key"],
                     item["fields"].get("updated", "")) for item in result.get("issues", [])]

def enabled_sources(mode):
    if mode == "demo":
        return ["Gmail", "Notion", "Jira"]
    return [name for name, keys in {
        "Gmail": ["GMAIL_ACCESS_TOKEN"], "Notion": ["NOTION_TOKEN"],
        "Jira": ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"]
    }.items() if all(os.getenv(key) for key in keys)]

def retrieve(query, mode):
    if mode == "demo":
        return rank(DEMO, query), []
    adapters = {"Gmail": gmail, "Notion": notion, "Jira": jira}
    sources = enabled_sources(mode)
    evidence, errors = [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(adapters[source], query): source for source in sources}
        for job, source in jobs.items():
            try:
                evidence.extend(job.result())
            except Exception as exc:
                errors.append({"source": source, "error": type(exc).__name__})
    return rank(evidence, query), errors
