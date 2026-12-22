from dataclasses import dataclass


@dataclass
class WritingSettings:
    """What the writing of the markdown of a document needs to know (see
    DocumentHierarchicalRoot.settings, set by ConverterBase). Unlike the
    ConversionSettings, which the construction of a document is given, these
    are options of the writer: a document read from a markdown is written with
    them too."""

    # See LineWrapper (None: the lines of the paragraphs are never broken)
    maximum_line_length: int | None = None
