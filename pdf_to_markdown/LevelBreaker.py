from dataclasses import dataclass
from typing import Callable, Protocol

from .Model import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    DocumentHierarchicalLevel,
    MesoChapter,
    Paragraph,
    Table,
)
from .PageLayout import PageLayout
from .Part import Part, PartKind
from .FontBlockMarker import FontBlockMarker
from .TableRegistry import TableRegistry
from .TextSanitizer import TextSanitizer
from .DiagnosticsReporter import DiagnosticsReporter
from .Errors import ConverterError
from .typo_rules import (
    LevelIsOnItsPrintedPage,
    UppercaseNameSplitAcrossLinesIsOneWord,
)


class Splitter(Protocol):
    """Protocol for level splitters.

    What split() returns depends on the level that is split:
    - the splitter of a level of sub-chapters returns the text cut around the
      names of the sub-chapters, as a list of str: the text standing before the
      first name if any, then alternately the text holding a name and the text
      of that sub-chapter;
    - the splitter of a level of paragraphs returns a list of Parts (see
      ParagraphAndBlockquoteSplitter).
    """

    def split(self, content_text: str) -> list[str] | list[Part]: ...
    def get_sublevel_name(self, content_text: str) -> str | None: ...


class ContentWithLayout(Protocol):
    """Protocol for content with page layout."""

    text: str
    page_layout: PageLayout


@dataclass
class TextWithLayout:
    """Some text and the layout (the page) it comes from."""

    text: str
    page_layout: PageLayout
    # The page where the name that starts the text is printed, when the name was
    # carried over from the page before (see LevelBreaker.break_into_sublevels):
    # None when the text does not start with such a name.
    name_page_layout: PageLayout | None = None


@dataclass(frozen=True)
class LevelBreakingContext:
    """What the builder of a document gives to every LevelBreaker that it creates:
    the callbacks that break the levels and paragraphs it finds, the implicit
    rules, and the collaborators shared by the whole conversion."""

    break_level_callback: Callable[[DocumentHierarchicalLevel], "TextWithLayout | None"]
    break_paragraphs_callback: Callable[
        [DocumentHierarchicalLevel, "list[ContentWithLayout] | None"], None
    ]
    # The rules (implicit) come from the rule register of the structural
    # information of the document
    level_page_rule: LevelIsOnItsPrintedPage
    name_rule: UppercaseNameSplitAcrossLinesIsOneWord
    diagnostics: DiagnosticsReporter | None = None
    table_registry: TableRegistry | None = None
    font_block_marker: FontBlockMarker | None = None


