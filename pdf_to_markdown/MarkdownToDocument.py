import json
import re
from dataclasses import dataclass, field
import nltk
import pypandoc
from mdutils.fileutils.fileutils import MarkDownFile

from pdf_to_markdown import (
    Document,
    Flow,
    FlowSentence,
    HeadingBlock,
    ImplicitListAnnotator,
    ImplicitListPlacement,
    ImplicitListRole,
    ListAnnotationPass,
    Numbering,
    PageLayout,
    Paragraph,
    ParagraphBlock,
    ParagraphKind,
    PositionalReference,
    ReferenceComment,
    ReferenceDisagreement,
    ConversionSettings,
    Table,
    TableBlock,
    TokenizerData,
    TreeBuilder,
)


class MarkdownToDocument:
    """Read a markdown file and reconstruct a pdf_to_markdown Document from it.

    Strategy: rather than parsing markdown with a hand-written regex scanner,
    we delegate to pandoc (via pypandoc) which converts the source file into a
    language-agnostic JSON AST.  Walking that AST is reliable and handles
    edge-cases (nested quotes, footnotes, links, blockquotes, HTML comments)
    that regex approaches miss.

    The AST is a tree of typed nodes.  Block-level nodes (Header, Para, Plain,
    BlockQuote, lists, Table, RawBlock) are read into the blocks of a Flow (the
    value that the converter builds its own documents from): the document is then
    built by TreeBuilder and numbered by Numbering, the one numbering of the
    package, the way the converter does it.
    Inline-level nodes (Str, Space, Quoted, Link, Note, ...) are flattened
    to plain text by _extract_text, which recurses as needed.

    The headers of every level open a level (a header of level 1 is the title of
    the document, of level 2 a chapter, of level 3 a sub-chapter...).

    A markdown that the converter wrote with its annotated profile carries the
    references of its elements (see ReferenceComment), and they are the valid
    ones:
    - the comments tell where each sentence ends, so the paragraphs are cut into
      sentences by them (the tokenizer of NLTK cuts the paragraphs of a markdown
      that has none);
    - once the document is numbered, the references that the file wrote must be
      those that the numbering gave: otherwise the document is not the one that
      the converter built, and ReferenceDisagreement is raised.

    The lists of the file are kept: the first paragraph of each item is placed in
    its list (ImplicitListPlacement: depth, tight or loose, marker), so that the
    markdown written from the document has the list back. Known limits: the other
    paragraphs of an item are written as paragraphs; a list nested in a numbered
    item is indented as in a bulleted one (INDENTATION_PER_DEPTH); an item whose
    marker has a reference of its own (a sentence) is written as the numbered
    lists of the converter are (a blank line between its items).

    Two concerns require extra bookkeeping beyond the basic walk:
    - Footnotes: pandoc inlines every [^name] reference at its call site as an
      anonymous Note node, discarding the label.  _footnote_reference_order
      recovers the original names from the raw source so they can be
      reattached, and duplicate references to the same footnote are collapsed
      to a single definition.
    - Omitted sections: headers carrying the HTML comment _OMIT_MARKER (and
      all content beneath them) are silently skipped.
    """

    # Note: concerning the JSON AST delivered by pandoc, many thanks to
    # https://stackoverflow.com/questions/40945364/parsing-elements-from-a-markdown-file-in-python-3)

    _DUMMY_LAYOUT = PageLayout(reader_page_number=0, page_number=0)
    _OMIT_MARKER = "<!-- omit from pdf-to-markdown:"
    _QUOTE_CHARS = {"DoubleQuote": ('"', '"'), "SingleQuote": ("'", "'")}
    # Stands, in the text that _extract_text gives, for a reference comment: the
    # reference of the sentence that ends there
    _REFERENCE_MARK = "\x00"
    _REFERENCE_MARKED = re.compile("\x00([0-9.:]+)\x00")
    _LIST_DELIMITERS = {"Period": "{}.", "OneParen": "{})", "TwoParens": "({})"}
    # The depth of the level that a header of the given level opens is one less (a
    # header of level 1 is the title of the document, at depth 0)
    _CHAPTER_DEPTH = 1

    def __init__(self, filepath: str) -> None:
        self._filepath = filepath

    def get_document(self) -> Document:
        try:
            pypandoc.get_pandoc_path()
        except OSError as error:
            raise OSError(
                "pandoc executable not found. On macOS (Apple Silicon) install it "
                "with: brew install pandoc"
            ) from error
        # markdown-smart disables pandoc's smart-quotes extension so ASCII
        # ' and " are not converted to typographic equivalents in the AST.
        # fancy_lists is disabled too: a line that starts with a letter or a
        # Roman numeral and a period ("l. As barriers...") is a line of text, not
        # an item of a list.
        blocks = json.loads(
            pypandoc.convert_text(
                self._source_for_pandoc(self._filepath),
                "json",
                format="markdown-smart-fancy_lists",
            )
        )["blocks"]

        reading = self._Reading(
            footnotes={
                "names": self._footnote_reference_order(self._filepath),
                "seen": {},
                "definitions": [],
            }
        )
        for block in blocks:
            self._dispatch_block(reading, block, ParagraphKind.PARAGRAPH)
        return self._end_of_blocks(reading)

    @dataclass
    class _Reading:
        """Where the reading of the blocks of pandoc stands: the blocks of the
        flow built so far, the references that the file wrote for them, the
        omit-section state and the footnotes met."""

        footnotes: dict
        title: str | None = None
        blocks: list = field(default_factory=list)
        # For each block (by id): the reference that the file wrote for a level
        # or a table, the list of those it wrote for the sentences of a paragraph
        # (None for a sentence that has none)
        written: dict = field(default_factory=dict)
        # The depth of the level that holds what is read: 0 for the document
        depth: int = 0
        omit_next_header: bool = False
        omitted_level: int | None = None
        # The reference that a comment of its own told, for the table that follows
        table_reference: PositionalReference | None = None
        # The line of text between that comment and the table: its caption
        table_caption: str | None = None
        has_chapter: bool = False
        # For each block (by id): the place that its paragraph has in the list
        # that the file writes it in (the first paragraph of an item, with its
        # marker), told to the paragraph once the document is built
        list_placements: dict = field(default_factory=dict)
        # The placements of the items that are being read, the innermost last: the
        # list that a nested list is read in
        open_items: list = field(default_factory=list)

    def _add_paragraph(
        self,
        reading: "MarkdownToDocument._Reading",
        text: str,
        kind: ParagraphKind,
        leading: list[tuple[str, PositionalReference | None]] | None = None,
        list_placement: ImplicitListPlacement | None = None,
    ) -> None:
        # Split text into sentences, merge stray footnote refs, and
        # append the result as a paragraph of the flow. A paragraph that no
        # chapter holds is left out. The leading sentences are those that the
        # text does not carry (the number of an item of a list).
        if reading.depth < self._CHAPTER_DEPTH:
            return
        sentences = [*(leading or []), *self._sentences_of(text)]
        if not sentences:
            return
        block = ParagraphBlock(
            id=len(reading.blocks),
            kind=kind,
            sentences=tuple(
                FlowSentence(sentence_text, self._DUMMY_LAYOUT)
                for sentence_text, _ in sentences
            ),
            page_layout=self._DUMMY_LAYOUT,
            depth=reading.depth,
        )
        reading.blocks.append(block)
        reading.written[block.id] = [reference for _, reference in sentences]
        if list_placement is not None and kind is ParagraphKind.PARAGRAPH:
            reading.list_placements[block.id] = list_placement

    def _sentences_of(self, text: str) -> list[tuple[str, PositionalReference | None]]:
        """The sentences of a text, each with the reference that the file wrote
        for it. A text that carries reference comments is cut where they stand
        (each ends a sentence: the references are the valid ones); any other is
        cut by the tokenizer of NLTK."""
        if not text:
            return []
        if self._REFERENCE_MARK not in text:
            # Only a text without reference comments needs the tokenizer: a
            # markdown that is fully annotated is read without its data
            TokenizerData.require("english")
            return [
                (sentence, None)
                for sentence in self._merge_footnote_refs(nltk.sent_tokenize(text))
            ]
        parts = self._REFERENCE_MARKED.split(text)
        sentences = []
        for index in range(0, len(parts) - 1, 2):
            sentence = parts[index].strip()
            if sentence:
                sentences.append(
                    (sentence, PositionalReference.parse(parts[index + 1]))
                )
        tail = parts[-1].strip()
        if tail:
            sentences.append((tail, None))
        return sentences

    def _dispatch_block(
        self,
        reading: "MarkdownToDocument._Reading",
        block: dict,
        kind: ParagraphKind,
    ) -> None:
        # Route one pandoc block to the appropriate handler, maintaining
        # the omit-section state and the flow built incrementally.
        block_type = block["t"]
        if block_type == "RawBlock":
            self._read_raw_block(reading, block)
            return
        table_reference = reading.table_reference
        if (
            table_reference is not None
            and block_type in ("Para", "Plain")
            and reading.table_caption is None
            and reading.omitted_level is None
        ):
            # The converter writes the caption of a table between its comment and
            # the table: it is not a paragraph
            reading.table_caption = self._extract_text(block["c"], reading.footnotes)
            return
        reading.table_reference = None
        if block_type == "Header":
            self._read_header(reading, block)
            return
        if reading.omitted_level is not None:
            return
        if block_type in ("Para", "Plain"):
            self._add_paragraph(
                reading, self._extract_text(block["c"], reading.footnotes), kind
            )
        elif block_type == "BlockQuote":
            for inner in block["c"]:
                self._dispatch_block(reading, inner, ParagraphKind.BLOCKQUOTE)
        elif block_type in ("OrderedList", "BulletList"):
            self._read_list(reading, block, kind)
        elif block_type == "Table":
            self._read_table(reading, block, table_reference)
        reading.table_caption = None

    def _read_raw_block(
        self, reading: "MarkdownToDocument._Reading", block: dict
    ) -> None:
        """An html block: the omit marker, or the reference of the table that
        follows. Any other comment (a page marker, a note of the converter) is
        no element."""
        language, raw = block["c"]
        if language != "html":
            return
        if self._OMIT_MARKER in raw:
            reading.omit_next_header = True
            return
        reference = ReferenceComment.parse(raw)
        if reference is not None and reading.omitted_level is None:
            reading.table_reference = reference

    def _read_list(
        self,
        reading: "MarkdownToDocument._Reading",
        block: dict,
        kind: ParagraphKind,
    ) -> None:
        """The items of a list are paragraphs. The number of an item (or its
        bullet) is a sentence of its own when the file wrote a reference for it:
        the converter counts it as one. Otherwise the first paragraph of the item
        is placed in its list (see ImplicitListPlacement), so that the markdown
        written from the document has the list back."""
        if block["t"] == "OrderedList":
            (start, _style, delimiter), items = block["c"]
            template = self._LIST_DELIMITERS.get(delimiter["t"], "{}.")
            markers = [template.format(start + index) for index in range(len(items))]
        else:
            items = block["c"]
            markers = ["-"] * len(items)
        # A list is loose when an item holds a paragraph (a tight one holds plain
        # text): the items of a loose list are separated by a blank line
        loose = any(content["t"] == "Para" for item in items for content in item)
        depth = len(reading.open_items)
        previous = reading.open_items[-1] if reading.open_items else None
        for marker, item in zip(markers, items):
            added_marker = marker + " "
            placement = ImplicitListPlacement(
                ImplicitListRole.ITEM,
                depth=depth,
                tight=previous is not None and not loose,
                added_marker=added_marker,
                content_indentation=depth * ImplicitListAnnotator.INDENTATION_PER_DEPTH
                + len(added_marker),
                comment_indentation=previous.content_indentation if previous else 0,
            )
            self._read_item(reading, marker, item, kind, placement)
            previous = placement

    def _read_item(
        self,
        reading: "MarkdownToDocument._Reading",
        marker: str,
        item: list[dict],
        kind: ParagraphKind,
        placement: ImplicitListPlacement,
    ) -> None:
        leading: list[tuple[str, PositionalReference | None]] = []
        contents = list(item)
        if (
            contents
            and contents[0]["t"] == "RawBlock"
            and contents[0]["c"][0] == "html"
        ):
            reference = ReferenceComment.parse(contents[0]["c"][1])
            if reference is not None:
                leading = [(marker, reference)]
                contents = contents[1:]
        # The marker of the item is written from its placement, unless the file
        # wrote a reference for the marker: it is then a sentence of its own,
        # that the paragraph writes (see NumberedListAnnotator)
        item_placement = None if leading else placement
        reading.open_items.append(placement)
        for inner in contents:
            if inner["t"] in ("Para", "Plain") and reading.omitted_level is None:
                self._add_paragraph(
                    reading,
                    self._extract_text(inner["c"], reading.footnotes),
                    kind,
                    leading,
                    item_placement,
                )
                leading = []
                item_placement = None
            else:
                self._dispatch_block(reading, inner, kind)
        reading.open_items.pop()
        if leading and reading.omitted_level is None:
            self._add_paragraph(reading, "", kind, leading)

    def _read_table(
        self,
        reading: "MarkdownToDocument._Reading",
        block: dict,
        reference: PositionalReference | None,
    ) -> None:
        if reading.depth < self._CHAPTER_DEPTH:
            return
        _attrs, caption, _columns, head, bodies, _foot = block["c"]
        head_rows = self._table_rows(head[1], reading)
        body_rows = [
            row
            for body in bodies
            for row in self._table_rows(body[2] + body[3], reading)
        ]
        caption_text = reading.table_caption or " ".join(
            self._extract_text(inner["c"], reading.footnotes)
            for inner in caption[1]
            if inner["t"] in ("Para", "Plain")
        )
        table = TableBlock(
            id=len(reading.blocks),
            name="",
            caption=caption_text or None,
            has_column_headings=bool(head_rows),
            rows=tuple(tuple(row) for row in [*head_rows, *body_rows]),
            page_layout=self._DUMMY_LAYOUT,
            depth=reading.depth,
        )
        reading.blocks.append(table)
        reading.written[table.id] = reference

    def _table_rows(
        self, rows: list, reading: "MarkdownToDocument._Reading"
    ) -> list[list[str]]:
        return [
            [
                " ".join(
                    self._extract_text(inner["c"], reading.footnotes)
                    for inner in cell[4]
                    if inner["t"] in ("Para", "Plain")
                )
                for cell in row[1]
            ]
            for row in rows
        ]

    def _read_header(self, reading: "MarkdownToDocument._Reading", block: dict) -> None:
        """A header opens the document (level 1) or a level of the document (level
        2 and more: a chapter, a sub-chapter...), unless it is omitted, in which
        case so is all that stands beneath it."""
        level, _attrs, inlines = block["c"]
        if reading.omitted_level is not None and level <= reading.omitted_level:
            reading.omitted_level = None
        if reading.omit_next_header or self._has_omit_marker(inlines):
            reading.omitted_level = level
            reading.omit_next_header = False
            return
        marked_title = self._extract_text(inlines, reading.footnotes)
        title = self._REFERENCE_MARKED.sub("", marked_title).strip()
        if level == 1:
            reading.title = title
            reading.depth = 0
            # The source is a markdown: it has no pages (the layouts are
            # dummies), hence an empty page plan and no page marker.
            return
        reading.depth = level - 1
        reading.has_chapter = True
        heading = HeadingBlock(
            id=len(reading.blocks),
            name=title,
            depth=reading.depth,
            label="Chapter" if reading.depth == self._CHAPTER_DEPTH else "SubChapter",
            page_layout=None,
        )
        reading.blocks.append(heading)
        reference = self._REFERENCE_MARKED.search(marked_title)
        reading.written[heading.id] = (
            PositionalReference.parse(reference.group(1)) if reference else None
        )

    def _end_of_blocks(self, reading: "MarkdownToDocument._Reading") -> Document:
        """Add the definitions of the footnotes at the end of the last chapter,
        build the document from the flow, number it, annotate its lists and check
        the references that the file wrote against the numbering."""
        if reading.footnotes["definitions"] and reading.has_chapter:
            reading.depth = self._CHAPTER_DEPTH
            for name, content in reading.footnotes["definitions"]:
                self._add_paragraph(
                    reading,
                    "",
                    ParagraphKind.PARAGRAPH,
                    [(f"[^{name}]: {content}", None)],
                )
        flow = Flow(blocks=tuple(reading.blocks))
        document = Document(reading.title or "")
        TreeBuilder.fill(document, flow)
        Numbering.apply(document)
        ListAnnotationPass(ConversionSettings()).annotate(document)
        # The document declares no list: the lists are those that the file wrote
        for block, element in zip(flow.blocks, self._elements_in_order(document)):
            if block.id in reading.list_placements:
                element.implicit_list_placement = reading.list_placements[block.id]
        self._check_references(document, flow, reading.written)
        return document

    def _check_references(self, document: Document, flow: Flow, written: dict) -> None:
        """The references that the file wrote are the valid ones: the numbering
        of the document read from it must give them back."""
        differences = []
        for block, element in zip(flow.blocks, self._elements_in_order(document)):
            if isinstance(block, ParagraphBlock):
                for sentence, reference in zip(
                    element.get_sentences(), written[block.id]
                ):
                    if reference is not None and sentence.reference != reference:
                        differences.append(
                            (
                                reference.text,
                                sentence.reference.text,
                                sentence.text[:60],
                            )
                        )
            elif (
                written[block.id] is not None and element.reference != written[block.id]
            ):
                title = block.name if isinstance(block, HeadingBlock) else "table"
                differences.append(
                    (written[block.id].text, element.reference.text, title[:60])
                )
        if differences:
            raise ReferenceDisagreement(self._filepath, differences)

    @classmethod
    def _elements_in_order(cls, level):
        """The levels, paragraphs and tables below a level, in reading order (the
        order of the blocks of the flow that built them)."""
        for sublevel in level.get_sublevels() or []:
            yield sublevel
            if not isinstance(sublevel, (Paragraph, Table)):
                yield from cls._elements_in_order(sublevel)

    # A line of comments only, followed by the first line of a list: pandoc does
    # not start a list right after such a line (the converter writes them there:
    # the page marker and the notes of a page break). The marker of a numbered
    # item is a number and a full stop: a line that starts with a number and a
    # parenthesis ("9) Able to...") is text, the converter writes the items that it
    # numbers with a parenthesis with a full stop (see
    # ImplicitListMarkerBasedDeclaration.marker_form).
    _COMMENT_LINE_BEFORE_ITEM = re.compile(
        r"(?m)^([ \t]*<!--.*?-->[ \t]*)\n(?=[ \t]*(?:[-*+]|\d{1,9}\.)[ \t])"
    )

    @classmethod
    def _source_for_pandoc(cls, filepath: str) -> str:
        """The markdown that pandoc is given: the source, with a blank line
        between a line of comments only and the list item that follows it."""
        return cls._COMMENT_LINE_BEFORE_ITEM.sub(
            r"\1\n\n", MarkDownFile.read_file(filepath)
        )

    @staticmethod
    def _footnote_reference_order(filepath: str) -> list[str]:
        # Pandoc anonymizes footnote names: every [^name] in the source
        # becomes a bare Note inline element in the AST with no label.
        # We recover the original names by scanning the raw source for
        # [^name] references (excluding definition lines [^name]:) in
        # first-appearance order, then positionally match them to the
        # Note elements the AST emits in the same order.
        content = MarkDownFile.read_file(filepath)
        seen: set[str] = set()
        ordered: list[str] = []
        for name in re.findall(r"\[\^([^\]]+)\](?!:)", content):
            if name not in seen:
                seen.add(name)
                ordered.append(name)
        return ordered

    @staticmethod
    def _extract_text(inlines: list, fn_state: dict | None = None) -> str:
        """Recursively extract plain text from a pandoc inline list.

        A reference comment stands in the text as _REFERENCE_MARK, the text of the
        reference, _REFERENCE_MARK (see _sentences_of); any other comment is left
        out.

        fn_state (optional) is a mutable dict that tracks footnotes across the
        whole document:
            "names"       - unique footnote names in source order, recovered by
                            _footnote_reference_order (pandoc drops them from the AST)
            "seen"        - maps note content -> original name; a footnote referenced
                            N times produces N identical Note elements in the AST, so
                            we deduplicate by content and emit only one definition
            "definitions" - ordered (name, content) pairs for first occurrences only,
                            written as [^name]: ... paragraphs at the end of the document
        """
        parts = []
        for inline in inlines:
            t = inline["t"]
            if t == "Str":
                parts.append(inline["c"])
            elif t in ("Space", "SoftBreak", "LineBreak"):
                parts.append(" ")
            elif t == "RawInline" and inline["c"][0] == "html":
                reference = ReferenceComment.parse(inline["c"][1])
                if reference is not None:
                    mark = MarkdownToDocument._REFERENCE_MARK
                    parts.append(f"{mark}{reference.text}{mark}")
            elif t == "Quoted":
                quote_type = inline["c"][0]["t"]
                open_q, close_q = MarkdownToDocument._QUOTE_CHARS.get(
                    quote_type, ('"', '"')
                )
                parts.append(
                    open_q
                    + MarkdownToDocument._extract_text(inline["c"][1], fn_state)
                    + close_q
                )
            elif t == "Link":
                # Reconstruct markdown link syntax so the URL survives
                # the round-trip.
                _attrs, link_inlines, (url, _title) = inline["c"]
                link_text = MarkdownToDocument._extract_text(link_inlines, fn_state)
                parts.append(f"[{link_text}]({url})")
            elif t == "Note" and fn_state is not None:
                note_parts = [
                    MarkdownToDocument._extract_text(block["c"], fn_state)
                    for block in inline["c"]
                    if block["t"] == "Para"
                ]
                content = " ".join(note_parts)
                if content in fn_state["seen"]:
                    # Duplicate reference: reuse the existing name,
                    # do not add a new definition entry.
                    name = fn_state["seen"][content]
                else:
                    idx = len(fn_state["definitions"])
                    names = fn_state["names"]
                    name = names[idx] if idx < len(names) else f"note_{idx + 1}"
                    fn_state["seen"][content] = name
                    fn_state["definitions"].append((name, content))
                parts.append(f"[^{name}]")
        return "".join(parts).strip()

    @staticmethod
    def _merge_footnote_refs(sentences: list[str]) -> list[str]:
        # nltk splits "text.[^name]" at the period, leaving "[^name]"
        # as a spurious sentence. Reattach any fragment that is nothing
        # but footnote references to the preceding sentence without
        # adding a space.
        footnote_ref_only = re.compile(r"^\s*(\[\^[^\]]+\]\s*)+$")
        merged: list[str] = []
        for sent in sentences:
            if footnote_ref_only.match(sent) and merged:
                merged[-1] += sent.strip()
            else:
                merged.append(sent)
        return merged

    @staticmethod
    def _has_omit_marker(inlines: list) -> bool:
        return any(
            inline["t"] == "RawInline"
            and inline["c"][0] == "html"
            and MarkdownToDocument._OMIT_MARKER in inline["c"][1]
            for inline in inlines
        )
