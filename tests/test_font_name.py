"""The name of a font, without the slash and the prefix of a subset."""

from pdf_to_markdown import FontName


class TestBase:
    def test_the_slash_and_the_subset_prefix_are_dropped(self):
        assert FontName.base("/AAAAAB+MinionPro-Regular") == "MinionPro-Regular"

    def test_a_name_without_prefix_is_left(self):
        assert FontName.base("MinionPro-It") == "MinionPro-It"
        assert FontName.base("/MinionPro-It") == "MinionPro-It"

    def test_a_prefix_is_six_capitals_and_a_plus(self):
        assert FontName.base("/ABC+Font") == "ABC+Font"
        assert FontName.base("ABCDEF+Font") == "Font"
        assert FontName.base("abcdef+Font") == "abcdef+Font"

    def test_no_font_is_an_empty_name(self):
        assert FontName.base(None) == ""
