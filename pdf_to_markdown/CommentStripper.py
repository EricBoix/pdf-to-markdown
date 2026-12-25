import re

from .PageMarker import PageMarker


class CommentStripper:
    """Takes the comments of the converter away from a markdown, as a profile that
    writes fewer of them would not have written them (see OutputProfile).

    It is the one rule that removes a comment, and the converter owns it: the
    markdown of a profile is the annotated one without those comments (the
    position table that the docs server derives relies on it), and the tests check
    it on what the writer writes.
    """

    # A comment of the converter: on one line, as every one that it writes
    _COMMENT = re.compile(r"(?P<lead> )?(?P<comment><!--.*?-->)(?P<trail> )?")
    # What a line of a paragraph starts with: its indentation (a list item) and
    # the marks of a blockquote
    _PREFIX = re.compile(r"^[ \t>]*")
    # What starts a block of its own: an item of a list (a marker, or a number
    # that ends with a dot or a parenthesis), a header, a row of a table
    _BLOCK_START = re.compile(r"[-*+] |\d+[.)] |#{1,6} |\|")

    def __init__(self, profile) -> None:
        """:param profile: the OutputProfile whose markdown is wanted."""
        self._profile = profile

    def strip(self, markdown: str) -> str:
        """The markdown that the profile writes, made from the one of a richer
        profile (the annotated one): the comments that the profile does not
        write are taken away, with the space or the line that held them.

        It is the one rule that removes a comment, and the converter owns it: the
        markdown of a profile is the annotated one without those comments (the
        position table that the docs server derives relies on it), and a test
        checks it on what the writer writes.

        - a comment inside a line goes with the space that precedes it (or, at the
          start of a line, the one that follows it);
        - a line that held comments and nothing else goes, and so does one of the
          blank lines around it when it stood between two of them (a comment that
          is a paragraph of its own).
        """
        lines = markdown.split("\n")
        result: list[str] = []
        previous_was_blank = False
        index = 0
        while index < len(lines):
            line = lines[index]
            stripped = self._COMMENT.sub(self._kept, line)
            if not self._held_comments_only(line, stripped):
                result.append(stripped)
                previous_was_blank = not line.strip()
                index += 1
                continue
            # A run of lines that held comments and nothing else
            while index < len(lines) and self._held_comments_only(
                lines[index], self._COMMENT.sub(self._kept, lines[index])
            ):
                index += 1
            next_is_blank = index >= len(lines) or not lines[index].strip()
            next_is_a_kept_comment = index < len(lines) and bool(
                self._COMMENT.fullmatch(
                    self._COMMENT.sub(self._kept, lines[index]).strip()
                )
            )
            if previous_was_blank and result and not next_is_a_kept_comment:
                # The comments were a paragraph of their own: one of the two blank
                # lines around them goes with them (when none follows them, the
                # blank line stood there for them: it was the one that parted a
                # list from its next item)
                result.pop()
            elif (
                not previous_was_blank
                and not next_is_blank
                and not next_is_a_kept_comment
                and result
                and not self._is_a_comment_line(result[-1])
                and not self._starts_a_block(lines[index])
            ):
                # The comments stood between two lines of a paragraph, which the
                # profile that has none writes as one: the two lines are joined
                continuation = self._COMMENT.sub(self._kept, lines[index])
                result[-1] = (
                    result[-1].rstrip()
                    + " "
                    + self._PREFIX.sub("", continuation, count=1)
                )
                index += 1
            previous_was_blank = False
        return "\n".join(result)

    def _starts_a_block(self, line: str) -> bool:
        """Whether a line starts something of its own (an item of a list, a header,
        a row of a table), not the continuation of the line above it: the comments
        between the two lines stood between two things, not within a paragraph."""
        return bool(self._BLOCK_START.match(self._PREFIX.sub("", line, count=1)))

    def _is_a_comment_line(self, line: str) -> bool:
        """Whether a line is made of a comment (that the profile keeps) only."""
        return bool(
            self._COMMENT.fullmatch(self._PREFIX.sub("", line, count=1).strip())
        )

    def _held_comments_only(self, line: str, stripped: str) -> bool:
        """Whether a line held comments and nothing else: nothing is left of it but
        the indentation and the quote marks that a paragraph line starts with."""
        return (
            bool(line.strip()) and not self._PREFIX.sub("", stripped, count=1).strip()
        )

    def _kept(self, match: re.Match) -> str:
        """What stands in place of a comment in a line: the comment (with its
        spaces) when this profile writes it, else only the space that is left
        between its two sides."""
        comment = match.group("comment")
        if self._profile.writes_page_markers and PageMarker.PATTERN.fullmatch(comment):
            return match.group(0)
        if self._profile.writes_notes:
            return match.group(0)
        # A comment that stands between two words leaves one space; one that
        # starts or ends a line, or is glued to a word, leaves none
        lead, trail = match.group("lead"), match.group("trail")
        return " " if lead and trail else ""
