# Indian Swing Trade Stock Finder

A lightweight web app that ranks the **top 5 Indian stocks** for next-day swing trading using:

- recent market momentum
- latest internet news headlines sentiment
- suggested buy/sell levels

> ⚠️ Educational prototype only. Not investment advice.

## Features

- Scans a built-in watchlist of major NSE stocks.
- Pulls recent daily prices from Yahoo Finance chart API.
- Pulls latest headlines from Google News RSS.
- Scores each stock with a composite model (`55% news + 45% momentum`).
- Shows best candidate + table of top N stocks (default 5).

## Run

```bash
python app.py
```

Then open:

- `http://localhost:8501`

## API endpoint

- `GET /api/top?limit=5`

Returns JSON rows with rank, symbol, score, news sentiment, and suggested buy/sell prices.

## Customize

Edit `WATCHLIST` in `stock_analyzer.py` to add/remove stocks.
