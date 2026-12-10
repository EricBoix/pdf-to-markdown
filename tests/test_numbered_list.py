"""Tests for the numbered lists spread over the paragraphs of a level.

Once converted to markdown, the paragraphs separating the items of a numbered
list must be indented (otherwise the list is broken in several lists that do
not start at one, which markdownlint rule MD029 rejects), a paragraph that
only looks like an item is left untouched and a numbering that restarts at
one while a list is open is a nested list.
"""

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    MarkdownWriter,
    DebugComments,
    NumberedListAnnotator,
    NumberedListPlacement,
    NumberedListRole,
    PageLayout,
    Paragraph,
    Sentence,
)

NONE = NumberedListPlacement()
ITEM = NumberedListPlacement(NumberedListRole.ITEM)


def continuation(indentation):
    return NumberedListPlacement(NumberedListRole.CONTINUATION, indentation)


def nested_item(indentation):
    return NumberedListPlacement(NumberedListRole.ITEM, indentation)


class TestNumberedListAnnotator:
    def test_consecutive_items_need_no_change(self):
        texts = ["1. First", "2. Second", "3. Third"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [ITEM, ITEM, ITEM]

    def test_paragraphs_between_items_are_continuations(self):
        texts = ["1. Posture", "a. Sit.", "b. Straighten.", "2. Relax", "Done."]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            continuation(3),
            continuation(3),
            ITEM,
            NONE,
        ]

    def test_item_of_a_list_that_never_started_is_marked_failed(self, caplog):
        texts = ["Some text.", "2. Set goals", "More text.", "5. Review"]
        failed = NumberedListPlacement(NumberedListRole.FAILED)
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            NONE,
            failed,
            NONE,
            failed,
        ]
        assert "belongs to no list" in caplog.text

    def test_sibling_that_is_not_a_paragraph_ends_the_list(self):
        texts = ["1. First", None, "2. Second"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            NONE,
            NumberedListPlacement(NumberedListRole.FAILED),
        ]

    def test_next_item_too_far_away_is_not_a_continuation(self):
        distance = NumberedListAnnotator.MAX_PARAGRAPHS_BETWEEN_ITEMS
        texts = ["1. First"] + ["Text."] * (distance + 1) + ["2. Second"]
        placements = NumberedListAnnotator().heuristic_annotate(texts)
        assert set(placements[1:-1]) == {NONE}

    def test_other_list_separated_by_prose_does_not_extend_the_list_above(self):
        texts = ["1. A", "2. B", "3. C", "Text.", "1. D", "2. E", "3. F", "4. G"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            ITEM,
            ITEM,
            NONE,
            ITEM,
            ITEM,
            ITEM,
            ITEM,
        ]

    def test_numbering_restarting_at_one_is_a_nested_list(self):
        texts = ["1. A", "2. B:", "1. x", "2. y", "3. z", "Detail of z.", "3. C"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            ITEM,
            nested_item(3),
            nested_item(3),
            nested_item(3),
            continuation(3),
            ITEM,
        ]

    def test_paragraph_closing_a_nested_list_belongs_to_the_outer_item(self):
        texts = ["1. A", "1. x", "2. y", "Outer detail.", "2. B"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            nested_item(3),
            nested_item(3),
            continuation(3),
            ITEM,
        ]


TABLE = NumberedListAnnotator.TABLE_SIBLING


class TestTableInsideAList:
    def test_table_and_paragraph_between_two_items_belong_to_the_item_above(self):
        texts = ["1. One", "2. Align:", TABLE, "Comment on the table.", "3. Next"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            ITEM,
            continuation(3),
            continuation(3),
            ITEM,
        ]

    def test_table_without_following_item_ends_the_list(self):
        texts = ["1. One", TABLE, "Text after the table.", "3. Out of order"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            NONE,
            NONE,
            NumberedListPlacement(NumberedListRole.FAILED),
        ]

    def test_table_outside_of_any_list_is_left_untouched(self):
        texts = ["Some text.", TABLE, "More text."]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [NONE] * 3

    def test_table_inside_a_nested_list_is_indented_like_the_item_above(self):
        texts = ["1. Outer", "1. Inner", TABLE, "2. Next inner"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            nested_item(3),
            continuation(6),
            nested_item(3),
        ]

    def test_other_sibling_still_ends_the_list(self):
        texts = ["1. One", None, TABLE, "2. Two"]
        assert NumberedListAnnotator().heuristic_annotate(texts) == [
            ITEM,
            NONE,
            NONE,
            NumberedListPlacement(NumberedListRole.FAILED),
        ]


