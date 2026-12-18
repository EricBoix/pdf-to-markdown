from .ConverterNote import ConverterNote
from .DroppedElementNote import DroppedElementNote
from .Model import DocumentHierarchicalLevel, Paragraph, Table
from .DiagnosticsReporter import DiagnosticsReporter
from .Errors import ConverterError
from .StructuralInfoBase import StructuralInfoBase


class SectionDropper:
    """Drops the sections (chapters, sub-chapters...) a converter asks to drop.

    The sections to drop are designated by their title: the converter declares
    them in the dropped_sections of its StructuralInfoBase derived class (see
    StructuralInfoBase.is_section_dropped for the matching rules). Every level
    carrying a designated title is dropped, at any depth, together with all
    its sublevels.

    The sections are dropped once the whole hierarchy is built, and not when
    the titles are met, because the pages of a dropped section must still be
    attributed to their chapter during the breaking of the document.

    This is meant to be applied before the paragraphs spreading over two pages
    are reconstituted (see ParagraphMerger), so that a paragraph is never
    glued to the text of a dropped section.
    """

    def __init__(
        self,
        structural_info: StructuralInfoBase,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        self._structural_info = structural_info
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        # The (casefolded) dropped titles that were met in the document
        self._matched_titles: set[str] = set()
        # The notes of the sections dropped (the markdown tells where)
        self.notes: list[DroppedElementNote] = []

    def _note_of_dropped(
        self,
        level: DocumentHierarchicalLevel,
        section: DocumentHierarchicalLevel,
        dropped_ids: set[int],
    ) -> DroppedElementNote | None:
        """The note that takes the place of a section that is dropped, None when
        the markdown cannot tell where it stood (the section knows no page, or
        it was all that its level held)."""
        siblings = level.get_sublevels()
        position = siblings.index(section)
        staying_after = [
            sibling
            for sibling in siblings[position + 1 :]
            if id(sibling) not in dropped_ids
        ]
        staying_before = [
            sibling for sibling in siblings[:position] if id(sibling) not in dropped_ids
        ]
        if section.page_layout is None or not (staying_after or staying_before):
            self._diagnostics.warn(
                f"The note of the section {section.name!r} that was dropped "
                f"cannot be placed: the markdown does not tell where it stood."
            )
            return None
        return DroppedElementNote(
            page_layout=section.page_layout,
            note=f"section dropped: {ConverterNote.quoted(section.name)}",
            before=staying_after[0] if staying_after else None,
            after=staying_before[-1] if staying_before else None,
        )

    def _drop_from(self, level: DocumentHierarchicalLevel) -> None:
        sublevels = list(level.get_sublevels() or [])
        dropped_ids = {
            id(sublevel)
            for sublevel in sublevels
            if not isinstance(sublevel, (Paragraph, Table))
            and self._structural_info.is_section_dropped(sublevel.name)
        }
        for sublevel in sublevels:
            # Paragraphs are nameless: their name is a mere placeholder that
            # must not be mistaken for a section title. Neither is a table (a
            # leaf with no sublevels).
            if isinstance(sublevel, (Paragraph, Table)):
                continue
            if self._structural_info.is_section_dropped(sublevel.name):
                self._diagnostics.debug(f"Dropping section: {sublevel.name!r}")
                self._matched_titles.add(sublevel.name.casefold())
                note = self._note_of_dropped(level, sublevel, dropped_ids)
                if note is not None:
                    self.notes.append(note)
                level.remove_sublevel(sublevel)
                continue
            self._drop_from(sublevel)
        level.renumber_sublevels()

    def drop_sections(self, document) -> None:
        self._matched_titles = set()
        self._drop_from(document)
        unmatched_titles = [
            title
            for title in self._structural_info.dropped_sections
            if title.casefold() not in self._matched_titles
        ]
        if unmatched_titles:
            raise ConverterError(
                f"Sections to drop not found in the document: {unmatched_titles}"
            )
