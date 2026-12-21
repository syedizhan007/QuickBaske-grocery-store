"""Load settings and construct the QuickBasket chat model."""

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient


def get_embeddings():
    """Construct the configured Gemini embeddings without exposing credentials."""
    load_dotenv()
    return GoogleGenerativeAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
        output_dimensionality=int(os.getenv("EMBEDDING_DIM", "768")),
        google_api_key=os.getenv("GOOGLE_API_KEY", ""),
    )


def get_vector_client(*, force_disable_check_same_thread=False):
    """Connect to configured cloud Qdrant, or the local Qdrant folder."""
    load_dotenv()
    url = os.getenv("QDRANT_URL", "").strip()
    if url:
        return QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY", ""))
    kwargs = {"path": os.getenv("QDRANT_PATH", "qdrant_data")}
    if force_disable_check_same_thread:
        kwargs["force_disable_check_same_thread"] = True
    return QdrantClient(**kwargs)


def get_model() -> BaseChatModel:
    """Create the configured Gemini chat model with retries and rate limiting."""
    load_dotenv()
    key = os.getenv("GOOGLE_API_KEY", "").strip()
    model = os.getenv("MODEL", "").strip()
    if not key:
        raise SystemExit("Set GOOGLE_API_KEY in .env before running the model check.")
    if not model:
        raise SystemExit("Set MODEL in .env, for example google_genai:gemini-3.1-flash-lite.")

    try:
        requests_per_minute = int(os.getenv("REQUESTS_PER_MINUTE", "6"))
        if requests_per_minute < 1:
            raise ValueError
    except ValueError:
        raise SystemExit("REQUESTS_PER_MINUTE must be a positive integer.") from None

    return init_chat_model(
        model,
        api_key=key,
        max_retries=2,
        rate_limiter=InMemoryRateLimiter(
            requests_per_second=requests_per_minute / 60,
            check_every_n_seconds=0.1,
            max_bucket_size=1,
        ),
    )


def store_today() -> str:
    """Return the configured date for the store's rules."""
    load_dotenv()
    return os.getenv("STORE_TODAY", "2026-12-21").strip()


def main() -> None:
    """Send one smoke-test message to the configured model."""
    reply = get_model().invoke("Reply with one short greeting.")
    print(reply.text)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rag":
        print(len(get_embeddings().embed_query("QuickBasket help")))
        client = get_vector_client()
        try:
            client.get_collections()
            print("Qdrant OK")
        finally:
            client.close()
    else:
        main()
