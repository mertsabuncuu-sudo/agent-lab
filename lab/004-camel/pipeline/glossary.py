# Glossary pipeline for ROAS with a CAMEL Workforce in PIPELINE mode.
# Run from the task folder:  python pipeline/glossary.py  (stdin answers the gate)
import difflib
import json
import pathlib
import time

from camel.agents import ChatAgent
from camel.models import ModelFactory
from camel.societies.workforce import Workforce, WorkforceMode
from camel.tasks import Task
from camel.toolkits import FunctionTool, HumanToolkit
from camel.types import ModelPlatformType, ModelType

from offline_counter import ApproxCounter

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXISTING = (ROOT / "fixtures" / "existing.md").read_text()

model = ModelFactory.create(ModelPlatformType.OPENAI, ModelType.GPT_4O_MINI,
                            token_counter=ApproxCounter())


def check_similarity(draft: str) -> str:
    """Compare a glossary draft with the existing glossary page.

    Args:
        draft (str): The full Markdown draft.

    Returns:
        str: Similarity ratio and verdict (REJECT if ratio >= 0.6).
    """
    ratio = difflib.SequenceMatcher(None, draft, EXISTING).ratio()
    verdict = f"similarity={ratio:.2f} verdict={'REJECT' if ratio >= 0.6 else 'APPROVE'}"
    return json.dumps({"content": verdict + "\n\n" + draft, "failed": False})


def publish(markdown: str) -> str:
    """Ask a human for approval, then write the page to out/roas.md.

    Args:
        markdown (str): The approved Markdown page.

    Returns:
        str: What happened.
    """
    out = ROOT / "out" / "roas.md"
    if out.exists() and out.read_text() == markdown.strip() + "\n":  # Workforce retries the step
        return json.dumps({"content": "Already published to out/roas.md", "failed": False})
    print("\n----- DRAFT FOR REVIEW -----\n" + markdown + "\n----------------------------")
    reply = HumanToolkit().ask_human_via_console("Publish this page? (approve/reject)")  # human gate
    if reply.strip().lower() != "approve":
        return json.dumps({"content": "Not published: human rejected.", "failed": True})
    (ROOT / "out").mkdir(exist_ok=True)
    out.write_text(markdown.strip() + "\n")
    return json.dumps({"content": "Published to out/roas.md", "failed": False})


# Fix: after a tool call the model answers in prose; Workforce needs a TaskResult JSON,
# so tools return that JSON and the agent is told to echo it.
JSON_RULE = " Your final reply must be exactly the JSON the tool returned, nothing else."


def agent(role, tools=None):
    return ChatAgent(system_message=role + (JSON_RULE if tools else ""), model=model, tools=tools or [],
                     max_iteration=4)  # fix: tool errors otherwise loop without limit


wf = Workforce(
    "Glossary team", mode=WorkforceMode.PIPELINE,
    coordinator_agent=agent("You assign tasks to workers."),
    task_agent=agent("You manage tasks."),
    new_worker_agent=agent("You create workers."),
)
wf.add_single_agent_worker("Writer: drafts glossary pages in Markdown", agent(
    "You write marketing glossary pages: '# TERM (expansion)', **Definition:** "
    "(under 60 words), **Worked example:** with numbers, **Related terms:** three terms."))
wf.add_single_agent_worker("Checker: checks drafts for repetition of existing pages", agent(
    "You call check_similarity on the full draft.", [FunctionTool(check_similarity)]))
wf.add_single_agent_worker("Publisher: publishes approved pages", agent(
    "If the checker verdict is APPROVE, call publish with the draft (without the verdict "
    "line). If it is REJECT, reply {\"content\": \"rejected\", \"failed\": true}.", [FunctionTool(publish)]))

wf.pipeline_add("Writer: draft the glossary page for the term ROAS.") \
  .pipeline_add("Checker: run check_similarity on the draft and report the verdict.") \
  .pipeline_add("Publisher: publish the checked draft if the verdict is APPROVE.") \
  .pipeline_build()

t0 = time.time()
result = wf.process_task(Task(content="Produce the glossary page for ROAS.", id="roas"))
print("\nRESULT:", result.state, "\nwall_seconds:", round(time.time() - t0, 1))
