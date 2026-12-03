import re

from .TypoRule import TypoRule


class KeyPointIsAPullQuote(TypoRule):
    """A "key point" box, set apart on a page (a title, then a few lines), is
    written in the layout of a pull quote.

    Otherwise its title would be taken for a chapter name (all capitals) and each
    of its lines for a paragraph. The title becomes the first line of the pull
    quote (a title wrapped on a second line being glued back together), emphasized,
    which also keeps it from being taken for a chapter name by the chapter
    splitter. The lines of the body keep one line each.

    Declaration: the rule in `valid_rules`, and two regular expressions in the
    structural information of the book, for the layout text of a page (see
    StructuralInfoBase.key_point_pattern and key_point_title_pattern). The first
    describes the whole box and has three groups: the title (its first line), the
    second line of the title if any, and the lines of the body. The second
    describes the title line alone: it lets the trap tell a box that was not
    recognized.
    Action site: DocumentBreaker.break_document_into_chapters, right before the
    sanitizing of the book.
    Trap: a title line that no box includes is reported with its page: the box
    was not recognized and its text stays as the page printed it.
    """

    def rewrite(self, page_text: str, key_point_pattern: str) -> str:
        """The text of the page with its key point boxes written as pull quotes."""

        def to_pull_quote(match: re.Match) -> str:
            title = match.group(1).strip()
            if match.group(2):
                separator = "" if title.endswith("-") else " "
                title += separator + match.group(2).strip()
            # Emphasized, which also keeps it from being taken for a chapter
            # name (all capitals) by the chapter splitter.
            title = "**" + title + "**"
            body_lines = [line.strip() for line in match.group(3).splitlines()]
            return "\n".join("    " + line for line in [title] + body_lines) + "\n"

        return re.sub(key_point_pattern, to_pull_quote, page_text, flags=re.MULTILINE)

    def titles_without_a_box(
        self, page_text: str, key_point_pattern: str, key_point_title_pattern: str
    ) -> list[str]:
        """The title lines of the page that no box includes (the trap)."""
        titles = [
            match.group(0).strip()
            for match in re.finditer(
                key_point_title_pattern, page_text, flags=re.MULTILINE
            )
        ]
        titles_in_a_box = [
            match.group(1).strip()
            for match in re.finditer(key_point_pattern, page_text, flags=re.MULTILINE)
        ]
        return [title for title in titles if title not in titles_in_a_box]
