# PDF to Markdown

A Python package for converting PDF documents to Markdown format.

## Installation

```bash
uv pip install git+https://github.com/EricBoix/pdf-to-markdown.git
```

The sentence tokenizer data of NLTK is downloaded by the install from source. A
checkout needs it once: see `docs/design_sentence_tokenizer_data.md`.

### macOS special instructions

On macOS with Apple Silicon the bundled `pandoc` of `pypandoc-binary` is
not usable (x86_64 only): it is not installed there and the system `pandoc` is
used instead, hence run `brew install pandoc` first.

## Usage

```python
from pdf_to_markdown import ConverterBase, DocumentBuilder, TextExtractor
```

## Version

The version is not written down in `pyproject.toml`: `setuptools-scm` derives it
from git when the package is built or installed, and the git commit is part of it.
Without any git tag the version reads `0.1.1.dev<commits>+g<sha>`, e.g.
`0.1.1.dev41+gf6691d12d` (`0.1.0` when git is not available).
A working tree with uncommitted changes adds a date, e.g. `….d20261112`: it tells
that the tree was dirty, not which changes.

Print the version of what is installed (also inside a converter image):

```bash
python -c "import importlib.metadata as m; print(m.version('pdf-to-markdown'))"
```

## Package testing

```bash
uv sync --extra dev
uv run pytest
```

Add `--cov=pdf_to_markdown --cov-report=term-missing` for a coverage report.

## Package testing against the full catalog

Refer to the [validate converters skill](.claude/skills/validate-converters/SKILL.md).

## Converting a new PDF

Extracting structure from PDFs requires inferring regex patterns for chapters, sub-chapters, figures, etc.

