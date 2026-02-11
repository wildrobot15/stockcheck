from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import json
import math
import statistics
from typing import Iterable
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


WATCHLIST = [
    ("RELIANCE.NS", "Reliance Industries"),
    ("TCS.NS", "Tata Consultancy Services"),
    ("INFY.NS", "Infosys"),
    ("HDFCBANK.NS", "HDFC Bank"),
    ("ICICIBANK.NS", "ICICI Bank"),
    ("SBIN.NS", "State Bank of India"),
    ("BHARTIARTL.NS", "Bharti Airtel"),
    ("LT.NS", "Larsen & Toubro"),
    ("ITC.NS", "ITC"),
    ("AXISBANK.NS", "Axis Bank"),
    ("KOTAKBANK.NS", "Kotak Mahindra Bank"),
    ("MARUTI.NS", "Maruti Suzuki"),
    ("TATAMOTORS.NS", "Tata Motors"),
    ("SUNPHARMA.NS", "Sun Pharma"),
    ("HINDUNILVR.NS", "Hindustan Unilever"),
]

POSITIVE_TERMS = {
    "surge", "beats", "growth", "strong", "up", "profit", "record", "rally",
    "gain", "expands", "buy", "bullish", "outperform", "upgrade", "positive",
}
NEGATIVE_TERMS = {
    "falls", "miss", "weak", "down", "loss", "drops", "slump", "decline",
    "bearish", "downgrade", "sell", "investigation", "fraud", "cuts", "negative",
}


@dataclass
class StockSignal:
    rank: int
    date: str
    symbol: str
    company: str
    last_close: float
    news_sentiment: float
    momentum_5d: float
    momentum_20d: float
    suggested_buy: float
    suggested_sell: float
    news_items: int
    top_headline: str
    composite_score: float


class StockAnalyzer:
    def __init__(self, timeout_seconds: int = 12):
        self.timeout_seconds = timeout_seconds
        self.user_agent = "Mozilla/5.0 (StockCheckBot/1.0)"

    def _get_json(self, url: str) -> dict:
        req = Request(url, headers={"User-Agent": self.user_agent})
        with urlopen(req, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def fetch_price_metrics(self, symbol: str) -> dict[str, float]:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=4mo&interval=1d"
        payload = self._get_json(url)
        result = payload.get("chart", {}).get("result", [None])[0]
        if not result:
            raise ValueError("No chart result")

        quote = result.get("indicators", {}).get("quote", [None])[0]
        closes = [x for x in (quote.get("close") or []) if isinstance(x, (float, int))]
        highs = [x for x in (quote.get("high") or []) if isinstance(x, (float, int))]
        lows = [x for x in (quote.get("low") or []) if isinstance(x, (float, int))]
        if len(closes) < 25:
            raise ValueError("Insufficient close data")

        latest = float(closes[-1])
        m5 = (latest - float(closes[-6])) / float(closes[-6])
        m20 = (latest - float(closes[-21])) / float(closes[-21])

        ranges = [h - l for h, l in zip(highs[-14:], lows[-14:]) if (h is not None and l is not None)]
        atr = statistics.mean(ranges) if ranges else latest * 0.015

        return {"close": latest, "momentum_5d": m5, "momentum_20d": m20, "atr": atr}

    def fetch_news_headlines(self, symbol: str, company: str, limit: int = 10) -> list[str]:
        query = quote_plus(f"{company} OR {symbol.replace('.NS', '')} stock")
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        req = Request(url, headers={"User-Agent": self.user_agent})
        with urlopen(req, timeout=self.timeout_seconds) as resp:
            xml_data = resp.read()

        root = ET.fromstring(xml_data)
        headlines: list[str] = []
        for item in root.findall("./channel/item/title"):
            if item.text:
                headlines.append(item.text.strip())
                if len(headlines) >= limit:
                    break
        return headlines

    @staticmethod
    def score_headlines(headlines: Iterable[str]) -> float:
        scores = []
        for line in headlines:
            tokens = {token.strip(".,:;!?()[]{}\"'").lower() for token in line.split()}
            pos = len(tokens.intersection(POSITIVE_TERMS))
            neg = len(tokens.intersection(NEGATIVE_TERMS))
            if pos == 0 and neg == 0:
                scores.append(0.0)
            else:
                scores.append((pos - neg) / (pos + neg))
        if not scores:
            return 0.0
        return max(min(sum(scores) / len(scores), 1.0), -1.0)

    def build_signal(self, symbol: str, company: str) -> dict:
        metrics = self.fetch_price_metrics(symbol)
        try:
            headlines = self.fetch_news_headlines(symbol, company)
        except Exception:
            headlines = []

        sentiment = self.score_headlines(headlines)
        momentum_score = 0.6 * metrics["momentum_5d"] + 0.4 * metrics["momentum_20d"]
        score = 0.55 * sentiment + 0.45 * momentum_score

        close = metrics["close"]
        atr = metrics["atr"] if metrics["atr"] > 0 and math.isfinite(metrics["atr"]) else close * 0.015
        buy = max(close - 0.6 * atr, close * 0.985)
        sell = close + 1.3 * atr

        return {
            "symbol": symbol,
            "company": company,
            "last_close": round(close, 2),
            "news_sentiment": round(sentiment, 3),
            "momentum_5d": round(metrics["momentum_5d"] * 100, 2),
            "momentum_20d": round(metrics["momentum_20d"] * 100, 2),
            "suggested_buy": round(buy, 2),
            "suggested_sell": round(sell, 2),
            "news_items": len(headlines),
            "top_headline": headlines[0] if headlines else "No recent headline found",
            "composite_score": round(score, 4),
        }

    def top_signals(self, limit: int = 5) -> list[dict]:
        rows: list[dict] = []
        for symbol, company in WATCHLIST:
            try:
                rows.append(self.build_signal(symbol, company))
            except Exception:
                continue

        rows.sort(key=lambda x: x["composite_score"], reverse=True)
        today = datetime.now().strftime("%Y-%m-%d")
        out: list[dict] = []
        for idx, row in enumerate(rows[:limit], start=1):
            signal = StockSignal(rank=idx, date=today, **row)
            out.append(asdict(signal))
        return out
