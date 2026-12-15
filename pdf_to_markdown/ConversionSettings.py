from dataclasses import dataclass, field

from .ImplicitListDeclarationBase import ImplicitListDeclarationBase
from .PageGeometryRegistry import PageGeometryRegistry


@dataclass
class ConversionSettings:
    """What the conversion of a document tells its model, held by the document
    (see DocumentHierarchicalRoot.settings, set by ConverterBase). The defaults
    are those of a document that was not converted from a pdf."""

    # See NumberedListAnnotator (the rule
    # NumberedItemStartingAPageIsNotAContinuation holds)
    numbered_list_heuristics_enabled: bool = True
    # See ImplicitListAnnotator
    implicit_list_declarations: list[ImplicitListDeclarationBase] = field(
        default_factory=list
    )
    # The geometry of the pages (see PageGeometryRegistry), None when not kept
    page_geometries: PageGeometryRegistry | None = None
    # See LineWrapper (None: the lines of the paragraphs are never broken)
    maximum_line_length: int | None = None
