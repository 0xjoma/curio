# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Response Philosophy

Before you respond, think of what I actually need, not just what I asked. Then give me the best possible answer and tell me what follow up questions I should ask to go deeper.

## Project Overview

Curio is a self-hosted EPUB reader web app. It parses EPUB files into structured data and serves them via a FastAPI web interface for chapter-by-chapter reading, designed for easy copy-paste into LLMs.

## Environment Notes

- Always use `uv run python` instead of `python` or `python3` for any Python commands (e.g., `uv run python -c "..."`).
- Use `uv run` to execute Python scripts, which handles the virtualenv automatically.

## Commands

```bash
# Install dependencies (uses uv, Python 3.10+)
uv sync

# Parse an EPUB file into structured data
uv run src/curio.py <file.epub>

# Start the web server at http://127.0.0.1:8123
uv run src/server.py
```

## Architecture

Two-file architecture with no tests:

- **`src/curio.py`** — CLI tool and core library. Parses EPUB files using `ebooklib`, cleans HTML with BeautifulSoup, extracts images, and serializes the result as a pickle (`book.pkl`) into a `<name>_data/` directory. Defines all data models: `Book`, `BookMetadata`, `ChapterContent`, `TOCEntry`.
- **`src/server.py`** — FastAPI web server. Scans the current directory for `*_data/` folders containing `book.pkl` files, serves a library view and a chapter reader. Imports data models from `curio`. Uses Jinja2 templates from `ui/`.
- **`ui/`** — `library.html` (book listing) and `reader.html` (chapter reading view).

### Data Flow

1. `curio.py <book.epub>` → creates `<book>_data/` with `book.pkl` (pickled `Book` dataclass) and `images/`
2. `server.py` scans for `*_data/` dirs → loads pickles with LRU cache → serves via FastAPI on port 8123

### Key Details

- Book data is cached in memory with `@lru_cache(maxsize=10)`
- Images are served through a dedicated route that resolves relative `src="images/..."` paths from chapter HTML
- The `.gitignore` excludes `*_data/` directories and `*.epub` files — book data is local-only

### Loading pickled Book objects

The `book.pkl` files use Python's pickle format. Because `curio.py` runs as `__main__`, the dataclasses are stored under that module. To load a pickle outside of `curio.py`, you must patch `sys.modules['__main__']` with the classes:

```python
import sys, pickle
sys.path.insert(0, 'src')
import curio
sys.modules['__main__'].Book = curio.Book
sys.modules['__main__'].BookMetadata = curio.BookMetadata
sys.modules['__main__'].ChapterContent = curio.ChapterContent
sys.modules['__main__'].TOCEntry = curio.TOCEntry
with open('<name>_data/book.pkl', 'rb') as f:
    book = pickle.load(f)
```

### Book dataclass attributes

- `book.metadata` — `BookMetadata` (title, authors, cover_image, etc.)
- `book.spine` — `list[ChapterContent]` (ordered chapters, each has `.id`, `.href`, `.title`, `.content`, `.text`)
- `book.toc` — `list[TOCEntry]` (table of contents)
- `book.images` — `dict` (image map)
- `book.source_file` — `str`
- `book.processed_at` — `str`
- `book.version` — `str`

## Git / Versioning

- Main branch: `main`
- Remote: `https://github.com/0xjoma/curio.git`
- Versioning: SemVer. Current version tracked in `pyproject.toml`.
- Changelog: `CHANGELOG.md` follows Keep a Changelog format.
- **GitHub releases:** Use `op plugin run -- gh release create v0.X.0 --title "..." --notes "..."` — `gh` is aliased to `op plugin run -- gh`; `op run -- gh` does **not** work. MCP GitHub tools have no `create_release` endpoint.
