from enum import Enum

from .CommentStripper import CommentStripper
from .DebugComments import DebugComments


class OutputProfile(Enum):
    """Which html comments the markdown of a document carries (see
    docs/design_output_profiles.md). The text and the structure are the same in
    every profile; the profiles differ by comments only.

    - clean: no comment. For reading and display.
    - markers: the page markers (see PageMarker), where each page of the original
      document starts. For tools that tell the page of a passage.
    - annotated: every comment that the converter can write: the page markers, the
      notes that tell what the converter did (a page left out, what was dropped, a
      footnote mark, a list that failed) and the markdownlint guards. The golden
      standard, for validating a converter.
    """

    CLEAN = "clean"
    MARKERS = "markers"
    ANNOTATED = "annotated"

    @property
    def writes_page_markers(self) -> bool:
        return self is not OutputProfile.CLEAN

    @property
    def writes_notes(self) -> bool:
        """Whether the converter notes (and the markdownlint guards) are written."""
        return self is OutputProfile.ANNOTATED

    @classmethod
    def default(cls) -> "OutputProfile":
        """The profile of a document written without being told one: annotated when
        the environment asks for the debug comments (see DebugComments), clean
        otherwise. The one place that reads that environment variable."""
        return cls.ANNOTATED if DebugComments.enabled() else cls.CLEAN

    def strip(self, markdown: str) -> str:
        """The markdown that this profile writes, made from the one of a richer
        profile (the annotated one): see CommentStripper."""
        return CommentStripper(self).strip(markdown)
