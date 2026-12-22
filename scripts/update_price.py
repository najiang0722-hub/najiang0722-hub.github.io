#!/usr/bin/env python3
"""Update prices.json with latest closing prices for common TWSE stocks and ETFs."""

from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "prices.json"
API_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY"
STOCKS = {
    "2330": "台積電",
    "2317": "鴻海",
    "2454": "聯發科",
    "2308": "台達電",
    "2382": "廣達",
    "2303": "聯電",
    "2881": "富邦金",
    "2882": "國泰金",
    "2886": "兆豐金",
    "2891": "中信金",
    "2603": "長榮",
    "0050": "元大台灣50",
    "0056": "元大高股息",
    "006208": "富邦台50",
    "00713": "元大台灣高息低波",
    "00878": "國泰永續高股息",
    "00881": "國泰台灣科技龍頭",
    "00919": "群益台灣精選高息",
    "00929": "復華台灣科技優息",
    "00940": "元大台灣價值高息",
}


def months_back(year: int, month: int, count: int):
    for _ in range(count):
        yield year, month
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)


def fetch_month(stock_code: str, year: int, month: int):
    params = urllib.parse.urlencode({
        "date": f"{year}{month:02d}01",
        "stockNo": stock_code,
        "response": "json",
    })
    request = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={"User-Agent": "Mozilla/5.0 (compatible; TSMCPriceUpdater/1.0)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)

    if payload.get("stat") != "OK":
        return []

    records = []
    for row in payload.get("data", []):
        if len(row) < 7:
            continue
        match = re.fullmatch(r"(\d{2,3})/(\d{2})/(\d{2})", row[0].strip())
        if not match:
            continue
        roc_year, month_number, day_number = map(int, match.groups())
        try:
            traded_on = date(roc_year + 1911, month_number, day_number)
            close = float(row[6].replace(",", ""))
        except ValueError:
            continue
        if close > 0:
            records.append((traded_on, close))
    return records


def fetch_latest_stock(stock_code: str, name: str, today: date):
    for year, month in months_back(today.year, today.month, 6):
        records = fetch_month(stock_code, year, month)
        if records:
            traded_on, close = max(records)
            return {
                "code": stock_code,
                "name": name,
                "price": close,
                "date": traded_on.isoformat(),
            }
    raise RuntimeError(f"TWSE returned no {stock_code} data for the last six months")


def main():
    today = date.today()
    with ThreadPoolExecutor(max_workers=4) as executor:
        stocks = list(executor.map(
            lambda item: fetch_latest_stock(item[0], item[1], today),
            STOCKS.items(),
        ))
    payload = {"source": "TWSE", "stocks": stocks}
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"Updated closing prices for {len(stocks)} stocks and ETFs.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Failed to update TSMC closing price: {error}", file=sys.stderr)
        raise
