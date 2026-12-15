"""Counts the unusual characters of a book, to decide its character rules.

An evaluation tool, outside the package (like geometry_candidate.py): it reads the
pdf and prints, as Markdown, the evidence that the doc-steward needs to decide
whether a book declares the rules that act on characters. It counts, it decides
nothing.

For each PDF it prints:
- the characters that are not ASCII, by kind, with their code point, their name,
  their count and the pages that hold them (0-based indexes): the letters that
  carry a diacritic (rule DiacriticsFoldToBaseLetters), the private use glyphs and
  the symbols that a font may use for a smiley (rule SmileyGlyphsFoldToAnEmoticon),
  the typographic quotes, dashes and ellipsis (folded to ASCII for every book, see
  TypographicQuotesAndDashesFoldToAscii of rules_implicit.md) and the others;
- the fragments of the visitor that hold a non-breaking space, and the words glued
  by it in the layout text (rule NonBreakingSpaceIsKept);
- the spaced ellipses ". . ." of the layout text (rule SpacedEllipsisIsAnEllipsis);
- the lines that end with a hyphen before a line that starts in lowercase (the
  words that the typesetter cut, a rule that a book may bring, see "Rules that a
  book brings" of rules_configurable.md);
- the lines that start with a bullet (a rule that a book may bring).

Usage: see README.md.
"""

import argparse
import collections
import logging
import re
import unicodedata

from pypdf import PdfReader


