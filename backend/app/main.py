import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import answering, auth, chunking, embeddings, extraction, llm, store

MAX_BYTES = 20 * 1024 * 1024
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
app = FastAPI(title="ResearchBrief")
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


@app.post("/api/documents")
async def upload(file: UploadFile = File(...), user: str = Depends(auth.current_user)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than the 20 MB limit.")
    try:
        pages = extraction.extract(data, file.filename or "")
    except extraction.UnsupportedType as e:
        raise HTTPException(415, str(e))
    except extraction.ExtractionError as e:
        raise HTTPException(422, str(e))
    doc = {"id": uuid.uuid4().hex, "owner": user, "filename": (file.filename or "document")[:200],
           "pages": pages, "chunks": chunking.chunk_pages(pages), "summary": None}
    store.save(doc)  # only extracted text is kept; the original upload is discarded
    if embeddings.available():
        store.save_vectors(doc["id"], embeddings.embed([c["text"] for c in doc["chunks"]]))
    return store.public(doc)


@app.get("/api/documents")
def list_documents(user: str = Depends(auth.current_user)):
    return [store.public(d) for d in store.all_docs(user)]


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str, user: str = Depends(auth.current_user)):
    try:
        store.delete(doc_id, user)
    except KeyError:
        raise HTTPException(404, "Document not found.")
    return {"deleted": True}


@app.get("/api/documents/{doc_id}/pages/{page}")
def get_page(doc_id: str, page: int, user: str = Depends(auth.current_user)):
    p = next((p for p in _doc(doc_id, user)["pages"] if p["page"] == page), None)
    if not p:
        raise HTTPException(404, "Page not found.")
    return p


@app.get("/api/documents/{doc_id}/summary")
def summary(doc_id: str, user: str = Depends(auth.current_user)):
    doc = _doc(doc_id, user)
    if not doc.get("summary"):
        doc["summary"] = answering.summarize(doc)
        store.save(doc)
    return doc["summary"]


@app.post("/api/documents/{doc_id}/questions")
def ask(doc_id: str, q: Question, user: str = Depends(auth.current_user)):
    return answering.answer(_doc(doc_id, user), q.question, store.load_vectors(doc_id))
