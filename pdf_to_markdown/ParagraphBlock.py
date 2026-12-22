from dataclasses import dataclass
from enum import Enum

from .FlowSentence import FlowSentence
from .PageLayout import PageLayout


class ParagraphKind(Enum):
    """What a paragraph block is, as the model tells it by the class of its
    paragraph."""

    PARAGRAPH = "paragraph"
    BLOCKQUOTE = "blockquote"
    BOX = "box"
    CAPTION = "caption"


@dataclass(frozen=True)
class ParagraphBlock:
    """A paragraph of the flow (see Flow): its sentences, the page it starts on
    and what the splitting of the page told of it. The text of the paragraph is
    that of its sentences (see Paragraph.get_markdown_text)."""

    id: int
    kind: ParagraphKind
    sentences: tuple[FlowSentence, ...]
    page_layout: PageLayout | None
    # The depth of the level that holds the paragraph: 0 for the document
    depth: int
    # Whether the original document sets the paragraph as one printed line (see
    # Paragraph.is_one_printed_line)
    is_one_printed_line: bool = False

    @property
    def markdown_text(self) -> str:
        """The text of the paragraph, as written in markdown (no list role): see
        Paragraph.get_markdown_text, and BlockQuoteParagraph for the marker of a
        blockquote."""
        text = " ".join(sentence.text for sentence in self.sentences)
        return "> " + text if self.kind is ParagraphKind.BLOCKQUOTE else text
