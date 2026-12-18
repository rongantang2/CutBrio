"""No console prompts. stdout is reserved for JSON, including MCP stdio."""
import argparse
import base64
import inspect
import json
from pathlib import Path
import sys

from . import VERSION
from .api import COMMANDS, schema


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, allow_nan=False), flush=True)


def mcp_reply(message):
    method = message["method"]
    if method == "initialize":
        version = message.get("params", {}).get("protocolVersion")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2025-06-18"
        return {"protocolVersion": version, "capabilities": {"tools": {}},
                "serverInfo": {"name": "cutbrio", "version": VERSION},
                "instructions": "Use absolute paths. cutbrio_catalog(code) shows numbered calls, cutbrio_call executes them. "
                                "Use cutbrio_templates with headline and cutbrio_sounds with sfx. Use cutbrio_presets for 200 effects and cutbrio_edit(op=fx) to add one. Use cutbrio_tools(op) for named edit signatures. "
                                "Timeline units are integer frames. Source offsets are seconds. "
                                "cutbrio_edit accepts operations with an op field. Use expected and request for safe retries."}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [schema(k, f) for k, f in COMMANDS.items()]}
    if method == "tools/call":
        params = message["params"]
        name = params["name"]
        if not name.startswith("cutbrio_"):
            raise ValueError("Unknown tool")
        key = name.removeprefix("cutbrio_")
        try:
            result = COMMANDS[key](**params.get("arguments", {}))
            blocks = [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]
            if key in ("export", "source", "review", "call", "sound_preview") and isinstance(result, dict) and result.get("path"):
                path = Path(result["path"])
                if path.suffix.lower() in (".png", ".wav") and path.stat().st_size < 2000000:
                    image = path.suffix.lower() == ".png"
                    blocks.append({"type": "image" if image else "audio",
                                   "mimeType": "image/png" if image else "audio/wav",
                                   "data": base64.b64encode(path.read_bytes()).decode()})
            return {"content": blocks, "isError": False}
        except Exception as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    raise LookupError(method)


def serve():
    for line in sys.stdin:
        req_id = None
        try:
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("Invalid request")
            if "id" not in request:
                continue
            req_id = request["id"]
            result = mcp_reply(request)
            emit(dict(jsonrpc="2.0", id=req_id, result=result))
        except Exception as exc:
            code = -32700 if isinstance(exc, json.JSONDecodeError) else -32601 if isinstance(exc, LookupError) else -32602
            emit(dict(jsonrpc="2.0", id=req_id, error={"code": code, "message": str(exc)}))


def operations(value):
    if value == "-":
        text = sys.stdin.read()
    elif value.startswith("@"):
        text = Path(value[1:]).read_text(encoding="utf-8-sig")
    else:
        text = value
    result = json.loads(text.lstrip("\ufeff"))
    return [result] if isinstance(result, dict) else result


def main():
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        stream.reconfigure(encoding="utf-8", errors="strict")
    parser = argparse.ArgumentParser(prog="cutbrio", description="CutBrio · 本地多轨剪辑引擎")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("mcp", help="MCP stdio server")
    for name, func in COMMANDS.items():
        cmd = sub.add_parser(name, help=func.__doc__, description=func.__doc__)
        fields = schema(name, func)["inputSchema"]["properties"]
        for key, p in inspect.signature(func).parameters.items():
            if p.default is p.empty:
                flag, opts = key, {}
            else:
                flag, opts = "--" + key.replace("_", "-"), {"default": p.default}
            if fields[key]["type"] == "boolean":
                cmd.add_argument(flag, action="store_true", **opts)
            else:
                cast = {"integer": int, "number": float}.get(fields[key]["type"], str)
                cmd.add_argument(flag, type=cast, **opts)
    args = vars(parser.parse_args())
    command = args.pop("command")
    if not command:
        parser.print_help()
        return 0
    if command == "mcp":
        serve()
        return 0
    try:
        if command == "edit":
            args["operations"] = operations(args["operations"])
        if command == "review":
            args["frames"] = json.loads(args["frames"])
        if command == "call" and args["params"] is not None:
            value = operations(args["params"])
            if not isinstance(value,list) or len(value)!=1 or not isinstance(value[0],dict):
                raise ValueError("params 需要单个对象")
            args["params"] = value[0]
        emit(COMMANDS[command](**args))
        return 0
    except Exception as exc:
        emit({"error": str(exc), "type": type(exc).__name__})
        return 1
