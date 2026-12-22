# Design note: the sentence tokenizer data is downloaded by the install

The paragraphs are cut into sentences by the English sentence tokenizer of
[NLTK](https://www.nltk.org/) (the Punkt models, resource `punkt_tab`, trained by
Jan Strunk, after Kiss and Strunk, 2006). The sentence is the atom of the
positional reference (see `design_positional_referencing.md`): where a sentence
ends must be the same on every machine. This note states where the tokenizer data
comes from, and why.

## The data is not part of the package

The NLTK project lists `punkt_tab` without a license (see `LICENSE-OVERVIEW.md`
and `DATASET-LICENSES.md` of
[nltk_data](https://github.com/nltk/nltk_data)). The Apache license of the NLTK
code does not cover it. The package therefore does not redistribute the files:
no vendoring, and no wheel built once and published with the data in it.

## The install brings it

- `setup.py` downloads the English tokenizer when a wheel is built, that is at
  each install from source (a git URL or a path, as the converters do). The
  address is the one of the official NLTK source (the `punkt_tab` package of the
  `nltk_data` index). The archive is checked against a pinned `sha256`, so the
  data is the same on every machine.
- The files land in the installed package (`pdf_to_markdown/nltk_data`).
  `TokenizerData` adds that folder to the places NLTK looks into, after the usual
  ones, so that the data of the user stays usable.
- The install fails when the address cannot be reached: a converter without its
  tokenizer cannot do its job, and a failure at install time is easier to read
  than one at the first paragraph.
- Nothing is downloaded when the package is imported or run.

## A checkout downloads nothing

An editable install links the source tree and builds no wheel, so `setup.py`
does not run for it. The data is then the one that NLTK finds in its usual places
(e.g. `~/nltk_data`). Install it once with:

```bash
uv run python -m nltk.downloader punkt_tab
```

Without the data the converter stops with an error that names the language and
says how to get the data (`TokenizerData.require`), instead of the bare
`LookupError` of NLTK on the first paragraph.

## Trap: hard links

NLTK (`pathsec`) refuses to load a data file that has several hard links. `uv`
installs the files of a wheel as hard links to its cache: it is its default on
Linux, hence in the docker images of the converters, and not on macOS, where it
copies on write. The converters then failed with
`refusing multiply-linked file`, which the tests run on macOS could not show.

`TokenizerData` therefore looks at the links of the installed files. When there
are several, it copies the data once, when it is needed, into a private temporary
folder (removed at the end of the process) and points NLTK to the copy.

## Only English

The converted texts are English, with some Pali and Sanskrit words that need no
tokenizer of their own. Only the English data is downloaded. Another language
declared by a book (`language` of its structural information) is refused with the
error above, unless the full data is installed with the command given earlier.
