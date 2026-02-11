# Indian Stock Finder (Swing + Intraday for T+1)

This app scans Indian large-cap stocks and suggests the **top 5 stocks** for the next trading day (**Today + 1 day**) for:

- Swing trade ideas
- Intraday trade ideas

It uses:

- latest internet news sentiment (Google News RSS)
- recent price momentum (Yahoo Finance chart API)
- volatility-based levels for buy/entry, target, and stop-loss

> ⚠️ Educational prototype only. Not investment advice.

## How to run the app

```bash
cd /workspace/stockcheck
python3 app.py
```

Then open:

- `http://localhost:8501`

Click **Run Daily Scan** to fetch recommendations.

## What the app shows

1. **Top Swing Trade Stocks (T+1)**
   - Suggested buy price
   - Suggested sell price
2. **Top Intraday Stocks (T+1)**
   - Suggested entry
   - Suggested target
   - Suggested stop-loss

Both sections show top 5 by default (configurable from 3 to 10).

## API

### Get both swing and intraday recommendations

```bash
curl "http://localhost:8501/api/top?limit=5"
```

Response shape:

- `swing`: list of top swing candidates
- `intraday`: list of top intraday candidates

## Customize watchlist

Edit `WATCHLIST` in `stock_analyzer.py`.
