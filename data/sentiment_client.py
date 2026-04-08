"""
sentiment_client.py — News sentiment scoring for the Infrastructure/EPC universe.

Fetches recent headlines via yfinance and scores them using VADER
(Valence Aware Dictionary and sEntiment Reasoner), a lexicon-based
model tuned for financial and social media text.

Signal thresholds:
    compound > +0.05  → BULL
    compound < -0.05  → BEAR
    otherwise         → NEUTRAL

Data flow:
    SentimentClient.full_signal(ticker)
        → fetch_news() via yfinance Ticker.news
        → score_headlines() via VADER SentimentIntensityAnalyzer
        → returns structured signal dict
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
except ImportError:
    yf = None  # type: ignore

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:
    SentimentIntensityAnalyzer = None  # type: ignore

# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------
BULL_THRESHOLD = 0.05
BEAR_THRESHOLD = -0.05


class SentimentClient:
    """
    Fetches and scores news sentiment for a given equity ticker.

    Uses Yahoo Finance as the headline source (via yfinance) and VADER
    for lexicon-based sentiment scoring. VADER requires no training data
    and handles financial headline language well without an LLM.
    """

    def __init__(self):
        if SentimentIntensityAnalyzer is None:
            raise ImportError(
                "vaderSentiment is not installed. Run: pip install vaderSentiment"
            )
        if yf is None:
            raise ImportError(
                "yfinance is not installed. Run: pip install yfinance"
            )
        self._analyzer = SentimentIntensityAnalyzer()

    # ------------------------------------------------------------------
    # Headline fetch
    # ------------------------------------------------------------------

    def fetch_news(self, ticker: str, n: int = 15) -> list[str]:
        """
        Fetch recent news headlines for a ticker via Yahoo Finance.

        Parameters
        ----------
        ticker : str
            Equity ticker symbol.
        n : int
            Maximum number of headlines to return. Default 15.

        Returns
        -------
        list[str]
            List of headline strings. Empty list if no news available.
        """
        try:
            stock = yf.Ticker(ticker)
            news_items = stock.news or []
        except Exception as exc:
            logger.warning(f"yfinance news fetch failed for {ticker}: {exc}")
            return []

        headlines = []
        for item in news_items[:n]:
            # yfinance news items are dicts; headline may be under 'title' or nested
            title = None
            if isinstance(item, dict):
                # Direct title key
                title = item.get("title")
                # Newer yfinance versions nest content
                if title is None:
                    content = item.get("content", {})
                    if isinstance(content, dict):
                        title = content.get("title")
            if title:
                headlines.append(str(title))

        logger.info(f"Fetched {len(headlines)} headlines for {ticker}")
        return headlines

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def score_headlines(self, headlines: list[str]) -> dict:
        """
        Score a list of headlines using VADER and return an aggregated
        sentiment signal.

        Parameters
        ----------
        headlines : list[str]
            News headline strings.

        Returns
        -------
        dict
            Keys:
                compound    — mean compound score across all headlines (-1 to +1)
                pos         — mean positive score
                neg         — mean negative score
                neutral     — mean neutral score
                bull_ratio  — fraction of headlines with compound > BULL_THRESHOLD
                headline_count — number of headlines scored
                tone        — 'BULL' | 'BEAR' | 'NEUTRAL'
        """
        if not headlines:
            return {
                "compound": 0.0,
                "pos": 0.0,
                "neg": 0.0,
                "neutral": 1.0,
                "bull_ratio": 0.0,
                "headline_count": 0,
                "tone": "NEUTRAL",
            }

        scores = [self._analyzer.polarity_scores(h) for h in headlines]

        compound = round(sum(s["compound"] for s in scores) / len(scores), 4)
        pos      = round(sum(s["pos"]      for s in scores) / len(scores), 4)
        neg      = round(sum(s["neg"]      for s in scores) / len(scores), 4)
        neutral  = round(sum(s["neu"]      for s in scores) / len(scores), 4)
        bull_ratio = round(
            sum(1 for s in scores if s["compound"] > BULL_THRESHOLD) / len(scores), 4
        )

        if compound > BULL_THRESHOLD:
            tone = "BULL"
        elif compound < BEAR_THRESHOLD:
            tone = "BEAR"
        else:
            tone = "NEUTRAL"

        return {
            "compound": compound,
            "pos": pos,
            "neg": neg,
            "neutral": neutral,
            "bull_ratio": bull_ratio,
            "headline_count": len(headlines),
            "tone": tone,
        }

    # ------------------------------------------------------------------
    # Convenience combined call
    # ------------------------------------------------------------------

    def full_signal(self, ticker: str, n: int = 15) -> dict:
        """
        Fetch headlines and score them in one call.

        Parameters
        ----------
        ticker : str
            Equity ticker symbol.
        n : int
            Max headlines to fetch. Default 15.

        Returns
        -------
        dict
            Merged result with 'ticker' field prepended to score_headlines output,
            plus a 'headlines' list for auditability.
        """
        headlines = self.fetch_news(ticker, n=n)
        scores = self.score_headlines(headlines)
        return {
            "ticker": ticker,
            **scores,
            "headlines": headlines,
        }


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json

    client = SentimentClient()

    print("=== Sentiment Signal: PWR ===")
    result = client.full_signal("PWR")
    print(json.dumps({k: v for k, v in result.items() if k != "headlines"}, indent=2))
    print(f"  Headlines fetched: {len(result['headlines'])}")
    if result["headlines"]:
        print(f"  Sample: {result['headlines'][0]}")
