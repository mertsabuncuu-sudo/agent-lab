"""Glossary pipeline for ROAS on swarms: Writer -> Checker -> HumanGate -> Publisher,
run as one SequentialWorkflow. Writer is a swarms Agent; Checker, the gate and the
publisher are plain members (anything with .name and .run(task))."""
import difflib, os, sys, time
from pathlib import Path
from swarms import Agent, SequentialWorkflow

ROOT = Path(__file__).resolve().parent.parent
EXISTING = (ROOT / "fixtures" / "existing.md").read_text()
LLM = dict(model_name="gpt-4o-mini", llm_base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:8799/v1"),
           llm_api_key=os.getenv("LLM_API_KEY", "sk-local"), max_loops=1, temperature=None)

writer = Agent(agent_name="Writer", **LLM, system_prompt=(
    "You write glossary pages in Markdown, in exactly this layout:\n"
    "# TERM (full name)\n\n**Definition:** under 60 words.\n\n**Worked example:** one example with numbers.\n\n"
    "**Related terms:** three terms.\nReturn only the page."))
class Checker:  # an LLM judge (first try) rejected a clean ROAS draft, so this is deterministic
    name = "Checker"
    def run(self, task, *a, **k):
        draft = task.split("Writer: ", 1)[1].strip()
        score = difflib.SequenceMatcher(None, draft.lower(), EXISTING.lower()).ratio()
        return f"{'REJECT' if score > 0.6 else 'APPROVE'} (similarity {score:.2f} vs existing.md)"

def split(text):  # members get the shared conversation flattened as "Name: content" turns
    draft = text.split("Writer: ", 1)[1].split("\n\nChecker: ", 1)[0].strip()
    verdict = text.rsplit("Checker: ", 1)[1].split("\n\n", 1)[0].strip()
    return draft, verdict

class HumanGate:
    name = "HumanGate"
    def run(self, task, *a, **k):
        draft, verdict = split(task)
        if not verdict.upper().startswith("APPROVE"):
            raise SystemExit(f"Checker rejected the draft: {verdict}")
        print("\n===== HUMAN GATE: draft awaiting approval =====\n" + draft)
        t = time.time()
        answer = "y" if os.getenv("AUTO_APPROVE") == "1" else input("Publish? [y/N] ")
        HumanGate.waited = time.time() - t
        if answer.strip().lower() != "y":
            raise SystemExit("Not approved; nothing published.")
        return "APPROVED"

class Publisher:
    name = "Publisher"
    def run(self, task, *a, **k):
        out = ROOT / "out" / "roas.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text(split(task)[0] + "\n")
        return f"published {out.relative_to(ROOT)}"

if __name__ == "__main__":
    HumanGate.waited = 0.0
    flow = SequentialWorkflow(name="glossary", agents=[writer, Checker(), HumanGate(), Publisher()],
                              output_type="final", autosave="--autosave" in sys.argv)
    t0 = time.time()
    result = flow.run("Write the glossary page for the term: ROAS")
    print(result)
    print("WRITER_USAGE", writer.usage)
    print(f"WALL_SECONDS={time.time() - t0 - HumanGate.waited:.1f} (gate wait excluded)")
