from dataclasses import dataclass, field

from .ImplicitListDeclarationBase import ImplicitListDeclarationBase
from .PageGeometryRegistry import PageGeometryRegistry


@dataclass(frozen=True)
class ConversionSettings:
    """What the construction of a document is given, complete before it starts
    (see DocumentBuilder, built by ConverterBase) and handed to the passes that
    need it (see ListAnnotationPass). The model does not hold it. The defaults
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
