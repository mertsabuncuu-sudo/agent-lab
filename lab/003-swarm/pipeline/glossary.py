"""Glossary pipeline on openai/swarm: Writer -> Checker -> human gate -> Publisher.

Run: OPENAI_BASE_URL=http://127.0.0.1:8799/v1 OPENAI_API_KEY=sk-local python pipeline/glossary.py ROAS
Set GATE=interactive to be asked at the gate; default auto-approves (unattended run).
"""
import difflib, json, os, sys, time
from pathlib import Path
from swarm import Swarm, Agent
from swarm.types import Result  # not re-exported from the package root

ROOT = Path(__file__).resolve().parent.parent
EXISTING = (ROOT / "fixtures" / "existing.md").read_text()
MAX_SIMILARITY = 0.5


class CountingSwarm(Swarm):  # measurement only: Swarm drops `usage`
    calls, tokens = 0, {"prompt": 0, "completion": 0}

    def get_chat_completion(self, *a, **kw):
        c = super().get_chat_completion(*a, **kw)
        self.calls += 1
        if c.usage:
            self.tokens["prompt"] += c.usage.prompt_tokens
            self.tokens["completion"] += c.usage.completion_tokens
        return c


def submit_draft(draft: str):
    """Submit the finished glossary page (Markdown) for checking."""
    return Result(value="Draft submitted.", agent=checker, context_variables={"draft": draft})


def check_similarity(context_variables):
    """Compare the submitted draft with the existing glossary pages."""
    time.sleep(float(os.getenv("SLOW_CHECK", "0")))  # test hook for the kill/resume test
    ratio = difflib.SequenceMatcher(None, context_variables["draft"].lower(), EXISTING.lower()).ratio()
    if ratio > MAX_SIMILARITY:
        return Result(value=f"REJECTED: similarity {ratio:.2f} to an existing page. Rewrite it in your own words.",
                      agent=writer)
    return Result(value=f"PASS: similarity {ratio:.2f}", context_variables={"checked": True, "similarity": ratio})


def publish(context_variables):
    """Publish the approved draft."""
    if not context_variables.get("approved"):
        return "Refused: no human approval."
    out = ROOT / "out" / f"{context_variables['term'].lower()}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(context_variables["draft"].strip() + "\n")
    return f"Published to out/{out.name}"


writer = Agent(
    name="Writer",
    instructions=lambda cv: (
        f"Write a glossary page in Markdown for the marketing term {cv['term']}: a title line, "
        "**Definition:** (under 60 words), **Worked example:** with concrete numbers, "
        "**Related terms:** exactly three terms. Then call submit_draft with the full page."),
    functions=[submit_draft],
)
checker = Agent(
    name="Checker",
    instructions="Call check_similarity once. If it returns PASS, reply with the single word APPROVED.",
    functions=[check_similarity],
)
publisher = Agent(
    name="Publisher",
    instructions="Call publish once, then reply with its result.",
    functions=[publish],
)


def human_gate(draft: str) -> bool:
    print("\n--- GATE: draft awaiting approval ---\n" + draft + "\n-------------------------------------")
    if os.getenv("GATE") == "interactive":
        return input("Publish? [y/N] ").strip().lower() == "y"
    print("GATE: auto-approved (unattended run)")
    return True


def main(term: str):
    client, t0 = CountingSwarm(), time.time()
    r1 = client.run(agent=writer, messages=[{"role": "user", "content": f"Glossary page for {term}"}],
                    context_variables={"term": term}, max_turns=12)
    t1 = time.time()
    if not r1.context_variables.get("checked"):
        sys.exit("Checker never passed a draft: " + str(r1.messages[-1].get("content")))
    if not human_gate(r1.context_variables["draft"]):  # the pause point: nothing runs until this returns
        sys.exit("Rejected at gate; nothing published.")
    t2 = time.time()
    r2 = client.run(agent=publisher, messages=r1.messages,
                    context_variables={**r1.context_variables, "approved": True}, max_turns=4)
    t3 = time.time()
    print(r2.messages[-1]["content"])
    print(json.dumps({"wall_s_excl_gate": round((t1 - t0) + (t3 - t2), 2), "model_calls": client.calls,
                      "tokens": client.tokens, "similarity": round(r1.context_variables["similarity"], 2),
                      "agents": [m.get("sender") for m in r1.messages + r2.messages if m.get("sender")]}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ROAS")
