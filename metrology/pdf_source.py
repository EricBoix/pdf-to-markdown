"""The pdf that a metrology tool measures, as the command line names it.

Every tool takes the same positional arguments, one or several, each of them
either:
- the path of a pdf file, as it is (`../jejune_doc_X/original_data/book.pdf`);
- the path of a clone of a book repository (`../jejune_doc_X`), whose
  `manifest.yaml` holds the entry `pdf_file`, the path of the pdf relative to
  the repository.

The name that titles the report is the name of the repository, or the name of
the pdf file without its extension.

The manifest is not parsed as yaml (the package does not depend on a yaml
reader): the entry is a line of its own at the start of a line.
"""

import argparse
import os
import re


class PdfSource:
    MANIFEST_NAME = "manifest.yaml"
    PDF_FILE_ENTRY = re.compile(r"^pdf_file:[ \t]*(?P<value>.*?)[ \t]*$", re.MULTILINE)
    # What may follow the value of an entry on its line
    TRAILING_COMMENT = re.compile(r"[ \t]+#.*$")

    def __init__(
        self, name: str, pdf_path: str, book_directory: str | None = None
    ) -> None:
        self.name = name
        self.pdf_path = pdf_path
        # None when the pdf was named directly
        self.book_directory = book_directory

    @classmethod
    def of(cls, argument: str) -> "PdfSource":
        """The source named by an argument of the command line: a pdf file or
        the clone of a book repository."""
        if os.path.isdir(argument):
            return cls.of_repository(argument)
        if os.path.isfile(argument):
            return cls(os.path.splitext(os.path.basename(argument))[0], argument)
        raise argparse.ArgumentTypeError(
            f"{argument!r} is neither a pdf file nor the clone of a book repository"
        )

    @classmethod
    def of_repository(cls, argument: str) -> "PdfSource":
        """The source named by the clone of a book repository, for the tools
        that read the converter of the book and not the pdf only."""
        if not os.path.isdir(argument):
            raise argparse.ArgumentTypeError(
                f"{argument!r} is not the clone of a book repository"
            )
        book_directory = os.path.abspath(argument)
        manifest_path = os.path.join(book_directory, cls.MANIFEST_NAME)
        if not os.path.isfile(manifest_path):
            raise argparse.ArgumentTypeError(
                f"{argument!r} holds no {cls.MANIFEST_NAME}"
            )
        with open(manifest_path, encoding="utf-8") as manifest_file:
            entry = cls.PDF_FILE_ENTRY.search(manifest_file.read())
        value = (
            cls.TRAILING_COMMENT.sub("", entry.group("value")).strip("\"'")
            if entry
            else ""
        )
        if not value:
            raise argparse.ArgumentTypeError(
                f"{manifest_path} has no entry pdf_file (a book whose original "
                f"form is not a pdf has none)"
            )
        return cls(
            os.path.basename(book_directory),
            os.path.join(book_directory, value),
            book_directory,
        )

    @staticmethod
    def add_arguments(parser: argparse.ArgumentParser) -> None:
        """The positional argument that every tool takes."""
        parser.add_argument(
            "sources",
            nargs="+",
            type=PdfSource.of,
            metavar="PDF_FILE_OR_BOOK_REPOSITORY",
            help="a pdf file, or the clone of a book repository (the pdf is "
            "then the pdf_file of its manifest.yaml)",
        )
