"""The spans that the pypdf visitor hands over, with the matrices that place them
(see FragmentReader and MatrixProduct)."""

import pytest

from pdf_to_markdown import FragmentReader, MatrixProduct

# A page flipped the way a layout program writes it (The Mind Illuminated)
FLIPPED_CM = [0.72, 0, 0, -0.72, 0, 792]
FLIPPED_TM = [1, 0, 0, -1, 100, 100]
IDENTITY = [1, 0, 0, 1, 0, 0]


class _Page:
    """What FragmentReader asks of a pypdf page: extract_text with a visitor."""

    def __init__(self, fragments):
        self.fragments = fragments

    def extract_text(self, visitor_text):
        for fragment in self.fragments:
            visitor_text(*fragment)


def _read(*fragments):
    return FragmentReader().read(_Page(fragments))


class TestMatrixProduct:
    def test_the_translation_of_a_flipped_page(self):
        product = MatrixProduct.of(FLIPPED_TM, FLIPPED_CM)
        assert product.e == pytest.approx(72)
        assert product.f == pytest.approx(720)
        assert product.d == pytest.approx(0.72)

    def test_the_identity_changes_nothing(self):
        product = MatrixProduct.of([10, 0, 0, 10, 56, 300], IDENTITY)
        assert (product.a, product.d, product.e, product.f) == (10, 10, 56, 300)

    def test_rotated_text_runs_up_the_page(self):
        assert MatrixProduct.of([0, 10, -10, 0, 100, 100], IDENTITY).is_rotated
        assert not MatrixProduct.of([10, 0, 0, 10, 100, 100], IDENTITY).is_rotated


class TestFragmentReader:
    def test_the_place_and_the_size_of_a_fragment(self):
        (span,) = _read(("Hello", FLIPPED_CM, FLIPPED_TM, {"/BaseFont": "/F1"}, 20.0))
        assert span.text == "Hello"
        assert span.x_pt == pytest.approx(72)
        assert span.baseline_in_points == 720
        assert span.size_in_tenths == 144
        assert span.font_name == "/F1"

    def test_a_size_that_the_matrix_holds(self):
        (span,) = _read(("word", IDENTITY, [10, 0, 0, 10, 56, 356], None, 1.0))
        assert span.size_in_tenths == 100
        assert span.baseline_in_points == 356
        assert span.font_name is None

    def test_the_baseline_is_rounded_to_the_point(self):
        (low,) = _read(("a", IDENTITY, [1, 0, 0, 1, 0, 355.4], None, 10.0))
        (high,) = _read(("a", IDENTITY, [1, 0, 0, 1, 0, 355.6], None, 10.0))
        assert (low.baseline_in_points, high.baseline_in_points) == (355, 356)

    def test_the_fragments_that_no_line_is_made_of_are_dropped(self):
        spans = _read(
            ("", FLIPPED_CM, FLIPPED_TM, None, 20.0),
            ("  \n", FLIPPED_CM, FLIPPED_TM, None, 20.0),
            ("rotated", IDENTITY, [0, 10, -10, 0, 100, 100], None, 1.0),
            ("outside", IDENTITY, [10, 0, 0, 10, -5076, 100], None, 1.0),
            ("kept", IDENTITY, [10, 0, 0, 10, 100, 100], None, 1.0),
        )
        assert [span.text for span in spans] == ["kept"]

    def test_the_spans_keep_the_order_of_the_visitor(self):
        spans = _read(
            ("b", IDENTITY, [10, 0, 0, 10, 200, 100], None, 1.0),
            ("a", IDENTITY, [10, 0, 0, 10, 100, 100], None, 1.0),
        )
        assert [span.text for span in spans] == ["b", "a"]


class TestRotatedTexts:
    def test_the_text_that_is_dropped_as_rotated_is_kept_apart(self):
        reader = FragmentReader()
        reader.read(
            _Page(
                (
                    ("Sleep Need ", IDENTITY, [0, 10, -10, 0, 100, 100], None, 1.0),
                    ("outside", IDENTITY, [10, 0, 0, 10, -5076, 100], None, 1.0),
                    ("kept", IDENTITY, [10, 0, 0, 10, 100, 100], None, 1.0),
                )
            )
        )
        assert reader.rotated_texts == ["Sleep Need", "outside"]

    def test_each_page_read_starts_the_list_again(self):
        reader = FragmentReader()
        reader.read(_Page((("axis", IDENTITY, [0, 10, -10, 0, 100, 100], None, 1.0),)))
        reader.read(_Page((("kept", IDENTITY, [10, 0, 0, 10, 100, 100], None, 1.0),)))
        assert reader.rotated_texts == []
