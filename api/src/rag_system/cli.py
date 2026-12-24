import argparse
import sys
from collections.abc import Iterable

import psycopg

from rag_system.chunking import CONFIGURATIONS, PRODUCTION, Configuration
from rag_system.documents import load_documents
from rag_system.evaluation import evaluate_retrieval
from rag_system.golden_set import GoldenSetError, load_golden_set
from rag_system.indexing import index_documents
from rag_system.models import Embedder, Reranker
from rag_system.retrieval import Retriever
from rag_system.settings import Settings
from rag_system.store import Store


def ingest(
    store: Store, settings: Settings, chosen: list[Configuration], delete_missing: bool
) -> None:
    documents = load_documents(settings.corpus_dir)
    embedder = Embedder(settings.embedding_model)
    for configuration in chosen:
        report = index_documents(
            documents, configuration, store, embedder, delete_missing
        )
        print(
            f"{configuration.id}: {len(report.new)} new,"
            f" {len(report.modified)} modified, {len(report.unchanged)} unchanged"
        )
        if report.missing:
            action = "deleted" if delete_missing else "no longer in the folder"
            print(f"  {action}: {', '.join(report.missing)}")


def search(store: Store, settings: Settings, chosen: str, question: str) -> None:
    retriever = _retriever(store, settings)
    chunks = retriever.rerank(question, retriever.search(chosen, question))
    if not chunks:
        raise LookupError(f"{chosen} is not indexed")
    for chunk in chunks[: settings.kept]:
        print(f"\n[{chunk.score:.2f}] {chunk.document}:{chunk.start}\n{chunk.text}")


def evaluate(store: Store, settings: Settings, chosen: list[Configuration]) -> None:
    questions = load_golden_set(
        settings.golden_set, load_documents(settings.corpus_dir)
    )
    retriever, kept = _retriever(store, settings), settings.kept
    print(f"{'':15}{'search':^16}{'reranked':^16}{'best score, lowest-highest':>30}")
    print(
        f"{'configuration':15}{f'hit@{kept}':>8}{'MRR':>8}{f'hit@{kept}':>8}{'MRR':>8}"
        f"{'answered':>16}{'not answered':>16}"
    )
    missed = {}
    for configuration in chosen:
        report = evaluate_retrieval(retriever, configuration.id, questions, kept)
        missed[configuration.id] = report.missed
        print(
            f"{configuration.id:15}"
            f"{report.searched.hit_at(kept):8.2f}{report.searched.mrr:8.2f}"
            f"{report.reranked.hit_at(kept):8.2f}{report.reranked.mrr:8.2f}"
            f"{_range(report.answerable_scores):>16}"
            f"{_range(report.unanswerable_scores):>16}"
        )
    print("\nMissed after reranking:")
    for configuration_id, ids in missed.items():
        print(f"  {configuration_id}: {', '.join(ids) or 'none'}")


def _retriever(store: Store, settings: Settings) -> Retriever:
    return Retriever(
        store,
        Embedder(settings.embedding_model),
        Reranker(settings.reranker_model),
        settings.candidates,
    )


def _range(scores: Iterable[float]) -> str:
    scores = list(scores)
    return f"{min(scores):.1f} / {max(scores):.1f}" if scores else "-"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rag")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help in (
        ("ingest", "index the documents that are new or modified"),
        ("evaluate", "measure the retrieval with the golden set"),
    ):
        command = commands.add_parser(name, help=help)
        command.add_argument(
            "configurations",
            nargs="*",
            metavar="configuration",
            help=f"one or more of: {', '.join(CONFIGURATIONS)}. All by default",
        )
        if name == "ingest":
            command.add_argument("--delete-missing", action="store_true")
    command = commands.add_parser("search", help="show the chunks for a question")
    command.add_argument("question")
    command.add_argument(
        "--configuration", choices=CONFIGURATIONS, default=PRODUCTION.id
    )
    return parser


def main() -> None:
    # The documents have characters that a Windows console cannot always encode.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = _parser()
    options = parser.parse_args()
    settings = Settings()
    if options.command != "search":
        if unknown := set(options.configurations) - set(CONFIGURATIONS):
            parser.error(f"unknown configuration: {', '.join(sorted(unknown))}")
        ids = options.configurations or CONFIGURATIONS
        chosen = [CONFIGURATIONS[id] for id in ids]
    try:
        with Store.open(settings.database_url) as store:
            if options.command == "ingest":
                ingest(store, settings, chosen, options.delete_missing)
            elif options.command == "evaluate":
                evaluate(store, settings, chosen)
            else:
                search(store, settings, options.configuration, options.question)
    except (FileNotFoundError, GoldenSetError, LookupError) as error:
        sys.exit(str(error))
    except psycopg.OperationalError as error:
        sys.exit(f"The database is not available: {error}")