class CharacterCensus:
    # The pages that an entry lists
    MAXIMUM_LISTED_PAGES = 8
    # The examples that an entry lists
    MAXIMUM_EXAMPLES = 5
    # The characters kept on each side of an example
    CONTEXT_LENGTH = 25
    NON_BREAKING_SPACE = "\xa0"
    SPACED_ELLIPSIS = re.compile(r"\.(?: \.){2,}")
    HYPHEN_AT_LINE_END = re.compile(r"[A-Za-z]-$")
    LOWERCASE_START = re.compile(r"^\s*[a-z]")
    BULLET_AT_LINE_START = re.compile(r"^\s*[•◦▪‣·●○]\s")
    # What the folding to ASCII of the package already handles for every book
    TYPOGRAPHIC_CATEGORIES = frozenset({"Pi", "Pf", "Pd", "Po", "Zs", "Cf"})
    TYPOGRAPHIC_NAMES = ("QUOTATION MARK", "APOSTROPHE", "DASH", "ELLIPSIS", "SPACE")

    def __init__(self, label: str, path: str, every: int) -> None:
        self.label = label
        self.page_count = 0
        # code point -> pages, and code point -> examples (page, context)
        self.character_pages: dict[str, set[int]] = collections.defaultdict(set)
        self.character_counts: collections.Counter = collections.Counter()
        self.character_examples: dict[str, list[tuple[int, str]]] = (
            collections.defaultdict(list)
        )
        self.non_breaking_fragments: list[tuple[int, str]] = []
        self.spaced_ellipses: list[tuple[int, str]] = []
        self.hyphenated_line_ends: list[tuple[int, str]] = []
        self.bullet_lines: list[tuple[int, str]] = []
        reader = PdfReader(path)
        for page_number in range(0, len(reader.pages), every):
            page = reader.pages[page_number]
            try:
                layout_text = page.extract_text(extraction_mode="layout")
                self._read_fragments(page_number, page)
            except NotImplementedError:
                continue
            self.page_count += 1
            self._read_layout_text(page_number, layout_text)

    # ---- reading --------------------------------------------------------

    def _read_fragments(self, page_number: int, page) -> None:
        def collect(text, cm_matrix, tm_matrix, font_dict, font_size):
            if self.NON_BREAKING_SPACE in text:
                self.non_breaking_fragments.append((page_number, text))

        page.extract_text(visitor_text=collect)

    def _read_layout_text(self, page_number: int, layout_text: str) -> None:
        lines = layout_text.split("\n")
        for line_index, line in enumerate(lines):
            for position, character in enumerate(line):
                if ord(character) < 128:
                    continue
                self.character_counts[character] += 1
                self.character_pages[character].add(page_number)
                examples = self.character_examples[character]
                if len(examples) < self.MAXIMUM_EXAMPLES:
                    context = line[
                        max(0, position - self.CONTEXT_LENGTH) : position
                        + self.CONTEXT_LENGTH
                    ]
                    examples.append((page_number, " ".join(context.split())))
            for match in self.SPACED_ELLIPSIS.finditer(line):
                self.spaced_ellipses.append((page_number, " ".join(line.split())))
            if self.BULLET_AT_LINE_START.match(line):
                self.bullet_lines.append((page_number, " ".join(line.split())))
            next_lines = [
                following for following in lines[line_index + 1 :] if following.strip()
            ]
            if (
                self.HYPHEN_AT_LINE_END.search(line.rstrip())
                and next_lines
                and self.LOWERCASE_START.match(next_lines[0])
            ):
                self.hyphenated_line_ends.append(
                    (page_number, " ".join(line.split())[-2 * self.CONTEXT_LENGTH :])
                )

    # ---- classifying ----------------------------------------------------

    @classmethod
    def kind_of(cls, character: str) -> str:
        name = unicodedata.name(character, "UNNAMED")
        category = unicodedata.category(character)
        if category == "Co":
            return "private use glyph"
        if unicodedata.category(character).startswith("L") and any(
            unicodedata.category(part) == "Mn"
            for part in unicodedata.normalize("NFD", character)
        ):
            return "letter with a diacritic"
        if category in cls.TYPOGRAPHIC_CATEGORIES or any(
            word in name for word in cls.TYPOGRAPHIC_NAMES
        ):
            return "typographic (folded to ASCII for every book)"
        if "FACE" in name or category == "So":
            return "symbol (a smiley, an arrow...)"
        return "other"

    # ---- report ---------------------------------------------------------

    def _pages_text(self, pages) -> str:
        shown = sorted(set(pages))[: self.MAXIMUM_LISTED_PAGES]
        more = len(set(pages)) - len(shown)
        return ", ".join(str(page) for page in shown) + (
            f" (and {more} more)" if more > 0 else ""
        )

    def _examples_text(self, entries: list[tuple[int, str]]) -> list[str]:
        return [
            f"  - page {page_number}: {text!r}"
            for page_number, text in entries[: self.MAXIMUM_EXAMPLES]
        ]

    def report(self) -> str:
        lines = [f"## {self.label.replace('_', ' ')}", ""]
        lines.append(f"{self.page_count} pages read. Page numbers are 0-based indexes.")
        lines += ["", "### Characters that are not ASCII", ""]
        by_kind: dict[str, list[str]] = collections.defaultdict(list)
        for character in self.character_counts:
            by_kind[self.kind_of(character)].append(character)
        if not by_kind:
            lines.append("None.")
        for kind, characters in sorted(by_kind.items()):
            lines += [f"**{kind}**", ""]
            for character in sorted(characters):
                lines.append(
                    f"- U+{ord(character):04X} {unicodedata.name(character, 'UNNAMED')} "
                    f"({character!r}): {self.character_counts[character]} times, pages "
                    f"{self._pages_text(self.character_pages[character])}"
                )
                lines += self._examples_text(self.character_examples[character][:2])
            lines.append("")
        lines += ["### Non-breaking spaces (NonBreakingSpaceIsKept)", ""]
        lines.append(
            f"{len(self.non_breaking_fragments)} fragments of the visitor hold one, "
            f"pages {self._pages_text(page for page, _ in self.non_breaking_fragments) or 'none'}."
        )
        lines += self._examples_text(self.non_breaking_fragments)
        lines += ["", "### Spaced ellipses (SpacedEllipsisIsAnEllipsis)", ""]
        lines.append(
            f"{len(self.spaced_ellipses)} lines hold one, pages "
            f"{self._pages_text(page for page, _ in self.spaced_ellipses) or 'none'}."
        )
        lines += self._examples_text(self.spaced_ellipses)
        lines += ["", "### Lines cut with a hyphen (a rule that a book may bring)", ""]
        lines.append(
            f"{len(self.hyphenated_line_ends)} lines end with a hyphen before a line "
            f"that starts in lowercase, pages "
            f"{self._pages_text(page for page, _ in self.hyphenated_line_ends) or 'none'}."
        )
        lines += self._examples_text(self.hyphenated_line_ends)
        lines += [
            "",
            "### Lines that start with a bullet (a rule that a book may bring)",
            "",
        ]
        lines.append(
            f"{len(self.bullet_lines)} lines, pages "
            f"{self._pages_text(page for page, _ in self.bullet_lines) or 'none'}."
        )
        lines += self._examples_text(self.bullet_lines)
        return "\n".join(lines) + "\n"


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("books", nargs="+", metavar="LABEL=PDF_PATH")
    parser.add_argument(
        "--every",
        type=int,
        default=1,
        help="read one page out of this many (default: all of them)",
    )
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)
    arguments = parse_arguments()
    print("# Character census\n")
    for book in arguments.books:
        label, path = book.split("=", 1)
        print(CharacterCensus(label, path, arguments.every).report())


if __name__ == "__main__":
    main()
