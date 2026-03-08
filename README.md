# Curio

A self-hosted EPUB reader with an integrated LLM chat panel — read books chapter by chapter and discuss them with a local Ollama model as you go.

## Features

- **Auto-detect EPUBs** — drop `.epub` files into the project root and Curio parses them automatically (background watcher, configurable interval)
- **Chapter-by-chapter reader** with collapsible TOC sidebar and keyboard navigation
- **Ollama chat panel** — streaming responses, draggable/resizable, context-aware (knows which chapter you're reading)
- **Bookmarks** saved per-book in localStorage
- **Cover image extraction** and display in the library grid
- **Responsive layout** for desktop and tablet

## Quick Start

**Prerequisites:** [uv](https://docs.astral.sh/uv/) (Python package manager) and [Ollama](https://ollama.com/) (for chat)

```bash
# Install dependencies
uv sync

# Option A: drop an EPUB into the project root, then start the server — it auto-parses
uv run src/server.py

# Option B: parse manually first
uv run src/curio.py <file.epub>
uv run src/server.py
```

Open [http://127.0.0.1:8123](http://127.0.0.1:8123) to browse your library.

To remove a book, delete its `<book>_data/` folder.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Ollama API endpoint |
| `CURIO_SCAN_INTERVAL` | `15` (seconds) | How often to scan for new EPUBs |

## Architecture

Two-file core:

- **`src/curio.py`** — CLI tool and library. Parses EPUBs via `ebooklib`, cleans HTML with BeautifulSoup, extracts images, and serializes the result as a pickle.
- **`src/server.py`** — FastAPI server. Scans for parsed books, serves the library and reader views, proxies Ollama chat with chapter context injected.
- **`ui/`** — Jinja2 templates (`library.html`, `reader.html`)

**Data flow:**

```
EPUB file → curio.py → <book>_data/book.pkl + images/ → server.py → browser
```

## License

MIT
