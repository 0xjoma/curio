# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.1] - 2026-03-07

### Changed
- Chat toggle button in `ui/reader.html` is now draggable: floating position persists across sessions via `localStorage`, position is clamped to the viewport on load, and `pointercancel` is handled for robustness. Default position moved above the nav bar.

### Fixed
- Removed a redundant comment from `src/curio.py` (code cleanup)

## [0.3.0] - 2026-03-07

### Added
- Background EPUB watcher in `server.py`: on startup the server scans the project root for `.epub` files and auto-parses any that do not yet have a `*_data/` directory, eliminating the need to run `curio.py` manually before books appear in the library
- `_epub_watcher_loop` async task polls for new `.epub` files every 15 seconds (configurable via `CURIO_SCAN_INTERVAL` environment variable)
- `_scan_and_parse_new_epubs` helper tracks permanently-failed EPUBs in `_failed_epubs` to avoid repeated parse attempts
- FastAPI `lifespan` context manager replaces the previous bare `FastAPI()` instantiation, managing watcher task startup and graceful cancellation on shutdown

## [0.2.1] - 2026-03-07

### Fixed
- LLM chat system prompt now includes the actual chapter title and uses "section" terminology for the spine index, preventing the LLM from confusing spine position with the book's own chapter numbering

## [0.2.0] - 2026-03-07

### Added
- Cover image detection and extraction in `curio.py`: supports `ITEM_COVER` type, EPUB3 `cover-image` property, EPUB2 OPF metadata, and name-based fallback
- `cover_image` field on `BookMetadata` dataclass (filename only, e.g. `"cover.jpg"`)
- Cover image display in the library view (`ui/library.html`) with `.book-cover` styling
- SVG `<image>` tag support during HTML processing — remaps both `xlink:href` and `href` attributes to local image paths
- `asyncio.to_thread` for Ollama model fetching in `server.py` to keep the event loop non-blocking

### Changed
- Refactored image extraction in `curio.py` to also capture items with `media_type` starting with `image/` (broader EPUB compatibility)
- Extracted `_sanitize_filename()`, `_detect_cover_image()`, and `_remap_image_src()` helpers from inline logic in `curio.py`
- Extracted `_get_book_and_chapter()` and `_fetch_ollama_models()` helpers in `server.py` to eliminate duplicated validation logic
- Image serving in `server.py` switched from `os.path.exists` guard to `try/except RuntimeError` pattern
- Cover metadata now passed to library template via `book.metadata.cover_image`
- Updated `CLAUDE.md` with pickle loading guide and `Book` dataclass attribute reference

## [0.1.2] - 2026-03-07

### Changed
- Moved `curio.py` and `server.py` from the project root into a `src/` subdirectory
- Updated `CLAUDE.md` and `README.md` to reflect new `src/` paths for all commands and architecture references

## [0.1.1] - 2026-03-06

### Changed
- Removed inline comments, section markers, and docstrings from `curio.py`, `server.py`, and `ui/reader.html` for cleaner source code

## [0.1.0] - 2026-03-06

### Added
- Initial public MVP
- EPUB parsing via `ebooklib` with BeautifulSoup HTML cleaning
- Structured `Book`, `BookMetadata`, `ChapterContent`, and `TOCEntry` dataclasses
- Pickle-based book serialization into `<name>_data/` directories with extracted images
- FastAPI web server (`server.py`) with library view and chapter reader
- LRU-cached book loading (`maxsize=10`)
- Jinja2 templates for library (`ui/library.html`) and reader (`ui/reader.html`)
- Integrated Ollama chat panel in reader view
- `uv`-based project setup targeting Python 3.10+

[Unreleased]: https://github.com/0xjoma/curio/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/0xjoma/curio/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/0xjoma/curio/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/0xjoma/curio/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/0xjoma/curio/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/0xjoma/curio/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/0xjoma/curio/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/0xjoma/curio/releases/tag/v0.1.0
