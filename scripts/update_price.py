#!/usr/bin/env python3
"""Update prices.json with the latest TSMC closing price published by TWSE."""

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


def months_back(year: int, month: int, count: int):
    for _ in range(count):
        yield year, month
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)


def fetch_month(year: int, month: int):
    params = urllib.parse.urlencode({
        "date": f"{year}{month:02d}01",
        "stockNo": "2330",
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
        roc_year, day_month, day = map(int, match.groups())
        try:
            traded_on = date(roc_year + 1911, day_month, day)
            close = float(row[6].replace(",", ""))
        except ValueError:
            continue
        if close > 0:
            records.append((traded_on, close))
    return records


def main():
    today = date.today()
    for year, month in months_back(today.year, today.month, 6):
        records = fetch_month(year, month)
        if records:
            traded_on, close = max(records)
            payload = {
                "price": close,
                "date": traded_on.isoformat(),
                "source": "TWSE",
            }
            OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            print(f"Updated TSMC closing price: {close:g} TWD on {traded_on.isoformat()}")
            return
    raise RuntimeError("TWSE returned no TSMC trading data for the last six months")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Failed to update TSMC closing price: {error}", file=sys.stderr)
        raise
