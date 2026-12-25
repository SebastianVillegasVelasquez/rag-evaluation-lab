"""What the API sends while it answers a question, in this order.

An answer is complete only if it ends with 'done'.
"""

from typing import Literal

from pydantic import BaseModel


class Fragment(BaseModel):
    """A chunk given to the language model. The answer cites it by its ID."""

    id: str
    document_id: str
    text: str
    score: float


class FragmentsEvent(BaseModel):
    type: Literal["fragments"] = "fragments"
    fragments: list[Fragment]


class TextEvent(BaseModel):
    """The next piece of the answer."""

    type: Literal["text"] = "text"
    text: str


class NoAnswerEvent(BaseModel):
    """Sent instead of the text when the fragments do not have the answer."""

    type: Literal["no_answer"] = "no_answer"


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    configuration_id: str
    latency_ms: int


type AnswerEvent = FragmentsEvent | TextEvent | NoAnswerEvent | DoneEvent
