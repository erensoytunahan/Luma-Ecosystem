"""Single-purpose local Qwen MCP server (stdio)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TOOL = {
    "name": "ask_qwen",
    "description": "Ask local Qwen an anonymous coding question. Verify replies independently.",
    "inputSchema": {
        "type": "object",
        "properties": {"question": {"type": "string", "minLength": 1, "maxLength": 4000}},
        "required": ["question"],
        "additionalProperties": False,
    },
}


def dispatch(method: str, params: dict | None):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "luma_qwen", "version": "3.7.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method != "tools/call":
        raise KeyError(method)
    if not isinstance(params, dict):
        raise ValueError("params must be an object")
    args = params.get("arguments")
    if params.get("name") != TOOL["name"] or not isinstance(args, dict) or set(args) != {"question"}:
        raise ValueError("invalid tool arguments")
    q = args["question"]
    if not isinstance(q, str) or not q.strip() or len(q) > 4000:
        raise ValueError("invalid question")
    try:
        reply = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("luma-fikir")), "-"],
            cwd=Path.home(),
            input=q,
            capture_output=True,
            encoding="utf-8",
            timeout=150,
            check=True,
        )
        return {"content": [{"type": "text", "text": reply.stdout.strip()}]}
    except (OSError, subprocess.SubprocessError):
        return {"isError": True, "content": [{"type": "text", "text": "Local Qwen is unreachable."}]}


def main() -> int:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    for line in sys.stdin:
        response: dict = {"jsonrpc": "2.0", "id": None}
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("expected JSON object")
            if "id" not in msg:
                continue
            response["id"] = msg["id"]
            response["result"] = dispatch(msg["method"], msg.get("params", {}))
        except KeyError:
            response["error"] = {"code": -32601, "message": "Unknown method"}
        except (ValueError, AttributeError, TypeError, json.JSONDecodeError):
            response["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(response, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
