"""Answers the golden set like a visitor would get it, and scores the answers."""

import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from groq import AsyncGroq, RateLimitError

from rag_system.answering import find_chunks, generate, name_fragments
from rag_system.documents import load_documents
from rag_system.evaluation_store import (
    ContextJudge,
    EvaluatedAnswer,
    EvaluationStore,
    Setup,
)
from rag_system.golden_set import (
    Question,
    golden_set_version,
    load_golden_set,
    load_questions,
)
from rag_system.prompt import NO_ANSWER
from rag_system.retrieval import Retriever
from rag_system.settings import AnswerSettings

if TYPE_CHECKING:
    # RAGAS takes long to load, and the API only needs it to evaluate.
    from rag_system.judge import Judge

# The answer, two for faithfulness and three for relevancy. If the language model
# also judges the context, three for precision (one per chunk) and one for recall.
LLM_CALLS_PER_QUESTION: dict[ContextJudge, int] = {"llm": 10, "ranges": 6}

NO_ANSWER_TEXT = "The documents do not contain the answer."


@dataclass(frozen=True, slots=True)
class AnswerEvaluator:
    retriever: Retriever
    llm: AsyncGroq
    llm_model: str
    judge: "Judge"
    store: EvaluationStore

    async def run(
        self, evaluation_id: int, questions: Sequence[Question]
    ) -> AsyncIterator[EvaluatedAnswer]:
        """Evaluates the questions that are not complete yet.

        Each answer is stored as soon as it is scored, so nothing is lost if the
        quota of the language model runs out.
        """
        try:
            stored = await self.store.list_answers(evaluation_id)
            done = {answer.question_id for answer in stored if answer.is_complete}
            for question in questions:
                if question.id not in done:
                    answer = await self._evaluate(question)
                    await self.store.save_answer(evaluation_id, answer)
                    yield answer
        except RateLimitError:
            await self.store.finish(evaluation_id, "failed", "llm_quota")
            raise
        except Exception:
            await self.store.finish(evaluation_id, "failed", "internal")
            raise
        except BaseException:
            await self.store.finish(evaluation_id, "failed", "interrupted")
            raise

        answers = await self.store.list_answers(evaluation_id)
        is_complete = all(answer.is_complete for answer in answers)
        await self.store.finish(
            evaluation_id, "completed" if is_complete else "incomplete"
        )

    async def _evaluate(self, question: Question) -> EvaluatedAnswer:
        ranked = await find_chunks(self.retriever, question.text)
        fragments = name_fragments(ranked)
        pieces = generate(self.llm, self.llm_model, question.text, fragments)
        answer = clean_answer("".join([piece async for piece in pieces]))
        scores, error = await self.judge.score(
            question=question,
            answer=answer,
            chunks=[chunk for chunk, _ in ranked],
        )
        return EvaluatedAnswer(
            question_id=question.id,
            question=question.text,
            reference=question.reference,
            answer=answer,
            fragments=fragments,
            scores=scores,
            error=error,
        )


def select_questions(
    settings: AnswerSettings, context_judge: ContextJudge, limit: int | None
) -> list[Question]:
    """Only the ranges need to find the evidence in the documents."""
    if context_judge == "llm":
        return load_questions(settings.golden_set)[:limit]
    documents = load_documents(settings.corpus_dir)
    return load_golden_set(settings.golden_set, documents)[:limit]


def build_setup(
    settings: AnswerSettings,
    configuration_id: str,
    question_count: int,
    context_judge: ContextJudge,
) -> Setup:
    return Setup(
        configuration_id=configuration_id,
        golden_set_version=golden_set_version(settings.golden_set),
        question_count=question_count,
        llm_model=settings.llm_model,
        embedding_model=settings.embedding_model,
        reranker_model=settings.reranker_model,
        search_limit=settings.search_limit,
        rerank_limit=settings.rerank_limit,
        min_rerank_score=settings.min_rerank_score,
        context_judge=context_judge,
    )


def build_llm(settings: AnswerSettings) -> AsyncGroq:
    # The free quota of Groq has a limit per minute, so it is worth insisting.
    return AsyncGroq(api_key=settings.llm_key.get_secret_value(), max_retries=10)


def clean_answer(answer: str) -> str:
    """Removes the marks that the web replaces, because the judge does not know them."""
    if answer.strip() == NO_ANSWER:
        return NO_ANSWER_TEXT
    return re.sub(r"\s*\[f\d+\]", "", answer).strip()
