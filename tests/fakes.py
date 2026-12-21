"""Offline chat model with scripted responses for LangChain agent tests."""

from collections.abc import Sequence
from typing import Any, Self

from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field
from langchain_core.embeddings import DeterministicFakeEmbedding
from qdrant_client import QdrantClient


def fake_embeddings():
    """Return deterministic offline embeddings for tests."""
    return DeterministicFakeEmbedding(size=64)


def memory_qdrant():
    """Return an isolated in-memory vector database."""
    return QdrantClient(":memory:")


class FakeChatModel(BaseChatModel):
    """Return scripted text or AI messages, including messages with tool calls."""

    replies: list[str | AIMessage]
    received_messages: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "quickbasket-fake"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> Self:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply_index = len(self.received_messages)
        self.received_messages.append(list(messages))
        if reply_index >= len(self.replies):
            raise AssertionError("The fake model received an unexpected extra call.")

        reply = self.replies[reply_index]
        message = AIMessage(content=reply) if isinstance(reply, str) else reply.model_copy(deep=True)
        return ChatResult(generations=[ChatGeneration(message=message)])
