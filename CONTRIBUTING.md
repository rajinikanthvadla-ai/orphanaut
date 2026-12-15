# Contributing to Orphanaut

Thank you for your interest in contributing! Orphanaut is an educational tool to help students find and clean up billable AWS resources.

## Getting Started

1. Fork the repository and clone it locally.
2. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # macOS/Linux
   .venv\Scripts\activate      # Windows
   ```
3. Install development dependencies:
   ```bash
   pip install -e ".[dev]"
   ```
4. Run the app:
   ```bash
   orphanaut
   # or
   python -m orphanaut
   ```

## Development

- **Lint:** `ruff check src tests`
- **Test:** `pytest -v`
- **Build locally:** `pyinstaller orphanaut.spec --noconfirm`

## Release dependencies

The installers are built from `requirements-build.txt`, a hash-pinned lock of every
dependency (installed with `pip install --require-hashes`). CI runs `pip-audit` against it.
After changing dependencies in `pyproject.toml`, regenerate it from scratch (uv reuses old
pins if the file exists):

```bash
rm requirements-build.txt
uv pip compile pyproject.toml --extra dev --universal --python-version 3.11 \
  --generate-hashes -o requirements-build.txt
```

Every release also publishes `SHA256SUMS.txt` (checked by the in-app updater) and a build
provenance attestation: `gh attestation verify <file> -R rajinikanthvadla-ai/orphanaut`.

## Adding a New Resource Scanner

1. Create a scanner in `src/orphanaut/scanners/` extending `BaseScanner`.
2. Register it in `src/orphanaut/scanners/registry.py`.
3. Add a delete handler in `src/orphanaut/actions/deleter.py` if deletion should be supported.
4. Add tests where practical.

## Pull Requests

- Keep changes focused and well-described.
- Ensure CI passes (`ruff` + `pytest`).
- Do not commit AWS credentials or `.env` files.

## Code of Conduct

Be respectful and constructive. This project is used in educational settings.
