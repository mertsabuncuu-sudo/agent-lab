#!/usr/bin/env python3
"""OpenAI-compatible endpoint backed by the Claude Code CLI (subscription, no API key).

    python3 harness/shim.py [--port 8799] [--model haiku]

Frameworks under test point their OpenAI client at http://127.0.0.1:8799/v1 with any api_key.
Supports /v1/chat/completions (with tools via a JSON protocol) and /v1/models. No streaming.
Every request is logged to harness/shim.log.jsonl (time, model, prompt chars, latency, tool call or text).
This is the "model" side of the lab: it lets each tool run for real while costs stay on one cheap model.
"""
import json, os, re, subprocess, sys, time, glob, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARGS = sys.argv[1:]
PORT = int(ARGS[ARGS.index("--port") + 1]) if "--port" in ARGS else 8799
MODEL = ARGS[ARGS.index("--model") + 1] if "--model" in ARGS else "haiku"
LOG = Path(__file__).with_name("shim.log.jsonl")


def claude_bin():
    ext = sorted(glob.glob(os.path.expanduser("~/.vscode/extensions/anthropic.claude-code-*-darwin-arm64")))
    if ext and os.path.exists(ext[-1] + "/resources/native-binary/claude"):
        return ext[-1] + "/resources/native-binary/claude"
    return "claude"


def flatten(messages, tools, tool_choice):
    """Turn an OpenAI chat into one prompt. Tools are described in the system text; the model must answer in JSON."""
    sys_parts, convo = [], []
    for m in messages:
        role, content = m.get("role"), m.get("content")
        if isinstance(content, list):
            content = "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
        content = content or ""
        if role == "system":
            sys_parts.append(content)
        elif role == "tool":
            convo.append("TOOL RESULT (%s): %s" % (m.get("tool_call_id", ""), content))
        elif role == "assistant" and m.get("tool_calls"):
            calls = [{"name": c["function"]["name"], "arguments": c["function"].get("arguments", "{}")} for c in m["tool_calls"]]
            convo.append("ASSISTANT called tools: %s" % json.dumps(calls))
        else:
            convo.append("%s: %s" % (role.upper(), content))
    if tools:
        spec = [{"name": t["function"]["name"], "description": t["function"].get("description", ""), "parameters": t["function"].get("parameters", {})} for t in tools if t.get("type") == "function"]
        must = tool_choice not in (None, "auto", "none")
        sys_parts.append(
            "You can call these tools:\n%s\n\nReply with ONLY a JSON object and nothing else. To call tools: "
            '{"tool_calls": [{"name": "<tool>", "arguments": {...}}]}. To answer the user directly: {"content": "<text>"}.%s'
            % (json.dumps(spec, ensure_ascii=False), " You must call a tool now." if must else ""))
    return "\n\n".join(sys_parts), "\n\n".join(convo)


def ask(system, prompt, model):
    cmd = [claude_bin(), "-p", prompt, "--model", model, "--output-format", "json", "--tools", "",
           "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "", "--no-session-persistence"]
    if system:
        cmd += ["--system-prompt", system]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd="/tmp")
    out = json.loads(r.stdout)
    return out.get("result", ""), out.get("usage", {})


def parse_tools(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None, text
    try:
        obj = json.loads(m.group(0))
    except Exception:
        return None, text
    if obj.get("tool_calls"):
        calls = [{"id": "call_" + uuid.uuid4().hex[:12], "type": "function",
                  "function": {"name": c["name"], "arguments": c["arguments"] if isinstance(c.get("arguments"), str) else json.dumps(c.get("arguments", {}))}}
                 for c in obj["tool_calls"] if c.get("name")]
        return calls, None
    return None, obj.get("content", text)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            return self.send(200, {"object": "list", "data": [{"id": m, "object": "model", "owned_by": "shim"} for m in ("haiku", "sonnet", "gpt-4o", "gpt-4o-mini")]})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.rstrip("/").endswith("/chat/completions"):
            return self.send(404, {"error": {"message": "only /v1/chat/completions"}})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        t0 = time.time()
        system, prompt = flatten(body.get("messages", []), body.get("tools"), body.get("tool_choice"))
        try:
            text, usage = ask(system, prompt, MODEL)
        except Exception as ex:
            return self.send(500, {"error": {"message": "shim: %s" % ex}})
        calls, content = parse_tools(text) if body.get("tools") else (None, text)
        msg = {"role": "assistant", "content": content}
        if calls:
            msg["tool_calls"] = calls
        pin, pout = usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0) + usage.get("cache_creation_input_tokens", 0), usage.get("output_tokens", 0)
        with LOG.open("a") as f:
            f.write(json.dumps({"t": round(time.time()), "model": MODEL, "asked_as": body.get("model"), "prompt_chars": len(system) + len(prompt),
                                "secs": round(time.time() - t0, 1), "in": pin, "out": pout, "tools": [c["function"]["name"] for c in calls] if calls else None}) + "\n")
        self.send(200, {"id": "chatcmpl-" + uuid.uuid4().hex[:16], "object": "chat.completion", "created": int(time.time()), "model": body.get("model", MODEL),
                        "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if calls else "stop"}],
                        "usage": {"prompt_tokens": pin, "completion_tokens": pout, "total_tokens": pin + pout}})


if __name__ == "__main__":
    print("shim on http://127.0.0.1:%d/v1 -> claude %s" % (PORT, MODEL), flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
