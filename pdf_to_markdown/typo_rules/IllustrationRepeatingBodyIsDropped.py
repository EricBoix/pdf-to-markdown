import re

from .TypoRule import TypoRule


class IllustrationRepeatingBodyIsDropped(TypoRule):
    """A page whose whole text repeats the text of other pages is an illustration
    decorated with a quote of the body: it is dropped, without loss of content.

    The text of a page is taken for a repetition when every stretch of it (the
    letters and digits only: a hyphen, a line break or a space do not count) is
    found in the pages that do not repeat anything themselves. An illustration
    whose text is its own (a caption, a list) is kept, and so is a page that only
    partly repeats the body.

    A book declares the rule when its illustrations are decorated with quotes of
    its body. It need not flag the pages: the pages it flags with `drop_page`
    (covers, tables of contents, blank pages...) are dropped without any test.

    Action site: TextExtractor.extract_all, which asks the rule once the text of
    every page is extracted and has the structural information drop the pages
    found (StructuralInfoBase.drop_page_repeating_the_body).
    Each page dropped leaves a converter note in the markdown, where the page was
    (see PageBreak and PageBreakInserter), in place of a page marker.
    Trap: a page whose text is half repeated or more, but not all, is kept and
    reported with its page, and so is a page that only repeats other pages that
    are dropped themselves.
    """

    # What the converter notes in the markdown where a page was dropped (when the
    # debug comments are on, see PageBreak)
    NOTE = "redundant illustration removed"

    # A text shorter than that (a page number, a title) is no quote: whatever
    # its length, it would be found in a body of a thousand pages.
    MINIMUM_LETTERS = 30
    # The text is checked by stretches of that many letters, taken at that step
    STRETCH_LETTERS = 30
    STRETCH_STEP = 15
    # The part of the stretches found from which a partial repetition is reported
    PARTIAL_REPETITION_RATIO = 0.5

    _NOT_A_LETTER = re.compile(r"[^a-z0-9]")

    @classmethod
    def letters_of(cls, page_text: str) -> str:
        return cls._NOT_A_LETTER.sub("", page_text.lower())

    @classmethod
    def _stretches(cls, letters: str) -> list[str]:
        stretches = [
            letters[start : start + cls.STRETCH_LETTERS]
            for start in range(0, len(letters) - cls.STRETCH_LETTERS, cls.STRETCH_STEP)
        ]
        stretches.append(letters[-cls.STRETCH_LETTERS :])
        return stretches

    @classmethod
    def _share_found_elsewhere(cls, letters: str, everything: str) -> float:
        """The share (0 to 1) of the stretches of a page that the pages joined in
        everything hold besides the page itself (which everything includes)."""
        stretches = cls._stretches(letters)
        return sum(
            1
            for stretch in stretches
            if everything.count(stretch) > letters.count(stretch)
        ) / len(stretches)

    @classmethod
    def _share_found_in(cls, letters: str, body: str) -> float:
        """The share (0 to 1) of the stretches of a page that the body holds (the
        body does not include the page)."""
        stretches = cls._stretches(letters)
        return sum(1 for stretch in stretches if stretch in body) / len(stretches)

    def pages_repeating_the_body(
        self, page_texts: dict[int, str]
    ) -> tuple[list[int], dict[int, float]]:
        """The pages whose whole text repeats the text of other pages, and the
        share found, for each page that repeats half of the others or more
        without being dropped (the material of the trap)."""
        letters_by_page = {
            page_number: self.letters_of(page_text)
            for page_number, page_text in page_texts.items()
        }
        long_enough = {
            page_number: letters
            for page_number, letters in letters_by_page.items()
            if len(letters) >= self.MINIMUM_LETTERS
        }
        # The candidates are first looked for among all the other pages, then
        # confirmed against the pages that are no candidates: two pages that
        # repeat each other, and nothing else, are both kept.
        everything = "|".join(letters_by_page.values())
        shares = {
            page_number: self._share_found_elsewhere(letters, everything)
            for page_number, letters in long_enough.items()
        }
        candidates = [
            page_number for page_number, share in shares.items() if share == 1
        ]
        body = "|".join(
            letters
            for page_number, letters in letters_by_page.items()
            if page_number not in candidates
        )
        dropped = [
            page_number
            for page_number in candidates
            if self._share_found_in(letters_by_page[page_number], body) == 1
        ]
        kept_repetitions = {
            page_number: share
            for page_number, share in shares.items()
            if page_number not in dropped and share >= self.PARTIAL_REPETITION_RATIO
        }
        return dropped, kept_repetitions
