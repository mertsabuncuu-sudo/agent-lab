from agentuniverse.llm.default.default_openai_llm import DefaultOpenAILLM


class OfflineOpenAILLM(DefaultOpenAILLM):
    """tiktoken downloads its BPE file on first use; approximate instead (no egress)."""

    def get_num_tokens(self, text: str) -> int:
        return len(text) // 4 + 1
