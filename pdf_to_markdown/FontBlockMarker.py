from .DiagnosticsReporter import DiagnosticsReporter
from .FontBlockFinder import FontBlock, FontBlockFinder
from .PageFontRegistry import PageFontRegistry
from .StructuralInfoBase import StructuralInfoBase


class FontBlockMarker:
    """Marks, in the text that is about to be split into paragraphs, the blocks
    set in a caption font: a box is framed (rule BoxIsATitledBlockInACaptionFont)
    and a caption is replaced by its placeholder (rule CaptionIsSetInACaptionFont).

    This happens when the text of a page reaches the splitter of paragraphs
    (LevelBreaker), not when the page is extracted: the chapters, the
    sub-chapters and the headings are found in the text as the page printed it,
    and nothing that this marker adds can disturb their patterns.
    """

    def __init__(
        self,
        structural_info: StructuralInfoBase,
        page_fonts: PageFontRegistry,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        self._page_fonts = page_fonts
        # The rules (None when the document does not hold them) come from the
        # structural information
        self._caption_rule = structural_info.rule_if_holds("CaptionIsSetInACaptionFont")
        self._box_rule = structural_info.rule_if_holds(
            "BoxIsATitledBlockInACaptionFont"
        )
        self._heading_rule = structural_info.rule_if_holds(
            "HeadingEndingAPageIsSetInAHeadingFont"
        )
        self._finder = FontBlockFinder(structural_info.caption_fonts)
        # For each page, the runs that were read in the text of the page, as the
        # text reaches the splitter in pieces
        self._runs_read: dict[int, set[int]] = {}
        if self._heading_rule is not None and not self._heading_rule.heading_fonts:
            # Rule HeadingEndingAPageIsSetInAHeadingFont (its trap), see
            # docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule HeadingEndingAPageIsSetInAHeadingFont holds but the "
                "structural information declares no heading font (heading_fonts): "
                "nothing can be recognized."
            )
        if (
            self._caption_rule is not None or self._box_rule is not None
        ) and not structural_info.caption_fonts:
            # Rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont
            # (their trap), see docs/rules_configurable.md
            self._diagnostics.warn(
                "A rule looking for the blocks set in a caption font holds but the "
                "structural information declares no caption font (caption_fonts): "
                "nothing can be recognized."
            )

    @property
    def is_needed(self) -> bool:
        return (
            self._caption_rule is not None
            or self._box_rule is not None
            or self._heading_rule is not None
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
        fragments = self._page_fonts.get(page_number)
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
        if self._heading_rule is not None and self._ends_in_a_heading(
            marked_lines, page_number
        ):
            # Rule HeadingEndingAPageIsSetInAHeadingFont, see
            # docs/rules_configurable.md
            last_line_index = max(
                index for index, line in enumerate(marked_lines) if line.strip()
            )
            marked_lines[last_line_index] = self._heading_rule.placeholder_for(
                marked_lines[last_line_index]
            )
        return "\n".join(marked_lines)

    def _ends_in_a_heading(self, lines: list[str], page_number: int) -> bool:
        """Whether the last line of the text is the last text of the page and is
        set in a font and a size of the headings."""
        fragments = self._page_fonts.get(page_number)
        sizes = self._page_fonts.get_sizes(page_number)
        non_blank_lines = [line for line in lines if line.strip()]
        if not non_blank_lines or len(sizes) != len(fragments):
            return False
        last_line_letters = FontBlockFinder.letters_of(non_blank_lines[-1])
        for (font_name, fragment_text), size in zip(
            reversed(fragments), reversed(sizes)
        ):
            fragment_letters = FontBlockFinder.letters_of(fragment_text)
            if not fragment_letters:
                continue
            return fragment_letters == last_line_letters and (
                self._heading_rule.is_set_in_a_heading_font(
                    FontBlockFinder.base_font_name(font_name), size
                )
            )
        return False

    def report_runs_never_read(self) -> None:
        """Warns about the texts set in a caption font that no piece of text read
        (rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont, their
        trap). To be called once the whole document was split."""
        for page_number, runs_read in sorted(self._runs_read.items()):
            runs = self._finder.runs(self._page_fonts.get(page_number))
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
