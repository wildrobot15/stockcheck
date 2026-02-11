from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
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
    "surge", "beats", "growth", "strong", "up", "profit", "record", "rally", "gain",
    "expands", "buy", "bullish", "outperform", "upgrade", "positive", "jumps", "rise",
}

NEGATIVE_TERMS = {
    "falls", "miss", "weak", "down", "loss", "drops", "slump", "decline", "bearish",
    "downgrade", "sell", "investigation", "fraud", "cuts", "negative", "plunges", "fall",
}


@dataclass
class CombinedSignal:
    symbol: str
    company: str
    last_close: float
    news_sentiment: float
    momentum_1d: float
    momentum_5d: float
    momentum_20d: float
    atr: float
    top_headline: str
    news_items: int
    swing_score: float
    intraday_score: float


class StockAnalyzer:
    def __init__(self, timeout_seconds: int = 12) -> None:
        self.timeout_seconds = timeout_seconds
        self.user_agent = "Mozilla/5.0 (StockCheckBot/2.0)"

    def _get_json(self, url: str) -> dict:
        req = Request(url, headers={"User-Agent": self.user_agent})
        with urlopen(req, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def fetch_price_metrics(self, symbol: str) -> dict[str, float]:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=6mo&interval=1d"
        payload = self._get_json(url)
        result = payload.get("chart", {}).get("result", [None])[0]
        if not result:
            raise ValueError("No chart result")

        quote = result.get("indicators", {}).get("quote", [None])[0]
        closes = [x for x in (quote.get("close") or []) if isinstance(x, (int, float))]
        highs = [x for x in (quote.get("high") or []) if isinstance(x, (int, float))]
        lows = [x for x in (quote.get("low") or []) if isinstance(x, (int, float))]

        if len(closes) < 25:
            raise ValueError("Insufficient close data")

        last_close = float(closes[-1])
        momentum_1d = (last_close - float(closes[-2])) / float(closes[-2])
        momentum_5d = (last_close - float(closes[-6])) / float(closes[-6])
        momentum_20d = (last_close - float(closes[-21])) / float(closes[-21])

        daily_ranges = [h - l for h, l in zip(highs[-14:], lows[-14:]) if h is not None and l is not None]
        atr = statistics.mean(daily_ranges) if daily_ranges else last_close * 0.015

        if not math.isfinite(atr) or atr <= 0:
            atr = last_close * 0.015

        return {
            "last_close": last_close,
            "momentum_1d": momentum_1d,
            "momentum_5d": momentum_5d,
            "momentum_20d": momentum_20d,
            "atr": atr,
        }

    def fetch_news_headlines(self, symbol: str, company: str, limit: int = 10) -> list[str]:
        query = quote_plus(f"{company} OR {symbol.replace('.NS', '')} stock")
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        req = Request(url, headers={"User-Agent": self.user_agent})
        with urlopen(req, timeout=self.timeout_seconds) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)
        headlines: list[str] = []
        for title_node in root.findall("./channel/item/title"):
            if title_node.text:
                headlines.append(title_node.text.strip())
            if len(headlines) >= limit:
                break

        return headlines

    @staticmethod
    def score_headlines(headlines: Iterable[str]) -> float:
        scores: list[float] = []
        for headline in headlines:
            words = {word.strip(".,:;!?()[]{}\"'").lower() for word in headline.split()}
            pos_hits = len(words.intersection(POSITIVE_TERMS))
            neg_hits = len(words.intersection(NEGATIVE_TERMS))
            if pos_hits == 0 and neg_hits == 0:
                scores.append(0.0)
                continue
            scores.append((pos_hits - neg_hits) / max(pos_hits + neg_hits, 1))

        if not scores:
            return 0.0

        avg = sum(scores) / len(scores)
        return max(min(avg, 1.0), -1.0)

    def build_combined_signal(self, symbol: str, company: str) -> CombinedSignal:
        metrics = self.fetch_price_metrics(symbol)
        try:
            headlines = self.fetch_news_headlines(symbol, company)
        except Exception:
            headlines = []

        sentiment = self.score_headlines(headlines)

        swing_score = (0.55 * sentiment) + (0.30 * metrics["momentum_5d"]) + (0.15 * metrics["momentum_20d"])
        intraday_score = (0.45 * sentiment) + (0.35 * metrics["momentum_1d"]) + (0.20 * metrics["momentum_5d"])

        return CombinedSignal(
            symbol=symbol,
            company=company,
            last_close=round(metrics["last_close"], 2),
            news_sentiment=round(sentiment, 3),
            momentum_1d=round(metrics["momentum_1d"] * 100, 2),
            momentum_5d=round(metrics["momentum_5d"] * 100, 2),
            momentum_20d=round(metrics["momentum_20d"] * 100, 2),
            atr=round(metrics["atr"], 2),
            top_headline=headlines[0] if headlines else "No recent headline found",
            news_items=len(headlines),
            swing_score=round(swing_score, 4),
            intraday_score=round(intraday_score, 4),
        )

    def _scan_all(self) -> list[CombinedSignal]:
        signals: list[CombinedSignal] = []
        for symbol, company in WATCHLIST:
            try:
                signals.append(self.build_combined_signal(symbol, company))
            except Exception:
                continue
        return signals

    @staticmethod
    def _next_trading_label() -> str:
        date = datetime.now().date() + timedelta(days=1)
        while date.weekday() >= 5:
            date += timedelta(days=1)
        return date.isoformat()

    def top_recommendations(self, limit: int = 5) -> dict[str, list[dict]]:
        signals = self._scan_all()
        if not signals:
            return {"swing": [], "intraday": []}

        day_label = self._next_trading_label()

        swing_sorted = sorted(signals, key=lambda item: item.swing_score, reverse=True)[:limit]
        intraday_sorted = sorted(signals, key=lambda item: item.intraday_score, reverse=True)[:limit]

        swing_rows: list[dict] = []
        for rank, signal in enumerate(swing_sorted, start=1):
            base = asdict(signal)
            buy_price = max(signal.last_close - 0.6 * signal.atr, signal.last_close * 0.985)
            sell_price = signal.last_close + 1.3 * signal.atr
            swing_rows.append(
                {
                    "rank": rank,
                    "for_date": day_label,
                    "symbol": base["symbol"],
                    "company": base["company"],
                    "last_close": base["last_close"],
                    "news_sentiment": base["news_sentiment"],
                    "momentum_5d_pct": base["momentum_5d"],
                    "momentum_20d_pct": base["momentum_20d"],
                    "suggested_buy": round(buy_price, 2),
                    "suggested_sell": round(sell_price, 2),
                    "news_items": base["news_items"],
                    "top_headline": base["top_headline"],
                    "score": base["swing_score"],
                }
            )

        intraday_rows: list[dict] = []
        for rank, signal in enumerate(intraday_sorted, start=1):
            base = asdict(signal)
            entry = max(signal.last_close - 0.25 * signal.atr, signal.last_close * 0.992)
            target = signal.last_close + 0.55 * signal.atr
            stoploss = min(signal.last_close - 0.55 * signal.atr, signal.last_close * 0.99)
            intraday_rows.append(
                {
                    "rank": rank,
                    "for_date": day_label,
                    "symbol": base["symbol"],
                    "company": base["company"],
                    "last_close": base["last_close"],
                    "news_sentiment": base["news_sentiment"],
                    "momentum_1d_pct": base["momentum_1d"],
                    "momentum_5d_pct": base["momentum_5d"],
                    "suggested_entry": round(entry, 2),
                    "target": round(target, 2),
                    "stop_loss": round(stoploss, 2),
                    "news_items": base["news_items"],
                    "top_headline": base["top_headline"],
                    "score": base["intraday_score"],
                }
            )

        return {"swing": swing_rows, "intraday": intraday_rows}
