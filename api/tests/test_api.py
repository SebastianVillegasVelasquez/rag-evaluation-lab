import pytest
from fastapi.testclient import TestClient

from rag_system.api import create_app
from rag_system.settings import ApiSettings


class FakeAnswerer:
    async def answer(self, question):
        yield "You asked: "
        yield question


@pytest.fixture
def client():
    app = create_app(ApiSettings(llm_key="test", llm_model="test"))
    app.state.answerer = FakeAnswerer()
    # Without "with", the client does not load the models.
    return TestClient(app)


def test_the_api_is_healthy(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_the_answer_is_plain_text(client):
    response = client.post("/api/v1/ask", json={"question": "Why?"})
    assert response.text == "You asked: Why?"
    assert response.headers["content-type"].startswith("text/plain")


def test_an_empty_question_is_rejected(client):
    assert client.post("/api/v1/ask", json={"question": ""}).status_code == 422
