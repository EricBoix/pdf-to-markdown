"""Tests for the pages that are declared not to open a chapter (a centered
sub-title followed by blank lines looks like a chapter title).
"""

from pdf_to_markdown import (
    ChapterSplitter,
    ExtractedPage,
    PageLayout,
    StructuralInfoBase,
)


class TestNoNewChapterPage:
    # A centered title followed by blank lines is what opens the chapters
    CHAPTER_LOOKING_TEXT = "A Centered Title\n\n\n\n\n\nSome text of the page."

    class _StructuralInfo(StructuralInfoBase):
        pages_info = {
            1: {"type": "generic", "no_new_chapter": True},
            2: {
                "type": "chapter",
                "chapter_info": {"name": "Declared chapter"},
                "no_new_chapter": True,
            },
            3: {"type": "generic"},
        }
        total_page_number = 4

    def _splitter(self):
        info = self._StructuralInfo()
        return ChapterSplitter(
            info,
            r"\A\s*+(?![a-z])(?=[\s\S]{0,100}?(?:\n){3,}(?:\w| ))",
            r"((?:\n){3,}(\w| ))",
            100,
        )

    def _holds_new_chapter(self, page_number):
        page = ExtractedPage(page_number, PageLayout(page_number, page_number), None)
        page.set_text(self.CHAPTER_LOOKING_TEXT)
        return self._splitter().holds_new_chapter(page)

    def test_page_without_the_flag_opens_a_chapter(self):
        assert self._holds_new_chapter(3)
        assert self._holds_new_chapter(0)

    def test_flagged_page_does_not_open_a_chapter(self):
        assert not self._holds_new_chapter(1)

    def test_page_declared_as_a_chapter_still_opens_one(self):
        assert self._holds_new_chapter(2)