1. Print raw PDF text using `pdf_to_markdown.PrintRawPages(pdf_filename).pages()`
2. Explore the raw output to identify structural patterns
3. Test patterns with [regex101](https://regex101.com/) (select Python)
4. Implement patterns using `pdf_to_markdown.Splitter`

## Features

### Debug comments and page markers

The markdown can carry html comments telling what the converter did (off by
default, for a clean markdown): the page markers `<!-- page reader=iv pdf=4 -->`
(`reader`: number printed on the page, `pdf`: PDF viewer page, first is 1), the
markdownlint guards (`<!-- markdownlint-disable-line MD026 -->`) and the
converter notes (`<!-- Converter note: ... -->`), among them the one standing where
the rule `FootnoteMarkIsDropped` dropped a footnote mark
(`<!-- Converter note: footnote 3 dropped -->`) and the one standing in the place
of each page that the book drops with `drop_page`
(`<!-- Converter note: page dropped, page reader=iv pdf=4 -->`). Every note
reads the same way (see `ConverterNote`): what the converter dropped from a page
(a running header, rotated text such as the title of an axis), a section
(`dropped_sections`), a blockquote that repeated a paragraph, a page. Setting
`PDF_TO_MARKDOWN_DEBUG_COMMENTS=1` switches them all on without changing the
converter (`jejune convert run --with-debug-comments` sets it).

- A sentence belongs to the page where it starts. Between blocks a marker is a
  paragraph of its own; within a paragraph it is on a line of its own (one
  newline before and after, no blank line: paragraph and sentence counts are
  unchanged).
- The markers come from the page breaks of the document (`PageBreak`). They are
  leaves of the tree, put by the `PageBreakInserter` as the last pass of the
  construction of the document: a page break stands before each element, and
  before each sentence of a paragraph, that is not on the page of what precedes
  it. They are no element of the document: `get_sublevels()`, `get_chapters()`
  and `get_sentences()` leave them aside (`get_sublevels_with_page_breaks()`
  does not). The pages of the page breaks strictly increase in reading order;
  the `PageBreakInserter` warns about the page that comes back or comes twice
  (it raises when built with `strict=True`).
- `document.to_markdown(path, page_markers=True/False)` overrides the switch. A
  document read from a markdown (`MarkdownToDocument`) has no pages, hence no
  page breaks and no markers.

### Typographic rules

A typographic convention is local to a book (does a lowercase start on a new page
continue the paragraph?). The converter acts on the rules a book declares in the
rule configuration section of its structural information (`valid_rules`,
`rejected_rules`); a rule that is in neither is unknown and never acts. The rules
are described in `docs/`:

- [rules_configurable.md](docs/rules_configurable.md): the rules the code relies
  on, and how a book declares them;
- [rules_implicit.md](docs/rules_implicit.md): the design choices that hold for
  every book;
- [rules_possible.md](docs/rules_possible.md): the candidate rules, with the
  evidence found for and against.

The converter of a document can list its rules: `RuleListing(structural_info).to_json()`
gives them as JSON, one entry per rule (its slug, whether the package or the
book brings it, its kind, whether it is implicit, what the document declares
about it, and its statement, the first paragraph of the documentation of its
class). The `main.py` of a document typically prints it for an option such as
`--rules`, which a tool can read.

Once the document is built, `RuleRecommendation.of_converter(converter).to_json(slug)`
gives as JSON the evidence that the conversion gives about a rule: for a rule that
decides whether a page continues the paragraph of the page before, the number of
page breaks where it applies, supported and contradicted (see
`RuleRecommendation`), with examples. The page breaks are those that
`ParagraphMerger` asked the rules about (`PageBreakSeen`), whatever the document
declares. The `main.py` of a document typically prints it for an option such as
`--rule-recommendation SLUG`.

## Model class diagram

The classes of `Model.py` (the semantic document) and of the conversion. The
levels are generic (`DocumentHierarchicalLevel~T, L~`): `T` is the kind of level
that a level holds (the relation labels tell it), `L` the leaves that it holds
directly (the compositions to `Table`, `PageBreak` and `Sentence` tell them).
There are two kinds of chapters, whatever the depth of the book: the
`TopLevelChapter` (the one under the `Document`, the only level that owns pages)
and the `MesoChapter` (any level between it and the paragraphs: a sub-chapter, a
section...). The depth of a book is not a class: a book declares its `level_names`
and one splitter per level (see `StructuralInfoBase`), e.g. `("Chapter",)` for
Document/Chapter/Paragraphs or `("Chapter", "SubChapter", "Section")` for
Document/Chapter/SubChapter/Section/Paragraphs. A chapter holds `Paragraph`s
and/or `MesoChapter`s, according to its depth.

```mermaid
classDiagram
  namespace SemanticDocument {
    class DocumentHierarchicalRoot {
    }
    class PublicationInfo {
    }
    class DocumentHierarchicalLevel~T, L~ {
    }
    class Document {
    }
    class TopLevelChapter~T~ {
      pages
      depth = 1
      label
    }
    class MesoChapter~T~ {
      depth
      label
    }
    class Paragraph {
    }
    class BlockQuoteParagraph {
    }
    class BoxParagraph {
    }
    class CaptionParagraph {
    }
    class Table {
    }
    class PageBreak {
    }
    class Sentence {
    }
  }

  DocumentHierarchicalRoot <|-- Document
  DocumentHierarchicalLevel <|-- Document : T = TopLevelChapter
  DocumentHierarchicalRoot o-- PublicationInfo

  DocumentHierarchicalLevel <|-- TopLevelChapter : T = Paragraph or MesoChapter
  DocumentHierarchicalLevel <|-- MesoChapter : T = Paragraph or MesoChapter
  DocumentHierarchicalLevel <|-- Paragraph : T = none
  Paragraph <|-- BlockQuoteParagraph
  Paragraph <|-- BoxParagraph
  Paragraph <|-- CaptionParagraph

  Document *-- TopLevelChapter
  Document *-- Table
  Document *-- PageBreak
  TopLevelChapter *-- MesoChapter
  MesoChapter *-- MesoChapter : deeper levels
  TopLevelChapter *-- Paragraph
  TopLevelChapter *-- Table
  TopLevelChapter *-- PageBreak
  MesoChapter *-- Paragraph
  MesoChapter *-- Table
  MesoChapter *-- PageBreak
  Paragraph *-- Sentence
  Paragraph *-- PageBreak

  namespace pypdf {
    class Reader {
    }
    class Page {
    }
  }
  Reader *-- Page

  namespace Conversion {
    class TextSanitizer {
    }
    class DocumentBuilder {
    }
    class ConverterBase {
    }
    class DocumentBreaker {
    }
    class ExtractedPage {
    }
    class PageLayout {
      reader_page_number  # printed on the page: int or str
      page_number  # index of the page, from 0
    }
  }
  TextSanitizer <|-- DocumentBuilder
  DocumentBuilder <|-- ConverterBase
  ConverterBase ..> DocumentBreaker : creates
  DocumentBreaker ..> ExtractedPage : creates
  TopLevelChapter o-- ExtractedPage : pages
  ExtractedPage --> Page : original_pdf_page

  DocumentHierarchicalLevel o-- PageLayout
  Sentence o-- PageLayout
  Table o-- PageLayout
  PageBreak o-- PageLayout
  ExtractedPage o-- PageLayout
```

### Diagnostics

The package reports warnings and debug traces through the standard `logging`
module, with the logger named `pdf_to_markdown`. It is silent by default: the
application decides what to show, e.g.

```python
import logging

logging.basicConfig(level=logging.WARNING)  # or logging.DEBUG for the traces
```

(`ConverterConfig` and the `config` parameter of the converters were removed:
they only held the former `warning_mode` and `debug_mode` switches.)

## References

### Recovering document structure from PDF

- Reddit post on [How to recover document structure and plain text from PDF?](https://www.reddit.com/r/LocalLLaMA/comments/1am3fz8/how_to_recover_document_structure_and_plain_text) with a focus on RAG applications.
- PDFMiner.six [explanations of how difficult extracting text from pdf can be](https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html)

### Converting PDF to markdown

<https://medium.com/data-science-collective/convert-pdfs-to-markdown-using-local-llms-c5232f3b50fc>
