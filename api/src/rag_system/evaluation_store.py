"""Keeps the evaluations of the answers, so that they can be compared over time."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    ColumnElement,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Integer,
    Row,
    Table,
    Text,
    false,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.database import metadata
from rag_system.events import Fragment
from rag_system.job_store import JobConflictError
from rag_system.locks import NEW_JOB_LOCK
from rag_system.verdict import THRESHOLDS, Scores

# Incomplete means that every question was answered, but a score is missing.
Status = Literal["queued", "running", "completed", "incomplete", "failed", "cancelled"]
FailureReason = Literal["llm_quota", "setup_changed", "interrupted", "internal"]
# Who scores the two metrics of the context: the language model, or the positions of
# the chunks. The language model always scores the two of the answer.
ContextJudge = Literal["llm", "ranges"]

EVALUATIONS = Table(
    "evaluations",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("status", Text, nullable=False, server_default="running"),
    Column("failure_reason", Text),
    Column("error_message", Text),
    # The API runs it, and not the command line.
    Column("in_background", Boolean, nullable=False, server_default=false()),
    Column("cancel_requested", Boolean, nullable=False, server_default=false()),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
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
    Column("context_judge", Text, nullable=False, server_default="llm"),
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
    # It writes the answers and also judges them, except what the ranges do.
    llm_model: str
    embedding_model: str
    reranker_model: str
    search_limit: int
    rerank_limit: int
    min_rerank_score: float | None
    context_judge: ContextJudge


@dataclass(frozen=True, slots=True)
class Evaluation:
    id: int
    status: Status
    failure_reason: FailureReason | None
    in_background: bool
    cancel_requested: bool
    created_at: datetime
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
        """Adds an evaluation that starts now, in the command line."""
        async with self._engine.begin() as connection:
            return await connection.scalar(
                insert(EVALUATIONS).values(asdict(setup)).returning(EVALUATIONS.c.id)
            )

    async def reopen(self, evaluation_id: int) -> None:
        """Continues an evaluation in the command line."""
        await self._update(
            evaluation_id,
            status="running",
            in_background=False,
            failure_reason=None,
            error_message=None,
            finished_at=None,
        )

    async def enqueue(self, setups: Sequence[Setup]) -> list[int]:
        """Adds evaluations that wait for their turn in the API.

        Raises:
            JobConflictError: If a configuration is already being evaluated.
        """
        columns = EVALUATIONS.c
        async with self._engine.begin() as connection:
            # Without it, two simultaneous requests could both find none active.
            await connection.execute(select(func.pg_advisory_xact_lock(NEW_JOB_LOCK)))
            active = await connection.scalars(
                select(columns.configuration_id)
                .where(columns.status.in_(["queued", "running"]))
                .where(columns.configuration_id.in_(s.configuration_id for s in setups))
            )
            if busy := sorted(set(active)):
                raise JobConflictError(f"Already being evaluated: {', '.join(busy)}")
            values = [
                {**asdict(setup), "status": "queued", "in_background": True}
                for setup in setups
            ]
            created = await connection.scalars(
                insert(EVALUATIONS).returning(columns.id, sort_by_parameter_order=True),
                values,
            )
            return list(created)

    async def next_queued(self) -> Evaluation | None:
        """The one that has waited the longest."""
        query = (
            select(EVALUATIONS)
            .where(EVALUATIONS.c.status == "queued")
            .order_by(EVALUATIONS.c.id)
            .limit(1)
        )
        async with self._engine.connect() as connection:
            row = (await connection.execute(query)).first()
        return read_evaluation(row) if row else None

    async def start(self, evaluation_id: int) -> bool:
        """Returns False if it was cancelled just before."""
        return await self._update(
            evaluation_id,
            EVALUATIONS.c.status == "queued",
            status="running",
            failure_reason=None,
            error_message=None,
            finished_at=None,
        )

    async def cancel(self, evaluation_id: int) -> None:
        """Cancels an evaluation that waits, or asks the runner to stop it.

        Raises:
            JobConflictError: If it has finished, or runs in the command line.
        """
        columns = EVALUATIONS.c
        if await self._update(
            evaluation_id,
            columns.status == "queued",
            status="cancelled",
            finished_at=func.now(),
        ):
            return
        if not await self._update(
            evaluation_id,
            columns.status == "running",
            columns.in_background,
            cancel_requested=True,
        ):
            raise JobConflictError(f"Evaluation {evaluation_id} cannot be cancelled")

    async def retry(self, evaluation_id: int) -> None:
        """Puts it back in the queue, to complete only what is missing.

        Raises:
            JobConflictError: If nothing is missing.
        """
        if not await self._update(
            evaluation_id,
            EVALUATIONS.c.status.in_(["incomplete", "failed", "cancelled"]),
            status="queued",
            in_background=True,
            cancel_requested=False,
        ):
            raise JobConflictError(f"Evaluation {evaluation_id} is not missing answers")

    async def fail_interrupted(self) -> None:
        """Fails those that the API was running when it stopped."""
        async with self._engine.begin() as connection:
            await connection.execute(
                update(EVALUATIONS)
                .where(EVALUATIONS.c.status == "running", EVALUATIONS.c.in_background)
                .values(
                    status="failed",
                    failure_reason="interrupted",
                    finished_at=func.now(),
                )
            )

    async def finish(
        self,
        evaluation_id: int,
        status: Status,
        failure_reason: FailureReason | None = None,
        error_message: str | None = None,
    ) -> None:
        await self._update(
            evaluation_id,
            status=status,
            failure_reason=failure_reason,
            error_message=error_message,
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

    async def _update(
        self, evaluation_id: int, *conditions: ColumnElement[bool], **values
    ) -> bool:
        """Changes an evaluation that meets the conditions. Tells whether it did."""
        query = (
            update(EVALUATIONS)
            .where(EVALUATIONS.c.id == evaluation_id, *conditions)
            .values(**values)
        )
        async with self._engine.begin() as connection:
            result = await connection.execute(query)
        return result.rowcount > 0


def read_evaluation(row: Row) -> Evaluation:
    return Evaluation(
        id=row.id,
        status=row.status,
        failure_reason=row.failure_reason,
        in_background=row.in_background,
        cancel_requested=row.cancel_requested,
        created_at=row.created_at,
        finished_at=row.finished_at,
        setup=Setup(
            **{field.name: getattr(row, field.name) for field in fields(Setup)}
        ),
    )


def read_scores(row: Row) -> Scores:
    return {metric: getattr(row, metric) for metric in THRESHOLDS}
