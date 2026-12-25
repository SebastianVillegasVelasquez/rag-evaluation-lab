"""The part of the API that shows the evaluations."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from rag_system.answer_evaluation import LLM_CALLS_PER_QUESTION
from rag_system.chunking import CONFIGURATIONS, PRODUCTION
from rag_system.evaluation_store import (
    ContextJudge,
    Evaluation,
    EvaluationStore,
    FailureReason,
    Status,
)
from rag_system.events import Fragment
from rag_system.golden_set import golden_set_version, load_questions
from rag_system.verdict import (
    THRESHOLDS,
    Metric,
    Scores,
    Verdict,
    average,
    decide,
    margin,
    worst_margin,
)

router = APIRouter(prefix="/api/v1")


class ConfigurationResponse(BaseModel):
    id: str
    size: int = Field(description="In characters, like the overlap.")
    overlap: int
    is_production: bool


class CallsResponse(BaseModel):
    llm: int
    ranges: int


class GoldenSetResponse(BaseModel):
    version: str
    question_count: int
    llm_calls_per_question: CallsResponse = Field(
        description="Approximate, by who judges the context."
    )


class MetricResponse(BaseModel):
    metric: Metric
    score: float | None
    threshold: float
    margin: float | None = Field(
        description="Distance to the threshold, negative when it is not reached."
    )


class EvaluationResponse(BaseModel):
    id: int
    status: Status
    failure_reason: FailureReason | None
    in_background: bool = Field(description="The API runs it, not a console.")
    cancel_requested: bool
    created_at: datetime
    finished_at: datetime | None
    configuration_id: str
    golden_set_version: str
    question_count: int
    answered_count: int
    llm_model: str
    context_judge: ContextJudge = Field(
        description="Who scores the precision and the recall of the context."
    )
    metrics: list[MetricResponse] = Field(description="Averages of the answers.")
    verdict: Verdict | None = Field(description="Null if it has not finished.")


class AnswerResponse(BaseModel):
    question_id: str
    question: str
    reference: str
    answer: str
    fragments: list[Fragment]
    metrics: list[MetricResponse]


def get_store(request: Request) -> EvaluationStore:
    return request.app.state.evaluation_store


Store = Annotated[EvaluationStore, Depends(get_store)]


@router.get("/configurations")
async def list_configurations() -> list[ConfigurationResponse]:
    return [
        ConfigurationResponse(
            id=configuration.id,
            size=configuration.size,
            overlap=configuration.overlap,
            is_production=configuration is PRODUCTION,
        )
        for configuration in CONFIGURATIONS.values()
    ]


@router.get("/golden-set")
async def describe_golden_set(request: Request) -> GoldenSetResponse:
    """The questions of the next evaluations, and what each one costs."""
    path = request.app.state.settings.golden_set
    return GoldenSetResponse(
        version=golden_set_version(path),
        question_count=len(load_questions(path)),
        llm_calls_per_question=CallsResponse(**LLM_CALLS_PER_QUESTION),
    )


@router.get("/evaluations")
async def list_evaluations(store: Store) -> list[EvaluationResponse]:
    """The most recent one first."""
    scores = await store.list_scores()
    return [
        describe_evaluation(evaluation, scores[evaluation.id])
        for evaluation in await store.list_all()
    ]


@router.get("/evaluations/{evaluation_id}/answers")
async def list_answers(evaluation_id: int, store: Store) -> list[AnswerResponse]:
    """The worst one first."""
    if await store.get(evaluation_id) is None:
        raise HTTPException(404, f"Evaluation {evaluation_id} does not exist")
    answers = await store.list_answers(evaluation_id)
    answers.sort(key=lambda answer: worst_margin(answer.scores))
    return [
        AnswerResponse(
            question_id=answer.question_id,
            question=answer.question,
            reference=answer.reference,
            answer=answer.answer,
            fragments=answer.fragments,
            metrics=describe_scores(answer.scores),
        )
        for answer in answers
    ]


def describe_evaluation(
    evaluation: Evaluation, answers: list[Scores]
) -> EvaluationResponse:
    averages = average(answers)
    has_finished = evaluation.status in ("completed", "incomplete")
    return EvaluationResponse(
        id=evaluation.id,
        status=evaluation.status,
        failure_reason=evaluation.failure_reason,
        in_background=evaluation.in_background,
        cancel_requested=evaluation.cancel_requested,
        created_at=evaluation.created_at,
        finished_at=evaluation.finished_at,
        configuration_id=evaluation.setup.configuration_id,
        golden_set_version=evaluation.setup.golden_set_version,
        question_count=evaluation.setup.question_count,
        answered_count=len(answers),
        llm_model=evaluation.setup.llm_model,
        context_judge=evaluation.setup.context_judge,
        metrics=describe_scores(averages),
        verdict=decide(averages) if has_finished else None,
    )


def describe_scores(scores: Scores) -> list[MetricResponse]:
    return [
        MetricResponse(
            metric=metric,
            score=score,
            threshold=THRESHOLDS[metric],
            margin=None if score is None else margin(metric, score),
        )
        for metric, score in scores.items()
    ]
