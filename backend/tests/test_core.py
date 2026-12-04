import io
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import answering, auth, chunking, embeddings, retrieval
from app.main import app

PAGES = [{"page": 1, "text": "Unemployment rose to 12 percent in 2023. Youth were hit hardest."},
         {"page": 2, "text": "Remittances account for a large share of household income. Inflation stayed near 6 percent."}]


def make_client():
    c = TestClient(app)
    cred = {"name": "u" + uuid.uuid4().hex[:8], "password": "password123"}
    c.post("/api/auth/register", json=cred)
    c.headers["Authorization"] = "Bearer " + c.post("/api/auth/login", json=cred).json()["token"]
    return c


@pytest.fixture
def client():
    return make_client()


def test_chunks_keep_page_numbers():
    assert {c["page"] for c in chunking.chunk_pages(PAGES)} == {1, 2}


def test_keyword_retrieval():
    assert retrieval.search(chunking.chunk_pages(PAGES), "what happened to inflation?")[0]["page"] == 2


def test_hybrid_retrieval_finds_paraphrase(monkeypatch):
    chunks = chunking.chunk_pages(PAGES)
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "embed", lambda t: np.array([[1.0, 0.0]], dtype="float32"))
    hits = retrieval.search(chunks, "joblessness", 3, np.array([[1.0, 0.0], [0.0, 1.0]], dtype="float32"))
    assert hits and hits[0]["page"] == 1  # no shared keyword, found by meaning


def test_quote_verification():
    doc = {"pages": PAGES + [{"page": 3, "ocr": True, "text": "Tbe survey found 42 percent cited transport costs today"}]}
    assert answering.verify(doc, 1, "unemployment  rose to 12 PERCENT")
    assert not answering.verify(doc, 2, "unemployment rose to 12 percent")
    assert answering.verify(doc, 3, "the survey found 42 percent cited transport costs")  # OCR typo tolerated


def test_auth_and_rejections(client):
    assert TestClient(app).get("/api/documents").status_code == 401
    assert client.post("/api/documents", files={"file": ("a.exe", b"hello")}).status_code == 415
    assert client.post("/api/documents", files={"file": ("a.pdf", b"%PDF-broken")}).status_code == 422


def test_txt_and_isolation(client):
    text = ("Inflation stayed near 6 percent throughout the period. " * 5).encode()
    doc = client.post("/api/documents", files={"file": ("n.txt", text)}).json()
    other = make_client()
    assert other.get("/api/documents").json() == []
    assert other.get(f"/api/documents/{doc['id']}/summary").status_code == 404
    assert other.delete(f"/api/documents/{doc['id']}").status_code == 404


def test_docx_with_table(client):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph("Household survey results for the reporting year, summarised below for readers.")
    t = d.add_table(rows=1, cols=2); t.rows[0].cells[0].text = "Transport barrier"; t.rows[0].cells[1].text = "42 percent"
    buf = io.BytesIO(); d.save(buf)
    doc = client.post("/api/documents", files={"file": ("r.docx", buf.getvalue())}).json()
    r = client.post(f"/api/documents/{doc['id']}/questions", json={"question": "transport barrier"}).json()
    assert "42 percent" in r["evidence"][0]["quote"] and r["evidence"][0]["verified"]


def test_pdf_end_to_end(client):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    buf = io.BytesIO(); c = canvas.Canvas(buf)
    c.drawString(72, 750, "The survey found that 42 percent of respondents cited transport costs as a major barrier.")
    c.showPage(); c.drawString(72, 750, "Inflation stayed near 6 percent throughout the period under review."); c.save()
    doc = client.post("/api/documents", files={"file": ("r.pdf", buf.getvalue())}).json()
    r = client.post(f"/api/documents/{doc['id']}/questions", json={"question": "transport costs barrier"}).json()
    assert r["evidence"][0]["page"] == 1 and r["evidence"][0]["verified"]
    assert client.get(f"/api/documents/{doc['id']}/summary").json()["mode"] == "extractive"
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 200



def test_logout_revokes_session(client):
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert client.get("/api/documents").status_code == 401


def test_expired_session_is_rejected(client):
    with auth._db() as connection:
        connection.execute("update sessions set expires_at=0")
    assert client.get("/api/documents").status_code == 401
