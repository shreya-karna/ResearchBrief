import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import answering, auth, chunking, embeddings, extraction, llm, store

MAX_BYTES = 20 * 1024 * 1024
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
app = FastAPI(title="ResearchBrief")

_AUTH_PATHS = {"/api/auth/register", "/api/auth/login"}
_AUTH_WINDOW_SECONDS = 15 * 60
_AUTH_MAX_REQUESTS = 10
_auth_attempts: dict[tuple[str, str], list[float]] = {}


@app.middleware("http")
async def limit_auth_requests(request: Request, call_next):
    if request.method == "POST" and request.url.path in _AUTH_PATHS:
        now = time.monotonic()
        address = request.client.host if request.client else "unknown"
        key = (address, request.url.path)
        recent = [
            attempt for attempt in _auth_attempts.get(key, [])
            if now - attempt < _AUTH_WINDOW_SECONDS
        ]
        if len(recent) >= _AUTH_MAX_REQUESTS:
            retry_after = max(1, int(_AUTH_WINDOW_SECONDS - (now - recent[0])))
            _auth_attempts[key] = recent
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many authentication attempts. Try again later."},
                headers={"Retry-After": str(retry_after)},
            )
        recent.append(now)
        _auth_attempts[key] = recent

        if len(_auth_attempts) > 10000:
            _auth_attempts.clear()

    return await call_next(request)


if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Creds(BaseModel):
    name: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=200)


def _doc(doc_id: str, user: str) -> dict:
    try:
        return store.get(doc_id, user)
    except KeyError:
        raise HTTPException(404, "Document not found.")


@app.get("/")
def index():
    f = DIST / "index.html"
    if not f.exists():
        raise HTTPException(503, "Frontend not built. Run: cd frontend && npm install && npm run build")
    return FileResponse(f)


@app.get("/api/status")
def status():
    return {"llm": llm.available(), "semantic": embeddings.available()}


@app.post("/api/auth/register")
def register(c: Creds):
    auth.register(c.name, c.password)
    return {"ok": True}


@app.post("/api/auth/login")
def login(c: Creds):
    return {"token": auth.login(c.name, c.password)}


@app.post("/api/auth/logout")
def logout(authorization: str = Header(default="")):
    auth.logout(authorization)
    return {"ok": True}


@app.post("/api/documents")
async def upload(file: UploadFile = File(...), user: str = Depends(auth.current_user)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than the 20 MB limit.")
    try:
        pages = extraction.extract(data, file.filename or "")
    except extraction.UnsupportedType as error:
        raise HTTPException(415, str(error))
    except extraction.ExtractionError as error:
        raise HTTPException(422, str(error))

    doc = {
        "id": uuid.uuid4().hex,
        "owner": user,
        "filename": (file.filename or "document")[:200],
        "pages": pages,
        "chunks": chunking.chunk_pages(pages),
        "summary": None,
    }
    store.save(doc)
    if embeddings.available():
        store.save_vectors(doc["id"], embeddings.embed([chunk["text"] for chunk in doc["chunks"]]))
    return store.public(doc)


@app.get("/api/documents")
def list_documents(user: str = Depends(auth.current_user)):
    return [store.public(document) for document in store.all_docs(user)]


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str, user: str = Depends(auth.current_user)):
    try:
        store.delete(doc_id, user)
    except KeyError:
        raise HTTPException(404, "Document not found.")
    return {"deleted": True}


@app.get("/api/documents/{doc_id}/pages/{page}")
def get_page(doc_id: str, page: int, user: str = Depends(auth.current_user)):
    page_data = next(
        (item for item in _doc(doc_id, user)["pages"] if item["page"] == page),
        None,
    )
    if not page_data:
        raise HTTPException(404, "Page not found.")
    return page_data


@app.get("/api/documents/{doc_id}/summary")
def summary(doc_id: str, user: str = Depends(auth.current_user)):
    document = _doc(doc_id, user)
    if not document.get("summary"):
        document["summary"] = answering.summarize(document)
        store.save(document)
    return document["summary"]


@app.post("/api/documents/{doc_id}/questions")
def ask(doc_id: str, question: Question, user: str = Depends(auth.current_user)):
    return answering.answer(_doc(doc_id, user), question.question, store.load_vectors(doc_id))