class LevelBreaker:
    """
    Breaks a DocumentHierarchicalLevel into sublevels using a splitter.
    Extracted from ConverterBase to simplify the code structure.
    """

    def __init__(
        self,
        level: DocumentHierarchicalLevel,
        level_splitter: Splitter,
        sublevel_factory: Callable[[PageLayout | None], DocumentHierarchicalLevel],
        context: "LevelBreakingContext",
        continue_callback: (
            Callable[
                [DocumentHierarchicalLevel, list[ContentWithLayout]],
                "TextWithLayout | None",
            ]
            | None
        ) = None,
        carries_trailing_name_out: bool = False,
        sublevel_kind: type | None = None,
    ) -> None:
        # The class of the sublevels that this breaker creates (Paragraph or
        # MesoChapter). When it is not given the factory is asked for one, a
        # level that is then thrown away.
        self._sublevel_kind = sublevel_kind
        # The rule (implicit) comes from the rule register of the structural
        # information of the document
        self._level_page_rule = context.level_page_rule
        self._name_rule = context.name_rule
        self.level = level
        self.level_splitter = level_splitter
        self.sublevel_factory = sublevel_factory
        self.break_level = context.break_level_callback
        self.break_paragraphs = context.break_paragraphs_callback
        self._diagnostics = DiagnosticsReporter.default_if_none(context.diagnostics)
        self._table_registry = context.table_registry
        self._font_block_marker = context.font_block_marker
        # What breaks the text that goes on in a sublevel that was already
        # broken (None: the text goes to the paragraph breaker), see
        # _handle_unbreakable_text. It may answer a name that ends the text.
        self.continue_level = continue_callback
        # Whether a name that is the last line of the text of this level (that
        # goes on in a following text that this breaker does not see) is handed
        # back to the caller, instead of being taken for text: true for a level
        # that is not the top one, whose text is cut by the pages.
        self._carries_trailing_name_out = carries_trailing_name_out
        # The name of a deeper level that ended a page, with the page it is
        # printed on, until the text of the next page is broken
        self._deeper_pending: TextWithLayout | None = None
        self._carried_name_layout: PageLayout | None = None

    def break_into_sublevels(
        self, contents: list[ContentWithLayout] | None = None
    ) -> "TextWithLayout | None":
        """Break a hierarchical level into sublevels using the provided splitter.

        Returns the name of a level that ends the text and that has no text yet,
        when this breaker carries it out (see carries_trailing_name_out): the
        caller prepends it to the text that follows. None otherwise."""
        self._diagnostics.debug(
            f"########### break_into_sublevels, level: {self.level}"
        )

        if not contents:
            contents = self.level.get_text_with_layout()
            if not contents:
                self._diagnostics.warn(
                    f"DocumentHierarchicalLevel {self.level} with NO text content."
                )

        current_level = self.level
        # A sublevel name (e.g. a section title) may be the very last line of
        # the text of a content (page) while the text it names starts on the
        # next content. Such a name is then carried over, and prepended to the
        # text of the next content, in order to be broken like any other name.
        pending_name_text = ""
        # The page the carried over name is printed on (a name belongs to the
        # page where it is printed, whereas the text it names starts on the next
        # one, see LevelIsOnItsPrintedPage).
        pending_name_layout: PageLayout | None = None
        for level_content in contents:
            content_text = level_content.text or ""
            name_layout = pending_name_layout
            if pending_name_text and content_text:
                # The newline is the one that ended the name on its page.
                content_text = pending_name_text + "\n" + content_text
            else:
                # (The text that a caller continues may start with a name that
                # a deeper level carried over: see name_page_layout.)
                name_layout = getattr(level_content, "name_page_layout", None)
            pending_name_text = ""
            pending_name_layout = None
            self._diagnostics.debug(
                f"####### break_into_sublevels, contents: {content_text}"
            )
            if not content_text:
                self._diagnostics.warn(f"level with NO text.")
                continue

            content_layout = level_content.page_layout
            new_layout = content_layout.__copy__()

            content_text = self._mark_font_blocks(content_text, content_layout)
            parts = self.level_splitter.split(content_text)
            if self._deeper_pending is not None:
                parts = self._with_the_deeper_name_carried_over(parts)
            while parts:
                self._diagnostics.debug(
                    f"### break_into_sublevels, ({len(parts)}) parts: {parts}"
                )

                if self._is_trailing_name_only(parts, level_content is contents[-1]):
                    pending_name_text = parts[0]
                    pending_name_layout = name_layout or new_layout
                    break

                new_sublevel, parts = self._try_create_sublevel(new_layout, parts)
                if new_sublevel:
                    self._set_page_of_level(new_sublevel, name_layout, new_layout)
                    name_layout = None
                    current_level = new_sublevel
                    continue
                name_layout = None

                should_break, parts = self._handle_unbreakable_text(
                    new_layout, current_level, parts
                )
                if should_break:
                    break
        return self._name_to_carry_out(pending_name_text, pending_name_layout)

    def _mark_font_blocks(self, content_text: str, content_layout: PageLayout) -> str:
        """The text, with the blocks set in the fonts that the rules look for
        marked."""
        # Rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont,
        # see docs/rules_configurable.md
        # Only the text that is about to be split into paragraphs holds
        # captions and boxes: the chapters, the sub-chapters and the sections
        # were found in the text as the page printed it.
        if self._font_block_marker is not None and (
            self._kind_of_sublevels() == MesoChapter
        ):
            # Rule TitleEndingAPageIsSetInATitleFont, see
            # docs/rules_configurable.md
            # A title that ends the page names a level that the text goes
            # on in: the splitter of the level reads its placeholder.
            content_text = self._font_block_marker.mark_ending_title(
                content_text, content_layout.page_number
            )
        if self._font_block_marker is not None and (
            self._kind_of_sublevels() == Paragraph
        ):
            content_text = self._font_block_marker.mark(
                content_text,
                content_layout.page_number,
                title_above=self._name_above_the_text_of(content_layout),
            )
        return content_text

    def _set_page_of_level(
        self,
        new_sublevel,
        name_layout: PageLayout | None,
        new_layout: PageLayout,
    ) -> None:
        # Rule LevelIsOnItsPrintedPage, see docs/rules_implicit.md
        # The text of the sub-level was broken with the page it is
        # printed on (_try_create_sublevel), the sub-level itself
        # is on the page of its name.
        new_sublevel.page_layout = self._level_page_rule.page_of_level(
            name_layout, new_layout
        )
        if self._level_page_rule.contradicted_by(new_sublevel, name_layout):
            self._diagnostics.warn(
                f"The rule {self._level_page_rule.name} does not hold for "
                f"{new_sublevel}: it is not on the page of its name."
            )

    def _name_to_carry_out(
        self, pending_name_text: str, pending_name_layout: PageLayout | None
    ) -> "TextWithLayout | None":
        """What this breaker hands back to its caller once its texts are broken:
        the name that ends the last text, if any and if this breaker carries
        names out (see carries_trailing_name_out)."""
        if self._deeper_pending is not None:
            if self._carries_trailing_name_out and not pending_name_text:
                return self._deeper_pending
            self._diagnostics.warn(
                f"The name {self._deeper_pending.text!r} ends the text of "
                f"{self.level} and no text follows it: it is left out."
            )
            self._deeper_pending = None
        if pending_name_text and self._carries_trailing_name_out:
            return TextWithLayout(pending_name_text, pending_name_layout)
        return None

    def _with_the_deeper_name_carried_over(self, parts: list[str]) -> list[str]:
        """The parts of a text, the first one preceded by the name that a deeper
        level carried over from the page before (that name ended the text of a
        level that goes on in this one: the name and its text are broken
        together by that level, see _handle_unbreakable_text). A name that stands
        at the very start of the text opens a level of this one and has no use
        for the carried name: it is reported."""
        deeper_pending = self._deeper_pending
        self._deeper_pending = None
        if parts and not self.level_splitter.get_sublevel_name(parts[0]):
            self._carried_name_layout = deeper_pending.page_layout
            return [deeper_pending.text + "\n" + parts[0]] + parts[1:]
        self._diagnostics.warn(
            f"The name {deeper_pending.text!r} ends a page but the next page "
            "starts with a name of a higher level: it is left out."
        )
        return parts

    def _name_above_the_text_of(self, content_layout: PageLayout) -> str:
        """The name of the level when the text is the one that the name opens (the
        text on the page of the name), "" otherwise. A text on a later page has
        the lines printed above it on that page instead."""
        level_layout = self.level.page_layout
        if (
            level_layout is None
            or level_layout.page_number != content_layout.page_number
        ):
            return ""
        return self.level.name or ""

    def _is_trailing_name_only(self, parts: list[str], is_last_content: bool) -> bool:
        """Whether the remaining parts boil down to a sublevel name that has no
        text yet, and that thus has to be carried over to the next content."""
        if (is_last_content and not self._carries_trailing_name_out) or len(parts) != 1:
            return False
        if self._kind_of_sublevels() == Paragraph:
            return False
        return bool(self.level_splitter.get_sublevel_name(parts[0]))

    def _kind_of_sublevels(self) -> type:
        """The class of the sublevels that this breaker creates."""
        if self._sublevel_kind is not None:
            return self._sublevel_kind
        return type(self.sublevel_factory(None))

    def _try_create_sublevel(
        self, new_layout: PageLayout, parts: list[str]
    ) -> tuple[DocumentHierarchicalLevel | None, list[str]]:
        """Try to create a sublevel from parts[0] (name) and parts[1] (content).
        Returns (new_sublevel, remaining_parts) tuple."""
        if len(parts) < 2:
            return None, parts
        new_sublevel_name = self.level_splitter.get_sublevel_name(parts[0])
        if not new_sublevel_name:
            return None, parts
        new_sublevel = self.sublevel_factory(new_layout)
        new_sublevel.set_name(self._normalized_name(new_sublevel_name))
        new_sublevel.append_text(parts[1])
        # (A deeper level that ends the text of the new sublevel hands back its
        # name: it goes on in the text that follows.)
        self._deeper_pending = self.break_level(new_sublevel)
        self.level.add_sublevel(new_sublevel)
        return new_sublevel, parts[2:]

    def _normalized_name(self, raw_name: str) -> str:
        """The name of a level as the document holds it."""
        # Rule UppercaseNameSplitAcrossLinesIsOneWord (its trap), see
        # docs/rules_implicit.md
        for word in self._name_rule.contradicted_by(raw_name):
            self._diagnostics.warn(
                f"UppercaseNameSplitAcrossLinesIsOneWord glued {word!r}, which is "
                f"longer than any word of a title: {raw_name!r}."
            )
        return TextSanitizer.normalize_chapter_name(raw_name, self._name_rule)

    def _add_table(
        self,
        new_layout: PageLayout,
        current_level: DocumentHierarchicalLevel,
        table_name: str,
    ) -> None:
        """Add to the current level the table that the splitter found by name."""
        table_content = (
            self._table_registry.get(table_name)
            if self._table_registry is not None
            else None
        )
        if table_content is None:
            raise ConverterError(f"Table {table_name!r} is unknown to the registry.")
        table = Table(
            new_layout,
            table_content.name,
            table_content.caption,
            table_content.has_column_headings,
            [list(row) for row in table_content.rows],
        )
        self.break_level(table)
        current_level.add_sublevel(table)

    def _level_that_the_text_goes_on_in(
        self, current_level: DocumentHierarchicalLevel
    ) -> DocumentHierarchicalLevel | None:
        """The meso chapter in which the text that no name precedes goes on: the
        current level when this breaker created it (it is the one that is open),
        otherwise the last sublevel of the level when it is a meso chapter (the
        text goes on in a level that an earlier text of the same chapter broke).
        None when no meso chapter is open: the text belongs to the level itself."""
        if current_level is not self.level:
            return current_level
        sublevels = self.level.get_sublevels()
        if sublevels and isinstance(sublevels[-1], MesoChapter):
            return sublevels[-1]
        return None

    def _handle_unbreakable_text(
        self,
        new_layout: PageLayout,
        current_level: DocumentHierarchicalLevel,
        parts: list[str],
    ) -> tuple[bool, list[str]]:
        """Handle text that cannot be broken into sublevels.
        Returns (should_break, remaining_parts) tuple."""
        new_sublevel_type = self._kind_of_sublevels()
        remaining = parts[1:]

        if new_sublevel_type == Paragraph:
            part: Part = parts[0]
            if part.kind is PartKind.TABLE:
                self._add_table(new_layout, current_level, part.text)
                return False, remaining
            if not part.text.strip():
                self._diagnostics.warn("Skipping paragraph with empty text.")
                return False, remaining
            paragraph_class = {
                PartKind.BLOCKQUOTE: BlockQuoteParagraph,
                PartKind.CAPTION: CaptionParagraph,
                PartKind.BOX: BoxParagraph,
            }.get(part.kind, Paragraph)
            new_paragraph = paragraph_class(new_layout)
            new_paragraph.append_text(part.text)
            new_paragraph.is_one_printed_line = (
                part.kind is PartKind.PARAGRAPH
                and sum(1 for line in part.text.split("\n") if line.strip()) == 1
            )
            self.break_level(new_paragraph)
            current_level.add_sublevel(new_paragraph)
            return False, remaining

        if new_sublevel_type == MesoChapter:
            text = TextWithLayout(
                parts[0], new_layout, name_page_layout=self._carried_name_layout
            )
            self._carried_name_layout = None
            level_to_continue = self._level_that_the_text_goes_on_in(current_level)
            if level_to_continue is None or self.continue_level is None:
                # Create a Paragraph directly in the chapter that holds meso
                # chapters instead of a MesoChapter containing a single paragraph.
                self.break_paragraphs(current_level, [text])
            else:
                # The text goes on in the meso chapter that is open: it is cut
                # again, by the splitter of that level (that may find the names of
                # its own sublevels), then goes on in the sublevel that is open.
                deeper_pending = self.continue_level(level_to_continue, [text])
                if deeper_pending is not None:
                    self._deeper_pending = deeper_pending
            return (not remaining), remaining

        raise ConverterError(
            f"Expected Paragraph or MesoChapter, got {new_sublevel_type}"
        )
