# Offline token counter: ChatAgent otherwise downloads a tiktoken file at construction.
from camel.utils import BaseTokenCounter


class ApproxCounter(BaseTokenCounter):
    def count_tokens_from_messages(self, messages):
        return sum(len(str(m.get("content", ""))) // 4 + 4 for m in messages)

    def encode(self, text):
        return list(range(len(text) // 4))

    def decode(self, token_ids):
        return ""
