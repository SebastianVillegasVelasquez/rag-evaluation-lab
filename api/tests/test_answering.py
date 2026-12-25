import pytest
from fakes import FakeLanguageModel, FakeRetriever

from rag_system.answering import Answerer, read_answer
from rag_system.events import DoneEvent, FragmentsEvent, NoAnswerEvent, TextEvent
from rag_system.prompt import NO_FRAGMENTS


@pytest.fixture
def outcomes():
    return []


def build_answerer(outcomes, retriever, llm):
    return Answerer(
        retriever, llm, "model", "recursive-256-20", on_finished=outcomes.append
    )


async def test_the_fragments_arrive_before_the_answer(outcomes):
    llm = FakeLanguageModel("Use ", None, "GIN [f1].")
    answerer = build_answerer(outcomes, FakeRetriever("About GIN", "About BRIN"), llm)
    found, *texts, done = [event async for event in answerer.answer("Which?")]

    assert isinstance(found, FragmentsEvent)
    assert [fragment.id for fragment in found.fragments] == ["f1", "f2"]
    assert texts == [TextEvent(text="Use "), TextEvent(text="GIN [f1].")]
    assert isinstance(done, DoneEvent)
    assert "[f1]\nAbout GIN\n\n[f2]\nAbout BRIN" in llm.prompt
    assert "Which?" in llm.prompt
    assert [(o.status, o.chunk_count) for o in outcomes] == [("answered", 2)]


async def test_the_model_is_told_when_nothing_is_found(outcomes):
    llm = FakeLanguageModel("NO_ANSWER")
    answerer = build_answerer(outcomes, FakeRetriever(), llm)
    events = [event async for event in answerer.answer("Which?")]
    assert [event.type for event in events] == ["fragments", "no_answer", "done"]
    assert NO_FRAGMENTS in llm.prompt


async def test_a_failure_is_sent_and_recorded(outcomes):
    llm = FakeLanguageModel("Use ", RuntimeError("no quota"))
    answerer = build_answerer(outcomes, FakeRetriever("About GIN"), llm)
    events = [event async for event in answerer.answer("Which?")]
    assert [event.type for event in events] == ["fragments", "text", "error"]
    assert [outcome.status for outcome in outcomes] == ["failed"]


async def test_a_visitor_who_leaves_is_recorded(outcomes):
    answerer = build_answerer(outcomes, FakeRetriever("x"), FakeLanguageModel("Use"))
    events = answerer.answer("Which?")
    await anext(events)
    await events.aclose()
    assert [outcome.status for outcome in outcomes] == ["cancelled"]


@pytest.mark.parametrize(
    ("pieces", "expected"),
    [
        (["NO_", "ANSWER", "\n"], [NoAnswerEvent()]),
        (["N", "ormal"], [TextEvent(text="Normal")]),
        (["Yes. ", "NO"], [TextEvent(text="Yes. "), TextEvent(text="NO")]),
        (["NO_ANSWER", " is a mark"], [TextEvent(text="NO_ANSWER is a mark")]),
        ([], []),
    ],
)
async def test_the_mark_of_no_answer_can_arrive_in_pieces(pieces, expected):
    async def stream():
        for piece in pieces:
            yield piece

    assert [event async for event in read_answer(stream())] == expected
