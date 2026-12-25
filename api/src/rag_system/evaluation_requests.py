"""The part of the API that starts evaluations. It needs the operator key."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from rag_system.answer_evaluation import build_setup
from rag_system.evaluation_store import ContextJudge, Evaluation, EvaluationStore
from rag_system.golden_set import load_questions
from rag_system.job_store import JobConflictError
from rag_system.lab import EvaluationResponse, Store, describe_evaluation
from rag_system.operation import ConfigurationIds, Engine
from rag_system.operator_key import require_operator
from rag_system.repository import ChunkRepository
from rag_system.settings import ApiSettings

router = APIRouter(
    prefix="/api/v1/evaluations",
    dependencies=[Depends(require_operator)],
    responses={401: {"description": "The operator key is missing or wrong"}},
)


class EvaluationRequest(BaseModel):
    configuration_ids: ConfigurationIds
    question_limit: int | None = Field(
        default=None, ge=1, description="Only the first questions, to save quota."
    )
    context_judge: ContextJudge = Field(
        default="llm", description="The ranges spend less quota."
    )


def get_settings(request: Request) -> ApiSettings:
    return request.app.state.settings


async def get_evaluation(evaluation_id: int, store: Store) -> Evaluation:
    evaluation = await store.get(evaluation_id)
    if evaluation is None:
        raise HTTPException(404, f"Evaluation {evaluation_id} does not exist")
    return evaluation


Settings = Annotated[ApiSettings, Depends(get_settings)]
ExistingEvaluation = Annotated[Evaluation, Depends(get_evaluation)]


@router.post("", status_code=202)
async def start_evaluations(
    body: EvaluationRequest, engine: Engine, settings: Settings, store: Store
) -> list[EvaluationResponse]:
    """Evaluates each configuration in the background, one after another.

    It spends quota of the language model: see '/golden-set'.
    """
    for configuration_id in body.configuration_ids:
        if not await ChunkRepository(engine, configuration_id).document_ids():
            raise HTTPException(422, f"{configuration_id} is not indexed yet")

    questions = load_questions(settings.golden_set)[: body.question_limit]
    try:
        evaluation_ids = await store.enqueue(
            [
                build_setup(
                    settings, configuration_id, len(questions), body.context_judge
                )
                for configuration_id in body.configuration_ids
            ]
        )
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return [await describe(id, store) for id in evaluation_ids]


@router.post("/{evaluation_id}/cancel", status_code=202)
async def cancel_evaluation(
    evaluation: ExistingEvaluation, store: Store
) -> EvaluationResponse:
    """The answers that were already scored are kept."""
    try:
        await store.cancel(evaluation.id)
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await describe(evaluation.id, store)


@router.post("/{evaluation_id}/retry", status_code=202)
async def retry_evaluation(
    evaluation: ExistingEvaluation, settings: Settings, store: Store
) -> EvaluationResponse:
    """Repeats only the questions that are missing a score."""
    setup = evaluation.setup
    current = build_setup(
        settings, setup.configuration_id, setup.question_count, setup.context_judge
    )
    if current != setup:
        raise HTTPException(409, "The questions or the models changed. Start a new one")
    try:
        await store.retry(evaluation.id)
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await describe(evaluation.id, store)


async def describe(evaluation_id: int, store: EvaluationStore) -> EvaluationResponse:
    evaluation = await get_evaluation(evaluation_id, store)
    answers = await store.list_answers(evaluation_id)
    return describe_evaluation(evaluation, [answer.scores for answer in answers])
