import logging

# Library convention: stay silent unless the application configures logging.
logging.getLogger("pdf_to_markdown").addHandler(logging.NullHandler())

from .Model import (
    Sentence,
    Paragraph,
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Table,
    TopLevelChapter,
    MesoChapter,
    DocumentHierarchicalRoot,
    PublicationInfo,
)
from .Document import Document
from .MarkdownWriter import MarkdownWriter
from .ConversionSettings import ConversionSettings
from .WritingSettings import WritingSettings
from .NumberedListAnnotator import NumberedListAnnotator
from .NumberedListPlacement import NumberedListPlacement, NumberedListRole
from .ImplicitListAnnotator import ImplicitListAnnotator, ImplicitListSpan
from .ImplicitListPlacement import ImplicitListPlacement, ImplicitListRole
from .ImplicitListDeclaration import ImplicitListDeclaration
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase
from .ImplicitListEnumeratedDeclaration import ImplicitListEnumeratedDeclaration
from .ImplicitListFontBasedDeclaration import ImplicitListFontBasedDeclaration
from .ImplicitListGluedItemsDeclaration import ImplicitListGluedItemsDeclaration
from .ImplicitListItemArranger import ImplicitListItemArranger
from .ListAnnotationPass import ListAnnotationPass
from .ImplicitListLetteredDeclaration import ImplicitListLetteredDeclaration
from .ImplicitListMarkerBasedDeclaration import ImplicitListMarkerBasedDeclaration
from .ImplicitListSpannedDeclaration import ImplicitListSpannedDeclaration
from .LineWrapper import LineWrapper
from .ConverterBase import ConverterBase
from .DocumentBuilder import DocumentBuilder
from .DocumentBreaker import DocumentBreaker
from .TextExtractor import TextExtractor
from .TextSanitizer import TextSanitizer
from .ParagraphMerger import ParagraphMerger
from .ExtractedPage import ExtractedPage
from .PageInfo import PageInfo, TypoFix
from .FontName import FontName
from .MatrixProduct import MatrixProduct
from .FragmentSize import FragmentSize
from .Span import Span, SpanRole
from .GeometryLine import GeometryLine
from .PageGeometry import PageGeometry
from .FragmentReader import FragmentReader
from .GeometryBuilder import GeometryBuilder
from .AlignedLine import AlignedLine
from .AlignedPage import AlignedPage
from .LineAligner import LineAligner
from .PageGeometryRegistry import PageGeometryRegistry
from .GeometryDeclaration import GeometryDeclaration
from .GeometryDeclarations import GeometryDeclarations
from .TypoFixer import TypoFixer
from .SentenceBreaker import SentenceBreaker
from .TokenizerData import TokenizerData
from .typo_rules import (
    TypoRule,
    TypoRuleForDocument,
    TypoRuleForGeometry,
    TypoRuleForMerge,
    TypoRuleRegister,
    TypoRuleStatus,
    TypoRuleVerdict,
)
from .StructuralInfoBase import StructuralInfoBase
from .RuleListing import RuleListing
from .PageBreakSeen import PageBreakSeen
from .PageBreaksMerged import PageBreaksMerged
from .RuleRecommendation import RuleRecommendation
from .Splitter import (
    ChapterSplitter,
    SinglePatternSplitter,
    Splitter,
    MultiplePatternSplitter,
    NameLessSinglePatternSplitter,
    ParagraphAndBlockquoteSplitter,
)
from .Part import Part, PartKind
from .ConverterNote import ConverterNote
from .PageNote import PageNote
from .OutputProfile import OutputProfile
from .PageMarker import PageMarker
from .TableDeclaration import TableDeclaration
from .TableExtractor import TableExtractor
from .TableLayoutParser import TableLayoutParser
from .BoxPlaceholder import BoxPlaceholder
from .CaptionPlaceholder import CaptionPlaceholder
from .TitlePlaceholder import TitlePlaceholder
from .FontBlockFinder import FontBlock, FontBlockFinder
from .FontBlockMarker import FontBlockMarker
from .PageFirstLineIndentation import (
    PageFirstLineIndentation,
    PageFirstLineIndentationKind,
)
from .FirstLineIndentationReader import FirstLineIndentationReader
from .TablePlaceholder import TablePlaceholder
from .TableRegistry import SpanningCellText, TableContent, TableRegistry
from .PageRecord import PageRecord, PageRecordKind
from .DroppedFootnoteMark import DroppedFootnoteMark
from .DroppedFootnoteMarkPlacer import DroppedFootnoteMarkPlacer
from .BlockquoteDeduplicator import BlockquoteDeduplicator
from .PagePlacer import PagePlacer
from .PagePlan import PageComment, PagePlan
from .SectionDropper import SectionDropper
from .Numbering import Numbering
from .FlowSentence import FlowSentence
from .HeadingBlock import HeadingBlock
from .ParagraphBlock import ParagraphBlock, ParagraphKind
from .TableBlock import TableBlock
from .Flow import Block, Flow
from .BlockMaker import BlockMaker
from .BlockSequence import BlockSequence
from .ChapterPages import ChapterPages
from .DocumentBlockBreaker import DocumentBlockBreaker
from .TreeBuilder import TreeBuilder
from .PageLayout import PageLayout
from .ReferenceComment import ReferenceComment
from .PositionalReference import PositionalReference, ReferenceKind
from .Errors import ConverterError
from .Traces import PrintDocument, PrintRawPages

from .ReferenceDisagreement import ReferenceDisagreement
from .MarkdownToDocument import MarkdownToDocument
