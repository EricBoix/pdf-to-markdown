"""The size of a fragment, as the books declare it: the effective size in tenths of
a point, read from the matrices (see FragmentSize)."""

import pytest

from pdf_to_markdown import FragmentSize

# The matrices of a page that is flipped (the usual pdf of a layout program):
# the current matrix scales by 0.72 and mirrors y, the text matrix mirrors it back
FLIPPED_CM = [0.72, 0, 0, -0.72, 0, 792]
FLIPPED_TM = [1, 0, 0, -1, 72, 600]
IDENTITY = [1, 0, 0, 1, 0, 0]


class TestInTenths:
    def test_the_size_of_the_operator_is_scaled_by_the_matrices(self):
        # The Mind Illuminated: 20 and 15 for 14.4 and 10.8 points
        assert FragmentSize.in_tenths(20.0, FLIPPED_CM, FLIPPED_TM) == 144
        assert FragmentSize.in_tenths(15.0, FLIPPED_CM, FLIPPED_TM) == 108
        assert FragmentSize.in_tenths(23.0, FLIPPED_CM, FLIPPED_TM) == 166

    def test_the_size_that_the_matrix_holds(self):
        # MCTB2: the operator says 1.0, the matrix says 10.0 or 5.8
        assert FragmentSize.in_tenths(1.0, IDENTITY, [10, 0, 0, 10, 56, 300]) == 100
        assert FragmentSize.in_tenths(1.0, IDENTITY, [5.8, 0, 0, 5.8, 56, 300]) == 58
        assert FragmentSize.in_tenths(1.0, IDENTITY, [28.6, 0, 0, 28.6, 0, 0]) == 286

    def test_the_sign_of_the_matrix_does_not_matter(self):
        assert FragmentSize.in_tenths(1.0, IDENTITY, [10, 0, 0, -10, 0, 0]) == 100

    def test_the_translation_is_no_part_of_the_size(self):
        assert FragmentSize.in_tenths(10.0, IDENTITY, [1, 0, 0, 1, 500, 700]) == 100

    @pytest.mark.parametrize(
        "font_size, scale, in_tenths",
        [(10.0, 0.75, 75), (28.3, 0.75, 212), (11.7, 0.75, 88)],
    )
    def test_the_size_is_rounded_to_the_tenth(self, font_size, scale, in_tenths):
        # Zen: 28.3 times 0.75 is 21.225 points, 212.25 tenths
        assert (
            FragmentSize.in_tenths(font_size, IDENTITY, [scale, 0, 0, scale, 0, 0])
            == in_tenths
        )

    def test_the_result_is_a_whole_number(self):
        assert type(FragmentSize.in_tenths(20.0, FLIPPED_CM, FLIPPED_TM)) is int
