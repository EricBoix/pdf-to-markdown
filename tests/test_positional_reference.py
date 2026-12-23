"""PositionalReference: where an element stands in a book, by its position only."""

import ast
import dataclasses
from pathlib import Path

import pytest

from pdf_to_markdown import PositionalReference, ReferenceKind

SENTENCE = PositionalReference((3, 2), 5, 1)
PARAGRAPH = PositionalReference((3, 2), 5)
LEVEL = PositionalReference((3, 2))
DOCUMENT = PositionalReference()


class TestKinds:
    def test_one_type_names_a_sentence_a_paragraph_a_level_and_the_document(self):
        assert [
            reference.kind for reference in (SENTENCE, PARAGRAPH, LEVEL, DOCUMENT)
        ] == [
            ReferenceKind.SENTENCE,
            ReferenceKind.PARAGRAPH,
            ReferenceKind.LEVEL,
            ReferenceKind.DOCUMENT,
        ]

    def test_a_paragraph_may_be_held_by_the_document_itself(self):
        assert PositionalReference((), 4).kind is ReferenceKind.PARAGRAPH

    @pytest.mark.parametrize(
        "arguments",
        [
            ((0,),),
            ((-1, 2),),
            ((1,), 0),
            ((1,), 1, 0),
            ((1,), None, 1),
            (("1",),),
            ((1,), "2"),
        ],
    )
    def test_numbers_start_at_1_and_a_sentence_has_a_paragraph(self, arguments):
        with pytest.raises(ValueError):
            PositionalReference(*arguments)


class TestTheTextForm:
    def test_the_text_of_each_kind(self):
        assert [
            reference.text for reference in (SENTENCE, PARAGRAPH, LEVEL, DOCUMENT)
        ] == [
            "3.2:5.1",
            "3.2:5",
            "3.2",
            "",
        ]
        assert PositionalReference((), 5, 1).text == ":5.1"
        assert str(SENTENCE) == "3.2:5.1"

    @pytest.mark.parametrize(
        "reference",
        [
            SENTENCE,
            PARAGRAPH,
            LEVEL,
            DOCUMENT,
            PositionalReference((12,)),
            PositionalReference((1, 10, 100), 20, 30),
            PositionalReference((), 5, 1),
            PositionalReference((), 7),
        ],
    )
    def test_the_text_parses_back_to_the_same_reference(self, reference):
        assert PositionalReference.parse(reference.text) == reference

    @pytest.mark.parametrize(
        "text",
        [
            "0",
            "01",
            "3.02",
            "3.2:05",
            "3..2",
            ".3",
            "3.",
            "3:",
            "3:5.",
            "3:5.1.2",
            "3.2:5:1",
            "3.2/5.1",
            "a",
            "3 .2",
            " 3.2",
            "3.2 ",
            "3.2:-5",
        ],
    )
    def test_a_text_that_is_not_canonical_is_refused(self, text):
        with pytest.raises(ValueError, match="not the text of a positional reference"):
            PositionalReference.parse(text)

    def test_the_text_is_safe_in_a_url_path_and_in_an_html_comment(self):
        allowed = set("0123456789.:")
        assert set(SENTENCE.text) <= allowed
        assert "--" not in SENTENCE.text and "/" not in SENTENCE.text


class TestGoingDownAndUp:
    def test_each_kind_builds_the_next(self):
        chapter = DOCUMENT.level(3)
        assert chapter.level(2) == LEVEL
        assert LEVEL.leaf(5) == PARAGRAPH
        assert PARAGRAPH.sentence_of(1) == SENTENCE

    def test_a_reference_has_no_sub_reference_of_a_kind_that_does_not_follow(self):
        for call in (
            lambda: PARAGRAPH.level(1),
            lambda: PARAGRAPH.leaf(1),
            lambda: SENTENCE.sentence_of(2),
            lambda: LEVEL.sentence_of(1),
        ):
            with pytest.raises(ValueError, match="no such sub-reference"):
                call()

    def test_the_parent_of_each_kind(self):
        assert SENTENCE.parent() == PARAGRAPH
        assert PARAGRAPH.parent() == LEVEL
        assert LEVEL.parent() == PositionalReference((3,))
        assert PositionalReference((3,)).parent() == DOCUMENT
        assert DOCUMENT.parent() is None

    def test_what_a_reference_holds(self):
        chapter = PositionalReference((3,))
        assert chapter.is_ancestor_of(SENTENCE)
        assert LEVEL.is_ancestor_of(PARAGRAPH)
        assert PARAGRAPH.is_ancestor_of(SENTENCE)
        assert DOCUMENT.is_ancestor_of(SENTENCE)

    def test_a_reference_is_not_its_own_ancestor_and_siblings_hold_nothing(self):
        assert not SENTENCE.is_ancestor_of(SENTENCE)
        assert not PARAGRAPH.is_ancestor_of(PositionalReference((3, 2), 6, 1))
        assert not PositionalReference((3, 1)).is_ancestor_of(SENTENCE)
        assert not SENTENCE.is_ancestor_of(PARAGRAPH)

    def test_the_paragraph_of_a_level_is_not_held_by_a_sub_level_of_the_same_number(
        self,
    ):
        """3.2:5 (a paragraph of 3.2) and 3.2.5 (the fifth sub-level of 3.2) have
        different texts: counters per kind."""
        assert (
            PositionalReference((3, 2), 5).text != PositionalReference((3, 2, 5)).text
        )
        assert not PositionalReference((3, 2, 5)).is_ancestor_of(PARAGRAPH)


class TestValue:
    def test_equal_by_value_and_hashable(self):
        assert PositionalReference((3, 2), 5, 1) == SENTENCE
        assert len({SENTENCE, PositionalReference((3, 2), 5, 1), PARAGRAPH}) == 2

    def test_immutable(self):
        with pytest.raises(dataclasses.FrozenInstanceError):
            SENTENCE.paragraph = 6

    def test_the_order_is_the_structural_one(self):
        in_order = [
            DOCUMENT,
            PositionalReference((1,)),
            PositionalReference((1,), 1),
            PositionalReference((1,), 1, 1),
            PositionalReference((1,), 1, 2),
            PositionalReference((1,), 2, 1),
            PositionalReference((1, 1)),
            PositionalReference((1, 1), 1, 1),
            PositionalReference((1, 2)),
            PositionalReference((2,)),
            PositionalReference((10,)),
        ]
        assert sorted(reversed(in_order)) == in_order

    def test_a_reference_is_not_ordered_against_something_else(self):
        with pytest.raises(TypeError):
            SENTENCE < "3.2:5.1"


def test_the_module_imports_nothing_from_the_package():
    """The splitters and the docs server import it: it stands alone."""
    source = Path(__file__).parent.parent / "pdf_to_markdown" / "PositionalReference.py"
    imported = [
        node
        for node in ast.walk(ast.parse(source.read_text()))
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert imported
    for node in imported:
        assert not (isinstance(node, ast.ImportFrom) and node.level > 0)
        assert not (
            isinstance(node, ast.ImportFrom)
            and (node.module or "").startswith("pdf_to_markdown")
        )
