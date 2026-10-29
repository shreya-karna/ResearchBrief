import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.getenv("RB_DATA_DIR") or Path(__file__).resolve().parents[1] / "data")
DATA.mkdir(parents=True, exist_ok=True)
_ID = re.compile(r"[0-9a-f]{32}")


def _path(doc_id: str) -> Path:
    if not _ID.fullmatch(doc_id):
        raise KeyError(doc_id)
    return DATA / f"{doc_id}.json"


def save(doc: dict) -> None:
    doc.setdefault("created", datetime.now(timezone.utc).isoformat())
    _path(doc["id"]).write_text(json.dumps(doc), encoding="utf-8")


def get(doc_id: str, owner: str | None = None) -> dict:
    p = _path(doc_id)
    if not p.exists():
        raise KeyError(doc_id)
    d = json.loads(p.read_text(encoding="utf-8"))
    if owner is not None and d.get("owner") != owner:
        raise KeyError(doc_id)  # same error as "missing": never reveal other users' documents
    return d


def all_docs(owner: str | None = None) -> list[dict]:
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in DATA.glob("*.json")]
    docs = [d for d in docs if owner is None or d.get("owner") == owner]
    return sorted(docs, key=lambda d: d["created"], reverse=True)


def delete(doc_id: str, owner: str | None = None) -> None:
    get(doc_id, owner)
    _path(doc_id).unlink()
    _path(doc_id).with_suffix(".npy").unlink(missing_ok=True)


def save_vectors(doc_id: str, vecs) -> None:
    import numpy as np
    np.save(_path(doc_id).with_suffix(".npy"), vecs)


def load_vectors(doc_id: str):
    p = _path(doc_id).with_suffix(".npy")
    if not p.exists():
        return None
    import numpy as np
    return np.load(p)


def public(doc: dict) -> dict:
    return {"id": doc["id"], "filename": doc["filename"], "created": doc["created"],
            "page_count": len(doc["pages"]), "chunk_count": len(doc["chunks"])}
