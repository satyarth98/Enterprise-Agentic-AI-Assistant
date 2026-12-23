"""Read-only MCP stdio server exposing the configured source search tool."""
import json
import sys
from .connectors import retrieve

VERSION = "2025-06-18"
TOOL = {
    "name": "search_sources",
    "description": "Search configured Gmail, Notion and Jira sources for evidence.",
    "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    "annotations": {"readOnlyHint": True, "destructiveHint": False}
}

def respond(request, mode, ready):
    method = request.get("method")
    if method == "initialize":
        return {
            "protocolVersion": VERSION, "capabilities": {"tools": {}},
            "serverInfo": {"name": "enterprise-source-server", "version": "1.0.0"}
        }
    if method == "ping":
        return {}
    if not ready:
        raise ValueError("Server has not been initialized")
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        params = request["params"]
        argument = params.get("arguments", {}).get("query")
        if params.get("name") != TOOL["name"] or not isinstance(argument, str) or not argument.strip():
            raise ValueError("Invalid search tool arguments")
        items, errors = retrieve(argument, mode)
        result = {"evidence": [item.serialize() for item in items], "errors": errors}
        return {"content": [{"type": "text", "text": json.dumps(result)}], "isError": False}
    raise ValueError("Unknown method")

def main():
    mode = sys.argv[1]
    if mode not in {"demo", "live"}:
        raise ValueError("Invalid data mode")
    ready = False
    initialized = False
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}), flush=True)
            continue
        if request.get("method") == "notifications/initialized":
            ready = initialized
            continue
        if "id" not in request:
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            reply["result"] = respond(request, mode, ready)
            if request.get("method") == "initialize":
                initialized = True
        except Exception:
            reply["error"] = {"code": -32602, "message": "Invalid or failed tool request"}
        print(json.dumps(reply), flush=True)

if __name__ == "__main__":
    main()
