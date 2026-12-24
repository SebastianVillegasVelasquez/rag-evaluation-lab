import argparse
import asyncio
import sys
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from rag_system.chunking import CONFIGURATIONS, PRODUCTION
from rag_system.documents import load_documents
from rag_system.evaluation import QuestionResult, evaluate_retrieval
from rag_system.golden_set import GoldenSetError, load_golden_set
from rag_system.ingestion import ingest_documents
from rag_system.metrics import hit_at_k, mean_reciprocal_rank
from rag_system.models import Embedder, Reranker
from rag_system.repository import ChunkRepository, create_tables
from rag_system.retrieval import Retriever
from rag_system.settings import Settings


async def ingest(
    engine: AsyncEngine, settings: Settings, configuration_id: str, delete_missing: bool
) -> None:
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
    chunks = await retriever.rerank(question, await retriever.search(question))
    for chunk in chunks:
        print(f"--- {chunk.document_id}, character {chunk.start}\n{chunk.text}\n")


async def evaluate(
    engine: AsyncEngine, settings: Settings, configuration_id: str
) -> None:
    documents = load_documents(settings.corpus_dir)
    questions = load_golden_set(settings.golden_set, documents)
    retriever = build_retriever(engine, settings, configuration_id)
    results = await evaluate_retrieval(retriever, questions)
    print_results(results, settings)


def build_retriever(
    engine: AsyncEngine, settings: Settings, configuration_id: str
) -> Retriever:
    return Retriever(
        ChunkRepository(engine, configuration_id),
        Embedder(settings.embedding_model),
        Reranker(settings.reranker_model),
        settings.search_limit,
        settings.rerank_limit,
        settings.min_rerank_score,
    )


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
    finally:
        await engine.dispose()


def main() -> None:
    # A Windows console cannot print every character of the documents by default.
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        asyncio.run(run(parse_arguments()))
    except ConnectionError:
        sys.exit("The database is not available. Start it with: docker compose up -d")
    except (FileNotFoundError, GoldenSetError) as error:
        sys.exit(str(error))
