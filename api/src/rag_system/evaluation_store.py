"""Keeps the evaluations of the answers, so that they can be compared over time."""

from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Integer,
    Row,
    Table,
    Text,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.database import metadata
from rag_system.events import Fragment
from rag_system.verdict import THRESHOLDS, Scores

# Incomplete means that every question was answered, but a score is missing.
Status = Literal["running", "completed", "incomplete", "failed"]
FailureReason = Literal["llm_quota", "interrupted", "internal"]

EVALUATIONS = Table(
    "evaluations",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("status", Text, nullable=False, server_default="running"),
    Column("failure_reason", Text),
    Column("started_at", DateTime(timezone=True), server_default=func.now()),
    Column("finished_at", DateTime(timezone=True)),
    Column("configuration_id", Text, nullable=False),
    Column("golden_set_version", Text, nullable=False),
    Column("question_count", Integer, nullable=False),
    Column("llm_model", Text, nullable=False),
    Column("embedding_model", Text, nullable=False),
    Column("reranker_model", Text, nullable=False),
    Column("search_limit", Integer, nullable=False),
    Column("rerank_limit", Integer, nullable=False),
    Column("min_rerank_score", Float),
)

EVALUATED_ANSWERS = Table(
    "evaluated_answers",
    metadata,
    Column(
        "evaluation_id",
        ForeignKey("evaluations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("question_id", Text, primary_key=True),
    Column("question", Text, nullable=False),
    Column("reference", Text, nullable=False),
    Column("answer", Text, nullable=False),
    Column("fragments", JSON, nullable=False),
    *(Column(metric, Float) for metric in THRESHOLDS),
    Column("error", Text),
)


@dataclass(frozen=True, slots=True)
class Setup:
    """What an evaluation measures. Two with the same setup can be compared."""

    configuration_id: str
    golden_set_version: str
    question_count: int
    # It writes the answers and also judges them.
    llm_model: str
    embedding_model: str
    reranker_model: str
    search_limit: int
    rerank_limit: int
    min_rerank_score: float | None


@dataclass(frozen=True, slots=True)
class Evaluation:
    id: int
    status: Status
    failure_reason: FailureReason | None
    started_at: datetime
    finished_at: datetime | None
    setup: Setup


@dataclass(frozen=True, slots=True)
class EvaluatedAnswer:
    question_id: str
    question: str
    reference: str
    answer: str
    fragments: list[Fragment]
    scores: Scores
    error: str | None

    @property
    def is_complete(self) -> bool:
        return None not in self.scores.values()


class EvaluationStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create(self, setup: Setup) -> int:
        async with self._engine.begin() as connection:
            return await connection.scalar(
                insert(EVALUATIONS).values(asdict(setup)).returning(EVALUATIONS.c.id)
            )

    async def reopen(self, evaluation_id: int) -> None:
        await self._update(
            evaluation_id, status="running", failure_reason=None, finished_at=None
        )

    async def finish(
        self,
        evaluation_id: int,
        status: Status,
        failure_reason: FailureReason | None = None,
    ) -> None:
        await self._update(
            evaluation_id,
            status=status,
            failure_reason=failure_reason,
            finished_at=func.now(),
        )

    async def get(self, evaluation_id: int) -> Evaluation | None:
        query = select(EVALUATIONS).where(EVALUATIONS.c.id == evaluation_id)
        async with self._engine.connect() as connection:
            row = (await connection.execute(query)).first()
        return read_evaluation(row) if row else None

    async def list_all(self) -> list[Evaluation]:
        """The most recent one first."""
        query = select(EVALUATIONS).order_by(EVALUATIONS.c.id.desc())
        async with self._engine.connect() as connection:
            rows = await connection.execute(query)
        return [read_evaluation(row) for row in rows]

    async def save_answer(self, evaluation_id: int, answer: EvaluatedAnswer) -> None:
        """Replaces the answer to the same question, if there was one."""
        values = {
            "question": answer.question,
            "reference": answer.reference,
            "answer": answer.answer,
            "fragments": [fragment.model_dump() for fragment in answer.fragments],
            "error": answer.error,
            **answer.scores,
        }
        query = (
            upsert(EVALUATED_ANSWERS)
            .values(
                evaluation_id=evaluation_id, question_id=answer.question_id, **values
            )
            .on_conflict_do_update(
                index_elements=["evaluation_id", "question_id"], set_=values
            )
        )
        async with self._engine.begin() as connection:
            await connection.execute(query)

    async def list_answers(self, evaluation_id: int) -> list[EvaluatedAnswer]:
        query = (
            select(EVALUATED_ANSWERS)
            .where(EVALUATED_ANSWERS.c.evaluation_id == evaluation_id)
            .order_by(EVALUATED_ANSWERS.c.question_id)
        )
        async with self._engine.connect() as connection:
            rows = await connection.execute(query)
        return [
            EvaluatedAnswer(
                question_id=row.question_id,
                question=row.question,
                reference=row.reference,
                answer=row.answer,
                fragments=[Fragment(**fragment) for fragment in row.fragments],
                scores=read_scores(row),
                error=row.error,
            )
            for row in rows
        ]

    async def list_scores(self) -> dict[int, list[Scores]]:
        """The scores of every answer, by evaluation."""
        columns = EVALUATED_ANSWERS.c
        query = select(
            columns.evaluation_id, *(columns[metric] for metric in THRESHOLDS)
        )
        scores = defaultdict(list)
        async with self._engine.connect() as connection:
            for row in await connection.execute(query):
                scores[row.evaluation_id].append(read_scores(row))
        return scores

    async def _update(self, evaluation_id: int, **values) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                update(EVALUATIONS)
                .where(EVALUATIONS.c.id == evaluation_id)
                .values(**values)
            )


def read_evaluation(row: Row) -> Evaluation:
    return Evaluation(
        id=row.id,
        status=row.status,
        failure_reason=row.failure_reason,
        started_at=row.started_at,
        finished_at=row.finished_at,
        setup=Setup(
            **{field.name: getattr(row, field.name) for field in fields(Setup)}
        ),
    )


def read_scores(row: Row) -> Scores:
    return {metric: getattr(row, metric) for metric in THRESHOLDS}
