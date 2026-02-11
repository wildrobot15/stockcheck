from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from stock_analyzer import StockAnalyzer


HTML = """<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Indian Stock Ideas: Swing + Intraday (T+1)</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 24px; background: #f8fafc; color: #0f172a; }
    h1 { margin-bottom: 8px; }
    h2 { margin-top: 28px; }
    .row { display: flex; align-items: center; gap: 12px; margin: 16px 0; }
    button { background: #2563eb; color: #fff; border: 0; padding: 10px 16px; border-radius: 8px; cursor: pointer; }
    select { padding: 8px; border-radius: 8px; }
    .card { background: white; border-radius: 12px; padding: 14px; margin: 16px 0; box-shadow: 0 2px 10px rgba(0,0,0,0.06); }
    table { width: 100%; border-collapse: collapse; font-size: 14px; background: white; margin-top: 10px; }
    th, td { border: 1px solid #e2e8f0; padding: 8px; text-align: left; vertical-align: top; }
    th { background: #eff6ff; }
    .muted { color: #475569; }
  </style>
</head>
<body>
  <h1>📈 Indian Stock Ideas for T+1 Day</h1>
  <p class="muted">Get top stocks for both <b>swing trade</b> and <b>intraday trade</b> using latest headlines + momentum.</p>

  <div class="row">
    <label>Top stocks:</label>
    <select id="limit">
      <option>5</option><option>3</option><option>4</option><option>6</option><option>7</option><option>8</option><option>9</option><option>10</option>
    </select>
    <button onclick="scan()">Run Daily Scan</button>
    <span id="status" class="muted"></span>
  </div>

  <div id="bestSwing" class="card" style="display:none"></div>
  <div id="bestIntraday" class="card" style="display:none"></div>

  <h2>Top Swing Trade Stocks (T+1)</h2>
  <div id="swingTable"></div>

  <h2>Top Intraday Stocks (T+1)</h2>
  <div id="intradayTable"></div>

  <p class="muted">Disclaimer: This app is an educational prototype and not investment advice.</p>

  <script>
    async function scan() {
      const limit = document.getElementById('limit').value;
      document.getElementById('status').textContent = 'Scanning market + news...';
      const res = await fetch('/api/top?limit=' + encodeURIComponent(limit));
      const data = await res.json();
      document.getElementById('status').textContent = data.error ? data.error : ('Updated: ' + new Date().toLocaleString());
      render(data.swing || [], data.intraday || []);
    }

    function renderTable(targetId, rows) {
      const tableEl = document.getElementById(targetId);
      if (!rows.length) {
        tableEl.innerHTML = '<div class="card">No data available right now. Please retry.</div>';
        return;
      }
      const headers = Object.keys(rows[0]);
      let html = '<table><thead><tr>' + headers.map(h => `<th>${h}</th>`).join('') + '</tr></thead><tbody>';
      for (const row of rows) {
        html += '<tr>' + headers.map(h => `<td>${String(row[h])}</td>`).join('') + '</tr>';
      }
      html += '</tbody></table>';
      tableEl.innerHTML = html;
    }

    function render(swingRows, intradayRows) {
      const bestSwingEl = document.getElementById('bestSwing');
      const bestIntradayEl = document.getElementById('bestIntraday');

      if (swingRows.length) {
        const best = swingRows[0];
        bestSwingEl.style.display = 'block';
        bestSwingEl.innerHTML = `<b>Best Swing Candidate (T+1 ${best.for_date}):</b> ${best.symbol} (${best.company}) | Buy near <b>₹${best.suggested_buy}</b>, target <b>₹${best.suggested_sell}</b>`;
      } else {
        bestSwingEl.style.display = 'none';
      }

      if (intradayRows.length) {
        const best = intradayRows[0];
        bestIntradayEl.style.display = 'block';
        bestIntradayEl.innerHTML = `<b>Best Intraday Candidate (T+1 ${best.for_date}):</b> ${best.symbol} (${best.company}) | Entry <b>₹${best.suggested_entry}</b>, target <b>₹${best.target}</b>, stop-loss <b>₹${best.stop_loss}</b>`;
      } else {
        bestIntradayEl.style.display = 'none';
      }

      renderTable('swingTable', swingRows);
      renderTable('intradayTable', intradayRows);
    }
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    analyzer = StockAnalyzer()

    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/top":
            query = parse_qs(parsed.query)
            try:
                limit = max(1, min(10, int(query.get("limit", ["5"])[0])))
            except ValueError:
                limit = 5

            try:
                result = self.analyzer.top_recommendations(limit=limit)
                self._json(result)
            except Exception as exc:
                self._json({"swing": [], "intraday": [], "error": f"Scan failed: {exc}"}, status=500)
            return

        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8501), Handler)
    print("App running on http://0.0.0.0:8501")
    server.serve_forever()
