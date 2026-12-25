import argparse
import asyncio
import sys
from collections.abc import Sequence

from groq import AsyncGroq, RateLimitError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from rag_system.answer_evaluation import LLM_CALLS_PER_QUESTION, AnswerEvaluator
from rag_system.chunking import CONFIGURATIONS, PRODUCTION
from rag_system.database import create_tables
from rag_system.documents import DocumentError, load_documents
from rag_system.evaluation_store import EvaluatedAnswer, EvaluationStore, Setup
from rag_system.golden_set import (
    GoldenSetError,
    golden_set_version,
    load_golden_set,
)
from rag_system.ingestion import ingest_documents
from rag_system.judge import build_judge
from rag_system.locks import INDEX_LOCK, hold_lock
from rag_system.metrics import hit_at_k, mean_reciprocal_rank
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository
from rag_system.retrieval import build_retriever
from rag_system.retrieval_evaluation import QuestionResult, evaluate_retrieval
from rag_system.settings import AnswerSettings, Settings
from rag_system.verdict import THRESHOLDS, average, decide


class EvaluationError(ValueError):
    """The evaluation cannot start."""


class IndexBusyError(RuntimeError):
    """Something else is changing the index."""


async def ingest(
    engine: AsyncEngine, settings: Settings, configuration_id: str, delete_missing: bool
) -> None:
    async with hold_lock(engine, INDEX_LOCK) as lock:
        if lock is None:
            raise IndexBusyError("The API is changing the index. Try again later")
        report = await ingest_documents(
            load_documents(settings.corpus_dir),
            CONFIGURATIONS[configuration_id],
            ChunkRepository(engine, configuration_id),
            Embedder(settings.embedding_model),
            delete_missing,
        )
    print(f"New: {len(report.new)}")
    print(f"Modified: {len(report.modified)}")
    print(f"Unchanged: {len(report.unchanged)}")
    print(f"Missing{' (deleted)' if delete_missing else ''}: {len(report.missing)}")


async def search(
    engine: AsyncEngine, settings: Settings, configuration_id: str, question: str
) -> None:
    retriever = build_retriever(engine, settings, configuration_id)
    ranked = await retriever.rerank(question, await retriever.search(question))
    for chunk, score in ranked:
        print(f"--- {score:.2f} {chunk.document_id}, character {chunk.start}")
        print(f"{chunk.text}\n")


async def evaluate(
    engine: AsyncEngine, settings: Settings, configuration_id: str
) -> None:
    documents = load_documents(settings.corpus_dir)
    questions = load_golden_set(settings.golden_set, documents)
    retriever = build_retriever(engine, settings, configuration_id)
    results = await evaluate_retrieval(retriever, questions)
    print_results(results, settings)


async def evaluate_answers(
    engine: AsyncEngine,
    settings: AnswerSettings,
    configuration_id: str,
    limit: int | None,
    resume_id: int | None,
) -> None:
    documents = load_documents(settings.corpus_dir)
    questions = load_golden_set(settings.golden_set, documents)[:limit]
    store = EvaluationStore(engine)
    setup = Setup(
        configuration_id=configuration_id,
        golden_set_version=golden_set_version(settings.golden_set),
        question_count=len(questions),
        llm_model=settings.llm_model,
        embedding_model=settings.embedding_model,
        reranker_model=settings.reranker_model,
        search_limit=settings.search_limit,
        rerank_limit=settings.rerank_limit,
        min_rerank_score=settings.min_rerank_score,
    )
    evaluation_id = await open_evaluation(store, setup, resume_id)
    print(f"Evaluation {evaluation_id} of {configuration_id}")
    print(f"About {LLM_CALLS_PER_QUESTION} model calls for each question\n")

    retriever = build_retriever(engine, settings, configuration_id)
    # The free quota of Groq has a limit per minute, so it is worth insisting.
    llm = AsyncGroq(api_key=settings.llm_key.get_secret_value(), max_retries=10)
    judge = build_judge(llm, settings.llm_model, retriever.embedder)
    evaluator = AnswerEvaluator(retriever, llm, settings.llm_model, judge, store)

    print("faith.  relev.  prec.  recall  question")
    try:
        async for answer in evaluator.run(evaluation_id, questions):
            print_answer(answer)
    except RateLimitError:
        sys.exit(
            "\nThe quota of the language model ran out. The answers are kept: "
            f"repeat the command with --resume {evaluation_id} to continue"
        )
    print_verdict(await store.list_answers(evaluation_id))


