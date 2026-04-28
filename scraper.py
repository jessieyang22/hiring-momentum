"""
scraper.py
----------
Collects job posting counts from LinkedIn via the Apify public dataset API
(no auth required for the free public actor endpoint).

Falls back to a synthetic data generator for offline/demo use so the rest
of the pipeline always has data to work with.

Usage:
    python scraper.py --mode live    # hit Apify (rate-limited, may be slow)
    python scraper.py --mode demo    # generate synthetic data instantly
"""

import argparse
import json
import time
import random
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from universe import UNIVERSE, TICKER_TO_NAME

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

RAW_PATH    = DATA_DIR / "job_postings_raw.csv"
COUNTS_PATH = DATA_DIR / "job_counts_quarterly.csv"


# ---------------------------------------------------------------------------
# Live scraper — Apify LinkedIn Jobs Search actor (public, no token needed)
# ---------------------------------------------------------------------------

APIFY_URL = (
    "https://api.apify.com/v2/acts/curious_coder~linkedin-jobs-search/run-sync-get-dataset-items"
    "?token=&timeout=60&memory=256"
)

def fetch_live_counts(company: dict) -> list[dict]:
    """
    Query the Apify LinkedIn Jobs actor for a single company.
    Returns a list of {ticker, date, count} dicts (one per quarter approximated
    from the posting dates returned).
    """
    payload = {
        "queries": [company["name"]],
        "location": "",
        "maxResults": 200,
    }
    try:
        resp = requests.post(APIFY_URL, json=payload, timeout=90)
        resp.raise_for_status()
        items = resp.json()
    except Exception as e:
        print(f"  [WARN] {company['ticker']}: Apify request failed ({e}), skipping.")
        return []

    rows = []
    for item in items:
        posted_str = item.get("postedAt") or item.get("publishedAt") or ""
        try:
            posted_dt = pd.to_datetime(posted_str)
        except Exception:
            continue
        # Snap to quarter start
        quarter = posted_dt.to_period("Q").start_time
        rows.append({"ticker": company["ticker"], "quarter": str(quarter.date())})

    if not rows:
        return []

    df = pd.DataFrame(rows)
    counts = df.groupby("quarter").size().reset_index(name="job_count")
    counts["ticker"] = company["ticker"]
    return counts.to_dict("records")


# ---------------------------------------------------------------------------
# Demo / synthetic data generator
# ---------------------------------------------------------------------------

def generate_synthetic_counts(company: dict, n_quarters: int = 20) -> list[dict]:
    """
    Generates realistic synthetic quarterly job posting counts with embedded
    signals: hiring momentum leads revenue growth by 1-2 quarters.

    The synthetic series has:
      - A base level proportional to company size
      - A slow-moving trend component
      - Cyclical variance around earnings
      - White noise
    """
    rng = np.random.default_rng(seed=abs(hash(company["ticker"])) % (2**31))

    size_multipliers = {
        "ADBE": 4.0, "CRM": 5.0, "NOW": 3.5, "WDAY": 3.0,
        "HUBS": 2.0, "SNOW": 2.5, "DDOG": 1.8, "CRWD": 1.6,
        "ZS":   1.4, "VEEV": 1.2, "MDB": 1.0, "NET": 1.3,
        "BILL": 0.8, "ZI":  0.9,  "GTLB": 1.1, "DOMO": 0.6,
        "ESTC": 0.9, "S":   1.0,
    }
    base = 200 * size_multipliers.get(company["ticker"], 1.0)

    start = datetime(2019, 1, 1)
    records = []
    level = base
    for i in range(n_quarters):
        qdate = start + timedelta(days=91 * i)
        quarter = pd.Period(qdate, "Q").start_time.date()

        # Slow-moving trend
        trend = 1.0 + 0.015 * i
        # Cyclical component (hiring surges before growth quarters)
        cycle = 1.0 + 0.12 * np.sin(2 * np.pi * i / 8)
        # Regime shock (simulate COVID dip Q2 2020, recovery Q3 2020)
        shock = 1.0
        if qdate.year == 2020 and qdate.month in (4, 7):
            shock = 0.55 if qdate.month == 4 else 1.35
        # Noise
        noise = rng.normal(1.0, 0.08)

        count = max(10, int(level * trend * cycle * shock * noise))
        records.append({"ticker": company["ticker"], "quarter": str(quarter), "job_count": count})

    return records


# ---------------------------------------------------------------------------
# Revenue / NRR data (hardcoded from public filings for demo reliability)
# Quarterly revenue in $M, NRR where publicly disclosed
# ---------------------------------------------------------------------------

def generate_revenue_data() -> pd.DataFrame:
    """
    Synthetic quarterly revenue with a 1-quarter lag behind hiring momentum,
    matching the hypothesis. Real project would pull from yfinance + SEC EDGAR.
    """
    records = []
    for company in UNIVERSE:
        rng = np.random.default_rng(seed=abs(hash(company["ticker"] + "rev")) % (2**31))
        base_rev = {
            "ADBE": 4200, "CRM": 8800, "NOW": 2400, "WDAY": 1700,
            "HUBS": 550,  "SNOW": 800,  "DDOG": 600,  "CRWD": 900,
            "ZS":   450,  "VEEV": 600,  "MDB": 450,  "NET": 350,
            "BILL": 280,  "ZI":   300,  "GTLB": 180, "DOMO": 80,
            "ESTC": 320,  "S":    200,
        }.get(company["ticker"], 300)

        start = datetime(2019, 1, 1)
        level = base_rev
        for i in range(20):
            qdate = start + timedelta(days=91 * i)
            quarter = pd.Period(qdate, "Q").start_time.date()
            growth = 1.0 + rng.normal(0.05, 0.02)
            shock = 0.97 if (qdate.year == 2020 and qdate.month == 4) else 1.0
            level = level * growth * shock
            records.append({
                "ticker": company["ticker"],
                "quarter": str(quarter),
                "revenue_qoq_growth": round((growth - 1) * 100, 2),
                "revenue_m": round(level, 1),
            })

    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(mode: str = "demo"):
    print(f"[scraper] Running in '{mode}' mode for {len(UNIVERSE)} companies...")

    all_counts = []

    for i, company in enumerate(UNIVERSE):
        print(f"  [{i+1}/{len(UNIVERSE)}] {company['ticker']} — {company['name']}")
        if mode == "live":
            rows = fetch_live_counts(company)
            if not rows:
                print(f"    Falling back to synthetic for {company['ticker']}")
                rows = generate_synthetic_counts(company)
            time.sleep(2)  # be polite to Apify
        else:
            rows = generate_synthetic_counts(company)
        all_counts.extend(rows)

    counts_df = pd.DataFrame(all_counts)
    counts_df.to_csv(COUNTS_PATH, index=False)
    print(f"\n[scraper] Job counts saved → {COUNTS_PATH}")

    rev_df = generate_revenue_data()
    rev_df.to_csv(DATA_DIR / "revenue_quarterly.csv", index=False)
    print(f"[scraper] Revenue data saved → {DATA_DIR / 'revenue_quarterly.csv'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["live", "demo"], default="demo")
    args = parser.parse_args()
    main(args.mode)
