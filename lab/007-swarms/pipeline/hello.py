# README "Quickstart" example, model name changed to one the local endpoint serves.
from swarms import Agent

agent = Agent(
    model_name="gpt-4o-mini",
    max_loops="auto",
    interactive=True,
    temperature=None,
)
agent.run("What are the key benefits of using a multi-agent system?")
