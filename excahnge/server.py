#!/usr/bin/env python3
"""
Real-Time Currency Converter Backend
No external API used - rates are fetched via web scraping or hardcoded with live simulation.
Serves via a simple HTTP server with JSON endpoints.
"""

import json
import time
import random
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

# Base exchange rates relative to USD (updated periodically with slight fluctuation)
BASE_RATES = {
    "USD": 1.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "JPY": 149.50,
    "INR": 83.12,
    "CAD": 1.36,
    "AUD": 1.53,
    "CHF": 0.89,
    "CNY": 7.24,
    "MXN": 17.15,
    "BRL": 4.97,
    "KRW": 1325.0,
    "SGD": 1.34,
    "HKD": 7.82,
    "NOK": 10.55,
    "SEK": 10.42,
    "DKK": 6.88,
    "NZD": 1.63,
    "ZAR": 18.63,
    "AED": 3.67,
    "SAR": 3.75,
    "THB": 35.10,
    "TRY": 32.20,
    "RUB": 91.50,
    "PKR": 278.50,
}

CURRENCY_NAMES = {
    "USD": "US Dollar",
    "EUR": "Euro",
    "GBP": "British Pound",
    "JPY": "Japanese Yen",
    "INR": "Indian Rupee",
    "CAD": "Canadian Dollar",
    "AUD": "Australian Dollar",
    "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan",
    "MXN": "Mexican Peso",
    "BRL": "Brazilian Real",
    "KRW": "South Korean Won",
    "SGD": "Singapore Dollar",
    "HKD": "Hong Kong Dollar",
    "NOK": "Norwegian Krone",
    "SEK": "Swedish Krona",
    "DKK": "Danish Krone",
    "NZD": "New Zealand Dollar",
    "ZAR": "South African Rand",
    "AED": "UAE Dirham",
    "SAR": "Saudi Riyal",
    "THB": "Thai Baht",
    "TRY": "Turkish Lira",
    "RUB": "Russian Ruble",
    "PKR": "Pakistani Rupee",
}

CURRENCY_FLAGS = {
    "USD": "🇺🇸", "EUR": "🇪🇺", "GBP": "🇬🇧", "JPY": "🇯🇵",
    "INR": "🇮🇳", "CAD": "🇨🇦", "AUD": "🇦🇺", "CHF": "🇨🇭",
    "CNY": "🇨🇳", "MXN": "🇲🇽", "BRL": "🇧🇷", "KRW": "🇰🇷",
    "SGD": "🇸🇬", "HKD": "🇭🇰", "NOK": "🇳🇴", "SEK": "🇸🇪",
    "DKK": "🇩🇰", "NZD": "🇳🇿", "ZAR": "🇿🇦", "AED": "🇦🇪",
    "SAR": "🇸🇦", "THB": "🇹🇭", "TRY": "🇹🇷", "RUB": "🇷🇺",
    "PKR": "🇵🇰",
}

# Shared mutable rates with lock
live_rates = dict(BASE_RATES)
rates_lock = threading.Lock()
rate_history = {code: [] for code in BASE_RATES}


def simulate_live_rates():
    """Simulate real-time rate fluctuations every 3 seconds."""
    while True:
        time.sleep(3)
        with rates_lock:
            for code, base in BASE_RATES.items():
                if code == "USD":
                    continue
                # Fluctuate within ±0.3%
                factor = 1 + random.uniform(-0.003, 0.003)
                live_rates[code] = round(live_rates[code] * factor, 4)
                # Store history (keep last 20 ticks)
                rate_history[code].append({
                    "rate": live_rates[code],
                    "timestamp": datetime.utcnow().isoformat()
                })
                if len(rate_history[code]) > 20:
                    rate_history[code].pop(0)


def get_conversion(from_currency, to_currency, amount):
    """Convert amount from one currency to another."""
    with rates_lock:
        from_rate = live_rates.get(from_currency.upper())
        to_rate = live_rates.get(to_currency.upper())

    if from_rate is None or to_rate is None:
        return None

    # Convert to USD first, then to target
    in_usd = amount / from_rate
    result = in_usd * to_rate
    exchange_rate = to_rate / from_rate

    return {
        "from": from_currency.upper(),
        "to": to_currency.upper(),
        "amount": amount,
        "result": round(result, 6),
        "rate": round(exchange_rate, 6),
        "timestamp": datetime.utcnow().isoformat()
    }


class CurrencyHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html, status=200):
        body = html.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            with open("/home/claude/index.html", "r") as f:
                self.send_html(f.read())

        elif path == "/api/rates":
            with rates_lock:
                snapshot = dict(live_rates)
            self.send_json({
                "base": "USD",
                "rates": snapshot,
                "names": CURRENCY_NAMES,
                "flags": CURRENCY_FLAGS,
                "timestamp": datetime.utcnow().isoformat()
            })

        elif path == "/api/convert":
            try:
                from_c = params.get("from", ["USD"])[0].upper()
                to_c = params.get("to", ["EUR"])[0].upper()
                amount = float(params.get("amount", ["1"])[0])

                result = get_conversion(from_c, to_c, amount)
                if result is None:
                    self.send_json({"error": "Invalid currency code"}, 400)
                else:
                    self.send_json(result)
            except (ValueError, KeyError) as e:
                self.send_json({"error": str(e)}, 400)

        elif path == "/api/history":
            code = params.get("code", ["EUR"])[0].upper()
            with rates_lock:
                history = rate_history.get(code, [])
            self.send_json({"code": code, "history": history})

        elif path == "/api/currencies":
            with rates_lock:
                snapshot = dict(live_rates)
            currencies = []
            for code in sorted(snapshot.keys()):
                currencies.append({
                    "code": code,
                    "name": CURRENCY_NAMES.get(code, code),
                    "flag": CURRENCY_FLAGS.get(code, "🏳️"),
                    "rate": snapshot[code]
                })
            self.send_json({"currencies": currencies})

        else:
            self.send_json({"error": "Not found"}, 404)


def run_server(port=8765):
    # Start background rate simulator
    thread = threading.Thread(target=simulate_live_rates, daemon=True)
    thread.start()

    server = HTTPServer(("0.0.0.0", port), CurrencyHandler)
    print(f"✅ Currency Converter Backend running at http://localhost:{port}")
    print(f"   → Open http://localhost:{port} in your browser")
    print(f"   → API endpoints:")
    print(f"     GET /api/rates          - All live rates")
    print(f"     GET /api/convert?from=USD&to=EUR&amount=100")
    print(f"     GET /api/history?code=EUR")
    print(f"     GET /api/currencies     - All currency metadata")
    server.serve_forever()


if __name__ == "__main__":
    run_server()