"""Attended mode: start the glossary agent on `opencode serve` and act as the human gate.
The run blocks inside opencode on the publisher's `ask` permission until it is answered here.
Usage: python3 gate.py TERM [server-url]. GATE_AUTO=1 approves without a prompt (unattended run)."""
import json, os, sys, time, urllib.request
TERM, URL = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:4096")
def call(path, body=None):
    req = urllib.request.Request(URL + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"})
    raw = urllib.request.urlopen(req).read(); return json.loads(raw) if raw else None
sid = call("/session", {"title": f"glossary {TERM}"})["id"]
call(f"/session/{sid}/prompt_async", {"agent": "glossary", "parts": [{"type": "text", "text": f"Term: {TERM}"}]})
t0, gate_s = time.time(), 0.0
while True:
    for p in call("/permission") or []:
        print("GATE: run paused on", p["permission"], p.get("patterns"), "\n", json.dumps(p.get("metadata", {}))[:800])
        g = time.time()
        ok = os.environ.get("GATE_AUTO") == "1" or input("publish? [y/N] ").strip().lower() == "y"
        call(f"/permission/{p['id']}/reply", {"reply": "once" if ok else "reject"}); gate_s += time.time() - g
        print("GATE:", "approved" if ok else "rejected")
    if time.time() - t0 > 5 and call("/session/status").get(sid) is None:  # idle sessions drop out of status
        break
    time.sleep(1)
msgs = call(f"/session/{sid}/message")
print("RESULT:", [p.get("text") for p in msgs[-1]["parts"] if p["type"] == "text"])
print(f"session={sid} wall_excl_gate={time.time()-t0-gate_s:.1f}s")
