import json

import pytest
from fastapi.testclient import TestClient

from rag_system.api import create_app
from rag_system.events import NoAnswerEvent, TextEvent
from rag_system.export_openapi import CONTRACT, build_contract
from rag_system.settings import ApiSettings


class FakeAnswerer:
    async def answer(self, question):
        yield TextEvent(text=question)
        yield NoAnswerEvent()


@pytest.fixture
def client():
    app = create_app(ApiSettings(llm_key="test", llm_model="test"))
    app.state.answerer = FakeAnswerer()
    # Without "with", the client does not load the models.
    return TestClient(app)


def test_the_api_is_healthy(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_every_line_is_an_event(client):
    response = client.post("/api/v1/ask", json={"question": "Why?"})
    assert [json.loads(line) for line in response.text.splitlines()] == [
        {"type": "text", "text": "Why?"},
        {"type": "no_answer"},
    ]


def test_an_empty_question_is_rejected(client):
    assert client.post("/api/v1/ask", json={"question": ""}).status_code == 422


def test_the_contract_is_up_to_date():
    """If it fails, run: uv run python -m rag_system.export_openapi"""
    assert CONTRACT.read_text(encoding="utf-8") == build_contract()
