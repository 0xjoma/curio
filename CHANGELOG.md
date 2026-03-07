# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/0xjoma/curio/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/0xjoma/curio/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/0xjoma/curio/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/0xjoma/curio/releases/tag/v0.1.0
