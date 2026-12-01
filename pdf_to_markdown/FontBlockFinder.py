import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class FontBlock:
    """Consecutive lines of the text of a page that are set entirely in the fonts
    that a FontBlockFinder looks for."""

    # The lines as they stand in the text of the page (indentation included)
    lines: tuple[str, ...]
    # The last line above the block that is not blank, stripped ("" when the
    # block starts the page)
    line_above: str
    # True when that line directly precedes the block (no blank line between) and
    # is indented like the first line of the block: both belong to one pull quote
    continues_the_line_above: bool = False

    @property
    def stripped_lines(self) -> list[str]:
        return [line.strip() for line in self.lines]


class FontBlockFinder:
    """Finds, in the text of a page, the blocks of lines that are set entirely in
    given fonts (the fonts a book reserves for its captions and its boxes, see the
    rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont).

    The text of a page comes from the layout extraction of pypdf, which does not
    tell fonts. The fonts come from a second extraction of the page, as fragments
    (name of the font, text). A run of consecutive fragments set in the fonts is
    found in the text of the page when consecutive lines read it from its first
    letter to its last: a line that mixes such a font and another one is not part
    of a block, and a run that the lines do not read as a whole is not found (the
    words of a title that begin a caption are no caption).
    """

    # The characters that identify a text whatever the way it was extracted
    # (spaces, punctuation, hyphens at the end of a line do not).
    _NOT_A_LETTER = re.compile(r"[^a-z0-9]")
    # A comment that the conversion leaves in the text when debug comments are
    # enabled (e.g. "picture removed") is no text of the page.
    _HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
    # The name of a font subset starts with six capital letters and a plus sign.
    _SUBSET_PREFIX = re.compile(r"^/?[A-Z]{6}\+")
    # A text set in the fonts shorter than that is not worth a warning when it
    # cannot be located (a label, a lone number).
    MINIMUM_LETTERS_TO_REPORT = 20
    # A word of another font that stands within a caption (the "I" and "it" set
    # in italics of a quotation) does not end the run when it is that short.
    MAXIMUM_LETTERS_INSERTED_IN_A_RUN = 3

    def __init__(self, fonts: Iterable[str]) -> None:
        self.fonts = frozenset(fonts)

    @classmethod
    def base_font_name(cls, font_name: str | None) -> str:
        """The name of a font without its leading slash and its subset prefix."""
        return cls._SUBSET_PREFIX.sub("", font_name or "")

    @classmethod
    def letters_of(cls, text: str) -> str:
        return cls._NOT_A_LETTER.sub("", cls._HTML_COMMENT.sub("", text).lower())

    def runs(self, fragments: Iterable[tuple[str | None, str]]) -> list[str]:
        """The letters of each run of consecutive fragments set in the fonts.

        :param fragments: (name of the font, text) in the order of the page
        """
        runs: list[str] = []
        in_a_run = False
        # What a word of another font (an italic "I", "it") adds, kept until the
        # run is seen to go on after it
        inserted = ""
        for font_name, text in fragments:
            if not text.strip():
                continue
            letters = self.letters_of(text)
            if self.base_font_name(font_name) in self.fonts:
                if in_a_run:
                    runs[-1] += inserted + letters
                else:
                    runs.append(letters)
                    in_a_run = True
                inserted = ""
            elif (
                in_a_run
                and len(inserted + letters) <= self.MAXIMUM_LETTERS_INSERTED_IN_A_RUN
            ):
                inserted += letters
            else:
                in_a_run = False
                inserted = ""
        return runs

    def find_blocks(
        self, page_lines: list[str], fragments: Iterable[tuple[str | None, str]]
    ) -> tuple[dict[int, FontBlock], set[int]]:
        """The blocks of the page, by the index of their first line, and the
        indexes of the runs (see runs) that the lines read.

        A run is found when consecutive lines (blank lines left aside) read it
        from its first letter to its last. The lines of a run make a block, and a
        blank line within it ends the block.
        """
        runs = self.runs(fragments)
        line_letters = [self.letters_of(line) for line in page_lines]
        in_a_run = [False] * len(page_lines)
        found_runs: set[int] = set()
        for run_index, run in enumerate(runs):
            for start_index, letters in enumerate(line_letters):
                if in_a_run[start_index] or not letters:
                    continue
                reading = self._lines_reading(run, line_letters, in_a_run, start_index)
                if reading is not None:
                    for line_index in reading:
                        in_a_run[line_index] = True
                    found_runs.add(run_index)
                    break
        blocks: dict[int, FontBlock] = {}
        block_start: int | None = None
        for index in range(len(page_lines) + 1):
            if index < len(page_lines) and in_a_run[index] and line_letters[index]:
                if block_start is None:
                    block_start = index
                continue
            if block_start is not None:
                blocks[block_start] = FontBlock(
                    tuple(page_lines[block_start:index]),
                    self._line_above(page_lines, block_start),
                    self._continues_the_line_above(page_lines, block_start),
                )
                block_start = None
        return blocks, found_runs

    @staticmethod
    def _continues_the_line_above(page_lines: list[str], index: int) -> bool:
        if index == 0 or not page_lines[index - 1].strip():
            return False
        indentation = len(page_lines[index]) - len(page_lines[index].lstrip())
        indentation_above = len(page_lines[index - 1]) - len(
            page_lines[index - 1].lstrip()
        )
        return indentation > 0 and indentation == indentation_above

    @staticmethod
    def _line_above(page_lines: list[str], index: int) -> str:
        for line in reversed(page_lines[:index]):
            if line.strip():
                return line.strip()
        return ""

    @staticmethod
    def _lines_reading(
        run: str, line_letters: list[str], in_a_run: list[bool], start_index: int
    ) -> list[int] | None:
        """The indexes of the lines that read the run as a whole from the line
        at start_index, None when they do not."""
        read = 0
        line_indexes = []
        for index in range(start_index, len(line_letters)):
            letters = line_letters[index]
            if not letters:
                continue
            if in_a_run[index] or not run.startswith(letters, read):
                return None
            read += len(letters)
            line_indexes.append(index)
            if read == len(run):
                return line_indexes
        return None
