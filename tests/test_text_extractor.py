"""Tests for the text-extraction pipeline stage.

TextExtractor reads text from pypdf page objects. These tests mock pypdf to
verify the normalization rules (tab→space, lstrip) without needing a real PDF.
"""

from unittest.mock import MagicMock

from pdf_to_markdown import GeometryDeclaration, PageGeometryRegistry, TextExtractor
from pdf_to_markdown.typo_rules import (
    DiacriticsFoldToBaseLetters,
    SmileyGlyphsFoldToAnEmoticon,
    TypoRuleForCharacters,
    LayoutTextCarriesIndentationAndColumns,
    SpacedEllipsisIsAnEllipsis,
)


def _make_mock(page_texts: list[str], held_rules=()):
    """Build a mock reader and structural_info for the given page texts. The
    structural_info holds the given rules (instances) and no other."""
    rules = {rule.name: rule for rule in held_rules}
    folding_rules = [
        rule for rule in held_rules if isinstance(rule, TypoRuleForCharacters)
    ]
    mock_pages = []
    for text in page_texts:
        page = MagicMock()
        page.extract_text.return_value = text
        mock_pages.append(page)

    mock_reader = MagicMock()
    mock_reader.pages = mock_pages

    mock_si = MagicMock()
    mock_si.rule_if_holds.side_effect = rules.get
    mock_si.character_folding_rules.return_value = folding_rules
    mock_si.total_page_number = len(page_texts)
    mock_si.page_is_dropped.return_value = False
    mock_si.strip_page_text_leading_whitespace.side_effect = (
        lambda page_text: page_text.lstrip()
    )

    return mock_reader, mock_si


def test_extract_all_tabs_become_spaces():
    reader, si = _make_mock(["Hello\tworld"])
    result = TextExtractor(reader, si).extract_all()
    assert result == {0: "Hello world"}


def test_extract_all_leading_whitespace_stripped():
    reader, si = _make_mock(["   text content"])
    result = TextExtractor(reader, si).extract_all()
    assert result == {0: "text content"}


def test_extract_all_multiple_pages_keyed_by_index():
    reader, si = _make_mock(["Page zero.", "Page one."])
    result = TextExtractor(reader, si).extract_all()
    assert result[0] == "Page zero."
    assert result[1] == "Page one."


def test_extract_all_dropped_page_skipped():
    reader, si = _make_mock(["Kept.", "Dropped.", "Kept."])
    # Mark page 1 as dropped.
    si.page_is_dropped.side_effect = lambda page_number: page_number == 1
    result = TextExtractor(reader, si).extract_all()
    assert 1 not in result
    assert 0 in result
    assert 2 in result


def test_extract_all_layout_mode_fallback():
    # When layout mode raises NotImplementedError, standard extraction is used.
    page = MagicMock()
    page.extract_text.side_effect = [NotImplementedError(), "fallback text"]

    mock_reader = MagicMock()
    mock_reader.pages = [page]

    mock_si = MagicMock()
    mock_si.rule_if_holds.return_value = None
    mock_si.character_folding_rules.return_value = []
    mock_si.total_page_number = 1
    mock_si.page_is_dropped.return_value = False
    mock_si.strip_page_text_leading_whitespace.side_effect = (
        lambda page_text: page_text.lstrip()
    )

    result = TextExtractor(mock_reader, mock_si).extract_all()
    assert result == {0: "fallback text"}


def test_extract_all_text_is_folded_to_ascii():
    reader, si = _make_mock(
        ["He said “No.” It’s — Paññā – done…"], [DiacriticsFoldToBaseLetters()]
    )
    result = TextExtractor(reader, si).extract_all()
    assert result == {0: 'He said "No." It\'s -- Panna - done...'}
    assert result[0].isascii()


def test_extract_all_spaced_ellipsis_is_spelled_plainly():
    reader, si = _make_mock(
        ["there is . . . and no space before. . . either"],
        [SpacedEllipsisIsAnEllipsis()],
    )
    result = TextExtractor(reader, si).extract_all()
    assert result == {0: "there is... and no space before... either"}


def test_extract_all_folds_before_the_leading_whitespace_is_stripped():
    # The book decides what to strip once it sees plain ASCII text.
    reader, si = _make_mock(["   “quoted”"])
    TextExtractor(reader, si).extract_all()
    si.strip_page_text_leading_whitespace.assert_called_once_with('   "quoted"')


def test_extract_all_spaced_ellipsis_is_left_alone_without_the_rule():
    reader, si = _make_mock(["there is . . . more"])
    result = TextExtractor(reader, si).extract_all()
    assert result == {0: "there is . . . more"}


