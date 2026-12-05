"""Glossary pipeline on agency-swarm: Writer > Checker flow, then Publisher; gate = needs_approval on publish."""
import asyncio, difflib, json, os, sys, time
from pathlib import Path
from agents import Runner, set_default_openai_api, set_tracing_disabled
from agency_swarm import Agency, Agent, function_tool

set_default_openai_api("chat_completions"); set_tracing_disabled(True)  # local endpoint: no Responses API, no trace upload
ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "out" / "threads.json"   # agency-swarm thread persistence (resume test)
DRAFT = {}

@function_tool
def check_similarity(draft: str) -> str:
    """Compare the draft with existing glossary pages. Returns OK or REJECT with a score."""
    time.sleep(float(os.getenv("SLOW_CHECK", "0")))  # lets us kill the run during step 2
    score = difflib.SequenceMatcher(None, draft, (ROOT / "fixtures/existing.md").read_text()).ratio()
    if score > 0.5:
        return f"REJECT score={score:.2f}: too similar to an existing page, rewrite it."
    DRAFT["text"] = draft
    return f"OK score={score:.2f}"

@function_tool(needs_approval=True)  # human gate: the SDK pauses the run before this tool executes
def publish(term: str) -> str:
    """Publish the last checked draft to out/<term>.md."""
    if "text" not in DRAFT:
        return "ERROR: no checked draft"
    (ROOT / "out" / f"{term.lower()}.md").write_text(DRAFT["text"].strip() + "\n")
    return "published"

M = "gpt-4o-mini"
writer = Agent(name="Writer", model=M, description="Drafts glossary pages.", instructions=(
    "Draft a Markdown glossary page for the given term: '# TERM (expansion)', '**Definition:**' under 60 words, "
    "'**Worked example:**' with numbers, '**Related terms:**' with three terms. Send the full draft to Checker. "
    "If Checker says REJECT, rewrite and resend. When Checker says OK, reply DONE."))
checker = Agent(name="Checker", model=M, description="Rejects drafts that repeat existing pages.", tools=[check_similarity],
                instructions="Call check_similarity with the exact draft you received and reply with its result verbatim.")
publisher = Agent(name="Publisher", model=M, description="Publishes approved drafts.", tools=[publish],
                  instructions="Call publish with the term you are given, then reply with the result.")

def load(chat_id=None):
    return json.loads(STATE.read_text()) if STATE.exists() else []

agency = Agency(writer, publisher, communication_flows=[writer > checker],
                load_threads_callback=load, save_threads_callback=lambda m: STATE.write_text(json.dumps(m)))

def gate(items) -> bool:
    for it in items:
        print(f"\n--- GATE: {it.raw_item.name}({it.raw_item.arguments}) ---\n{DRAFT.get('text')}\n")
    return input("approve? [y/N] ").lower() == "y" if os.getenv("GATE") == "interactive" else True

async def main():
    t0 = time.time()
    r = await agency.get_response("Write the glossary page for ROAS.")           # steps 1-2: Writer <-> Checker
    print("writer:", r.final_output)
    r = await agency.get_response("Publish the term ROAS.", recipient_agent="Publisher")
    t_gate = time.time()
    if not r.interruptions:                                                       # SDK pauses before publish()
        sys.exit("no approval interruption: refusing to publish")
    state = r.to_state()
    for it in r.interruptions:                                                    # step 3: human gate
        state.approve(it) if gate([it]) else state.reject(it)
    t_gate = time.time() - t_gate
    r = await Runner.run(publisher, state)                                        # step 4: resume, publish runs
    print("publisher:", r.final_output)
    print(f"wall {time.time() - t0 - t_gate:.1f}s (gate excluded); out exists: {(ROOT / 'out/roas.md').exists()}")

if __name__ == "__main__":
    asyncio.run(main())
