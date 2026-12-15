"""The geometry layer: spans grouped into lines from the whole numbers that a book
declares (see GeometryDeclaration and docs/design_exact_geometry.md)."""

from pdf_to_markdown import (
    GeometryBuilder,
    GeometryDeclaration,
    Span,
    SpanRole,
)

BODY_SIZE = 100
MARK_SIZE = 58
INITIAL_SIZE = 286

MCTB2_LIKE = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_sizes_in_tenths=frozenset({MARK_SIZE}),
    raised_mark_maximum_offset=4,
    initial_sizes_in_tenths=frozenset({INITIAL_SIZE}),
)
NOTHING_DECLARED = GeometryDeclaration()


def _span(text, x_pt, baseline, size=BODY_SIZE):
    return Span(text, x_pt, baseline, size)


def _keys(geometry):
    return [line.key for line in geometry.lines]


class TestGroupingTheBody:
    def test_spans_on_one_baseline_make_one_line_from_left_to_right(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("world", 200, 700), _span("Hello ", 56, 700)]
        )
        assert len(geometry.lines) == 1
        assert [span.text for span in geometry.lines[0].spans] == ["Hello ", "world"]
        assert geometry.lines[0].text == "Hello world"

    def test_lines_run_from_the_top_of_the_page_to_its_bottom(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("low", 56, 100), _span("high", 56, 700), _span("middle", 56, 400)]
        )
        assert _keys(geometry) == ["high", "middle", "low"]
        assert [line.baseline_in_points for line in geometry.lines] == [700, 400, 100]

    def test_a_baseline_within_the_tolerance_joins_the_line(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("one", 56, 700), _span("two", 100, 697)]
        )
        assert _keys(geometry) == ["onetwo"]

    def test_a_baseline_beyond_the_tolerance_starts_a_line(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("one", 56, 700), _span("two", 100, 696)]
        )
        assert _keys(geometry) == ["one", "two"]

    def test_the_tolerance_is_the_one_that_the_book_declares(self):
        wider = GeometryDeclaration(baseline_tolerance=5)
        geometry = GeometryBuilder(wider).build(
            [_span("one", 56, 700), _span("two", 100, 696)]
        )
        assert _keys(geometry) == ["onetwo"]

    def test_the_baseline_of_a_line_is_that_of_its_first_span(self):
        # no drift: the third span is 4 points from the line, not from the second
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("a", 56, 700), _span("b", 70, 698), _span("c", 90, 696)]
        )
        assert _keys(geometry) == ["ab", "c"]

    def test_the_key_leaves_out_the_whitespace(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("Hello \t", 56, 700), _span(" world", 200, 700)]
        )
        assert geometry.lines[0].key == "Helloworld"

    def test_the_x_of_a_line_is_that_of_its_first_span(self):
        geometry = GeometryBuilder(NOTHING_DECLARED).build(
            [_span("world", 200, 700), _span("Hello", 56, 700)]
        )
        assert geometry.lines[0].x_pt == 56

    def test_a_page_without_span_has_no_line(self):
        assert GeometryBuilder(MCTB2_LIKE).build([]).lines == ()


class TestRaisedMarks:
    def test_a_mark_too_far_for_the_tolerance_is_attached_when_declared(self):
        spans = [_span("mindfulness.", 56, 355), _span("3", 114, 359, MARK_SIZE)]
        # without the declaration the mark is a line of its own
        assert _keys(GeometryBuilder(NOTHING_DECLARED).build(spans)) == [
            "3",
            "mindfulness.",
        ]
        # with it, the mark belongs to the line of the word
        geometry = GeometryBuilder(MCTB2_LIKE).build(spans)
        assert _keys(geometry) == ["mindfulness.3"]
        assert geometry.lines[0].spans[1].role is SpanRole.RAISED_MARK
        assert geometry.lines[0].spans[0].role is SpanRole.BODY

    def test_a_mark_is_flagged_even_where_the_tolerance_would_take_it(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("word", 56, 355), _span("3", 114, 357, MARK_SIZE)]
        )
        assert geometry.lines[0].spans[1].role is SpanRole.RAISED_MARK

    def test_a_mark_beyond_the_maximum_offset_is_a_line_of_its_own(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("word", 56, 355), _span("3", 114, 360, MARK_SIZE)]
        )
        assert _keys(geometry) == ["3", "word"]
        assert geometry.lines[0].spans[0].role is SpanRole.RAISED_MARK

    def test_the_maximum_offset_itself_is_attached(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("word", 56, 355), _span("3", 114, 359, MARK_SIZE)]
        )
        assert _keys(geometry) == ["word3"]

    def test_a_mark_below_the_baseline_is_not_raised(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("word", 56, 355), _span("3", 114, 352, MARK_SIZE)]
        )
        assert _keys(geometry) == ["word", "3"]

    def test_a_mark_goes_to_the_nearest_line_below_it(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [
                _span("upper", 56, 360),
                _span("lower", 56, 356),
                _span("1", 300, 358, MARK_SIZE),
            ]
        )
        # 2 points above "lower", but it is below the baseline of "upper"
        assert _keys(geometry) == ["upper", "lower1"]

    def test_a_mark_does_not_build_a_line(self):
        # the mark would otherwise open a line at its own baseline and take the
        # next words of the real line for a line of their own
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [
                _span("before", 56, 355),
                _span("3", 114, 359, MARK_SIZE),
                _span("after", 120, 355),
            ]
        )
        assert _keys(geometry) == ["before3after"]


