# Curio

A self-hosted EPUB reader for reading books chapter by chapter alongside an LLM.

## How it works

Parse an EPUB into local structured data, then run the web server to browse your library and read. Each chapter view includes a chat panel connected to a local Ollama model so you can discuss the text as you read.

## Usage

Requires [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/) (for chat).

```bash
# Parse an EPUB (creates <book>_data/ in the current directory)
uv run src/curio.py <file.epub>

# Start the reader at http://127.0.0.1:8123
uv run src/server.py
```

Add books by parsing more EPUBs. Remove them by deleting the `<book>_data/` folder.

## License

MIT