class TestIsNextItem:
    def test_item_following_the_last_item(self):
        texts = ["1. First", "continuation", "2. Second", "more text"]
        assert NumberedListAnnotator().heuristic_is_next_item(texts, "3. Third")

    def test_number_not_following_the_last_item(self):
        texts = ["1. First", "2. Second"]
        assert not NumberedListAnnotator().heuristic_is_next_item(texts, "5. Fifth")

    def test_text_that_is_not_an_item(self):
        assert not NumberedListAnnotator().heuristic_is_next_item(
            ["1. First"], "the end of"
        )

    def test_no_item_among_the_preceding_paragraphs(self):
        assert not NumberedListAnnotator().heuristic_is_next_item(
            ["Text."], "2. Second"
        )


class TestHeuristicsSwitch:
    def test_the_heuristics_are_a_rule_that_a_document_holds_or_not(self):
        from pdf_to_markdown import StructuralInfoBase

        class _StructuralInfo(StructuralInfoBase):
            pages_info = {}
            total_page_number = 1

        assert (
            _StructuralInfo().rule_if_holds(
                "NumberedItemStartingAPageIsNotAContinuation"
            )
            is None
        )

        _StructuralInfo.valid_rules = frozenset(
            {"NumberedItemStartingAPageIsNotAContinuation"}
        )
        assert (
            _StructuralInfo().rule_if_holds(
                "NumberedItemStartingAPageIsNotAContinuation"
            )
            is not None
        )


class TestFailureNote:
    def test_original_number_kept_without_note_by_default(self):
        assert NumberedListAnnotator.annotate_failure("4. Review") == "4. Review"

    def test_original_number_kept_and_note_appended(self, monkeypatch):
        monkeypatch.setenv(DebugComments.ENV_VAR, "1")
        assert NumberedListAnnotator.annotate_failure("4. Review") == (
            "4. Review <!-- Converter note: failing on ordered list -->"
        )


class TestLetteredItems:
    """The lettered items (see ImplicitListLetteredDeclaration) are a list nested
    in the numbered item above them, numbered from one."""

    def test_letters_are_a_sequence_of_their_own(self):
        texts = ["1. Posture", "a. sit", "b. straighten", "2. Relax", "a. release"]
        flags = [False, True, True, False, True]
        placements = NumberedListAnnotator().heuristic_annotate(texts, flags)
        assert [placement.letter_number for placement in placements] == [0, 1, 2, 0, 1]
        assert [placement.indentation for placement in placements] == [0, 3, 3, 0, 3]
        assert all(placement.role == NumberedListRole.ITEM for placement in placements)

    def test_the_number_after_two_letters_is_not_a_nested_item(self):
        texts = ["1. One", "a. sit", "2. Two", "a. release", "b. relax", "3. Three"]
        flags = [False, True, False, True, True, False]
        placements = NumberedListAnnotator().heuristic_annotate(texts, flags)
        assert [placement.indentation for placement in placements] == [0, 3, 0, 3, 3, 0]

    def test_letters_of_the_last_item_are_indented_too(self):
        texts = ["1. One", "2. Two", "a. sit", "b. relax"]
        flags = [False, False, True, True]
        placements = NumberedListAnnotator().heuristic_annotate(texts, flags)
        assert [placement.letter_number for placement in placements] == [0, 0, 1, 2]
        assert [placement.indentation for placement in placements] == [0, 0, 3, 3]

    def test_an_unflagged_letter_is_left_alone(self):
        texts = ["1. One", "a. sit", "2. Two"]
        placements = NumberedListAnnotator().heuristic_annotate(texts)
        assert [placement.letter_number for placement in placements] == [0, 0, 0]

    def test_a_letter_out_of_sequence_is_left_alone(self):
        texts = ["1. One", "c. sit", "2. Two"]
        placements = NumberedListAnnotator().heuristic_annotate(
            texts, [False, True, False]
        )
        assert placements[1].letter_number == 0

    def test_a_letter_with_no_numbered_list_is_left_alone(self):
        placements = NumberedListAnnotator().heuristic_annotate(["a. sit"], [True])
        assert placements[0].letter_number == 0

    def test_a_lettered_item_is_written_as_a_number(self):
        texts = ["1. One", "a. sit", "b. relax", "2. Two"]
        text = TestLetteredItems.written(texts, [False, True, True, False])
        assert text == "1. One\n\n   1. sit\n\n   2. relax\n\n2. Two"

    @staticmethod
    def written(texts, lettered_flags):
        paragraphs = []
        for text in texts:
            paragraph = Paragraph(PageLayout(1, 0))
            paragraph.add_sublevel(Sentence(text, PageLayout(1, 0)))
            paragraphs.append(paragraph)
        placements = NumberedListAnnotator().heuristic_annotate(texts, lettered_flags)
        lines = []
        for paragraph, placement in zip(paragraphs, placements):
            paragraph.numbered_list_placement = placement
            lines.append(
                MarkdownWriter(MdUtils(file_name="unused")).paragraph_lines(paragraph)
            )
        return "\n\n".join(lines)
