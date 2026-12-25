"""The markdownlint guard of a header: written by the writer, kept by the
annotated profile only (see OutputProfile)."""

from pdf_to_markdown import MarkdownWriter, OutputProfile

MD026_GUARD = "<!-- markdownlint-disable-line MD026 -->"


class TestTheGuard:
    def test_markdownlint_guard(self):
        # (a question mark is not among the punctuation that MD026 rejects)
        assert MarkdownWriter.get_header_line("What?", 2) == "## What?"
        assert MarkdownWriter.get_header_line("Stop.", 2) == "## Stop." + MD026_GUARD

    def test_only_the_annotated_markdown_keeps_it(self):
        line = MarkdownWriter.get_header_line("Stop.", 2)
        assert OutputProfile.ANNOTATED.strip(line) == line
        for profile in (OutputProfile.CLEAN, OutputProfile.MARKERS):
            assert profile.strip(line) == "## Stop."
