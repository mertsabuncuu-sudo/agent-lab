"""Glossary pipeline on Hindsight (memory layer). Hindsight has no steps, gates or
checkpoints, so flow control, gate and resume state are our own code.
Needs a running hindsight-api (HINDSIGHT_URL), configured with the local LLM endpoint."""
import json, os, re, sys, time
from pathlib import Path
from hindsight_client import Hindsight

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "out" / "state.json"          # our own resume checkpoint
BANK, TERM = "glossary", "ROAS"
client = Hindsight(base_url=os.environ.get("HINDSIGHT_URL", "http://127.0.0.1:8888"))

def load(): return json.loads(STATE.read_text()) if STATE.exists() else {}
def save(s): STATE.parent.mkdir(exist_ok=True); STATE.write_text(json.dumps(s))
def words(t): return set(re.findall(r"[a-z]+", t.lower()))

def seed(s):  # existing pages -> bank memory (document_id makes it idempotent)
    client.create_bank(bank_id=BANK, mission="Marketing glossary pages; never repeat an existing page.")
    for p in (ROOT / "fixtures").glob("*.md"):
        client.retain(bank_id=BANK, content=p.read_text(), document_id=p.stem, context="existing glossary page")
    s["seeded"] = True

def writer(s):  # Hindsight reflect = LLM answer grounded in bank memories
    q = (f"Write a Markdown glossary page for {TERM}: a definition under 60 words, one worked "
         "example with numbers, three related terms. Do not reuse wording of existing pages.")
    s["draft"] = client.reflect(bank_id=BANK, query=q, budget="low").text

def checker(s):  # recall nearest stored memories, reject on high word overlap
    hits = client.recall(bank_id=BANK, query=s["draft"], max_tokens=1024).results
    d = words(s["draft"])
    sim = max((len(d & words(h.text)) / len(d | words(h.text)) for h in hits), default=0.0)
    s["similarity"] = round(sim, 3)
    if sim > 0.5: raise SystemExit(f"Checker rejected draft (similarity {sim:.2f})")

def gate(s):  # human gate: real pause point; AUTO_APPROVE=1 for unattended runs
    print("---- DRAFT ----\n" + s["draft"])
    ok = "y" if os.environ.get("AUTO_APPROVE") == "1" else input("Publish? [y/N] ")
    if ok.strip().lower() != "y": raise SystemExit("Not approved")
    s["approved"] = True

def publisher(s):
    (ROOT / "out" / "roas.md").write_text(s["draft"] + "\n")
    client.retain(bank_id=BANK, content=s["draft"], document_id=TERM.lower(), context="published page")
    s["published"] = True

if __name__ == "__main__":
    s, t0 = load(), time.time()
    for key, step in [("seeded", seed), ("draft", writer), ("similarity", checker),
                      ("approved", gate), ("published", publisher)]:
        if key in s: continue                 # resume: skip finished steps
        step(s); save(s)
    print(f"done in {time.time() - t0:.1f}s, similarity={s.get('similarity')}")
