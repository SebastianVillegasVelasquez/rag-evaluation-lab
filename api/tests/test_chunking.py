from itertools import pairwise

import pytest

from rag_system.chunking import CONFIGURATIONS, by_sentence, fixed_size, recursive

DOCUMENT = "\n\n".join(
    [
        "# Title",
        "First sentence. Second one, a bit longer than the first! Is this a third?",
        "| a | b |\n| --- | --- |\n" + "| some cell | another cell |\n" * 40,
        "x" * 3000,
        "Ünïcödé at the end.   ",
    ]
)

everyone = pytest.mark.parametrize(
    "configuration", CONFIGURATIONS.values(), ids=CONFIGURATIONS
)


def cut(strategy, text, size, overlap):
    return [text[start:end] for start, end in strategy(text, size, overlap)]


@everyone
def test_a_chunk_knows_its_position(configuration):
    for chunk in configuration.chunk(DOCUMENT):
        assert DOCUMENT[chunk.start : chunk.end] == chunk.text


@everyone
def test_chunks_fit_and_lose_nothing(configuration):
    chunks = configuration.chunk(DOCUMENT)
    covered = {i for chunk in chunks for i in range(chunk.start, chunk.end)}
    missing = {i for i, char in enumerate(DOCUMENT) if not char.isspace()} - covered
    assert not missing
    assert max(len(chunk.text) for chunk in chunks) <= configuration.size


@everyone
def test_no_chunk_is_inside_another(configuration):
    chunks = configuration.chunk(DOCUMENT)
    for previous, following in pairwise(chunks):
        assert previous.start < following.start
        assert previous.end < following.end


@everyone
@pytest.mark.parametrize("text", ["", " \n\n "])
def test_an_empty_document_has_no_chunks(configuration, text):
    assert configuration.chunk(text) == []


def test_fixed_size_ignores_the_words():
    assert cut(fixed_size, "abcdefgh", 4, 1) == ["abcd", "defg", "gh"]


def test_sentences_stay_whole_and_the_short_ones_are_repeated():
    text = "One two. Go. Three four."
    assert cut(by_sentence, text, 15, 4) == ["One two. Go.", "Go. Three four."]


def test_recursive_prefers_the_limits_of_the_paragraphs():
    text = "Aa. Bb.\n\nCc. Dd.\n\nA paragraph that is too long."
    assert cut(recursive, text, 20, 0) == [
        "Aa. Bb.\n\nCc. Dd.",
        "A paragraph that is",
        "too long.",
    ]
