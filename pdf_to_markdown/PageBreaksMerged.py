from dataclasses import dataclass

from .Flow import Flow
from .PageBreakSeen import PageBreakSeen


@dataclass(frozen=True)
class PageBreaksMerged:
    """What a merge of ParagraphMerger gives: the flow in which what a page break
    cut is whole, and the page breaks that the typographic rules were asked about
    on the way (what a rule is evaluated on, see RuleRecommendation). Only the
    merge of paragraphs asks the rules: the other merges report none."""

    flow: Flow
    page_breaks_seen: tuple[PageBreakSeen, ...] = ()
