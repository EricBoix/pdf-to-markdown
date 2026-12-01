from ..BoxPlaceholder import BoxPlaceholder
from ..FontBlockFinder import FontBlock
from .TypoRule import TypoRule


class BoxIsATitledBlockInACaptionFont(TypoRule):
    """A block of lines set in a caption font is a box, not a caption, when a
    title in capitals stands right above it, or when it is longer than the
    maximum that a caption has (StructuralInfoBase.caption_maximum_lines).

    A box is a text set apart from the running text of a page (a summary, a list
    of steps, a reminder). It stays part of the text: it is the object that a
    later rule may drop or condense, and for the time being the converter reads
    it like any paragraph: ParagraphMerger takes its paragraphs for paragraphs.
    Only the boxes set entirely in a caption font are found: a box that mixes
    fonts stays plain text.

    Action site: TextExtractor.extract_all, which frames the box in the text of
    the page (BoxPlaceholder); the splitter marks each paragraph of the framed
    text as a paragraph of a box, and the level breaker makes it a BoxParagraph.
    Trap: each box found is reported with its page and what made it a box (debug),
    to be compared with the pages.
    """

    def __init__(self, maximum_caption_lines: int = 9) -> None:
        self.maximum_caption_lines = maximum_caption_lines

    @staticmethod
    def is_a_title(line: str) -> bool:
        """A title is a line in capitals (it holds at least one letter and no
        lowercase one)."""
        return line.isupper()

    def why_a_box(self, block: FontBlock) -> str | None:
        """What makes the block a box, None when it is no box."""
        if self.is_a_title(block.line_above):
            return f"the title {block.line_above!r} stands above it"
        if len(block.lines) > self.maximum_caption_lines:
            return (
                f"it holds {len(block.lines)} lines, more than the "
                f"{self.maximum_caption_lines} of a caption"
            )
        return None

    @staticmethod
    def frame(block_lines: list[str]) -> list[str]:
        """The lines of the box, framed in the text of the page."""
        return BoxPlaceholder.frame(block_lines)
