from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages
from tests.fakes import fake_embeddings, memory_qdrant


def test_K1_load_pages():
    pages = load_help_pages()
    page = next(p for p in pages if p.metadata['file'] == '03-delivery-times-and-fees.md')
    assert page.metadata['title'] == 'Delivery times and fees'
    assert len(pages) == 20


def test_K2_sections_and_boundaries():
    chunks = split_pages(load_help_pages())
    fee = next(c for c in chunks if c.metadata['source'] == 'Delivery times and fees › Delivery fee')
    assert 'Rs 150' in fee.page_content
    for n in (799, 800, 801):
        parts = split_pages([Document(page_content='# Title\n\n## Section\n' + 'x' * n, metadata={'file': 'test.md', 'title': 'Title'})])
        assert parts and all(len(c.page_content) <= 800 for c in parts)
        assert len(parts) == (1 if n <= 800 else 2)


def test_K3_K4_K5_rebuild():
    client = memory_qdrant(); embeddings = fake_embeddings()
    one = build_index(client, embeddings)
    two = build_index(client, embeddings)
    assert one == two and one['pages'] == 20 and one['chunks'] > 20
    assert client.count('quickbasket_help', exact=True).count == one['chunks']
    chunk = split_pages(load_help_pages())[0]
    assert HelpSearch(client, embeddings).search(chunk.page_content)['found']
    client.close()


def test_K6_results():
    client = memory_qdrant(); embeddings = fake_embeddings(); build_index(client, embeddings)
    chunk = next(c for c in split_pages(load_help_pages()) if c.metadata['source'] == 'Delivery times and fees › Delivery fee')
    result = HelpSearch(client, embeddings, min_score=-1).search(chunk.page_content)
    assert result['found'] and 1 <= len(result['results']) <= 3
    assert all(set(r) == {'text', 'source', 'file', 'score'} for r in result['results'])
    assert [r['score'] for r in result['results']] == sorted((r['score'] for r in result['results']), reverse=True)
    assert result['results'][0]['source'] == chunk.metadata['source']
    client.close()


@pytest.mark.parametrize('score,found', [(0.599, False), (0.6, True), (0.601, True)])
def test_K7_cutoff(score, found):
    client = Mock(); client.query_points.return_value.points = [Mock(score=score, payload={'text': 'x', 'source': 's', 'file': 'f'})]
    result = HelpSearch(client, fake_embeddings(), min_score=0.6).search('delivery')
    assert result['found'] is found
    assert bool(result['results']) is found


def test_K8_failure():
    client = Mock(); client.query_points.side_effect = RuntimeError('offline')
    result = HelpSearch(client, fake_embeddings()).search('milk')
    assert result['found'] is False and result['results'] == [] and result['error']


def test_K1_empty_folder(tmp_path: Path):
    assert load_help_pages(tmp_path) == []


def test_K2_long_sections_overlap():
    text = ''.join(chr(65 + (i % 26)) for i in range(801))
    parts = split_pages([Document(page_content='# Title\n## Section\n' + text, metadata={'file': 'test.md', 'title': 'Title'})])
    assert len(parts) == 2 and parts[0].page_content[-100:] == parts[1].page_content[:100]
