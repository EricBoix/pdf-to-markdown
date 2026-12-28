"""The flow of blocks that the tests of the merges of ParagraphMerger give to it,
and the document that they read it back as."""

from pdf_to_markdown import Document, TreeBuilder

from .flow_reader import FlowReader


def a_document_of(*chapters):
    document = Document("Test")
    for chapter in chapters:
        document.add_chapter(chapter)
    return document


def merged(merger, merge_name, *chapters):
    """The document of the chapters, once the merger (the method named) has
    merged what a page break cut, as built again from the flow. The chapters
    given are no longer the levels of the document: read it."""
    document = a_document_of(*chapters)
    TreeBuilder.fill(
        document, getattr(merger, merge_name)(FlowReader.read(document)).flow
    )
    return document
