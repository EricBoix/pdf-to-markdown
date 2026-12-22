"""The page records: what the converter has to say about a page that has no
sentence to say it with."""

import dataclasses

import pytest

from pdf_to_markdown import PageLayout, PageRecord, PageRecordKind

PAGE_FOUR = PageLayout("iv", 3)


class TestConstructors:
    def test_a_left_out_page_holds_no_anchor(self):
        record = PageRecord.left_out_page(PAGE_FOUR, "page dropped")
        assert record.kind is PageRecordKind.LEFT_OUT_PAGE
        assert (record.page_layout, record.note) == (PAGE_FOUR, "page dropped")
        assert (record.before, record.after) == (None, None)

    def test_a_page_note_holds_no_anchor(self):
        record = PageRecord.page_note(PAGE_FOUR, "running header dropped: 'X'")
        assert record.kind is PageRecordKind.PAGE_NOTE
        assert (record.before, record.after) == (None, None)

    def test_a_dropped_element_holds_the_elements_around_it(self):
        following, preceding = object(), object()
        record = PageRecord.dropped_element(PAGE_FOUR, "quote", following, preceding)
        assert record.kind is PageRecordKind.DROPPED_ELEMENT
        assert (record.before, record.after) == (following, preceding)


def test_a_record_is_immutable():
    record = PageRecord.page_note(PAGE_FOUR, "note")
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.note = "other"
