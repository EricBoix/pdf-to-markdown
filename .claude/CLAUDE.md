#

## Other sources of information

@../docs/design_positional_referencing.md

## Code Style & Tooling

### black (python formatter)

black is not a project dependency and not on the shell PATH. It is provided
through PYTHONPATH by the VS Code Black Formatter extension.

- After modifying any Python file, run `uv run python -m black <file>` before
  considering the change complete.
- If PYTHONPATH does not hold the extension, set it inline for that command
  (the shell state does not persist, so never rely on `export`):

  ```bash
  PYTHONPATH=$(ls -d \
    ~/.vscode/extensions/ms-python.black-formatter-*/bundled/libs \
    | tail -1) uv run python -m black <file>
  ```

- Never run a bare `black` or `uv run black`, and never add black as a
  dependency: a second version would reformat the output of the IDE's one.
- Never reformat by hand: the options come from `[tool.black]` in
  `pyproject.toml`.

### Markdown

When the markdownlint extension (`davidanson.vscode-markdownlint`) is
recommended in `.vscode/extensions.json`, lint every Markdown file written or
modified with `npx markdownlint-cli2 <file>.md`.
