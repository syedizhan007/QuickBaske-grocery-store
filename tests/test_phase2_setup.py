"""Offline checks for the Phase 2 setup contract."""

from copilot import config
from tests.fakes import fake_embeddings, memory_qdrant


def test_P4_fake_embeddings_are_stable_and_64_dimensional():
    embeddings = fake_embeddings()
    first = embeddings.embed_query("delivery")
    assert len(first) == 64
    assert first == embeddings.embed_query("delivery")
    assert first != embeddings.embed_query("refund")


def test_P4_memory_qdrant_is_isolated():
    client = memory_qdrant()
    assert client.get_collections().collections == []
    client.close()


def test_P3_local_vector_client_uses_configured_path(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.setenv("QDRANT_URL", "")
    monkeypatch.setenv("QDRANT_PATH", str(tmp_path / "vectors"))
    client = config.get_vector_client()
    assert client.get_collections().collections == []
    client.close()


def test_P3_cloud_vector_client_receives_settings(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.setenv("QDRANT_URL", "https://example.invalid:6333")
    monkeypatch.setenv("QDRANT_API_KEY", "fake-key")
    captured = {}
    monkeypatch.setattr(config, "QdrantClient", lambda **kw: captured.update(kw))
    config.get_vector_client()
    assert captured == {"url": "https://example.invalid:6333", "api_key": "fake-key"}


def test_P3_embeddings_use_configured_model_and_size(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")
    captured = {}
    monkeypatch.setattr(config, "GoogleGenerativeAIEmbeddings", lambda **kw: captured.update(kw))
    config.get_embeddings()
    assert captured == {"model": "gemini-embedding-001", "output_dimensionality": 768, "google_api_key": "fake-key"}
