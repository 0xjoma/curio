import os
import pickle
import shutil
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
from urllib.parse import unquote

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup, Comment


def _sanitize_filename(name: str) -> str:
    return "".join(c for c in name if c.isalpha() or c.isdigit() or c in '._-').strip()


def _detect_cover_image(book, image_map, extracted_covers):
    # extracted_covers: list of (item_type, safe_fname) found during extraction
    for item_type, safe_fname in extracted_covers:
        if item_type == ebooklib.ITEM_COVER:
            return safe_fname
    for item_type, safe_fname in extracted_covers:
        if item_type != ebooklib.ITEM_COVER:
            return safe_fname
    # EPUB2: cover via OPF metadata
    cover_meta = book.get_metadata('OPF', 'cover')
    if cover_meta:
        cover_id = (cover_meta[0][1] or {}).get('content', '')
        cover_item = book.get_item_with_id(cover_id)
        if cover_item and cover_item.get_name() in image_map:
            return os.path.basename(image_map[cover_item.get_name()])
    # Fallback: any image with "cover" in its name
    for key, val in image_map.items():
        if 'cover' in key.lower():
            return os.path.basename(val)
    return None


def _remap_image_src(tag, attrs, image_map):
    for attr in attrs:
        src = tag.get(attr, '')
        if not src:
            continue
        src_decoded = unquote(src)
        filename = os.path.basename(src_decoded)
        if src_decoded in image_map:
            tag[attr] = image_map[src_decoded]
        elif filename in image_map:
            tag[attr] = image_map[filename]

@dataclass
class ChapterContent:
    id: str
    href: str
    title: str
    content: str
    text: str
    order: int


@dataclass
class TOCEntry:
    title: str
    href: str
    file_href: str
    anchor: str
    children: List['TOCEntry'] = field(default_factory=list)


@dataclass
class BookMetadata:
    title: str
    language: str
    authors: List[str] = field(default_factory=list)
    description: Optional[str] = None
    publisher: Optional[str] = None
    date: Optional[str] = None
    identifiers: List[str] = field(default_factory=list)
    subjects: List[str] = field(default_factory=list)
    cover_image: Optional[str] = None  # filename only, e.g. "cover.jpg"


@dataclass
class Book:
    metadata: BookMetadata
    spine: List[ChapterContent]
    toc: List[TOCEntry]
    images: Dict[str, str]
    source_file: str
    processed_at: str
    version: str = "3.0"


def clean_html_content(soup: BeautifulSoup) -> BeautifulSoup:
    for tag in soup(['script', 'style', 'iframe', 'video', 'nav', 'form', 'button']):
        tag.decompose()

    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    for tag in soup.find_all('input'):
        tag.decompose()

    return soup


def extract_plain_text(soup: BeautifulSoup) -> str:
    return ' '.join(soup.get_text(separator=' ').split())


def parse_toc_recursive(toc_list, depth=0) -> List[TOCEntry]:
    result = []

    for item in toc_list:
        if isinstance(item, tuple):
            section, children = item
            entry = TOCEntry(
                title=section.title,
                href=section.href,
                file_href=section.href.split('#')[0],
                anchor=section.href.split('#')[1] if '#' in section.href else "",
                children=parse_toc_recursive(children, depth + 1)
            )
            result.append(entry)
        elif isinstance(item, (epub.Link, epub.Section)):
            # Note: ebooklib sometimes returns direct Section objects without children
            result.append(TOCEntry(
                title=item.title,
                href=item.href,
                file_href=item.href.split('#')[0],
                anchor=item.href.split('#')[1] if '#' in item.href else ""
            ))

    return result


def _normalize_toc_hrefs(entries, spine_lookup):
    for entry in entries:
        basename = os.path.basename(entry.file_href)
        if basename in spine_lookup:
            canonical = spine_lookup[basename]
            entry.file_href = canonical
            entry.href = canonical + ('#' + entry.anchor if entry.anchor else '')
        if entry.children:
            _normalize_toc_hrefs(entry.children, spine_lookup)


def get_fallback_toc(book_obj) -> List[TOCEntry]:
    toc = []
    for item in book_obj.get_items():
        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            name = item.get_name()
            title = name.replace('.html', '').replace('.xhtml', '').replace('_', ' ').title()
            toc.append(TOCEntry(title=title, href=name, file_href=name, anchor=""))
    return toc


