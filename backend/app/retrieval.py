import math
import re
from collections import Counter

STOP = set("the a an and or of to in on for with is are was were be by as at it this that from which what who how why does do did report about".split())


def tokenize(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9%]+", t.lower()) if len(w) > 1 and w not in STOP]


def _bm25(chunks, query):
    q = tokenize(query)
    docs = [tokenize(c["text"]) for c in chunks]
    N = len(docs)
    avg = (sum(map(len, docs)) / N) if N else 1
    df = Counter(t for d in docs for t in set(d))
    out = []
    for d in docs:
        tf, s = Counter(d), 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
        out.append(s)
    return out


def search(chunks: list[dict], query: str, k: int = 5, vectors=None) -> list[dict]:
    """Hybrid retrieval: BM25 keywords + embedding similarity, merged with reciprocal rank fusion.
    Falls back to BM25 alone when no vectors/embedding model are available."""
    from . import embeddings
    kw = _bm25(chunks, query)
    ranks = {i: r for r, i in enumerate(sorted((i for i, s in enumerate(kw) if s > 0), key=lambda i: -kw[i]))}
    sem = {}
    if vectors is not None and len(vectors) == len(chunks) and embeddings.available():
        sims = vectors @ embeddings.embed([query])[0]
        sem = {i: r for r, i in enumerate(i for i in sims.argsort()[::-1] if sims[i] >= 0.25)}
    score = {i: sum(1 / (60 + m[i]) for m in (ranks, sem) if i in m) for i in set(ranks) | set(sem)}
    top = sorted(score, key=lambda i: -score[i])[:k]
    return [dict(chunks[i], score=round(score[i], 4)) for i in top]
