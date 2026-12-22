"""Glossary steps, each run as an ordinary process inside a herdr pane.
Usage: steps.py write|check|gate|publish TERM WORKDIR"""
import difflib, json, os, pathlib, sys, urllib.request

BASE = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8799/v1")
step, term, work = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
work.mkdir(parents=True, exist_ok=True)
draft, verdict = work / "draft.md", work / "check.json"
root = pathlib.Path(__file__).resolve().parent.parent

def chat(prompt):
    req = urllib.request.Request(BASE + "/chat/completions", headers={
        "Content-Type": "application/json", "Authorization": "Bearer sk-local"},
        data=json.dumps({"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]}).encode())
    r = json.load(urllib.request.urlopen(req, timeout=120))
    print("usage:", json.dumps(r.get("usage")))
    return r["choices"][0]["message"]["content"]

if step == "write" and not draft.exists():  # skip if done: our own resume
    draft.write_text(chat(
        f"Write a Markdown glossary page for the marketing term {term}: a '# {term}' title, "
        "a **Definition:** under 60 words, a **Worked example:** with numbers, "
        "and **Related terms:** with exactly three terms. Output only the Markdown."))
elif step == "check" and not verdict.exists():
    ratios = {p.name: difflib.SequenceMatcher(None, draft.read_text(), p.read_text()).ratio()
              for p in (root / "fixtures").glob("*.md")}
    ok = all(r < 0.6 for r in ratios.values())
    verdict.write_text(json.dumps({"ok": ok, "ratios": ratios}))
    if not ok:
        sys.exit(print("CHECK REJECTED", ratios) or 1)
elif step == "gate":
    print(draft.read_text())
    if input("APPROVE? [y/N] ").strip().lower() != "y":  # the pause point
        sys.exit(print("GATE REJECTED") or 1)
elif step == "publish":
    out = root / "out" / f"{term.lower()}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(draft.read_text())
print(f"STEP {step} OK")
