import re

from ..Errors import ConverterError
from .TypoRule import TypoRule


class IlluminatedLettering(TypoRule):
    """A page that opens a chapter with an illumination (a decorated first letter,
    set larger than the text and spreading over two lines, also called a drop
    capital) confuses the extraction of the text: the letter of the illumination
    ends up away from the first word of the paragraph. The rule puts it back,
    before the first word of the paragraph.

    Illuminations are rare: the rule is opt-in, page by page. A page that opens
    with an illumination is declared so, in the declaration of the page
    (StructuralInfoBase.pages_info), by the key "illumination" set to True. The
    page is not necessarily one of those that open a chapter of the top level of
    the document: it is the page where the illumination is.

    There are two ways to find the letter, the declaration of the page telling
    which one holds:
    - the delimiter: the key "illumination_delimiter" of the page is the letter
      of the illumination followed by the text that stands after it in the
      extracted text (e.g. "Wwords" for a chapter that starts with "W" then
      "words"). A delimiter is refused without the key "illumination".
    - the pattern (no delimiter): the text of the page is a title, then blank
      lines, then the text of the paragraph, whose first line misses its first
      letter (it starts with a lowercase letter) while the letter is the first
      character of the second line:
                  1.   INTRODUCTION



             f you have not yet read the Foreword and Warning, please do so
          I often been called a "spiritual path", [...]
      A letter that is a word on its own ("I") is followed by a space that is
      dropped with it.

    Action site: DocumentBreaker._treat_page_text, for each page that declares an
    illumination, right before the sanitizing of the book.
    Trap: a page that declares an illumination where nothing is found to repair
    stops the conversion, naming the page: a delimiter that is not found in the
    text of the page, or found more than once; a text that has no title and
    blank lines, or whose first line does not start with a lowercase letter.
    """

    # The title of a chapter followed by the first two lines of its text.
    OPENING_PATTERN = re.compile(
        r"\A(?P<title>[^\n]+)\n{3,}(?P<first_line>[^\n]*)\n(?P<second_line>[^\n]*)\n"
    )

    def repair(
        self,
        page_text: str,
        delimiter: str | None,
        separator_regex: str | None,
        page_number: int,
    ) -> str:
        """The text of the page that opens with an illumination, with the letter
        put back.

        :param delimiter: the illumination_delimiter of the page, None for the
            pattern
        :param separator_regex: the regular expression that separates the first
            lines of a chapter (ChapterSplitter.separator_regex), None for a page
            that does not open a chapter of the top level of the document (the
            hand made spacing of its first lines is then left as it is)
        """
        if delimiter is None:
            return self._repair_by_pattern(page_text, page_number)
        return self._repair_by_delimiter(
            page_text, delimiter, separator_regex, page_number
        )

    def _repair_by_pattern(self, page_text: str, page_number: int) -> str:
        opening = self.OPENING_PATTERN.match(page_text)
        if opening is None:
            raise ConverterError(
                f"IlluminatedLettering: the text of the page {page_number + 1} "
                f"(index {page_number}) is not a title followed by blank lines "
                f"and two lines of text, it starts with {page_text[:100]!r}."
            )
        first_line = opening.group("first_line")
        second_line = opening.group("second_line")
        if not first_line.strip() or not second_line:
            raise ConverterError(
                f"IlluminatedLettering: the first two lines of the text of the "
                f"page {page_number + 1} (index {page_number}) are not both "
                f"filled: {first_line!r} and {second_line!r}."
            )
        if not first_line.lstrip()[0].islower():
            raise ConverterError(
                f"IlluminatedLettering: the first line of the text of the page "
                f"{page_number + 1} (index {page_number}) does not miss its "
                f"first letter (it does not start with a lowercase letter): "
                f"{first_line!r}."
            )
        indentation = first_line[: len(first_line) - len(first_line.lstrip())]
        repaired_first_line = indentation + second_line[0] + first_line.lstrip()
        repaired_second_line = second_line[1:].lstrip(" ")
        return (
            page_text[: opening.start("first_line")]
            + repaired_first_line
            + "\n"
            + repaired_second_line
            + page_text[opening.end("second_line") :]
        )

    def _repair_by_delimiter(
        self,
        page_text: str,
        delimiter: str,
        separator_regex: str | None,
        page_number: int,
    ) -> str:
        # The illumination character that got embedded in the text happens to
        # to always be preceded by a return character. Looking for the delimiter
        # prefixed with a return character will make the result a little more
        # secure (yet not foolproof):
        delimiter_with_return = "[\n]" + delimiter
        match = re.search(delimiter_with_return, page_text)
        if not match:
            raise ConverterError(
                f"IlluminatedLettering: the delimiter {delimiter!r} of the "
                f"illumination is not found in the text of the page "
                f"{page_number + 1} (index {page_number}), which starts with "
                f"{page_text[:100]!r}."
            )
        if len(re.findall(delimiter_with_return, page_text)) > 1:
            raise ConverterError(
                f"IlluminatedLettering: the delimiter {delimiter!r} of the "
                f"illumination is found more than once in the text of the page "
                f"{page_number + 1} (index {page_number})."
            )

        # We shall only "fix" on the illumination concerned part of the text,
        # that is the text appearing before the delimiter. We thus split the
        # text in two parts:
        # - illumination_part: the part of the text that is prior to the
        #   delimiter and on which we shall proceed with modifications
        # - end_of_text: the remaining of the text that shall remain unchanged.
        illumination_part = page_text[: match.end()]
        end_of_text = page_text[match.end() :]

        # The first thing to do is to remove the illumination character from
        # the text. We use this opportunity to replace the return character,
        # that prefixed the delimiter, with a whitespace:
        corrected_snippet = delimiter[1:]
        illumination_part = re.sub(
            delimiter_with_return, " " + corrected_snippet, illumination_part
        )
        # The second thing to do is to reinsert the illumination character
        # within the text. It belongs right before the first word of the
        # paragraph, that is the first indented line. Note that this is not
        # always the very beginning of the text: some chapters have a title
        # line (e.g. "CAUSE AND EFFECT CHAIN") standing prior to the paragraph.
        paragraph_start = re.search(r"^ +(?=\S)", illumination_part, re.MULTILINE)
        if paragraph_start:
            # The hand made indentation is dropped (it would be overwritten
            # by the illumination drawing of the leading character)
            title_part = illumination_part[: paragraph_start.start()]
            paragraph_part = illumination_part[paragraph_start.end() :]
        else:
            title_part = ""
            paragraph_part = illumination_part
        # Eventually remove the occurrence (or the couple occurrences) of
        # returns + whitespaces that were added to reserve some space for the
        # illuminations on the second or third line of the text. Only the
        # paragraph is concerned (the title, if any, must keep its own line).
        # The following does work but goes too far...
        paragraph_part = re.sub("(\n( *))", " ", paragraph_part)
        # When the illumination character is a word on its own (e.g. "A
        # remember") it must be separated from the first word of the paragraph
        illumination_character = delimiter[0]
        if corrected_snippet[:1].isspace():
            illumination_character += " "
        illumination_part = title_part + illumination_character + paragraph_part
        # The third fix consists in removing the hand made spacing of the
        # beginning of the text (that would be overwritten by the illumination
        # drawing of the leading character):
        if separator_regex is not None:
            illumination_part = re.sub(
                separator_regex + "( *)",
                "",
                illumination_part,
            )

        # Eventually update the text of the page
        return illumination_part + end_of_text
