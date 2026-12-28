---
name: bump-pdf-to-markdown-version-number
description: Bump the version of pdf-to-markdown that each book of the jejune
  catalog locks (Convert/uv.lock), but only for the books whose conversion does
  not change with the new version, then validate the locked versions. Use when
  asked to bump, upgrade or update the pdf-to-markdown version of the books.
---

# Bump the version of pdf-to-markdown locked by the books

A book locks the version of pdf-to-markdown that its converter uses in
`Convert/uv.lock`. The lock moves to the new version only for a book whose
conversion does not change with it: a book whose result changes needs its
steward, who accepts (or rejects) the difference, so it is left alone.

## Prerequisites

Stop and report when one does not hold:

- `JEJUNE_ROOT_DIR` is set (it is the directory that holds the repositories,
  `..` of this repository) and `../jejune_catalog` exists.
- This repository is committed and pushed: `git status` is clean and the branch
  is in sync with its remote. `uv lock` resolves pdf-to-markdown from GitHub,
  while the conversion below uses the local checkout: they must be the same
  commit.
- `uv run --extra dev pytest` passes, from the root of this repository.

## The books

The books are the `documents` of `../jejune_catalog/catalog.yaml` and, when the
file exists, of `../jejune_catalog/catalog-private.yaml`. For each entry `name`,
the clone to work in is the repository that the Document entry `name` of
`jejune ecosystem status` designates (located in `JEJUNE_ROOT_DIR`). Fail
early: when that command fails, or does not list a book of the catalogs, or its
clone does not exist, stop the whole procedure and report it (something else is
off, and it is probably related).

## The loop

For each book, in the order of the catalogs, from its clone (the shell state
does not persist: `cd` in each command line):

1. Is the bump needed? The lock of the book names the commit of pdf-to-markdown
   that it locks, in the line of `Convert/uv.lock` that ends with
   `pdf-to-markdown.git#<commit>"`. When that commit is the one of this
   repository (`git rev-parse HEAD`), the book was already bumped: record it as
   `already current` and go on with the next book, with no build and no
   conversion (nothing would change: the lock is already on this version).
   Otherwise (another commit, or no such line) go on:

2. Before it is converted, `git status --porcelain -- result_data` (from the
   clone) must be empty. A clone with uncommitted changes there is reported and
   left out (it counts as a book that stops the validation): the comparison of
   the next step could not tell them from the conversion. Go on with the next
   book.

3. Convert it with the local pdf-to-markdown, into its `result_data`:

   ```sh
   cd <clone> && export CONVERT_DOC_DIR=. \
     && jejune convert build --local-pdf-to-markdown --no-cache \
     && jejune convert run --profile annotated --profile clean \
     --local-pdf-to-markdown --output-dir result_data/
   ```

   `--local-pdf-to-markdown` is deliberate: this is the stage before the
   version is bumped, and the first thing to assert is that the local
   pdf-to-markdown converts the book smoothly. `CONVERT_DOC_DIR` is the clone
   itself (`jejune convert` only exists for it): it is set on the command line,
   whatever the configuration of the clone says (the `.jejune/` directory is
   never read, see below).

4. `git status --porcelain -- result_data` (from the clone):
   - **a file changed** (modified, deleted or new): the new version changes the
     conversion of this book. Do not touch it, do not restore the files (they
     are the difference that the steward reviews), record the book as
     `changed` and go on with the next one.
   - **nothing changed**: bump its lock, in the `Convert` directory of the
     clone:

     ```sh
     cd <clone>/Convert && uv lock --upgrade-package pdf-to-markdown
     ```

     Record the book as `bumped` (the lock moved) or `already current` (it
     did not: e.g. the lock names a branch or a tag of the same commit).

A book without `DockerContext` has no converter: record it as `skipped` with
the reason, and go on: a skipped book is no obstacle to the validation. A build
or a run that fails is recorded as `failed` with its output, and the loop goes
on. A `uv lock` that fails is recorded as `failed` too.

## The validation

The validation runs unless a book stops it: a book is `failed` (its conversion
did not run successfully, or its `uv lock` failed), or `changed` (git status
reports a change in `result_data`), or was left out because its `result_data`
was dirty. A book that is `skipped`, `bumped` or `already current` stops
nothing. The locked versions are validated (no `--local-pdf-to-markdown`: the
point is to test the new locks), from `../jejune_catalog`, with the time of the
run in the name of the file, which goes in its `Validations` directory:

```sh
cd ../jejune_catalog && JEJUNE_ROOT_DIR=.. jejune --no-next-steps \
  converters validate \
  --json-file Validations/<year>_<month>_<day>_<hour>H<minute>-_verdict.json \
  > <scratchpad>/out.txt 2>&1
```

Run it in the background, as the skill `validate-converters` does, and read its
verdict file the same way (`result`, `documents[].outcome`, `coverage`). All
documents `unchanged` is the success; anything else is reported with the same
details as in that skill.

Otherwise, no validation: say which books stopped it, and why.

## Report

End with plain text:

- the commit of pdf-to-markdown that the locks were bumped to (`git log -1` of
  this repository);
- one line per book: name, `bumped` / `already current` / `changed` / `skipped`
  / `failed` / `left out`, and for `changed` the files of `result_data` that
  differ (the clone stays dirty: it is the steward's to review and commit);
- the verdict of the validation, or why it was not run;
- the files that the steward commits, per book (`Convert/uv.lock`), with the
  message `pdf-to-markdown version bump`.

## Never

- Make any commit, or push, in any repository.
- Edit any file of a book but `Convert/uv.lock` (and the files that the
  conversion writes in `result_data`).
- Restore or delete a file of `result_data` that the conversion changed.
- Read, print or copy `.jejune/` (it holds the access keys and the secrets,
  its `env-config` included) or any `*.access_keys` file.
- Run `docker system prune` (the user does): when the output holds `no space
  left on device`, tell the user to run it, then restart.
- Run other `jejune` commands than those above.
- Pipe a command whose exit status matters into `tail`, `head` or any command
  that replaces it: redirect its output to a file of the scratchpad directory.
