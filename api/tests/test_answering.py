from types import SimpleNamespace

import pytest

from rag_system.answering import Answerer
from rag_system.chunking import Chunk
from rag_system.prompt import NO_CONTEXT


class FakeRetriever:
    def __init__(self, *texts):
        self.chunks = [Chunk("a.md", 0, text) for text in texts]

    async def search(self, question):
        return self.chunks

    async def rerank(self, question, chunks):
        return chunks


class FakeLanguageModel:
    """Imitates the client of Groq. An exception among the pieces is raised."""

    def __init__(self, *pieces):
        self.pieces = pieces
        self.chat = SimpleNamespace(completions=self)

    async def create(self, model, messages, stream):
        self.messages = messages
        return self._stream()

    async def _stream(self):
        for piece in self.pieces:
            if isinstance(piece, Exception):
                raise piece
            delta = SimpleNamespace(content=piece)
            yield SimpleNamespace(choices=[SimpleNamespace(delta=delta)])
        yield SimpleNamespace(choices=[])


@pytest.fixture
def outcomes():
    return []


def build_answerer(outcomes, retriever, llm):
    return Answerer(retriever, llm, "model", on_finished=outcomes.append)


async def test_the_answer_arrives_in_pieces(outcomes):
    llm = FakeLanguageModel("Use ", None, "GIN.")
    answerer = build_answerer(outcomes, FakeRetriever("About GIN", "About B-tree"), llm)
    assert [piece async for piece in answerer.answer("Which?")] == ["Use ", "GIN."]

    prompt = llm.messages[-1]["content"]
    assert "About GIN\n\nAbout B-tree" in prompt
    assert "Which?" in prompt
    [outcome] = outcomes
    assert (outcome.status, outcome.chunk_count) == ("answered", 2)


async def test_the_model_is_told_when_there_is_no_context(outcomes):
    llm = FakeLanguageModel("Not covered.")
    answerer = build_answerer(outcomes, FakeRetriever(), llm)
    assert [piece async for piece in answerer.answer("Which?")] == ["Not covered."]
    assert NO_CONTEXT in llm.messages[-1]["content"]
    assert outcomes[0].chunk_count == 0


async def test_a_failure_is_recorded(outcomes):
    llm = FakeLanguageModel("Use ", RuntimeError("no quota"))
    answerer = build_answerer(outcomes, FakeRetriever("About GIN"), llm)
    with pytest.raises(RuntimeError):
        [piece async for piece in answerer.answer("Which?")]
    assert outcomes[0].status == "failed"


async def test_a_visitor_who_leaves_is_recorded(outcomes):
    llm = FakeLanguageModel("Use ", "GIN.")
    answer = build_answerer(outcomes, FakeRetriever("x"), llm).answer("Which?")
    assert await anext(answer) == "Use "
    await answer.aclose()
    assert outcomes[0].status == "cancelled"
