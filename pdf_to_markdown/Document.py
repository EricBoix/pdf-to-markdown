from mdutils.mdutils import MdUtils

from .DebugComments import DebugComments
from .MarkdownWriter import MarkdownWriter
from .Model import (
    ChapterLeaf,
    DocumentHierarchicalLevel,
    DocumentHierarchicalRoot,
    PublicationInfo,
    TopLevelChapter,
)


class Document(
    DocumentHierarchicalRoot, DocumentHierarchicalLevel[TopLevelChapter, ChapterLeaf]
):
    """A document whose chapters are TopLevelChapters, whatever the depth of the
    hierarchy of the book (see StructuralInfoBase.level_names)."""

    DOCUMENT_LEVEL_NAME = "Document"

    def __init__(
        self, title: str, publication_info: "PublicationInfo | None" = None
    ) -> None:
        DocumentHierarchicalRoot.__init__(self, title, publication_info)
        DocumentHierarchicalLevel.__init__(self, self.DOCUMENT_LEVEL_NAME)

    add_chapter = DocumentHierarchicalLevel.add_sublevel
    get_chapters = DocumentHierarchicalLevel.get_sublevels
    get_chapters_with_page_breaks = (
        DocumentHierarchicalLevel.get_sublevels_with_page_breaks
    )

    def to_markdown(
        self,
        filepath: str,
        page_markers: bool | None = None,
    ) -> None:
        """
        Generate a markdown file representing the document.

        :param page_markers: write the page markers (see PageMarker) of the page
            breaks of the document (see PageBreak), where the page changes. None
            leaves the choice to the debug comments (see DebugComments), and to
            whether the document knows its pages. Meant for the documents
            extracted from a pdf: the pages of the other ones are not known (and
            have no page break).
        """
        md_file = MdUtils(
            file_name=filepath, title=self.title, title_header_style="atx"
        )
        if page_markers is None:
            page_markers = DebugComments.enabled() and self.knows_pages
        MarkdownWriter(
            md_file, page_markers, self.settings.maximum_line_length
        ).write_sublevels(self.get_chapters_with_page_breaks() or [], 2)
        # Appending a "table a content" makes the Markdown to Pdf conversion
        # fail. This is because (well inquire on that) converting the table of
        # contents requires converting markdown links (things of the form
        # "[some name](#some-name-tag)") and resolving them, when they
        # do not exist in the text:
        #    md_file.new_table_of_contents(table_title="Contents", depth=2)
        md_file.create_md_file()
