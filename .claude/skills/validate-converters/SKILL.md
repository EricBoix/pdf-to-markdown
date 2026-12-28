---
name: validate-converters
description: Validate the local pdf-to-markdown against every book of the
  jejune catalog (build the converters, run their tests, report). Use when
  asked to validate, regression-test or check the converters against the
  books, or before the user commits a change of the converter.
---

# Validate the converters against the catalog

The validity of pdf-to-markdown arises from the set of books it converts,
listed in `jejune_catalog/catalog.yaml`. The books live in their own
repositories, kept by other stewards: this procedure only reads them.

A verdict is only meaningful with the commits it was obtained on. Always
report them: `jejune converters validate` records them in its JSON file.

## Prerequisites

- `../jejune_catalog` exists, next to this repository.
- The local tests pass first, from the root of this repository:
  `uv run --extra dev pytest`. Do not call `pytest` or `.venv/bin/python`
  directly. Stop on a failure: the catalog test is slow and would only repeat
  it.
  - A test failure (tests ran, some failed): stop and report the failures.
  - An environment error (nothing ran: a plugin or an import fails before
    collection): stop and report it as such. Do not touch the environment
    without asking. Propose `uv sync --extra dev`, which modifies `.venv` and
    therefore needs the approval of the user, then restart the procedure from
    the beginning.

## Procedure

One command, from `../jejune_catalog`. `JEJUNE_ROOT_DIR` must be set in the
same command line, because the shell state does not persist between calls:

```sh
JEJUNE_ROOT_DIR=.. jejune --no-next-steps converters validate \
  --local-pdf-to-markdown \
  --json-file Validations/<year>_<month>_<day>_<hour>H<minute>-_verdict.json \
  > <scratchpad>/out.txt 2>&1
```

The verdict file (called `verdict.json` below) is written in the `Validations`
directory of `../jejune_catalog`, named after the time of the run (the same
scheme as the skill `bump-pdf-to-markdown-version-number`): it is kept, and the
user commits it or not. `<scratchpad>` is the scratchpad directory (never inside
a repository), where the output of the command goes.

The command checks the ecosystem, builds the converters without cache (a book
clones its document from GitHub in its `remote-doc` stage, so a cached layer
can be stale: never ask for a cached build) and tests them. It takes minutes:
run it in the background and read the files when the task ends. Do not pipe it
into `tail`, `head` or any command that replaces its exit status (see
"Never"), and do not append an `echo`: the verdict file holds the status.

The books are tested where the user works on them (`JEJUNE_ROOT_DIR`, only
read by the command), else in `.jejune/tmp`, where a missing book is cloned
and a book is aligned on its remote HEAD by the command itself.

If `out.txt` holds the docker message `no space left on device`, report to
the user: "The host or Docker Desktop disk is full. Run
`docker system prune`." The user runs it: never run it here. Then restart the
procedure.

If `verdict.json` does not exist, the command crashed: report `out.txt`.

## Reading `verdict.json`

- `result`: `validated` (the tests ran) or `refused` (nothing was built).
  `exit_status` is 0 when validated with no failure, 1 when a document
  failed, 2 when refused.
- `preconditions`: the findings of the check of the ecosystem. A finding with
  `refusal: true` stops the validation (result `refused`):
  - `behind`: a book of `JEJUNE_ROOT_DIR` is behind its remote. Report the
    book. The user pulls it: never do it here. Then restart the procedure.
  - `root_dir_unset`, `sync_failed`, `malformed_entry`: report the `detail`.
  A finding without refusal is a note (`cloned`, `realigned`): a book was
  cloned or aligned in `.jejune/tmp`. Mention it.
- `ecosystem.repositories`: the commit and state of every repository the run
  used. `kind: component` is this repository (`pdf-to-markdown`), `kind: book`
  is a book. For a book, `remote_relation` says `in-sync`, `ahead` or
  `diverged`: all three are valid (the user works on it), report them. For
  this repository, `remote_relation` says `in-sync`, `ahead`, `behind` or
  `diverged`: all four are valid, it is the code under test, report it (the
  `up_to_date: false` of a dirty tree does not say it). A
  `dirty` repository holds uncommitted changes: for this repository it is the
  point of `--local-pdf-to-markdown`; for a book it is the work in progress of
  its steward. Report both, never stop on them, never suggest to commit.
