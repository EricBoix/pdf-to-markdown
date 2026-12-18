import logging
import re
from dataclasses import dataclass, field
from enum import Enum

from .ConverterNote import ConverterNote
from .DebugComments import DebugComments


class NumberedListRole(Enum):
    """The role of a paragraph with respect to the markdown numbered lists."""

    NONE = "none"
    # The paragraph is an item of a numbered list (possibly a nested list).
    ITEM = "item"
    # The paragraph sits between two items of the same numbered list: it must
    # be indented in order to belong to the item it follows (otherwise it
    # breaks the list in several lists, which markdownlint rule MD029 rejects).
    CONTINUATION = "continuation"
    # The paragraph is numbered but fits in no list (broken numbering): the
    # original number is kept and a note is appended for the human reader.
    FAILED = "failed"


@dataclass(frozen=True)
class NumberedListPlacement:
    """The role of a paragraph, and the indentation (number of spaces) it must
    be written with in order to be nested at the right place in its list."""

    role: NumberedListRole = NumberedListRole.NONE
    indentation: int = 0
    # The number that the letter of a lettered item is written as ("c." is
    # written "3."), 0 for any other paragraph.
    letter_number: int = 0


class NumberedListAnnotator:
    """Detects the numbered lists spread over the paragraphs of a level.

    A pdf document numbers the items of a list ("1. ", "2. ", ...) and
    separates them with paragraphs (continuation of the item, sub-items...).
    Once converted to markdown, each item is a paragraph of its own.

    HEURISTIC. The entry points of this class (their name starts with
    "heuristic_") rest on hypotheses on the text extracted from the pdf, they
    are not deterministic transformations:
    - Assumption: the numbering of the original document is trustworthy (items
      are numbered 1, 2, 3...) but its layout is not: the indentation of a
      nested list may have been lost by the text extraction. A numbering that
      restarts at one while a list is open is thus taken for a nested list, and
      a paragraph between two items of a list is taken for a continuation of
      the item above (when the next item is found within
      MAX_PARAGRAPHS_BETWEEN_ITEMS paragraphs).
    - Failure mode: a wrong hypothesis misindents paragraphs, or makes a list
      out of paragraphs that merely begin with a number. An item that belongs
      to no list is left untouched and reported as a warning (it is a
      deliberate dead end: no attempt is made to repair it), which markdownlint
      rule MD029 then flags in the generated markdown.
    - Disable: a document that does not hold the rule
      NumberedItemStartingAPageIsNotAContinuation.
    """

    # Paragraphs separating two consecutive items of a list. Beyond this
    # distance the second numbered paragraph is not taken for the next item.
    MAX_PARAGRAPHS_BETWEEN_ITEMS = 20

    _logger = logging.getLogger("pdf_to_markdown")

    FAILURE_NOTE = ConverterNote.comment("failing on ordered list")

    # Stands for a table in the paragraph texts given to heuristic_annotate.
    # Unlike any other sibling that is not a paragraph (None), a table does not
    # end the lists: the one lying between two items of a list belongs to the
    # item above it.
    TABLE_SIBLING = object()

    _ITEM_REGEX = re.compile(r"(\d+)\. ")

    def heuristic_annotate(
        self,
        paragraph_texts: list[str | object | None],
        lettered_flags: list[bool] | None = None,
    ) -> list[NumberedListPlacement]:
        """Return the placement of each paragraph.

        A None text stands for a sibling that is not a paragraph (e.g. a
        sub-chapter): such a sibling ends any list. A TABLE_SIBLING stands for
        a table: it is a continuation of the list it lies in when the next
        item of that list follows it (and ends the list otherwise). A numbered
        paragraph that belongs to no list is marked FAILED (and a warning is
        logged).

        A flagged paragraph (lettered_flags, see ImplicitListLetteredDeclaration)
        that starts with the next letter of the lettered list of the last item
        is an item of a list nested in that item, numbered from one: the letters
        are a sequence of their own, the numbering of the lists that enclose it
        is not changed by it.
        """
        placements = [NumberedListPlacement()] * len(paragraph_texts)
        numbering = self._Numbering()
        for index, text in enumerate(paragraph_texts):
            if text is None:
                numbering.open_lists = []
                continue
            if text is self.TABLE_SIBLING:
                placement = self._place_table(numbering, paragraph_texts, index)
            else:
                placement = self._place_paragraph(
                    numbering,
                    paragraph_texts,
                    index,
                    bool(lettered_flags and lettered_flags[index]),
                )
            if placement is not None:
                placements[index] = placement
        return placements

    @dataclass
    class _Numbering:
        """Where the numbering stands while the paragraphs of a level are read."""

        # The number of the last item of each (nested) open list, outermost
        # list first.
        open_lists: list[int] = field(default_factory=list)
        # How many lettered items the last item of the open lists holds
        letters_seen: int = 0

    def _place_table(
        self,
        numbering: "NumberedListAnnotator._Numbering",
        paragraph_texts: list[str | object | None],
        index: int,
    ) -> NumberedListPlacement | None:
        """The placement of a table: a continuation of the list it lies in when
        the next item of that list follows it, none (and the lists end)
        otherwise."""
        if not numbering.open_lists:
            return None
        following_depth = self._depth_of_following_item(
            paragraph_texts, index, numbering.open_lists
        )
        if following_depth is None:
            numbering.open_lists = []
            return None
        return NumberedListPlacement(
            NumberedListRole.CONTINUATION,
            self._indentation(numbering.open_lists, following_depth + 1),
        )

    def _place_paragraph(
        self,
        numbering: "NumberedListAnnotator._Numbering",
        paragraph_texts: list[str | object | None],
        index: int,
        is_flagged_as_lettered: bool,
    ) -> NumberedListPlacement | None:
        """The placement of a paragraph (None when it has no place in a list),
        the numbering being updated by what the paragraph is."""
        text = paragraph_texts[index]
        letter_number = self._letter_number(
            text, is_flagged_as_lettered, numbering.letters_seen
        )
        if numbering.open_lists and letter_number:
            numbering.letters_seen = letter_number
            return NumberedListPlacement(
                NumberedListRole.ITEM,
                self._indentation(numbering.open_lists, len(numbering.open_lists)),
                letter_number,
            )
        item_number = self._item_number(text)
        if item_number is not None:
            numbering.letters_seen = 0
            return self._place_item(numbering, text, item_number)
        if numbering.open_lists:
            return self._place_between_items(numbering, paragraph_texts, index)
        return None

    def _place_item(
        self,
        numbering: "NumberedListAnnotator._Numbering",
        text: str,
        item_number: int,
    ) -> NumberedListPlacement:
        """The placement of a numbered item: of the list it belongs to, or FAILED
        when it belongs to none (the lists then end)."""
        depth = self._depth_of_item(numbering.open_lists, item_number)
        if depth is None:
            self._logger.warning(
                f"Numbered item that belongs to no list, original number kept, note added: {text[:60]!r}"
            )
            numbering.open_lists = []
            return NumberedListPlacement(NumberedListRole.FAILED)
        if depth == len(numbering.open_lists):
            numbering.open_lists.append(item_number)
        else:
            del numbering.open_lists[depth + 1 :]
            numbering.open_lists[depth] = item_number
        return NumberedListPlacement(
            NumberedListRole.ITEM, self._indentation(numbering.open_lists, depth)
        )

    def _place_between_items(
        self,
        numbering: "NumberedListAnnotator._Numbering",
        paragraph_texts: list[str | object | None],
        index: int,
    ) -> NumberedListPlacement | None:
        """The placement of a paragraph that is no item and stands in the open
        lists: a continuation of the item above when the next item follows, none
        (and the lists end) otherwise."""
        following_depth = self._depth_of_following_item(
            paragraph_texts, index, numbering.open_lists
        )
        if following_depth is None:
            numbering.open_lists = []
            return None
        return NumberedListPlacement(
            NumberedListRole.CONTINUATION,
            self._indentation(numbering.open_lists, following_depth + 1)
            + self._letters_width(
                numbering.letters_seen, following_depth, numbering.open_lists
            ),
        )

    @staticmethod
    def _letters_width(
        letters_seen: int, following_depth: int, open_lists: list[int]
    ) -> int:
        """The width of the marker of the last lettered item, when the
        continuation belongs to it (the next item is of the innermost list)."""
        if letters_seen and following_depth == len(open_lists) - 1:
            return len(str(letters_seen)) + 2
        return 0

    def _letter_number(self, text: str, is_flagged: bool, letters_seen: int) -> int:
        """The number of a lettered item, 0 for a paragraph that is none: a
        flagged one that starts with the letter that follows the last one."""
        if not is_flagged or len(text) < 3 or text[1:3] != ". ":
            return 0
        position = ord(text[0]) - ord("a") + 1
        return position if position == letters_seen + 1 else 0

    @staticmethod
    def _depth_of_item(open_lists: list[int], item_number: int) -> int | None:
        """The depth (0 for the outermost list) of the list an item belongs to.

        None when the item belongs to no list. The depth is len(open_lists)
        for the first item of a nested list.
        """
        for depth in reversed(range(len(open_lists))):
            if item_number == open_lists[depth] + 1:
                return depth
        if item_number == 1:
            return len(open_lists)
        return None

    @staticmethod
    def _indentation(open_lists: list[int], depth: int) -> int:
        """The width of the markers ("12. ") of the lists enclosing a depth."""
        return sum(len(str(number)) + 2 for number in open_lists[:depth])

    def _item_number(self, text: str) -> int | None:
        match = self._ITEM_REGEX.match(text)
        return int(match.group(1)) if match else None

    def _depth_of_following_item(
        self,
        paragraph_texts: list[str | object | None],
        index: int,
        open_lists: list[int],
    ) -> int | None:
        """The depth of the list of the next item, when it is not too far.

        None when there is no next item, or when it belongs to no open list
        (e.g. it is the "1." of another list).
        """
        last_index = min(
            len(paragraph_texts), index + 1 + self.MAX_PARAGRAPHS_BETWEEN_ITEMS
        )
        for following_text in paragraph_texts[index + 1 : last_index]:
            if following_text is None:
                return None
            if following_text is self.TABLE_SIBLING:
                continue
            following_number = self._item_number(following_text)
            if following_number is not None:
                # Any item ends the search. A "1." is not taken for a nested
                # list here, since the text in between would then belong to
                # the list (e.g. two lists separated by prose).
                for depth in reversed(range(len(open_lists))):
                    if following_number == open_lists[depth] + 1:
                        return depth
                return None
        return None

    def heuristic_is_next_item(self, preceding_texts: list[str], text: str) -> bool:
        """Whether the text is the item following the last item preceding it.

        Heuristic, see the class documentation: the numbering is trusted.

        The last item among the preceding paragraphs is looked for no further
        than MAX_PARAGRAPHS_BETWEEN_ITEMS paragraphs away.
        """
        item_number = self._item_number(text)
        if item_number is None:
            return False
        for preceding_text in reversed(
            preceding_texts[-(self.MAX_PARAGRAPHS_BETWEEN_ITEMS + 1) :]
        ):
            preceding_number = self._item_number(preceding_text)
            if preceding_number is not None:
                return item_number == preceding_number + 1
        return False

    @classmethod
    def indentation_of_comment_before(
        cls, text: str, placement: NumberedListPlacement
    ) -> int:
        """The indentation of an html comment (e.g. a PageMarker) that stands on
        a line of its own before a paragraph, so that it does not break the
        list that the paragraph belongs to.

        A comment at the indentation of an item (e.g. none for an item of the
        outermost list) would end the list above it, and the item would start
        a new list. The comment thus belongs to the previous item, whose
        content starts after its number: the width of the marker "N. " of the
        previous item is added to the indentation.
        """
        if placement.role == NumberedListRole.ITEM and placement.letter_number:
            if placement.letter_number > 1:
                return placement.indentation + len(str(placement.letter_number - 1)) + 2
            return placement.indentation
        if placement.role == NumberedListRole.ITEM:
            item_number = cls._ITEM_REGEX.match(text)
            if item_number and int(item_number.group(1)) > 1:
                previous_number = int(item_number.group(1)) - 1
                return placement.indentation + len(str(previous_number)) + 2
        return placement.indentation

    @classmethod
    def indentation_inside(cls, text: str, placement: NumberedListPlacement) -> int:
        """The indentation of the lines that follow an html comment standing
        within the paragraph (e.g. a PageMarker on a line of its own): the
        content of an item starts after its number, a line at the column of the
        item would end the list.
        """
        if placement.role == NumberedListRole.ITEM and placement.letter_number:
            return placement.indentation + len(str(placement.letter_number)) + 2
        if placement.role == NumberedListRole.ITEM:
            item_number = cls._ITEM_REGEX.match(text)
            if item_number:
                return placement.indentation + len(item_number.group(1)) + 2
        return placement.indentation

    @classmethod
    def annotate_failure(cls, text: str) -> str:
        """Append the converter note to an item that fits in no list."""
        return text + cls.failure_suffix()

    @classmethod
    def failure_suffix(cls) -> str:
        """What annotate_failure appends to the text: the converter note, when
        the debug comments are on (see DebugComments)."""
        return f" {cls.FAILURE_NOTE}" if DebugComments.enabled() else ""
