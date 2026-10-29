import re

_SENT = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def chunk_pages(pages: list[dict], size: int = 900) -> list[dict]:
    """Sentence-aware chunks that never cross a page boundary (so citations stay exact),
    with a one-sentence overlap between neighbouring chunks."""
    out = []
    for p in pages:
        sents = [s.strip() for s in _SENT.split(p["text"]) if s.strip()]
        cur, n = [], 0
        for s in sents:
            if cur and n + len(s) > size:
                out.append({"id": len(out), "page": p["page"], "text": " ".join(cur)})
                cur = cur[-1:]
                n = len(cur[0])
            cur.append(s)
            n += len(s) + 1
        if cur:
            out.append({"id": len(out), "page": p["page"], "text": " ".join(cur)})
    return out
