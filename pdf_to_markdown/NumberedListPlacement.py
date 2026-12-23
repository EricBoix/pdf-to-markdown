from dataclasses import dataclass
from enum import Enum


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
