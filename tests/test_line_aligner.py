"""The alignment of the lines of the text of a page with its geometry lines (see
LineAligner): by key, in order, then out of order, then by merging; a line that no
step matches keeps its text alone, and the page is reported."""

import logging

from pdf_to_markdown import (
    FragmentReader,
    GeometryLine,
    LineAligner,
    PageGeometry,
    Span,
)

BODY_SIZE = 100


def _line(baseline, *pieces):
    """A geometry line from (text, x) pieces."""
    return GeometryLine(
        baseline,
        tuple(Span(text, x_pt, baseline, BODY_SIZE) for text, x_pt in pieces),
    )


def _geometry(*lines):
    return PageGeometry(tuple(lines))


def _align(page_text, geometry):
    return LineAligner().align(page_text, geometry, 7)


class TestInOrder:
    def test_every_line_finds_its_geometry(self):
        page = _align(
            "First line\nSecond line",
            _geometry(_line(700, ("First line", 56)), _line(686, ("Second line", 56))),
        )
        assert page.is_aligned
        assert [line.geometry_lines[0].key for line in page.lines] == [
            "Firstline",
            "Secondline",
        ]

    def test_the_padding_and_the_spacing_do_not_count(self):
        page = _align(
            "      First   line\n\n          Second line   ",
            _geometry(
                _line(700, ("First", 56), ("line", 90)), _line(686, ("Secondline", 56))
            ),
        )
        assert page.is_aligned

    def test_the_empty_lines_count_in_the_place_of_a_line_in_the_text(self):
        page = _align(
            "First line\n\n\nSecond line",
            _geometry(_line(700, ("First line", 56)), _line(686, ("Second line", 56))),
        )
        assert [line.line_index for line in page.lines] == [0, 3]
        assert [line.text for line in page.lines] == ["First line", "Second line"]

    def test_the_spans_of_a_line_run_from_left_to_right(self):
        page = _align(
            "word mark",
            _geometry(_line(700, ("word", 56), ("mark", 120))),
        )
        assert [span.text for span in page.lines[0].spans] == ["word", "mark"]

    def test_a_page_without_text_or_geometry_is_aligned(self):
        assert _align("", _geometry()).is_aligned
        assert _align("\n\n", _geometry()).lines == ()


class TestFallback:
    def test_a_line_without_geometry_keeps_its_text_alone(self):
        page = _align(
            "First line\nA line that nothing matches\nThird line",
            _geometry(_line(700, ("First line", 56)), _line(672, ("Third line", 56))),
        )
        assert [line.has_geometry for line in page.lines] == [True, False, True]
        assert page.lines[1].geometry_lines == ()
        assert page.lines[1].spans == ()
        assert not page.is_aligned

    def test_the_page_is_reported_with_its_number_and_the_first_line(self, caplog):
        with caplog.at_level(logging.WARNING):
            _align(
                "First line\nA line that nothing matches",
                _geometry(_line(700, ("First line", 56))),
            )
        assert "Page 7: 1 of 2 lines have no geometry" in caplog.text
        assert "A line that nothing matches" in caplog.text

    def test_nothing_is_reported_when_every_line_has_geometry(self, caplog):
        with caplog.at_level(logging.WARNING):
            _align("First line", _geometry(_line(700, ("First line", 56))))
        assert caplog.text == ""

    def test_a_geometry_line_that_serves_no_line_is_left_over(self):
        page = _align(
            "First line",
            _geometry(_line(700, ("First line", 56)), _line(30, ("12", 300))),
        )
        assert [line.key for line in page.unused_geometry_lines] == ["12"]
        assert not page.is_aligned
        assert all(line.has_geometry for line in page.lines)

    def test_a_leftover_geometry_line_is_no_warning(self, caplog):
        with caplog.at_level(logging.WARNING):
            _align(
                "First line",
                _geometry(_line(700, ("First line", 56)), _line(30, ("12", 300))),
            )
        assert caplog.text == ""


class TestOutOfOrder:
    def test_lines_read_in_another_order_still_match(self):
        page = _align(
            "Alpha\nBravo\nCharlie",
            _geometry(
                _line(700, ("Alpha", 56)),
                _line(686, ("Charlie", 56)),
                _line(672, ("Bravo", 56)),
            ),
        )
        assert page.is_aligned
        assert [line.geometry_lines[0].key for line in page.lines] == [
            "Alpha",
            "Bravo",
            "Charlie",
        ]

    def test_the_first_of_two_equal_lines_from_the_top_is_taken(self):
        top = _line(700, ("Same", 56))
        bottom = _line(300, ("Same", 56))
        page = _align("Other\nSame", _geometry(_line(500, ("Other", 56)), top, bottom))
        # "Other" matches in order and "Same" takes the first free equal line
        assert page.lines[1].geometry_lines == (top,)


class TestMerge:
    def test_a_line_cut_in_two_geometry_lines_takes_both(self):
        heading = _line(700, ("THE NOVICE", 56))
        text = _line(695, ("The novice meditator", 150))
        page = _align("THE NOVICE The novice meditator", _geometry(heading, text))
        assert page.is_aligned
        assert page.lines[0].geometry_lines == (heading, text)
        assert [span.text for span in page.lines[0].spans] == [
            "THE NOVICE",
            "The novice meditator",
        ]

    def test_the_pieces_are_put_end_to_end_from_left_to_right(self):
        right = _line(700, ("end", 300))
        left = _line(690, ("start", 56))
        page = _align("start end", _geometry(right, left))
        assert page.is_aligned
        assert [span.text for span in page.lines[0].spans] == ["start", "end"]

    def test_three_pieces_may_be_merged(self):
        page = _align(
            "a b c",
            _geometry(
                _line(700, ("a", 56)), _line(690, ("b", 100)), _line(680, ("c", 140))
            ),
        )
        assert page.is_aligned
        assert len(page.lines[0].geometry_lines) == 3

    def test_four_pieces_are_not_merged(self):
        page = _align(
            "a b c d",
            _geometry(
                _line(700, ("a", 56)),
                _line(690, ("b", 100)),
                _line(680, ("c", 140)),
                _line(670, ("d", 180)),
            ),
        )
        assert not page.lines[0].has_geometry

    def test_the_pieces_must_follow_each_other_among_the_free_lines(self):
        page = _align(
            "a b",
            _geometry(
                _line(700, ("a", 56)), _line(690, ("x", 56)), _line(680, ("b", 100))
            ),
        )
        # "x" stands between them and is free too: the window "a x b" is not "ab"
        assert not page.lines[0].has_geometry

    def test_a_line_is_matched_before_it_is_merged(self):
        whole = _line(700, ("ab", 56))
        page = _align(
            "ab", _geometry(_line(690, ("a", 56)), whole, _line(680, ("b", 90)))
        )
        assert page.lines[0].geometry_lines == (whole,)


class TestTheTextOfTheSpansIsFoldedLikeTheText:
    def test_the_reader_folds_the_text_of_a_span(self):
        class _Page:
            def extract_text(self, visitor_text):
                visitor_text(
                    "café “quote”",
                    [1, 0, 0, 1, 0, 0],
                    [10, 0, 0, 10, 56, 700],
                    None,
                    1.0,
                )

        spans = FragmentReader(fold=lambda text: text.replace("é", "e")).read(_Page())
        assert spans[0].text == "cafe “quote”"