async def open_evaluation(
    store: EvaluationStore, setup: Setup, resume_id: int | None
) -> int:
    if resume_id is None:
        return await store.create(setup)
    evaluation = await store.get(resume_id)
    if evaluation is None:
        raise EvaluationError(f"Evaluation {resume_id} does not exist")
    if evaluation.setup != setup:
        raise EvaluationError(
            f"Evaluation {resume_id} is not comparable. It used {evaluation.setup}"
        )
    await store.reopen(resume_id)
    return resume_id


def print_answer(answer: EvaluatedAnswer) -> None:
    cells = [format_score(score) for score in answer.scores.values()]
    print("   ".join(cells), f"  {answer.question}", flush=True)
    if answer.error:
        print(answer.error, file=sys.stderr)


def print_verdict(answers: Sequence[EvaluatedAnswer]) -> None:
    averages = average([answer.scores for answer in answers])
    print()
    for metric, score in averages.items():
        print(f"{metric:<18}{format_score(score)}  at least {THRESHOLDS[metric]:.2f}")
    print(f"Verdict: {decide(averages) or 'none, a metric is missing'}")


def format_score(score: float | None) -> str:
    return " -- " if score is None else f"{score:.2f}"


def print_results(results: Sequence[QuestionResult], settings: Settings) -> None:
    print("search  rerank  question")
    for result in results:
        search_rank = result.search_rank or "-"
        rerank_rank = result.rerank_rank or "-"
        print(f"{search_rank:^6}  {rerank_rank:^6}  {result.question.text}")

    print()
    stages = [
        ("search", [result.search_rank for result in results], settings.search_limit),
        ("rerank", [result.rerank_rank for result in results], settings.rerank_limit),
    ]
    for name, ranks, k in stages:
        print(
            f"{name}  hit@1 {hit_at_k(ranks, 1):.2f}  hit@{k} {hit_at_k(ranks, k):.2f}"
            f"  MRR {mean_reciprocal_rank(ranks):.2f}"
        )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="rag")
    parser.add_argument(
        "--configuration", choices=CONFIGURATIONS, default=PRODUCTION.id
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest_command = commands.add_parser("ingest", help="index the documents")
    ingest_command.add_argument("--delete-missing", action="store_true")

    search_command = commands.add_parser("search", help="find chunks for a question")
    search_command.add_argument("question")

    commands.add_parser("evaluate", help="measure the search with the golden set")

    answers_command = commands.add_parser(
        "evaluate-answers", help="measure the answers, with a language model as judge"
    )
    answers_command.add_argument(
        "--limit", type=int, help="only the first questions, to save quota"
    )
    answers_command.add_argument(
        "--resume", type=int, metavar="ID", help="continue an evaluation that stopped"
    )
    return parser.parse_args()


async def run(arguments: argparse.Namespace) -> None:
    settings = Settings()
    configuration_id = arguments.configuration
    engine = create_async_engine(settings.database_url)
    try:
        await create_tables(engine)
        match arguments.command:
            case "ingest":
                await ingest(
                    engine, settings, configuration_id, arguments.delete_missing
                )
            case "search":
                await search(engine, settings, configuration_id, arguments.question)
            case "evaluate":
                await evaluate(engine, settings, configuration_id)
            case "evaluate-answers":
                await evaluate_answers(
                    engine,
                    AnswerSettings(),
                    configuration_id,
                    arguments.limit,
                    arguments.resume,
                )
    finally:
        await engine.dispose()


def main() -> None:
    # A Windows console cannot print every character of the documents by default.
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        asyncio.run(run(parse_arguments()))
    except ConnectionError:
        sys.exit("The database is not available. Start it with: docker compose up -d")
    except (
        FileNotFoundError,
        DocumentError,
        GoldenSetError,
        EvaluationError,
        IndexBusyError,
    ) as error:
        sys.exit(str(error))
