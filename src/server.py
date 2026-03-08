import asyncio
import contextlib
import json
import logging
import os
import pickle
import urllib.request
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from curio import Book, process_epub, save_to_pickle

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

logger = logging.getLogger("curio.watcher")
SCAN_INTERVAL_SECONDS = int(os.environ.get("CURIO_SCAN_INTERVAL", "15"))
_failed_epubs: set[str] = set()


def _scan_and_parse_new_epubs() -> list[str]:
    newly_parsed = []
    for filename in os.listdir(BASE_DIR):
        if not filename.lower().endswith(".epub"):
            continue
        name = os.path.splitext(filename)[0]
        data_dir = os.path.join(BASE_DIR, f"{name}_data")
        pkl_path = os.path.join(data_dir, "book.pkl")
        if os.path.exists(pkl_path) or filename in _failed_epubs:
            continue
        epub_path = os.path.join(BASE_DIR, filename)
        try:
            logger.info("Detected new EPUB: %s — parsing...", filename)
            book = process_epub(epub_path, data_dir)
            save_to_pickle(book, data_dir)
            newly_parsed.append(f"{name}_data")
            logger.info("Successfully parsed: %s", filename)
        except Exception:
            _failed_epubs.add(filename)
            logger.exception("Failed to parse EPUB: %s (skipping permanently)", filename)
    return newly_parsed


async def _epub_watcher_loop():
    while True:
        await asyncio.sleep(SCAN_INTERVAL_SECONDS)
        newly_parsed = await asyncio.to_thread(_scan_and_parse_new_epubs)
        if newly_parsed:
            logger.info("Added %d new book(s) to library: %s", len(newly_parsed), ", ".join(newly_parsed))


@asynccontextmanager
async def lifespan(app):
    newly_parsed = await asyncio.to_thread(_scan_and_parse_new_epubs)
    if newly_parsed:
        logger.info("Startup scan parsed %d book(s): %s", len(newly_parsed), ", ".join(newly_parsed))
    watcher_task = asyncio.create_task(_epub_watcher_loop())
    yield
    watcher_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await watcher_task


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
OLLAMA_BASE = os.environ.get("OLLAMA_URL", "http://localhost:11434")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "ui"))


@lru_cache(maxsize=10)
def load_book_cached(folder_name: str) -> Book | None:
    file_path = os.path.join(BASE_DIR, folder_name, "book.pkl")
    try:
        with open(file_path, "rb") as f:
            book = pickle.load(f)
        return book
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"Error loading book {folder_name}: {e}")
        return None


@app.get("/", response_class=HTMLResponse)
async def library_view(request: Request):
    books = []

    for item in os.listdir(BASE_DIR):
        if item.endswith("_data") and os.path.isdir(os.path.join(BASE_DIR, item)):
            book = load_book_cached(item)
            if book:
                books.append(
                    {
                        "id": item,
                        "title": book.metadata.title,
                        "author": ", ".join(book.metadata.authors),
                        "chapters": len(book.spine),
                        "cover": book.metadata.cover_image,
                    }
                )

    return templates.TemplateResponse("library.html", {"request": request, "books": books})


@app.get("/read/{book_id}", response_class=HTMLResponse)
async def redirect_to_first_chapter(request: Request, book_id: str):
    return await read_chapter(request=request, book_id=book_id, chapter_index=0)


def _get_book_and_chapter(book_id: str, chapter_index: int):
    book = load_book_cached(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    if chapter_index < 0 or chapter_index >= len(book.spine):
        raise HTTPException(status_code=404, detail="Chapter not found")
    return book, book.spine[chapter_index]


@app.get("/read/{book_id}/{chapter_index}", response_class=HTMLResponse)
async def read_chapter(request: Request, book_id: str, chapter_index: int):
    book, current_chapter = _get_book_and_chapter(book_id, chapter_index)

    prev_idx = chapter_index - 1 if chapter_index > 0 else None
    next_idx = chapter_index + 1 if chapter_index < len(book.spine) - 1 else None

    return templates.TemplateResponse(
        "reader.html",
        {
            "request": request,
            "book": book,
            "current_chapter": current_chapter,
            "chapter_index": chapter_index,
            "book_id": book_id,
            "prev_idx": prev_idx,
            "next_idx": next_idx,
        },
    )


@app.get("/read/{book_id}/images/{image_name}")
async def serve_image(book_id: str, image_name: str):
    safe_book_id = os.path.basename(book_id)
    safe_image_name = os.path.basename(image_name)

    img_path = os.path.join(BASE_DIR, safe_book_id, "images", safe_image_name)
    try:
        return FileResponse(img_path)
    except RuntimeError as err:
        raise HTTPException(status_code=404, detail="Image not found") from err


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    book_id: str
    chapter_index: int


def _fetch_ollama_models():
    req = urllib.request.Request(f"{OLLAMA_BASE}/api/tags")
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read())
    return {"models": [m["name"] for m in data.get("models", [])]}


@app.get("/api/ollama/models")
async def ollama_models():
    try:
        return await asyncio.to_thread(_fetch_ollama_models)
    except Exception as e:
        return {"models": [], "error": str(e)}


@app.post("/api/ollama/chat")
async def ollama_chat(body: ChatRequest):
    book, chapter = _get_book_and_chapter(body.book_id, body.chapter_index)
    chapter_text = chapter.text
    if len(chapter_text) > 8000:
        chapter_text = chapter_text[:8000] + "\n\n[Text truncated...]"

    system_msg = {
        "role": "system",
        "content": (
            f'You are a helpful reading assistant. The user is reading "{book.metadata.title}" '
            f"by {', '.join(book.metadata.authors)}. They are currently reading the section titled "
            f'"{chapter.title}" (section {body.chapter_index + 1} of {len(book.spine)}).\n\n'
            f"Current chapter/section text:\n{chapter_text}"
        ),
    }

    messages = [system_msg] + [{"role": m.role, "content": m.content} for m in body.messages]

    def stream():
        payload = json.dumps({"model": body.model, "messages": messages, "stream": True}).encode()
        req = urllib.request.Request(
            f"{OLLAMA_BASE}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                thinking = False
                while True:
                    line = resp.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    chunk = json.loads(line)
                    msg = chunk.get("message", {})
                    token = msg.get("content", "")
                    thinking_token = chunk.get("thinking", "")
                    if thinking_token:
                        if not thinking:
                            thinking = True
                            yield f"data: {json.dumps({'status': 'thinking'})}\n\n"
                        else:
                            yield ": heartbeat\n\n"
                    if token:
                        if thinking:
                            thinking = False
                            yield f"data: {json.dumps({'status': 'responding'})}\n\n"
                        yield f"data: {json.dumps({'token': token})}\n\n"
                    if chunk.get("done"):
                        yield "data: [DONE]\n\n"
                        return
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    import uvicorn

    print("Starting server at http://127.0.0.1:8123")
    uvicorn.run(app, host="127.0.0.1", port=8123)