def _fallback_reader_and_info(held_rules):
    page = MagicMock()
    page.extract_text.side_effect = [NotImplementedError(), "plain text"]
    reader, si = _make_mock([""], held_rules)
    reader.pages = [page]
    return reader, si


def test_layout_fallback_is_reported_when_the_document_holds_the_rule(caplog):
    reader, si = _fallback_reader_and_info([LayoutTextCarriesIndentationAndColumns()])
    with caplog.at_level("WARNING", logger="pdf_to_markdown"):
        TextExtractor(reader, si).extract_all()
    assert "LayoutTextCarriesIndentationAndColumns" in caplog.text
    assert "page 0" in caplog.text


def test_layout_fallback_is_not_reported_without_the_rule(caplog):
    reader, si = _fallback_reader_and_info([])
    with caplog.at_level("WARNING", logger="pdf_to_markdown"):
        TextExtractor(reader, si).extract_all()
    assert caplog.text == ""


def _page_with_fragments(layout_text, fragments):
    """A mock page: the layout text for the layout mode, the fragments (text, x,
    y, font size) for the visitor."""
    page = MagicMock()

    def extract_text(extraction_mode=None, visitor_text=None):
        if visitor_text is not None:
            for text, x_pt, baseline, font_size in fragments:
                visitor_text(
                    text,
                    [1, 0, 0, 1, 0, 0],
                    [1, 0, 0, 1, x_pt, baseline],
                    {"/BaseFont": "/Font"},
                    font_size,
                )
            return ""
        return layout_text

    page.extract_text.side_effect = extract_text
    return page


def _reader_of(*pages):
    reader = MagicMock()
    reader.pages = list(pages)
    return reader


class TestGeometryNextToTheText:
    def _structural_info(self, page_count, held_rules=()):
        _, si = _make_mock(["" for _ in range(page_count)], held_rules)
        si.geometry_declaration.return_value = GeometryDeclaration()
        return si

    def test_the_geometry_of_a_page_is_aligned_with_its_text(self):
        page = _page_with_fragments(
            "      First line\n   Second line",
            [("First line", 56, 700, 10.0), ("Second line", 56, 686, 10.0)],
        )
        registry = PageGeometryRegistry()
        TextExtractor(
            _reader_of(page), self._structural_info(1), page_geometries=registry
        ).extract_all()
        aligned_page = registry.get(0)
        assert aligned_page.is_aligned
        assert [line.line_index for line in aligned_page.lines] == [0, 1]
        assert [span.size_in_tenths for span in aligned_page.lines[0].spans] == [100]
        assert aligned_page.lines[0].spans[0].baseline_in_points == 700

    def test_the_text_is_the_same_with_or_without_the_geometry(self):
        fragments = [("First line", 56, 700, 10.0)]
        text = "      First line\tof text"
        without = TextExtractor(
            _reader_of(_page_with_fragments(text, fragments)), self._structural_info(1)
        ).extract_all()
        with_geometry = TextExtractor(
            _reader_of(_page_with_fragments(text, fragments)),
            self._structural_info(1),
            page_geometries=PageGeometryRegistry(),
        ).extract_all()
        assert with_geometry == without

    def test_the_geometry_is_not_read_without_a_registry(self):
        page = _page_with_fragments("Text", [("Text", 56, 700, 10.0)])
        TextExtractor(_reader_of(page), self._structural_info(1)).extract_all()
        visitor_calls = [
            call
            for call in page.extract_text.call_args_list
            if call.kwargs.get("visitor_text")
        ]
        assert visitor_calls == []

    def test_the_text_of_the_spans_is_folded_like_the_text_of_the_page(self):
        page = _page_with_fragments(
            "caf\u00e9\tau lait", [("caf\u00e9\tau lait", 56, 700, 10.0)]
        )
        registry = PageGeometryRegistry()
        TextExtractor(
            _reader_of(page),
            self._structural_info(1, (DiacriticsFoldToBaseLetters({"\u00e9": "e"}),)),
            page_geometries=registry,
        ).extract_all()
        aligned_page = registry.get(0)
        assert aligned_page.is_aligned
        assert aligned_page.lines[0].spans[0].text == "cafe au lait"

    def test_a_page_that_pypdf_cannot_read_keeps_its_text_alone(self, caplog):
        page = MagicMock()

        def extract_text(extraction_mode=None, visitor_text=None):
            if visitor_text is not None:
                raise NotImplementedError
            return "Some text"

        page.extract_text.side_effect = extract_text
        registry = PageGeometryRegistry()
        with caplog.at_level("WARNING"):
            result = TextExtractor(
                _reader_of(page), self._structural_info(1), page_geometries=registry
            ).extract_all()
        assert result == {0: "Some text"}
        assert registry.get(0) is None
        assert "geometry of page 0 cannot be read" in caplog.text
