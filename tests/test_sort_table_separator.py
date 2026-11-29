"""Regression tests for associating the catalogue with its own separator."""

from collections import Counter
import importlib.util
from pathlib import Path
import re
from unittest.mock import Mock

import pytest


CATEGORY_TABLE = (
    "## Categories\n\n"
    "| Category | Description | Repos | Guide |\n"
    "|---|---|:---:|:---:|\n"
    "| Agents | Tools | 2 | Guide |\n\n"
)
HEADING = "## Complete catalogue\n\n"
HEADER = "|<ins>#</ins>| Repo | Repo_Stars | User_Stars | Language | Description | Year |\n"
SEPARATOR = "|---|---|---|---|---|---|---|\n"
ALPHA = "|1| [alpha](https://github.com/acme/alpha) | badge | owner | Python | Alpha | 2025 |\n"
BETA = "|2| [beta](https://github.com/acme/beta) | badge | owner | Python | Beta | 2026 |\n"
FOOTER = "\n## Contributors\n\nSynthetic footer.\n"


@pytest.fixture
def sorter(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    path = Path(__file__).resolve().parents[1] / "sort_table.py"
    spec = importlib.util.spec_from_file_location("sort_table", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def stars(monkeypatch, sorter):
    lookup = Mock(side_effect={"acme/alpha": 10, "acme/beta": 20}.__getitem__)
    monkeypatch.setattr(sorter, "get_github_stars", lookup)
    monkeypatch.setattr(sorter.time, "sleep", lambda _: None)
    monkeypatch.setattr(
        sorter.requests, "get", Mock(side_effect=AssertionError("Unexpected network call"))
    )
    return lookup


def row_payloads(document):
    return Counter(re.sub(r"^\|\d+\|", "|", row) for row in re.findall(r"^\|\d+\|.*$", document, re.M))


@pytest.mark.parametrize("prefix", ["", CATEGORY_TABLE], ids=["single-table", "preceding-table"])
def test_sort_preserves_document_and_rows(prefix, stars, sorter):
    before = "# Synthetic catalogue\n\n" + prefix + HEADING
    original = before + HEADER + SEPARATOR + ALPHA + BETA + FOOTER
    expected = before + HEADER + SEPARATOR + BETA.replace("|2|", "|1|", 1)
    expected += ALPHA.replace("|1|", "|2|", 1) + FOOTER

    result = sorter.sort_markdown_table(original)

    assert result == expected
    assert row_payloads(result) == row_payloads(original)
    assert [call.args[0] for call in stars.call_args_list] == ["acme/alpha", "acme/beta"]


def test_repeated_sort_is_idempotent(stars, sorter):
    original = CATEGORY_TABLE + HEADING + HEADER + SEPARATOR + ALPHA + BETA + FOOTER

    first = sorter.sort_markdown_table(original)
    second = sorter.sort_markdown_table(first)

    assert first == second
    assert second.count(HEADER) == 1
    assert stars.call_count == 4


def test_missing_catalogue_separator_does_not_use_another_table(stars, sorter):
    original = CATEGORY_TABLE + HEADING + HEADER + ALPHA + BETA + FOOTER

    assert sorter.sort_markdown_table(original) == original
    stars.assert_not_called()


def test_later_separator_is_not_used(stars, sorter):
    original = HEADING + HEADER + ALPHA + BETA + "\n" + CATEGORY_TABLE + FOOTER

    assert sorter.sort_markdown_table(original) == original
    stars.assert_not_called()