def extract_metadata_robust(book_obj) -> BookMetadata:
    def get_list(key):
        data = book_obj.get_metadata('DC', key)
        return [x[0] for x in data] if data else []

    def get_one(key):
        data = book_obj.get_metadata('DC', key)
        return data[0][0] if data else None

    return BookMetadata(
        title=get_one('title') or "Untitled",
        language=get_one('language') or "en",
        authors=get_list('creator'),
        description=get_one('description'),
        publisher=get_one('publisher'),
        date=get_one('date'),
        identifiers=get_list('identifier'),
        subjects=get_list('subject')
    )


def process_epub(epub_path: str, output_dir: str) -> Book:
    print(f"Loading {epub_path}...")
    book = epub.read_epub(epub_path)

    metadata = extract_metadata_robust(book)

    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    images_dir = os.path.join(output_dir, 'images')
    os.makedirs(images_dir, exist_ok=True)

    print("Extracting images...")
    image_map = {}
    cover_candidates = []

    for item in book.get_items():
        item_type = item.get_type()
        is_image = (item_type in (ebooklib.ITEM_IMAGE, ebooklib.ITEM_COVER)
                    or (getattr(item, 'media_type', '') or '').startswith('image/'))
        if is_image:
            item_name = item.get_name()
            original_fname = os.path.basename(item_name)
            safe_fname = _sanitize_filename(original_fname)
            local_path = os.path.join(images_dir, safe_fname)
            with open(local_path, 'wb') as f:
                f.write(item.get_content())
            rel_path = f"images/{safe_fname}"
            image_map[item_name] = rel_path
            image_map[original_fname] = rel_path
            if item_type == ebooklib.ITEM_COVER:
                cover_candidates.append((item_type, safe_fname))
            else:
                props = getattr(item, 'properties', []) or []
                if 'cover-image' in props:
                    cover_candidates.append((item_type, safe_fname))

    metadata.cover_image = _detect_cover_image(book, image_map, cover_candidates)

    print("Parsing Table of Contents...")
    toc_structure = parse_toc_recursive(book.toc)
    if not toc_structure:
        print("Warning: Empty TOC, building fallback from Spine...")
        toc_structure = get_fallback_toc(book)

    print("Processing chapters...")
    spine_chapters = []

    for i, spine_item in enumerate(book.spine):
        item_id, linear = spine_item
        item = book.get_item_with_id(item_id)

        if not item:
            continue

        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            raw_content = item.get_content().decode('utf-8', errors='ignore')
            soup = BeautifulSoup(raw_content, 'html.parser')

            for tag in soup.find_all(['img', 'image']):
                attrs = ('xlink:href', 'href') if tag.name == 'image' else ('src',)
                _remap_image_src(tag, attrs, image_map)

            soup = clean_html_content(soup)

            body = soup.find('body')
            if body:
                final_html = "".join(str(x) for x in body.contents)
            else:
                final_html = str(soup)

            chapter = ChapterContent(
                id=item_id,
                href=item.get_name(),
                title=f"Section {i+1}",
                content=final_html,
                text=extract_plain_text(soup),
                order=i
            )
            spine_chapters.append(chapter)

    spine_href_by_basename = {}
    for ch in spine_chapters:
        spine_href_by_basename[os.path.basename(ch.href)] = ch.href

    _normalize_toc_hrefs(toc_structure, spine_href_by_basename)

    final_book = Book(
        metadata=metadata,
        spine=spine_chapters,
        toc=toc_structure,
        images=image_map,
        source_file=os.path.basename(epub_path),
        processed_at=datetime.now().isoformat()
    )

    return final_book


def save_to_pickle(book: Book, output_dir: str):
    p_path = os.path.join(output_dir, 'book.pkl')
    with open(p_path, 'wb') as f:
        pickle.dump(book, f)
    print(f"Saved structured data to {p_path}")


if __name__ == "__main__":

    import sys
    if len(sys.argv) < 2:
        print("Usage: python curio.py <file.epub>")
        sys.exit(1)

    epub_file = sys.argv[1]
    assert os.path.exists(epub_file), "File not found."
    out_dir = os.path.splitext(epub_file)[0] + "_data"

    book_obj = process_epub(epub_file, out_dir)
    save_to_pickle(book_obj, out_dir)
    print("\n--- Summary ---")
    print(f"Title: {book_obj.metadata.title}")
    print(f"Authors: {', '.join(book_obj.metadata.authors)}")
    print(f"Physical Files (Spine): {len(book_obj.spine)}")
    print(f"TOC Root Items: {len(book_obj.toc)}")
    print(f"Images extracted: {len(book_obj.images)}")
