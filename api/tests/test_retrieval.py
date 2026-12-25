import pytest

from rag_system.chunking import Chunk
from rag_system.retrieval import Retriever

LOW, HIGH, MEDIUM = (Chunk(name, 0, name) for name in ("low", "high", "medium"))


class FakeReranker:
    def score(self, question, texts):
        return [{"low": 0.1, "medium": 0.5, "high": 0.9}[text] for text in texts]


def build_retriever(**options):
    return Retriever(None, None, FakeReranker(), search_limit=5, **options)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"rerank_limit": 3}, [HIGH, MEDIUM, LOW]),
        ({"rerank_limit": 1}, [HIGH]),
        ({"rerank_limit": 3, "min_rerank_score": 0.5}, [HIGH, MEDIUM]),
    ],
)
async def test_rerank_keeps_the_best(options, expected):
    retriever = build_retriever(**options)
    ranked = await retriever.rerank("?", [LOW, HIGH, MEDIUM])
    assert [chunk for chunk, _ in ranked] == expected


async def test_there_is_nothing_to_rerank_without_chunks():
    assert await build_retriever(rerank_limit=3).rerank("?", []) == []
