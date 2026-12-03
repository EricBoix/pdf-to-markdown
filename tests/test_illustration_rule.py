"""A page whose whole text repeats the body is an illustration decorated with a
quote of the body: it is dropped, with no flag declared by the book."""

from pdf_to_markdown import StructuralInfoBase, TextExtractor
from pdf_to_markdown.typo_rules import IllustrationRepeatingBodyIsDropped

from .test_text_extractor import _make_mock

BODY = (
    "We always need to remember the difference between personal exertion and "
    "the energy of the dhamma taking over. If you are personally very involved "
    "in trying to do the practice, you will not be able to see what is going "
    "on naturally. When you step back you are able to see that the process of "
    "awareness is already happening quite naturally."
)
QUOTE = (
    "If you are personally very involved in trying to do the\npractice, you "
    "will not be able to see what is going\non naturally."
)
OWN_TEXT = "An illustration that carries a caption of its own, found nowhere else."


class TestRule:
    rule = IllustrationRepeatingBodyIsDropped()

    def test_a_page_whose_text_the_body_repeats_is_dropped(self):
        dropped, kept = self.rule.pages_repeating_the_body(
            {0: BODY, 1: QUOTE, 2: "Another page of the body, with other words."}
        )
        assert dropped == [1]
        assert kept == {}

    def test_an_illustration_with_text_of_its_own_is_kept(self):
        dropped, _ = self.rule.pages_repeating_the_body({0: BODY, 1: OWN_TEXT})
        assert dropped == []

    def test_a_short_text_is_no_quote(self):
        dropped, _ = self.rule.pages_repeating_the_body({0: BODY, 1: "the energy"})
        assert dropped == []

    def test_two_pages_that_repeat_each_other_and_nothing_else_are_kept(self):
        dropped, kept = self.rule.pages_repeating_the_body(
            {0: "A body that has other words.", 1: OWN_TEXT, 2: OWN_TEXT}
        )
        assert dropped == []
        assert kept == {1: 1.0, 2: 1.0}

    def test_a_page_that_repeats_the_body_in_part_is_kept_and_reported(self):
        dropped, kept = self.rule.pages_repeating_the_body(
            {0: BODY, 1: QUOTE + " " + OWN_TEXT}
        )
        assert dropped == []
        assert 0.5 <= kept[1] < 1

    def test_hyphens_line_breaks_and_spaces_do_not_count(self):
        dropped, _ = self.rule.pages_repeating_the_body(
            {
                0: BODY,
                1: "If you are personally  very in-\nvolved in trying to do the practice, "
                "you will not be able to see what is going on naturally.",
            }
        )
        assert dropped == [1]


class TestExtraction:
    def test_the_pages_found_are_dropped_from_the_text_and_the_document(self):
        reader, si = _make_mock(
            [BODY, QUOTE], held_rules=[IllustrationRepeatingBodyIsDropped()]
        )
        result = TextExtractor(reader, si).extract_all()
        assert list(result) == [0]
        si.drop_page_repeating_the_body.assert_called_once_with(1)

    def test_nothing_is_dropped_when_the_rule_does_not_hold(self):
        reader, si = _make_mock([BODY, QUOTE])
        assert list(TextExtractor(reader, si).extract_all()) == [0, 1]

    def test_a_partly_repeated_page_is_reported(self, caplog):
        caplog.set_level("WARNING", logger="pdf_to_markdown")
        reader, si = _make_mock(
            [BODY, QUOTE + " " + OWN_TEXT],
            held_rules=[IllustrationRepeatingBodyIsDropped()],
        )
        TextExtractor(reader, si).extract_all()
        assert "Page 1 repeats" in caplog.text


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 3


class TestStructuralInformation:
    def test_a_page_dropped_by_the_rule_is_a_dropped_page(self):
        structural_info = _Declaring()
        assert not structural_info._page_is_dropped(1)
        structural_info.drop_page_repeating_the_body(1)
        assert structural_info._page_is_dropped(1)
        assert not structural_info._page_is_dropped(2)
