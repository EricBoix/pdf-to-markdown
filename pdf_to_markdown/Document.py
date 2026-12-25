from mdutils.mdutils import MdUtils

from .OutputProfile import OutputProfile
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

    def to_markdown(
        self,
        filepath: str,
        profile: OutputProfile | None = None,
    ) -> None:
        """
        Generate a markdown file representing the document.

        :param profile: which comments the markdown carries (see OutputProfile).
            None leaves the choice to the environment (see OutputProfile.default).
            The markdown is written with every comment, then made the one of the
            profile (see OutputProfile.strip). A document read from a markdown has
            no page plan: it has no page marker to write, whatever the profile.
        """
        md_file = MdUtils(
            file_name=filepath, title=self.title, title_header_style="atx"
        )
        MarkdownWriter(
            md_file,
            self.settings.maximum_line_length,
            self.page_plan,
        ).write_sublevels(self.get_chapters() or [], 2, self)
        md_file.file_data_text = (profile or OutputProfile.default()).strip(
            md_file.file_data_text
        )
        # Appending a "table a content" makes the Markdown to Pdf conversion
        # fail. This is because (well inquire on that) converting the table of
        # contents requires converting markdown links (things of the form
        # "[some name](#some-name-tag)") and resolving them, when they
        # do not exist in the text:
        #    md_file.new_table_of_contents(table_title="Contents", depth=2)
        md_file.create_md_file()
