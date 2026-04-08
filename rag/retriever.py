"""
retriever.py — Similarity search over financial knowledge base chunks.

Provides lightweight retrieval for the memo generator. When XLS data
is available, chunks are embedded using TF-IDF (no external embedding model
required) and retrieved via cosine similarity. This keeps the RAG layer
self-contained and avoids heavy GPU dependencies.

For the current 20-ticker universe with structured financial data, TF-IDF
is sufficient — semantic embeddings add value primarily for unstructured
text (10-Ks, earnings call transcripts), which is a future extension.
"""

from __future__ import annotations

import logging
from typing import Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from rag.knowledge_base import FinancialKnowledgeBase

logger = logging.getLogger(__name__)


class FinancialRetriever:
    """
    TF-IDF based retriever over FinancialKnowledgeBase context strings.

    Stores one chunk per ticker (the formatted financial context) and
    retrieves the most relevant chunks for a given query. Useful for
    cross-ticker comparison queries (e.g., 'Which EPC firms have the
    highest EBITDA margin?').
    """

    def __init__(self, knowledge_base: Optional[FinancialKnowledgeBase] = None):
        self._kb = knowledge_base or FinancialKnowledgeBase()
        self._chunks: list[dict] = []     # [{ticker, text}]
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._tfidf_matrix = None
        self._built = False

    def build_index(self, tickers: Optional[list[str]] = None) -> int:
        """
        Build the TF-IDF index over all tickers with available XLS data.

        Parameters
        ----------
        tickers : list[str], optional
            Subset of tickers to index. Defaults to full universe.

        Returns
        -------
        int
            Number of chunks indexed.
        """
        from data.tickers import UNIVERSE

        target_tickers = tickers or list(UNIVERSE.keys())
        self._chunks = []

        for ticker in target_tickers:
            ctx = self._kb.get_context(ticker)
            if ctx:
                self._chunks.append({"ticker": ticker, "text": ctx})

        if not self._chunks:
            logger.warning("No chunks indexed — XLS data directory may be empty.")
            self._built = False
            return 0

        texts = [c["text"] for c in self._chunks]
        self._vectorizer = TfidfVectorizer(stop_words="english")
        self._tfidf_matrix = self._vectorizer.fit_transform(texts)
        self._built = True
        logger.info(f"Retriever indexed {len(self._chunks)} ticker chunks.")
        return len(self._chunks)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """
        Retrieve the top-k most relevant ticker contexts for a query.

        Parameters
        ----------
        query : str
            Natural language query.
        top_k : int
            Number of results to return.

        Returns
        -------
        list[dict]
            Each dict: {ticker, text, score}. Empty if index not built.
        """
        if not self._built or self._vectorizer is None:
            logger.warning("Index not built. Call build_index() first.")
            return []

        query_vec = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self._tfidf_matrix).flatten()

        ranked = sorted(
            zip(range(len(scores)), scores),
            key=lambda x: x[1],
            reverse=True,
        )[:top_k]

        return [
            {
                "ticker": self._chunks[idx]["ticker"],
                "text": self._chunks[idx]["text"],
                "score": round(float(score), 4),
            }
            for idx, score in ranked
            if score > 0
        ]

    def get_ticker_context(self, ticker: str) -> Optional[str]:
        """Shortcut: return the formatted financial context for one ticker."""
        return self._kb.get_context(ticker)


if __name__ == "__main__":
    retriever = FinancialRetriever()
    n = retriever.build_index()
    print(f"Indexed {n} ticker chunks.")
    if n > 0:
        results = retriever.search("highest EBITDA margin in EPC sector")
        for r in results:
            print(f"  {r['ticker']}: score={r['score']}")
    else:
        print("  (no XLS data available — index empty, expected)")
