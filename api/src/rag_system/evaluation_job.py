"""An evaluation of the answers that runs in the background of the API."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from groq import RateLimitError
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.answer_evaluation import (
    AnswerEvaluator,
    build_llm,
    build_setup,
    select_questions,
)
from rag_system.evaluation_store import (
    ContextJudge,
    Evaluation,
    EvaluationStore,
    Status,
)
from rag_system.job_store import JobError
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository
from rag_system.retrieval import Retriever
from rag_system.settings import AnswerSettings

if TYPE_CHECKING:
    from rag_system.judge import Judge


def load_judge(
    settings: AnswerSettings, embedder: Embedder, context_judge: ContextJudge
) -> "Judge":
    # RAGAS takes long to load, so the API does not do it until it is needed.
    from rag_system.judge import build_judge

    return build_judge(build_llm(settings), settings.llm_model, embedder, context_judge)


@dataclass(frozen=True, slots=True)
class EvaluationJobHandler:
    engine: AsyncEngine
    settings: AnswerSettings
    # The one of production, which already has the models loaded.
    retriever: Retriever
    store: EvaluationStore
    load_judge: Callable[[AnswerSettings, Embedder, ContextJudge], "Judge"]

    async def run(self, evaluation: Evaluation) -> Status:
        """Evaluates the questions that are not complete yet.

        Raises:
            JobError: If the setup changed, or the quota of the model ran out.
        """
        setup = evaluation.setup
        questions = select_questions(
            self.settings, setup.context_judge, setup.question_count
        )
        current = build_setup(
            self.settings, setup.configuration_id, len(questions), setup.context_judge
        )
        if current != setup:
            raise JobError("setup_changed", f"The setup is now {current}")

        evaluator = AnswerEvaluator(
            replace(
                self.retriever,
                repository=ChunkRepository(self.engine, setup.configuration_id),
            ),
            build_llm(self.settings),
            self.settings.llm_model,
            await asyncio.to_thread(
                self.load_judge,
                self.settings,
                self.retriever.embedder,
                setup.context_judge,
            ),
            self.store,
        )
        try:
            async for _ in evaluator.run(evaluation.id, questions):
                pass
        except RateLimitError as error:
            raise JobError("llm_quota", str(error)) from error

        answers = await self.store.list_answers(evaluation.id)
        is_complete = all(answer.is_complete for answer in answers)
        return "completed" if is_complete else "incomplete"
