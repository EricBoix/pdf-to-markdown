"""The book that a metrology tool measures, as the converter of that book sees it.

A book repository (see jejune_catalog) holds its converter in `Convert/`, whose
`StructuralInfo.py` declares the rules and the geometry of the book, and its pdf
in `original_data/`. The tools that measure what the converter does with a book
(and not only the pdf) read both through this class.

Trap: the converter of the book is imported, with the modules it imports: a
dependency of the book that this environment lacks (`roman` for Collecting Gold
Dust and Mastering the Core Teachings of the Buddha) makes the import fail, see
README.md. One book per process: the module is named StructuralInfo in every
book. A book without Convert/StructuralInfo.py (Rob Burbea) cannot be read.
"""

import importlib
import os
import sys

from pypdf import PdfReader

from pdf_source import PdfSource
from pdf_to_markdown import PageGeometryRegistry, TextExtractor


class BookUnderMeasure:
    def __init__(self, source: PdfSource) -> None:
        # The source comes from PdfSource.of_repository
        self.name = source.name
        self.pdf_path = source.pdf_path
        convert_directory = os.path.join(source.book_directory, "Convert")
        sys.path.insert(0, convert_directory)
        # The converter of a book reads its files relative to its own folder
        os.chdir(convert_directory)
        self.structural_info = importlib.import_module(
            "StructuralInfo"
        ).StructuralInfo()

    def extract(self) -> PageGeometryRegistry:
        """Runs the extraction stage of the converter on the pdf, and returns the
        geometry of every page that it aligned."""
        registry = PageGeometryRegistry()
        TextExtractor(
            PdfReader(self.pdf_path),
            self.structural_info,
            page_geometries=registry,
        ).extract_all()
        return registry
