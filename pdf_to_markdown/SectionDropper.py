from .ConverterNote import ConverterNote
from .Flow import Flow
from .HeadingBlock import HeadingBlock
from .PageRecord import PageRecord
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

    def drop(self, flow: Flow) -> Flow:
        """The flow without the sections that the book designates (the heading
        and the blocks that follow it, up to the next block that is not deeper than
        the heading), and with a record per section dropped, after those that the
        flow already holds. The flow given is left as it is.

        The titles that the book designates and that no heading carries raise a
        ConverterError. A section within a dropped one is dropped with it, its
        title is not looked for.
        """
        holders = flow.holder_indexes()
        # The blocks that each block holds, by the index of the holder (None: the
        # document), in reading order
        held: dict[int | None, list[int]] = {}
        for index, holder in enumerate(holders):
            held.setdefault(holder, []).append(index)
        matched_titles: set[str] = set()
        removed: set[int] = set()
        records: list[PageRecord] = []
        self._drop_from_held(None, flow, held, matched_titles, removed, records)
        self._raise_if_unmatched(matched_titles)
        return Flow(
            tuple(
                block for index, block in enumerate(flow.blocks) if index not in removed
            ),
            flow.page_records + tuple(records),
        )

    def _drop_from_held(
        self,
        holder: int | None,
        flow: Flow,
        held: dict[int | None, list[int]],
        matched_titles: set[str],
        removed: set[int],
        records: list[PageRecord],
    ) -> None:
        """The sections held by the holder (the document for None), then, for each
        one that stays, those that it holds: the order of the notes is the one of
        the reading."""
        siblings = held.get(holder, [])
        dropped = [
            index
            for index in siblings
            if isinstance(flow.blocks[index], HeadingBlock)
            and self._structural_info.is_section_dropped(flow.blocks[index].name)
        ]
        for index in siblings:
            block = flow.blocks[index]
            # (Paragraphs and tables are no section: a paragraph is nameless, its
            # name is a mere placeholder that must not be mistaken for a title.)
            if not isinstance(block, HeadingBlock):
                continue
            if index in dropped:
                self._diagnostics.debug(f"Dropping section: {block.name!r}")
                matched_titles.add(block.name.casefold())
                record = self._record_of_dropped(flow, siblings, index, dropped)
                if record is not None:
                    records.append(record)
                self._remove_span(index, held, removed)
                continue
            self._drop_from_held(index, flow, held, matched_titles, removed, records)

    @staticmethod
    def _remove_span(
        index: int, held: dict[int | None, list[int]], removed: set[int]
    ) -> None:
        """Remove the block and all the blocks that it holds, at any depth."""
        removed.add(index)
        for held_index in held.get(index, []):
            SectionDropper._remove_span(held_index, held, removed)

    def _record_of_dropped(
        self, flow: Flow, siblings: list[int], index: int, dropped: list[int]
    ) -> PageRecord | None:
        """The record that takes the place of a section that is dropped, None when
        the markdown cannot tell where it stood (the section knows no page, or it
        was all that its level held). The elements that it stands next to are the
        siblings that stay, told by the id of their first block."""
        position = siblings.index(index)
        staying_after = [
            sibling for sibling in siblings[position + 1 :] if sibling not in dropped
        ]
        staying_before = [
            sibling for sibling in siblings[:position] if sibling not in dropped
        ]
        section = flow.blocks[index]
        if section.page_layout is None or not (staying_after or staying_before):
            self._diagnostics.warn(
                f"The note of the section {section.name!r} that was dropped "
                f"cannot be placed: the markdown does not tell where it stood."
            )
            return None
        return PageRecord.dropped_element(
            page_layout=section.page_layout,
            note=f"section dropped: {ConverterNote.quoted(section.name)}",
            before=flow.blocks[staying_after[0]].id if staying_after else None,
            after=flow.blocks[staying_before[-1]].id if staying_before else None,
        )

    def _raise_if_unmatched(self, matched_titles: set[str]) -> None:
        unmatched_titles = [
            title
            for title in self._structural_info.dropped_sections
            if title.casefold() not in matched_titles
        ]
        if unmatched_titles:
            raise ConverterError(
                f"Sections to drop not found in the document: {unmatched_titles}"
            )
