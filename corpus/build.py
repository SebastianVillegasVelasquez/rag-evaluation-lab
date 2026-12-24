"""Downloads the chosen pages of the PostgreSQL manual and converts them to Markdown.

The result is committed, so this only runs again to change the pages or the version:

    uv run --project api --group corpus python corpus/build.py
"""

import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from markdownify import markdownify

VERSION = 19
BASE_URL = f"https://www.postgresql.org/docs/{VERSION}"
OUTPUT = Path(__file__).parent / "postgresql"
PAGES = [
    "explicit-locking",
    "indexes-bitmap-scans",
    "indexes-expressional",
    "indexes-index-only-scans",
    "indexes-intro",
    "indexes-multicolumn",
    "indexes-partial",
    "indexes-types",
    "indexes-unique",
    "mvcc-intro",
    "planner-stats",
    "routine-vacuuming",
    "runtime-config-query",
    "runtime-config-resource",
    "runtime-config-vacuum",
    "textsearch-controls",
    "textsearch-indexes",
    "textsearch-intro",
    "textsearch-tables",
    "transaction-iso",
    "using-explain",
    "wal-async-commit",
    "wal-configuration",
    "wal-intro",
]


def to_markdown(html: str, url: str) -> str:
    content = BeautifulSoup(html, "html.parser").select_one("#docContent")
    if content is None:
        raise ValueError(f"{url} has no manual content")
    for extra in content.select(".navheader, .navfooter, .id_link, .indexterm, .toc"):
        extra.decompose()
    for link in content.select("a"):
        link.unwrap()
    # A definition list has no Markdown equivalent: the term becomes a paragraph.
    for term in content.select("dt"):
        term.name = "p"
    for tag in content.select("dl, dd"):
        tag.unwrap()

    text = markdownify(
        str(content),
        heading_style="ATX",
        escape_asterisks=False,
        escape_underscores=False,
    )
    text = text.replace("\N{NO-BREAK SPACE}", " ")
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return f"{text}\n\nSource: {url}\n"


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    with httpx.Client(timeout=30) as client:
        for page in PAGES:
            url = f"{BASE_URL}/{page}.html"
            markdown = to_markdown(client.get(url).raise_for_status().text, url)
            path = OUTPUT / f"{page}.md"
            path.write_text(markdown, encoding="utf-8", newline="\n")
            print(f"{path.name}: {len(markdown):,} characters")


if __name__ == "__main__":
    main()
