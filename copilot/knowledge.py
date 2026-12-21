"""Load, index and search the QuickBasket help center."""

import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from langchain_core.documents import Document
from qdrant_client import models


def load_help_pages(folder="data/help"):
    pages = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = re.search(r"(?m)^#\s+(.+?)\s*$", text)
        pages.append(Document(page_content=text, metadata={"file": path.name, "title": title.group(1) if title else path.stem}))
    return pages


def split_pages(pages, max_chars=800):
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    chunks = []
    for page in pages:
        sections = re.split(r"(?m)^##\s+(.+?)\s*$", page.page_content)
        for heading, body in zip(sections[1::2], sections[2::2]):
            body = body.strip()
            start = 0
            overlap = min(100, max_chars // 5)
            while start < len(body):
                text = body[start:start + max_chars]
                chunks.append(Document(page_content=text, metadata={**page.metadata, "heading": heading.strip(), "source": f"{page.metadata['title']} › {heading.strip()}"}))
                if start + max_chars >= len(body):
                    break
                start += max_chars - overlap
    return chunks


def build_index(client, embeddings, collection="quickbasket_help", folder="data/help"):
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    vectors = embeddings.embed_documents([chunk.page_content for chunk in chunks]) if chunks else []
    dimension = len(vectors[0]) if vectors else len(embeddings.embed_query("dimension"))
    if client.collection_exists(collection):
        client.delete_collection(collection)
    client.create_collection(collection_name=collection, vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE))
    if chunks:
        points = [models.PointStruct(id=str(uuid5(NAMESPACE_URL, f"{c.metadata['file']}:{i}:{c.page_content}")), vector=v, payload={"text": c.page_content, **c.metadata}) for i, (c, v) in enumerate(zip(chunks, vectors))]
        client.upsert(collection_name=collection, points=points, wait=True)
    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    def __init__(self, client, embeddings, collection="quickbasket_help", min_score=0.6):
        self.client, self.embeddings, self.collection, self.min_score = client, embeddings, collection, min_score

    def search(self, query):
        try:
            vector = self.embeddings.embed_query(query)
            points = self.client.query_points(collection_name=self.collection, query=vector, limit=3, with_payload=True).points
            if not points or points[0].score < self.min_score:
                return {"found": False, "results": [], "error": None}
            return {"found": True, "results": [{"text": p.payload["text"], "source": p.payload["source"], "file": p.payload["file"], "score": p.score} for p in points], "error": None}
        except Exception:
            return {"found": False, "results": [], "error": "The help center is temporarily unavailable."}
