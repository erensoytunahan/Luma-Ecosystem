"""Single-purpose local Qwen MCP server (stdio)."""
import json
from pathlib import Path
import subprocess
import sys

TOOL = {"name": "ask_qwen", "description": "Yerel Qwen'e anonim kod sorusu sor. Yanıtı bağımsız doğrula.",
        "inputSchema": {"type": "object", "properties": {
            "question": {"type": "string", "minLength": 1, "maxLength": 4000}},
            "required": ["question"], "additionalProperties": False}}


def dispatch(method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                "serverInfo": {"name": "luma_qwen", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method != "tools/call":
        raise KeyError
    args = params.get("arguments")
    if params.get("name") != TOOL["name"] or not isinstance(args, dict) or set(args) != {"question"}:
        raise ValueError
    q = args["question"]
    if not isinstance(q, str) or not q.strip() or len(q) > 4000:
        raise ValueError
    try:
        reply = subprocess.run(
            ["/usr/bin/python3", "-I", str(Path(__file__).with_name("luma-fikir")), "-"],
            cwd=Path.home(), input=q, capture_output=True, encoding="utf-8",
            timeout=150, check=True)
        return {"content": [{"type": "text", "text": reply.stdout.strip()}]}
    except (OSError, subprocess.SubprocessError):
        return {"isError": True, "content": [{"type": "text", "text": "Yerel Qwen erişilemedi."}]}


for line in sys.stdin:
    response = {"jsonrpc": "2.0", "id": None}
    try:
        msg = json.loads(line)
        if not isinstance(msg, dict):
            raise ValueError
        if "id" not in msg:
            continue
        response["id"] = msg["id"]
        response["result"] = dispatch(msg["method"], msg.get("params", {}))
    except KeyError:
        response["error"] = {"code": -32601, "message": "Unknown method"}
    except (ValueError, AttributeError, TypeError):
        response["error"] = {"code": -32602, "message": "Invalid parameters"}
    print(json.dumps(response), flush=True)
