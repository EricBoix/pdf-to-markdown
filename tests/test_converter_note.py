"""Every converter note is written by ConverterNote, so that all of them read the
same way."""

from pdf_to_markdown import (
    ConverterNote,
    DroppedFootnoteMark,
    NumberedListAnnotator,
    PageComment,
    PageLayout,
    PageMarker,
)


class TestComment:
    def test_a_note_tells_what_the_converter_did(self):
        assert (
            ConverterNote.comment("picture removed")
            == "<!-- Converter note: picture removed -->"
        )

    def test_a_note_about_a_page_tells_where(self):
        assert ConverterNote.comment("page dropped", "page reader=iv pdf=4") == (
            "<!-- Converter note: page dropped, page reader=iv pdf=4 -->"
        )


class TestTheNotesOfTheConverter:
    def test_the_place_of_a_page_is_the_text_of_its_marker(self):
        marker = PageMarker("a b", 4)
        assert marker.place == "page reader=a%20b pdf=4"
        assert marker.to_comment() == f"<!-- {marker.place} -->"

    def test_the_note_of_a_page_is_written_by_the_converter_note(self):
        marker = PageMarker("iv", 4)
        assert marker.to_note_comment("page dropped") == ConverterNote.comment(
            "page dropped", marker.place
        )

    def test_a_page_comment_with_a_note_is_that_note(self):
        assert PageComment(PageLayout("iv", 3), note="page dropped").comment == (
            "<!-- Converter note: page dropped, page reader=iv pdf=4 -->"
        )

    def test_the_note_of_a_dropped_footnote_mark(self):
        assert DroppedFootnoteMark.comment_of("3") == (
            "<!-- Converter note: footnote 3 dropped -->"
        )

    def test_the_note_of_an_item_that_fits_in_no_list(self):
        assert NumberedListAnnotator.FAILURE_NOTE == (
            "<!-- Converter note: failing on ordered list -->"
        )


class TestQuoted:
    def test_a_text_is_quoted_on_one_line(self):
        assert ConverterNote.quoted("Sleep\n  Need") == "'Sleep Need'"

    def test_two_dashes_in_a_row_do_not_close_the_comment(self):
        assert ConverterNote.quoted("a--b --> c") == "'a- -b - -> c'"
        assert "--" not in ConverterNote.comment(
            "running header dropped: " + ConverterNote.quoted("x --> y")
        ).removeprefix("<!--").removesuffix("-->")
