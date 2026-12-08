# Smallest example, after examples/hello_world.py in the MetaGPT repo.
import asyncio
from metagpt.llm import LLM


async def main():
    llm = LLM()
    print(await llm.aask("hello world"))
    print(await llm.aask("Answer in one word: what is 2+2?", system_msgs=["You are terse."]))


asyncio.run(main())
