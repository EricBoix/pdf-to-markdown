from typing import Sequence

from .DiagnosticsReporter import DiagnosticsReporter
from .DroppedElementNote import DroppedElementNote
from .Errors import ConverterError
from .Model import (
    DocumentHierarchicalLevel,
    PageBreak,
    Paragraph,
    Table,
)
from .PageLayout import PageLayout
from .typo_rules import ReadingOrderIsLineOrder


class PageBreakInserter:
    """Puts the page breaks (see PageBreak) in a document that is built.

    It is the last pass of the construction of a document: once the paragraphs
    spreading over two pages are reconstituted, the pages of the document are
    read in reading order. A page break is put before each element that is not on
    the page of what precedes it, and before each sentence of a paragraph that is
    not on the page of the previous sentence. What an element is on is the page
    of its layout (the one of its first sentence for a paragraph, a paragraph
    without sentences and a table without rows are not written, hence not
    counted); an element without layout leaves the page as it is.

    The pages of the page breaks must then strictly increase: a page that comes
    twice, or a page that comes back, means that the document is not in the order
    of its pages (e.g. a text moved across a page break). This is the trap of the
    rule ReadingOrderIsLineOrder, which the structural information hands over
    when the document holds it (*reading_order_rule*, None: the order of the pages
    is not checked). It is reported as a warning, or as an error when *strict* is
    set (meant for the tests).
    """

    def __init__(
        self,
        reading_order_rule: ReadingOrderIsLineOrder | None = None,
        diagnostics: DiagnosticsReporter | None = None,
        strict: bool = False,
    ) -> None:
        self._reading_order_rule = reading_order_rule
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        self._strict = strict
        self._current_page_number: int | None = None
        # The page breaks in reading order, with what they stand before
        self._page_breaks: list[tuple[PageBreak, str]] = []
        # The pages left out of the text whose note is not written yet
        self._pending_notes: list[tuple[PageLayout, str]] = []
        # The notes of what was dropped from the pages, not written yet
        self._page_notes: list[tuple[PageLayout, str]] = []
        # What is wrong with the order of the pages, as messages
        self.violations: list[str] = []

    def insert_page_breaks(
        self,
        document: DocumentHierarchicalLevel,
        left_out_pages: Sequence[tuple[PageLayout, str]] = (),
        dropped_element_notes: Sequence[DroppedElementNote] = (),
        page_notes: Sequence[tuple[PageLayout, str]] = (),
    ) -> None:
        """Put the page breaks in the document (those that it already has are
        replaced), then check the order of the pages.

        :param left_out_pages: the pages that the converter left out of the text
            (page layout, note telling what it did). They have no element in the
            document: each stands, as a page break that is a note, before the
            first element that is on a later page.
        :param dropped_element_notes: the notes of the elements that were dropped
            from the document, which stood on a page that still has elements
            (e.g. a blockquote that repeated a paragraph): each is written where
            the element stood, just before the element that followed it (or just
            after the one that preceded it). Unlike a left out page it does not
            take the place of a page marker.
        :param page_notes: the notes of what was dropped from the pages that
            stay in the document (page layout, note telling what it did: a
            running header, rotated text): each is written right after the page
            marker of its page, or, when no element starts on that page, before
            the marker of the next one.
        """
        self._current_page_number = None
        self._page_breaks = []
        self.violations = []
        self._pending_notes = sorted(
            left_out_pages, key=lambda left_out: left_out[0].page_number
        )
        self._page_notes = sorted(
            page_notes, key=lambda page_note: page_note[0].page_number
        )
        self._notes_before: dict[int, list[DroppedElementNote]] = {}
        self._notes_after: dict[int, list[DroppedElementNote]] = {}
        for dropped_note in dropped_element_notes:
            if dropped_note.before is not None:
                self._notes_before.setdefault(id(dropped_note.before), []).append(
                    dropped_note
                )
            elif dropped_note.after is not None:
                self._notes_after.setdefault(id(dropped_note.after), []).append(
                    dropped_note
                )
            else:
                self._diagnostics.warn(
                    f"The note of an element dropped from page "
                    f"{dropped_note.page_layout.page_number + 1} cannot be placed: "
                    f"nothing stays around it."
                )
        self._insert_in_level(document)
        for dropped_notes in (
            *self._notes_before.values(),
            *self._notes_after.values(),
        ):
            for dropped_note in dropped_notes:
                self._diagnostics.warn(
                    f"The note of an element dropped from page "
                    f"{dropped_note.page_layout.page_number + 1} was not placed: "
                    f"the element that it stands next to is not in the document."
                )
        for layout, _note in self._pending_notes:
            self._diagnostics.warn(
                f"The page {layout.page_number} that the converter left out of "
                f"the text follows the last element of the document: its note is "
                f"not written."
            )
        for layout, _note in self._page_notes:
            self._diagnostics.warn(
                f"The note of what was dropped from the page "
                f"{layout.page_number + 1} follows the last element of the "
                f"document: it is not written."
            )
        self._check_the_order_of_the_pages()

    def _page_breaks_for(
        self,
        layout: PageLayout | None,
        before: str,
        dropped_notes: Sequence[DroppedElementNote] = (),
    ) -> list[PageBreak]:
        """The page breaks to put before a text of the given layout: the notes of
        the pages left out and of the elements dropped that are before the page of
        the text, then the page break of the text itself, none when that text is on
        the page of the text before it (or when its page is not known), then the
        notes of the elements dropped on the page of the text. The text is then the
        one before the next."""
        if layout is None:
            return [
                PageBreak(note.page_layout, note=note.note) for note in dropped_notes
            ]
        earlier_notes = [
            note
            for note in dropped_notes
            if note.page_layout.page_number < layout.page_number
        ]
        later_notes = [note for note in dropped_notes if note not in earlier_notes]
        page_breaks = [
            PageBreak(note.page_layout, note=note.note) for note in earlier_notes
        ]
        while (
            self._pending_notes
            and self._pending_notes[0][0].page_number < layout.page_number
        ):
            note_layout, note = self._pending_notes.pop(0)
            self._current_page_number = note_layout.page_number
            note_break = PageBreak(note_layout, note=note)
            self._page_breaks.append((note_break, "the page left out: " + note))
            page_breaks.append(note_break)
        # The pages that no element starts on: their notes stand before the
        # marker of this page (they are no marker, the order of the pages does
        # not count them)
        while (
            self._page_notes and self._page_notes[0][0].page_number < layout.page_number
        ):
            note_layout, note = self._page_notes.pop(0)
            page_breaks.append(PageBreak(note_layout, note=note))
        page_breaks.sort(key=lambda page_break: page_break.page_layout.page_number)
        if layout.page_number != self._current_page_number:
            self._current_page_number = layout.page_number
            page_break = PageBreak(layout)
            self._page_breaks.append((page_break, before))
            page_breaks.append(page_break)
        # What was dropped from this page stands right after its marker
        while (
            self._page_notes
            and self._page_notes[0][0].page_number == layout.page_number
        ):
            note_layout, note = self._page_notes.pop(0)
            page_breaks.append(PageBreak(note_layout, note=note))
        page_breaks += [
            PageBreak(note.page_layout, note=note.note) for note in later_notes
        ]
        return page_breaks

    @staticmethod
    def _layout_of(sublevel) -> PageLayout | None:
        """The page that a sublevel starts on, None when it does not stand in the
        markdown (or when it does not tell)."""
        if isinstance(sublevel, Paragraph):
            sentences = sublevel.get_sentences()
            return sentences[0].page_layout if sentences else None
        if isinstance(sublevel, Table):
            return sublevel.page_layout if sublevel.rows else None
        return getattr(sublevel, "page_layout", None)

    @staticmethod
    def _description_of(sublevel) -> str:
        name = getattr(sublevel, "name", None)
        return (
            f"{type(sublevel).__name__} {name!r}" if name else type(sublevel).__name__
        )

    def _insert_in_level(self, level: DocumentHierarchicalLevel) -> None:
        # (The page breaks that the level already holds are not elements: they
        # are left aside, and put again where they belong.)
        sublevels = level.get_sublevels()
        if not sublevels:
            return
        with_page_breaks = []
        for sublevel in sublevels:
            for page_break in self._page_breaks_for(
                self._layout_of(sublevel),
                "before " + self._description_of(sublevel),
                self._notes_before.pop(id(sublevel), []),
            ):
                page_break.set_owning_hierarchical_level(level)
                with_page_breaks.append(page_break)
            with_page_breaks.append(sublevel)
            if isinstance(sublevel, Paragraph):
                self._insert_in_paragraph(sublevel)
            elif isinstance(sublevel, DocumentHierarchicalLevel):
                self._insert_in_level(sublevel)
            for dropped_note in self._notes_after.pop(id(sublevel), []):
                note_break = PageBreak(dropped_note.page_layout, note=dropped_note.note)
                note_break.set_owning_hierarchical_level(level)
                with_page_breaks.append(note_break)
        level.sublevels = with_page_breaks

    def _insert_in_paragraph(self, paragraph: Paragraph) -> None:
        """The page of the first sentence was dealt with by the owner."""
        sentences = paragraph.get_sentences()
        if not sentences:
            return
        with_page_breaks = [sentences[0]]
        for sentence in sentences[1:]:
            for page_break in self._page_breaks_for(
                sentence.page_layout,
                f"inside a paragraph, before the sentence {sentence.text[:40]!r}",
            ):
                page_break.set_owning_hierarchical_level(paragraph)
                with_page_breaks.append(page_break)
            with_page_breaks.append(sentence)
        paragraph.sublevels = with_page_breaks

    def _check_the_order_of_the_pages(self) -> None:
        # Rule ReadingOrderIsLineOrder, see docs/rules_configurable.md
        if self._reading_order_rule is not None:
            self.violations = self._reading_order_rule.order_violations(
                self._page_breaks
            )
        for violation in self.violations:
            self._diagnostics.warn(violation)
        if self.violations and self._strict:
            raise ConverterError("\n".join(self.violations))
