# README "Starting with ChatAgent" example, search tool removed (DuckDuckGo is unreachable here).
from camel.models import ModelFactory
from camel.types import ModelPlatformType, ModelType
from camel.agents import ChatAgent
from offline_counter import ApproxCounter  # fix 3: no tiktoken download

model = ModelFactory.create(
    model_platform=ModelPlatformType.OPENAI,
    model_type=ModelType.GPT_4O,
    model_config_dict={"temperature": 0.0},
    token_counter=ApproxCounter(),
)
agent = ChatAgent(model=model)
r1 = agent.step("What is CAMEL-AI?")
print(r1.msgs[0].content)
r2 = agent.step("What is the Github link to CAMEL framework?")
print(r2.msgs[0].content)
print("usage:", r2.info.get("usage"))
