"""Writer -> (Checker inside Plano) -> human gate -> Publisher."""
import json, os, pathlib, sys, time, urllib.request

TERM = sys.argv[1] if len(sys.argv) > 1 else "ROAS"
PROMPT = (f"Write a Markdown glossary page for the marketing term {TERM}: a '# {TERM}' title, "
          "a definition under 60 words, one worked example with numbers, and three related terms.")

t0 = time.time()
req = urllib.request.Request(  # Writer: one model call through the Plano gateway
    "http://127.0.0.1:12000/v1/chat/completions",
    data=json.dumps({"model": "gpt-4o-mini", "messages": [{"role": "user", "content": PROMPT}]}).encode(),
    headers={"Content-Type": "application/json"})
resp = json.loads(urllib.request.urlopen(req).read())  # HTTP 4xx here = Checker rejected
draft, usage = resp["choices"][0]["message"]["content"], resp.get("usage", {})
t_write = time.time() - t0

# Human gate: Plano has no pause concept, so this is our code.
print(draft)
if os.environ.get("AUTO_APPROVE") != "1" and input("Publish? [y/N] ").strip().lower() != "y":
    sys.exit("not approved")

t1 = time.time()
pathlib.Path("out").mkdir(exist_ok=True)
pathlib.Path(f"out/{TERM.lower()}.md").write_text(draft.strip() + "\n")  # Publisher
print(json.dumps({"wall_s": round(t_write + time.time() - t1, 2), "model_calls": 1, "usage": usage}))
