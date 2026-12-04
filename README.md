# ResearchBrief — AI Report Assistant

Upload a long PDF report and get a structured summary, questions answered **only from the document**, and evidence you can check against the original page.

## Features
- PDF upload with type/size validation (20 MB), per-page text extraction (pypdf)
- Structured summary: overview, key findings, evidence quotes, limitations
- Grounded Q&A: BM25 retrieval over page-aware chunks, then an LLM answers from those passages only
- Verification: every quote is re-checked against the page text and flagged ✓ verbatim / ⚠ not found; "View in page" highlights it
- Says so when the document doesn't support an answer
- Works without an API key (extractive mode: verbatim passages, no AI wording)
- Document text is treated as untrusted data (prompt-injection resistant system prompt)

## Run
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # optional
uvicorn app.main:app --reload
```
Build the frontend once: `cd frontend && npm install && npm run build`, then open http://127.0.0.1:8000. For live frontend dev run `npm run dev` (proxies /api to :8000). Tests: `pip install -r requirements-dev.txt && pytest -q`.

## API
`POST /api/documents` · `GET /api/documents` · `DELETE /api/documents/{id}` · `GET /api/documents/{id}/summary` · `POST /api/documents/{id}/questions` · `GET /api/documents/{id}/pages/{n}`

## Configuration
| Capability | How to enable |
|---|---|
| Hosted AI | `ANTHROPIC_API_KEY` |
| Fully local AI (nothing leaves your machine) | `RB_PROVIDER=ollama`, `RB_MODEL=llama3.1`, run Ollama |
| Semantic search | `pip install sentence-transformers` (auto-detected; merged with BM25) |
| OCR for scanned PDFs | install Tesseract + `pip install pypdfium2 pytesseract` (auto-detected, per page) |

## Notes and remaining limits
- Accounts: scrypt-hashed passwords in SQLite, hashed bearer-token digests, seven-day session expiry, and logout. Every document is owner-checked. There is no password reset or email verification yet. Login and registration are throttled per IP in this single-process demo; use a shared rate limiter and HTTPS for a multi-instance production deployment.
- Documents are stored as JSON files (+ `.npy` vectors) under `backend/data/`, not in a database. This folder is local runtime data and is ignored by Git.
- DOCX/TXT have no real pages: text is split into ~3000-character "pages" for citation.
- Whole-report summaries use one AI call per ~12k-character section (max 10, evenly sampled beyond that).
- OCR'd quotes are checked loosely (85% word match) since OCR makes small errors.
- With a hosted AI provider, relevant excerpts are sent to it; use the Ollama option to avoid that.
- Models can still misread a passage: the Verify view is the safeguard.
