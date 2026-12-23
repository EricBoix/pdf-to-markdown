from .DiagnosticsReporter import DiagnosticsReporter
from .GeometryDeclaration import GeometryDeclaration
from .FontBlockFinder import FontBlock, FontBlockFinder
from .PageGeometryRegistry import PageGeometryRegistry
from .StructuralInfoBase import StructuralInfoBase
from .typo_rules import (
    CaptionIsSetInACaptionFont,
    BoxIsATitledBlockInACaptionFont,
    TitleEndingAPageIsSetInATitleFont,
)


class FontBlockMarker:
    """Marks, in the text that is about to be split into paragraphs, the blocks
    set in a caption font: a box is framed (rule BoxIsATitledBlockInACaptionFont)
    and a caption is replaced by its placeholder (rule CaptionIsSetInACaptionFont).

    This happens when the text of a page reaches the splitter of paragraphs
    (BlockBreaker), not when the page is extracted: the chapters, the
    sub-chapters and the sections are found in the text as the page printed it,
    and nothing that this marker adds can disturb their patterns. The one
    exception is the title that ends a page (rule
    TitleEndingAPageIsSetInATitleFont, see mark_ending_title), that no pattern can
    find: it is marked before the text is split into the levels that it names.
    """

    def __init__(
        self,
        structural_info: StructuralInfoBase,
        page_geometries: PageGeometryRegistry,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        self._page_geometries = page_geometries
        # The rules (None when the document does not hold them) come from the
        # structural information
        self._caption_rule = structural_info.rule_if_holds(
            CaptionIsSetInACaptionFont.name
        )
        self._box_rule = structural_info.rule_if_holds(
            BoxIsATitledBlockInACaptionFont.name
        )
        self._title_rule = structural_info.rule_if_holds(
            TitleEndingAPageIsSetInATitleFont.name
        )
        self._finder = FontBlockFinder()
        # For each page, the runs that were read in the text of the page, as the
        # text reaches the splitter in pieces
        self._runs_read: dict[int, set[int]] = {}
        if (
            self._title_rule is not None
            and not structural_info.geometry_declares_style(GeometryDeclaration.TITLE)
        ):
            # Rule TitleEndingAPageIsSetInATitleFont (its trap), see
            # docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule TitleEndingAPageIsSetInATitleFont holds but the "
                "structural information declares no title style (the style "
                f"{GeometryDeclaration.TITLE!r} of its geometry): nothing can be "
                "recognized."
            )
        if (
            self._caption_rule is not None or self._box_rule is not None
        ) and not structural_info.geometry_declares_style(GeometryDeclaration.CAPTION):
            # Rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont
            # (their trap), see docs/rules_configurable.md
            self._diagnostics.warn(
                "A rule looking for the blocks set in a caption font holds but the "
                "structural information declares no caption style (the style "
                f"{GeometryDeclaration.CAPTION!r} of its geometry): nothing can be "
                "recognized."
            )

    @property
    def is_needed(self) -> bool:
        return (
            self._caption_rule is not None
            or self._box_rule is not None
            or self._title_rule is not None
        )

    def mark(self, text: str, page_number: int, title_above: str = "") -> str:
        """The text (of a page, or a piece of it) with its boxes framed and its
        captions replaced by their placeholder.

        :param title_above: the name of the level that the text opens, which the
            splitter of the level took out of the text: it stands above a block
            that starts the text, as a title printed on the page does.
        """
        if not self.is_needed:
            return text
        fragments = self._fragments_of(page_number)
        page_lines = text.split("\n")
        blocks, runs_read = self._finder.find_blocks(page_lines, fragments)
        self._runs_read.setdefault(page_number, set()).update(runs_read)
        marked_lines: list[str] = []
        index = 0
        while index < len(page_lines):
            block = blocks.get(index)
            if block is None:
                marked_lines.append(page_lines[index])
                index += 1
                continue
            index += len(block.lines)
            if block.continues_the_line_above:
                # The line above and the block are indented alike: one pull quote
                # (a blockquote of the splitter), neither a caption nor a box.
                marked_lines.extend(block.lines)
                continue
            if not block.line_above:
                block = FontBlock(block.lines, title_above)
            reason_to_be_a_box = (
                self._box_rule.why_a_box(block) if self._box_rule is not None else None
            )
            if reason_to_be_a_box is not None:
                self._diagnostics.debug(
                    f"A box of {len(block.lines)} lines on page {page_number} "
                    f"({reason_to_be_a_box}): {block.stripped_lines[0][:60]!r}"
                )
                marked_lines.extend(self._box_rule.frame(list(block.lines)))
            elif self._caption_rule is not None:
                marked_lines.append(
                    self._caption_rule.placeholder_for(block.stripped_lines)
                )
            else:
                marked_lines.extend(block.lines)
        return "\n".join(self._with_the_ending_title_marked(marked_lines, page_number))

    def mark_ending_title(self, text: str, page_number: int) -> str:
        """The text (of a page, or a piece of it) with its last line replaced by the
        placeholder of a title when it is one (rule
        TitleEndingAPageIsSetInATitleFont): the text is not marked otherwise.

        A title that ends a page has no blank line after it, hence it cannot be
        found by a pattern: the splitter of the level that the title names reads
        the placeholder instead (see TitlePlaceholder)."""
        if self._title_rule is None:
            return text
        return "\n".join(
            self._with_the_ending_title_marked(text.split("\n"), page_number)
        )

    def _with_the_ending_title_marked(
        self, lines: list[str], page_number: int
    ) -> list[str]:
        """The lines, the last one replaced by the placeholder of a title when it
        is one."""
        if self._title_rule is None or not self._ends_in_a_title(lines, page_number):
            return lines
        # Rule TitleEndingAPageIsSetInATitleFont, see
        # docs/rules_configurable.md
        marked_lines = list(lines)
        last_line_index = max(
            index for index, line in enumerate(marked_lines) if line.strip()
        )
        marked_lines[last_line_index] = self._title_rule.placeholder_for(
            marked_lines[last_line_index]
        )
        return marked_lines

    def _fragments_of(self, page_number: int) -> list[tuple[bool, str]]:
        """The pieces of text of the page, each with whether it is set in the style
        of the captions, in the order that the page is read (none for a page whose
        geometry was not read)."""
        geometry = self._page_geometries.get_geometry(page_number)
        if geometry is None:
            return []
        return [
            (GeometryDeclaration.CAPTION in span.styles, span.text)
            for span in geometry.spans
        ]

    def _ends_in_a_title(self, lines: list[str], page_number: int) -> bool:
        """Whether the last line of the text is the last text of the page and is
        set in a font and a size of the titles: the last span of the page, in
        reading order, that holds letters."""
        geometry = self._page_geometries.get_geometry(page_number)
        non_blank_lines = [line for line in lines if line.strip()]
        if geometry is None or not non_blank_lines:
            return False
        last_line_letters = FontBlockFinder.letters_of(non_blank_lines[-1])
        for span in reversed(geometry.spans):
            span_letters = FontBlockFinder.letters_of(span.text)
            if not span_letters:
                continue
            return span_letters == last_line_letters and (
                self._title_rule.is_set_in_a_title_font(span)
            )
        return False

    def report_runs_never_read(self) -> None:
        """Warns about the texts set in a caption font that no piece of text read
        (rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont, their
        trap). To be called once the whole document was split."""
        for page_number, runs_read in sorted(self._runs_read.items()):
            runs = self._finder.runs(self._fragments_of(page_number))
            for run_index, run in enumerate(runs):
                if (
                    run_index not in runs_read
                    and len(run) >= FontBlockFinder.MINIMUM_LETTERS_TO_REPORT
                ):
                    self._diagnostics.warn(
                        f"A text set in a caption font on page {page_number} is "
                        f"not found in the text of the page (letters "
                        f"{run[:40]!r}...)."
                    )
