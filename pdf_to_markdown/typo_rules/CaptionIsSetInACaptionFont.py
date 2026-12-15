from ..CaptionPlaceholder import CaptionPlaceholder
from .TypoRule import TypoRule


class CaptionIsSetInACaptionFont(TypoRule):
    """The legends of the pictures are set in fonts that the book reserves for
    them: a block of lines set entirely in such a font, that is not a box, is a
    caption, never running text.

    The fonts are those of the style that the book declares
    (GeometryDeclaration.CAPTION: base font names, without the prefix of a font
    subset). A line that mixes a caption
    font and another font is left to the running text. A block set in a caption
    font that is a box (see BoxIsATitledBlockInACaptionFont) is not a caption:
    the font alone cannot tell them apart, so a book that holds this rule holds
    that one too, or its boxes are taken for captions.

    Action site: TextExtractor.extract_all, which cuts the caption out of the
    text of the page (CaptionPlaceholder) so that no paragraph ever holds it.
    Trap: a text set in a caption font that cannot be located in the text of the
    page is reported with its page, and so is a rule that holds without any
    declared caption style.
    """

    def placeholder_for(self, block_lines: list[str]) -> str:
        """What stands in the text of the page for the caption made of the lines."""
        return CaptionPlaceholder.make("\n".join(block_lines))
