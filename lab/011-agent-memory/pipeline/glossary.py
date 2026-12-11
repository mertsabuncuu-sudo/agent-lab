"""Glossary pipeline on agent-memory: the store is the checkpoint and the corpus the Checker searches."""
import os, pathlib, re, sys, time

from agent_memory.core.recall import Recall
from agent_memory.core.store import Store
from agent_memory.executor.reasoners import EndpointReasoner

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
TERM = sys.argv[1] if len(sys.argv) > 1 else "ROAS"
SLUG = TERM.lower()
OUT = ROOT / "out" / f"{SLUG}.md"
MAX_SIMILARITY = 0.5
os.environ.setdefault("GEMINI_API_KEY", "sk-local")  # the library's endpoint key variable

store = Store(HERE / "store", agent="glossary-pipeline")
store.init()
ask = EndpointReasoner(model="gpt-4o-mini", base_url="http://127.0.0.1:8799/v1")
calls, tokens = 0, 0


def page(source):  # active memory holding this term's page in group `source`, or None
    return next((r for r in store.records() if r.fields.get("source") == source
                 and r.fields.get("subject") == SLUG), None)


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


# Seed: existing pages become memories (upsert on source+subject, so reruns are no-ops).
for f in (ROOT / "fixtures").glob("*.md"):
    body = f.read_text()
    store.record(type="reference", create_group=True,
                 fields={"source": "glossary", "subject": f.stem},
                 abstract=body.splitlines()[0].lstrip("# "), body=body)

t0 = time.monotonic()
feedback = ""
for attempt in range(3):
    draft = page("drafts")
    if draft is None:  # Writer (skipped on resume: the draft is already a memory)
        rules = "\n".join(h.abstract for h in Recall(store).recall("glossary page rules", log=False))
        text = ask(f"Write a Markdown glossary page for the marketing term {TERM}. Start with "
                   f"'# {TERM} (full name)', then **Definition:** (under 60 words), **Worked "
                   f"example:** with numbers, **Related terms:** exactly three.\nKnown rules:\n"
                   f"{rules}\n{feedback}\nReturn only the page.")
        calls += 1
        tokens += int((ask.last_usage or {}).get("total_tokens", 0))
        draft = store.record(type="reference", create_group=True, name=f"draft-{SLUG}-{attempt}"
                             f"-{int(time.time())}", fields={"source": "drafts", "subject": SLUG},
                             abstract=f"Draft glossary page for {TERM}", body=text.strip())
        print(f"writer: drafted {draft.name}")
    if os.environ.get("SLOW_CHECK"):
        time.sleep(float(os.environ["SLOW_CHECK"]))  # window for the kill test
    # Checker: BM25 recall over published pages, then word-overlap on the hits.
    hits = Recall(store).recall(draft.body[:500], scope="reference/glossary", limit=3, log=False)
    scores = {h.name: len(words(draft.body) & words(store.find(h.name).body))
              / len(words(draft.body) | words(store.find(h.name).body)) for h in hits}
    worst = max(scores.items(), key=lambda kv: kv[1], default=("-", 0.0))
    print(f"checker: closest={worst[0]} similarity={worst[1]:.2f}")
    if worst[1] < MAX_SIMILARITY:
        break
    store.delete(draft.name)
    feedback = f"A previous draft was too close to {worst[0]}; use different wording and numbers."
else:
    sys.exit("checker rejected every draft")
work = time.monotonic() - t0

# Human gate: show the draft and wait. GLOSSARY_AUTO_APPROVE=1 approves in unattended runs.
print("---- draft for approval ----\n" + draft.body + "\n----------------------------")
if os.environ.get("GLOSSARY_AUTO_APPROVE") == "1":
    print("gate: auto-approved")
elif input("publish? [y/N] ").strip().lower() != "y":
    sys.exit("gate: rejected; draft kept in the store for the next run")

# Publisher: write the file, promote the draft into the published corpus.
t1 = time.monotonic()
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(draft.body + "\n")
store.record(type="reference", create_group=True, name=SLUG, fields={"source": "glossary",
             "subject": SLUG}, abstract=f"Glossary page for {TERM}", body=draft.body)
store.delete(draft.name)
work += time.monotonic() - t1
print(f"published {OUT.relative_to(ROOT)}; wall(ex-gate)={work:.2f}s calls={calls} tokens={tokens}")
