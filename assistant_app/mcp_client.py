"""Dedicated MCP client for the local read-only source server."""
import json
import select
import subprocess
import sys
from .models import Evidence

VERSION = "2025-06-18"

def retrieve(query, mode):
    try:
        with subprocess.Popen(
            [sys.executable, "-m", "assistant_app.mcp_server", mode],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        ) as process:
            def send(method, params=None, request_id=None):
                message = {"jsonrpc": "2.0", "method": method}
                if params is not None:
                    message["params"] = params
                if request_id is not None:
                    message["id"] = request_id
                process.stdin.write(json.dumps(message) + "\n")
                process.stdin.flush()
                if request_id is None:
                    return None
                if not select.select([process.stdout], [], [], 90)[0]:
                    raise TimeoutError("MCP request timed out")
                response = json.loads(process.stdout.readline())
                if response.get("id") != request_id or "error" in response:
                    raise ValueError("MCP request failed")
                return response["result"]

            try:
                initialized = send("initialize", {"protocolVersion": VERSION, "capabilities": {}, "clientInfo": {"name": "enterprise-agent", "version": "1.0.0"}}, 1)
                if initialized.get("protocolVersion") != VERSION:
                    raise ValueError("MCP protocol mismatch")
                send("notifications/initialized")
                tools = send("tools/list", {}, 2)
                if "search_sources" not in {tool["name"] for tool in tools["tools"]}:
                    raise ValueError("Source search unavailable")
                result = send("tools/call", {"name": "search_sources", "arguments": {"query": query}}, 3)
                if result.get("isError"):
                    raise ValueError("Search tool failed")
                payload = json.loads(result["content"][0]["text"])
                return [Evidence(**item) for item in payload["evidence"]], payload["errors"]
            finally:
                process.stdin.close()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
    except (ValueError, OSError, KeyError, TypeError, TimeoutError) as exc:
        return [], [{"source": "MCP", "error": type(exc).__name__}]