- `documents[]`: one verdict per catalog entry, by `outcome`:
  - `unchanged`: the converter tests pass against the reference. Action: none.
  - `skipped`: not run, `skipped_reason` gives the reason. Action: by reason
    (see below).
  - `changed`: those tests fail, the conversion drifted. Action: a failure
    until the user says otherwise. `failed_tests` and `output_tail` point at
    the failure, `output_file` holds the whole pytest output.
  - `build-failed`, `image-not-found`: the image of the converter is absent.
    Action: a failure. The reason is in `detail`, the docker output in
    `out.txt`.
- `coverage.entries_without_verdict`: catalog entries that got no verdict.
  Any name there is lost coverage: say so in the summary. `catalog_entries`
  is the number of entries of the catalog.

A `skipped` is not a pass by itself: it is a book that was not validated.
Report the reason of each one.

A skip whose `skipped_reason` is exactly `no DockerContext` is by design: the
original form of that book is Markdown, not a PDF, so it has no converter to
build or run. It is not lost coverage. Do not inquire about it, do not stop,
and do not propose to fix it. Count it as `skipped by design`.

The books known to be Markdown-original are: none at present (the Markdown
originals, `jejune_doc_Rob_Burbea` and `jejune_doc_Four_Noble_Truths`, have a
converter that reads them with `MarkdownToDocument`).

A `no DockerContext` on a book that is not in this list is reported once, in
the summary, as a book to add to the list or a converter that was lost. It
does not stop the procedure. Any other skip reason is lost coverage, as above.

A `changed` may be an intended consequence of the change under test, or a
regression. Do not decide: show the user the difference per book (read its
`output_file`), and which rule or code path most plausibly explains it, with
the help of `ecosystem.repositories` (which repository is dirty or ahead).
Accepting it means the steward of the book updates its own repository: that is
never done here.

## Report

End with plain text, in this shape:

- the commit of this repository (`pdf-to-markdown` of
  `ecosystem.repositories`) with its `remote_relation` when it is not
  `in-sync`, and whether the tree is dirty (tell apart the
  user's changes from those the procedure caused: `uv run` may rewrite
  `uv.lock`; report it, never commit it);
- the commit of each book repository, with its `remote_relation` and `dirty`
  when they are not `in-sync` and clean, and the books cloned or aligned in
  `.jejune/tmp` (`preconditions`);
- one line per catalog entry: name, verdict, reason if skipped;
- a coverage line, e.g. `5 unchanged, 1 skipped by design (1 no DockerContext)`
  (add `n entries without verdict` if `coverage` lists any);
- the path of the verdict file (in `../jejune_catalog/Validations`);
- for each `changed` or error: the difference or the error, with the path of
  its `output_file` and of `out.txt`, then stop.

## Never

- Edit or push in `jejune_catalog` (the verdict file that the command writes in
  its `Validations` directory is its only change) or in any book repository.
- Make any commit, in `jejune_catalog` or in any repository.
- Read, print or copy `.jejune/` (it holds the access keys and the secrets)
  or any `*.access_keys` file. Do not set anything but `JEJUNE_ROOT_DIR`.
- Run other `jejune` commands (`ecosystem status`, `converters build`,
  `catalog sync`, `catalog check`...) as part of this procedure.
- Retry a failing step with other flags, or disable a plugin, to obtain a
  pass. Repairing the environment as the user approved is not that.
- Pipe a command whose exit status matters into `tail`, `head` or any command
  that replaces it: redirect its output to a file in the scratchpad directory
  (never inside a repository) and read the file.
- Edit `verdict.json` or the files next to it (the other verdict files of
  `Validations` included).
- Lengthen this file with progress notes: those go to `PROGRESS.md`.
