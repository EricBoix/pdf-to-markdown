"""The lists of a markdown are lists again in the markdown that is written from
the document that MarkdownToDocument read: the document knows the place of each
item in its list (see ImplicitListPlacement)."""

import pytest

from pdf_to_markdown import MarkdownToDocument, OutputProfile, TokenizerData

HEADER = "# Book\n\n## Chapter <!-- ref 1 -->\n\n"


def _written(tmp_path, body):
    source = tmp_path / "source.md"
    source.write_text(HEADER + body, encoding="utf-8")
    document = MarkdownToDocument(str(source)).get_document()
    target = tmp_path / "written.md"
    document.to_markdown(str(target), OutputProfile.ANNOTATED)
    return target.read_text(encoding="utf-8").split("<!-- ref 1 -->\n\n", 1)[1]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            "Intro. <!-- ref 1:1.1 -->\n\n"
            "- A one. <!-- ref 1:2.1 -->\n- B two. <!-- ref 1:3.1 -->\n\n"
            "After. <!-- ref 1:4.1 -->\n",
            id="tight bullets",
        ),
        pytest.param(
            "1. First. <!-- ref 1:1.1 -->\n2. Second. <!-- ref 1:2.1 -->\n",
            id="numbered items",
        ),
        pytest.param(
            "- First. <!-- ref 1:1.1 -->\n\n- Second. <!-- ref 1:2.1 -->\n",
            id="loose list",
        ),
        pytest.param(
            "- Top. <!-- ref 1:1.1 -->\n"
            "  - Inner a. <!-- ref 1:2.1 -->\n"
            "  - Inner b. <!-- ref 1:3.1 -->\n"
            "- Next. <!-- ref 1:4.1 -->\n",
            id="nested bullets",
        ),
    ],
)
def test_the_written_markdown_has_the_lists_of_the_one_that_was_read(tmp_path, body):
    assert _written(tmp_path, body) == body


def test_the_list_of_a_markdown_without_references_is_a_list_too(tmp_path, monkeypatch):
    monkeypatch.setattr(TokenizerData, "require", lambda language: None)
    written = _written(tmp_path, "- one\n- two\n\n1. x\n2. y\n")
    assert written.splitlines() == [
        "- one <!-- ref 1:1.1 -->",
        "- two <!-- ref 1:2.1 -->",
        "",
        "1. x <!-- ref 1:3.1 -->",
        "2. y <!-- ref 1:4.1 -->",
    ]
