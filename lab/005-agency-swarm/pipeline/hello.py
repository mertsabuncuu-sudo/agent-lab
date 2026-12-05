# README "Getting Started" example, pointed at the local endpoint.
import asyncio
from agents import set_default_openai_api, set_tracing_disabled  # fix 1+2: local endpoint has no Responses API; no tracing upload
set_default_openai_api("chat_completions"); set_tracing_disabled(True)
from agency_swarm import Agency, Agent, function_tool

@function_tool
def my_custom_tool(example_field: str) -> str:
    """A brief description of what the custom tool does."""
    return f"Result: {example_field}"

ceo = Agent(name="CEO", description="Responsible for client communication.",
            instructions="You must converse with other agents to ensure complete task execution.",
            tools=[my_custom_tool], model="gpt-4o-mini")
dev = Agent(name="Developer", description="Executes tasks.", instructions="Do the task.", model="gpt-4o-mini")
agency = Agency(ceo, communication_flows=[ceo > dev])

async def main():
    resp = await agency.get_response("Ask the Developer for a one-line project skeleton, then call my_custom_tool with it.")
    print(resp.final_output)

asyncio.run(main())