class TestInitials:
    def test_an_initial_is_attached_to_the_line_that_shares_its_baseline(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [
                _span("here is the first line", 100, 600),
                _span("T", 56, 587, INITIAL_SIZE),
                _span("and the second one", 100, 587),
            ]
        )
        assert _keys(geometry) == ["hereisthefirstline", "Tandthesecondone"]
        assert geometry.lines[1].spans[0].role is SpanRole.INITIAL

    def test_an_initial_beyond_the_tolerance_is_a_line_of_its_own(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("text", 100, 600), _span("T", 56, 590, INITIAL_SIZE)]
        )
        assert _keys(geometry) == ["text", "T"]

    def test_an_initial_is_not_taken_for_a_raised_mark(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("text", 100, 600), _span("T", 56, 602, INITIAL_SIZE)]
        )
        assert geometry.lines[0].spans[0].role is SpanRole.INITIAL


class TestTheSpansThemselves:
    def test_only_the_role_changes(self):
        mark = _span("3", 114, 359, MARK_SIZE)
        geometry = GeometryBuilder(MCTB2_LIKE).build([_span("word", 56, 355), mark])
        attached = geometry.lines[0].spans[1]
        assert attached.text == mark.text
        assert attached.x_pt == mark.x_pt
        assert attached.baseline_in_points == mark.baseline_in_points
        assert attached.size_in_tenths == mark.size_in_tenths
        # the input is untouched
        assert mark.role is SpanRole.BODY

    def test_a_size_that_nobody_declares_is_body(self):
        geometry = GeometryBuilder(MCTB2_LIKE).build(
            [_span("a note", 56, 355, 84), _span("text", 120, 355)]
        )
        assert [span.role for span in geometry.lines[0].spans] == [
            SpanRole.BODY,
            SpanRole.BODY,
        ]


class TestStyles:
    TITLE_FONT = "/ABCDEF+MinionPro-It"
    DECLARATION = GeometryDeclaration(
        styles={
            GeometryDeclaration.TITLE: frozenset({("MinionPro-It", 166)}),
            GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)}),
        }
    )

    def _tagged(self, span):
        (tagged,) = GeometryBuilder(self.DECLARATION).build([span]).spans
        return tagged

    def test_a_span_of_a_declared_font_and_size_is_tagged(self):
        span = Span("A Title", 56, 700, 166, self.TITLE_FONT)
        assert self._tagged(span).styles == {GeometryDeclaration.TITLE}

    def test_the_font_is_compared_without_its_subset_prefix(self):
        span = Span("A Title", 56, 700, 166, "/ZZZZZZ+MinionPro-It")
        assert self._tagged(span).styles == {GeometryDeclaration.TITLE}

    def test_another_font_or_another_size_is_not_tagged(self):
        assert self._tagged(Span("x", 56, 700, 166, "Other")).styles == frozenset()
        assert (
            self._tagged(Span("x", 56, 700, 144, self.TITLE_FONT)).styles == frozenset()
        )

    def test_a_style_without_font_is_tagged_whatever_the_font(self):
        span = Span("12", 56, 700, 108, "Anything")
        assert self._tagged(span).styles == {GeometryDeclaration.FOOTNOTE_REFERENCE}

    def test_a_style_does_not_change_the_grouping(self):
        spans = [
            Span("Title", 56, 700, 166, self.TITLE_FONT),
            Span("text", 120, 698, 144),
        ]
        with_styles = GeometryBuilder(self.DECLARATION).build(spans)
        without = GeometryBuilder(GeometryDeclaration()).build(spans)
        assert [line.key for line in with_styles.lines] == [
            line.key for line in without.lines
        ]

    def test_the_other_fields_of_the_span_are_kept(self):
        span = Span("A Title", 56, 700, 166, self.TITLE_FONT)
        tagged = self._tagged(span)
        assert (tagged.text, tagged.x_pt, tagged.baseline_in_points) == (
            "A Title",
            56,
            700,
        )
        assert tagged.role is SpanRole.BODY
        assert span.styles == frozenset()
