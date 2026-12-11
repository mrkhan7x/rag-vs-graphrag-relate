"""Plain RAG retriever: chunk the corpus, TF-IDF index, cosine retrieval.

This is the BASELINE system. No LLM is needed to test retrieval quality:
for each question we check whether the gold facts land in the top-k chunks.

Usage:
    python src/rag.py "What is a semantic network?"
    python src/rag.py            # interactive
"""
import re
import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
CHUNK_WORDS = 180
OVERLAP = 40


def load_chunks() -> list[str]:
    text = (ROOT / "data" / "corpus_kr.txt").read_text(encoding="utf-8")
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunks.append(" ".join(words[i : i + CHUNK_WORDS]))
        i += CHUNK_WORDS - OVERLAP
    return chunks


class RagIndex:
    def __init__(self):
        self.chunks = load_chunks()
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform(self.chunks)

    def retrieve(self, query: str, k: int = 4) -> list[tuple[float, str]]:
        q = self.vectorizer.transform([query])
        sims = cosine_similarity(q, self.matrix)[0]
        top = sims.argsort()[::-1][:k]
        return [(float(sims[i]), self.chunks[i]) for i in top]


if __name__ == "__main__":
    idx = RagIndex()
    print(f"index: {len(idx.chunks)} chunks")
    query = " ".join(sys.argv[1:]) or "What is a semantic network?"
    for score, chunk in idx.retrieve(query):
        print(f"\n--- score {score:.3f} ---\n{chunk[:300]}...")
