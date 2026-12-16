"""Glossary pipeline on OpenViking: Writer -> Checker -> human gate -> Publisher.
OpenViking holds the existing pages (searched by the Checker) and the run state (resume)."""
import json, os, sys, time
from openai import OpenAI
from openviking_sdk import SyncHTTPClient

TERM = sys.argv[1] if len(sys.argv) > 1 else "ROAS"
SLUG = TERM.lower()
OV = SyncHTTPClient(url=os.environ.get("OV_URL", "http://127.0.0.1:1934"))
OV.initialize()
LLM = OpenAI(base_url="http://127.0.0.1:8799/v1", api_key="sk-local")
GLOSSARY = "viking://resources/glossary"
RUN = f"viking://resources/glossary_runs/{SLUG}"
THRESHOLD = float(os.environ.get("SIM_THRESHOLD", "0.85"))


def state(name):
    try:
        return OV.read(f"{RUN}/{name}")
    except Exception:
        return None


def save(name, text):
    OV.write(f"{RUN}/{name}", text, mode="create", wait=True)


def writer(feedback=""):
    msg = (f"Write a Markdown glossary page for the marketing term {TERM}: a '# {TERM} (...)' title, "
           "**Definition:** under 60 words, **Worked example:** with numbers, **Related terms:** three terms. "
           "Do not reuse the wording of other glossary pages. " + feedback)
    r = LLM.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": msg}])
    return r.choices[0].message.content.strip()


def checker(draft):
    time.sleep(float(os.environ.get("CHECK_DELAY", "0")))  # widens the kill window for the resume test
    hits = OV.find(query=draft, target_uri=GLOSSARY, limit=3).get("resources", [])
    top = max(hits, key=lambda h: h.get("score", 0), default={"uri": None, "score": 0.0})
    return {"ok": top["score"] < THRESHOLD, "closest": top["uri"], "score": round(top["score"], 4)}


def human_gate(draft):
    """Pause point: nothing is published until approval exists in OpenViking state."""
    if state("approval.json"):
        return True
    print(f"--- draft awaiting approval ---\n{draft}\n-------------------------------")
    answer = "yes" if os.environ.get("AUTO_APPROVE") == "1" else input("Publish? [yes/no] ")
    if answer.strip().lower() != "yes":
        return False
    save("approval.json", json.dumps({"by": "auto" if os.environ.get("AUTO_APPROVE") == "1" else "human", "at": time.time()}))
    return True


def main():
    t0 = time.time()
    if state("published.json"):
        return print("already published")
    draft, check, feedback = state("draft.md"), json.loads(state("check.json") or "null"), ""
    print("resumed state:", {"draft": draft is not None, "check": check})
    for attempt in range(3):
        if draft is None:
            draft = writer(feedback)
            save("draft.md", draft)
        if check is None:
            check = checker(draft)
            save("check.json", json.dumps(check))
        print("checker:", check)
        if check["ok"]:
            break
        feedback = f"Previous draft was too close to {check['closest']}; rephrase."
        OV.rm(f"{RUN}/draft.md"); OV.rm(f"{RUN}/check.json"); draft = check = None
    else:
        sys.exit("rejected 3 times")
    t_gate = time.time()
    if not human_gate(draft):
        sys.exit("not approved")
    t_after_gate = time.time()
    os.makedirs("out", exist_ok=True)
    with open(f"out/{SLUG}.md", "w") as f:
        f.write(draft + "\n")
    OV.write(f"{GLOSSARY}/{SLUG}.md", draft, mode="create", wait=True)  # future checks see it
    save("published.json", "{}")
    print(f"published out/{SLUG}.md; wall time excl. gate {(t_gate - t0) + (time.time() - t_after_gate):.1f}s")


if __name__ == "__main__":
    main()
