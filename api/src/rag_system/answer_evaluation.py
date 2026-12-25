"""Answers the golden set like a visitor would get it, and scores the answers."""

import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from groq import AsyncGroq, RateLimitError

from rag_system.answering import find_fragments, generate
from rag_system.evaluation_store import EvaluatedAnswer, EvaluationStore
from rag_system.golden_set import Question
from rag_system.judge import Judge
from rag_system.prompt import NO_ANSWER
from rag_system.retrieval import Retriever

# The answer, two for faithfulness, three for relevancy, three for precision (one
# per chunk) and one for recall.
LLM_CALLS_PER_QUESTION = 10

NO_ANSWER_TEXT = "The documents do not contain the answer."


@dataclass(frozen=True, slots=True)
class AnswerEvaluator:
    retriever: Retriever
    llm: AsyncGroq
    llm_model: str
    judge: Judge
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
        fragments = await find_fragments(self.retriever, question.text)
        pieces = generate(self.llm, self.llm_model, question.text, fragments)
        answer = clean_answer("".join([piece async for piece in pieces]))
        scores, error = await self.judge.score(
            question=question.text,
            answer=answer,
            contexts=[fragment.text for fragment in fragments],
            reference=question.reference,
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


def clean_answer(answer: str) -> str:
    """Removes the marks that the web replaces, because the judge does not know them."""
    if answer.strip() == NO_ANSWER:
        return NO_ANSWER_TEXT
    return re.sub(r"\s*\[f\d+\]", "", answer).strip()
