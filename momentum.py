"""
momentum.py
-----------
Core analytics module:
  1. Compute hiring momentum index per company (3-quarter rolling z-score of job count growth)
  2. Lag correlation analysis: does hiring momentum predict revenue growth?
  3. Long/short signal construction and backtest
  4. Methodology notes and bias checks
"""

import pandas as pd
import numpy as np
from scipy import stats
from pathlib import Path

DATA_DIR   = Path(__file__).parent / "data"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Load data
# ---------------------------------------------------------------------------

def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    counts = pd.read_csv(DATA_DIR / "job_counts_quarterly.csv", parse_dates=["quarter"])
    revenue = pd.read_csv(DATA_DIR / "revenue_quarterly.csv", parse_dates=["quarter"])
    return counts, revenue


# ---------------------------------------------------------------------------
# 2. Hiring momentum index
#    Definition: 3-quarter rolling z-score of QoQ job count growth rate
#    Why z-score: normalizes across companies of different sizes so ADBE
#    (thousands of postings) and DOMO (hundreds) are directly comparable
# ---------------------------------------------------------------------------

def compute_hiring_momentum(counts: pd.DataFrame) -> pd.DataFrame:
    df = counts.copy().sort_values(["ticker", "quarter"])
    df["job_count_growth"] = df.groupby("ticker")["job_count"].pct_change()

    # Rolling 3-quarter z-score within each ticker
    def rolling_zscore(series, window=4):
        roll_mean = series.rolling(window, min_periods=2).mean()
        roll_std  = series.rolling(window, min_periods=2).std()
        return (series - roll_mean) / roll_std.replace(0, np.nan)

    df["hiring_momentum"] = df.groupby("ticker")["job_count_growth"].transform(rolling_zscore)
    df = df.dropna(subset=["hiring_momentum"])
    return df[["ticker", "quarter", "job_count", "job_count_growth", "hiring_momentum"]]


# ---------------------------------------------------------------------------
# 3. Lag correlation analysis
#    Test: does hiring momentum at quarter t predict revenue growth at t+1 and t+2?
# ---------------------------------------------------------------------------

def lag_correlation_analysis(momentum: pd.DataFrame, revenue: pd.DataFrame) -> pd.DataFrame:
    merged = pd.merge(momentum, revenue, on=["ticker", "quarter"], how="inner")
    merged = merged.sort_values(["ticker", "quarter"])

    results = []
    for lag in [1, 2, 3]:
        # Shift revenue growth backward so we can correlate with lagged hiring signal
        merged[f"rev_growth_lead_{lag}"] = merged.groupby("ticker")["revenue_qoq_growth"].shift(-lag)

        clean = merged.dropna(subset=["hiring_momentum", f"rev_growth_lead_{lag}"])
        if len(clean) < 10:
            continue

        r, p = stats.pearsonr(clean["hiring_momentum"], clean[f"rev_growth_lead_{lag}"])
        n = len(clean)
        results.append({
            "lag_quarters": lag,
            "pearson_r": round(r, 4),
            "p_value": round(p, 4),
            "n_obs": n,
            "significant": p < 0.05,
        })

    return pd.DataFrame(results)


# ---------------------------------------------------------------------------
# 4. Per-company correlation — which companies show the strongest signal?
# ---------------------------------------------------------------------------

def per_company_correlation(momentum: pd.DataFrame, revenue: pd.DataFrame, lag: int = 1) -> pd.DataFrame:
    merged = pd.merge(momentum, revenue, on=["ticker", "quarter"], how="inner")
    merged = merged.sort_values(["ticker", "quarter"])
    merged["rev_growth_lead"] = merged.groupby("ticker")["revenue_qoq_growth"].shift(-lag)

    results = []
    for ticker, group in merged.groupby("ticker"):
        clean = group.dropna(subset=["hiring_momentum", "rev_growth_lead"])
        if len(clean) < 6:
            continue
        r, p = stats.pearsonr(clean["hiring_momentum"], clean["rev_growth_lead"])
        results.append({
            "ticker": ticker,
            "pearson_r": round(r, 4),
            "p_value": round(p, 4),
            "n_obs": len(clean),
            "significant": p < 0.05,
        })

    return pd.DataFrame(results).sort_values("pearson_r", ascending=False)


# ---------------------------------------------------------------------------
# 5. Long/short signal
#    Each quarter: rank companies by hiring momentum
#    Long top tercile, short bottom tercile
#    Measure: average revenue growth of long vs short portfolio next quarter
# ---------------------------------------------------------------------------

def construct_signal(momentum: pd.DataFrame, revenue: pd.DataFrame) -> pd.DataFrame:
    merged = pd.merge(momentum, revenue, on=["ticker", "quarter"], how="inner")
    merged = merged.sort_values(["ticker", "quarter"])
    merged["rev_growth_next"] = merged.groupby("ticker")["revenue_qoq_growth"].shift(-1)
    merged = merged.dropna(subset=["hiring_momentum", "rev_growth_next"])

    signal_results = []
    for quarter, group in merged.groupby("quarter"):
        if len(group) < 6:
            continue
        terciles = pd.qcut(group["hiring_momentum"], q=3, labels=["short", "neutral", "long"], duplicates="drop")
        if terciles.isna().all() or terciles.nunique() < 2:
            continue
        group = group.copy()
        group["signal"] = terciles

        long_return  = group[group["signal"] == "long"]["rev_growth_next"].mean()
        short_return = group[group["signal"] == "short"]["rev_growth_next"].mean()
        signal_results.append({
            "quarter": quarter,
            "long_avg_rev_growth":  round(long_return, 3),
            "short_avg_rev_growth": round(short_return, 3),
            "long_minus_short":     round(long_return - short_return, 3),
        })

    return pd.DataFrame(signal_results).sort_values("quarter")


# ---------------------------------------------------------------------------
# 6. Bias and methodology checks
# ---------------------------------------------------------------------------

def methodology_notes() -> str:
    return """
METHODOLOGY NOTES
=================

Signal construction:
  - Hiring momentum = 3-quarter rolling z-score of QoQ job count growth rate
  - Z-score normalization allows comparison across companies of different sizes
  - Minimum 2 quarters of history required before signal is valid

Lag correlation:
  - Pearson correlation between hiring momentum at t and revenue growth at t+k
  - Tested for k = 1, 2, 3 quarters forward
  - p < 0.05 threshold for significance (two-tailed)

Long/short portfolio:
  - Quarterly rebalancing
  - Top tercile by hiring momentum = long; bottom tercile = short
  - Outcome measured as avg revenue growth of portfolio next quarter
  - NOT a trading strategy — revenue growth, not stock returns

Known biases and limitations:
  1. Survivorship bias: universe excludes failed/acquired SaaS companies
     which may have had declining hiring before revenue collapse.
  2. Data snooping: universe was chosen ex-post. In live deployment, the
     universe must be defined before the signal is computed.
  3. LinkedIn posting counts are noisy — companies shift to referral hiring,
     use multiple job boards, or batch-post. Count changes may reflect hiring
     strategy shifts, not just hiring volume changes.
  4. Lag assumption: the 1-2 quarter lead time assumes a constant hiring-to-
     revenue conversion cycle. This varies significantly across segments
     (enterprise sales cycles vs. PLG).
  5. Synthetic data: demo mode generates data with an embedded signal by
     construction. Live deployment requires real LinkedIn data to validate.

Next steps for a production version:
  - Pull real job posting counts from LinkedIn via Apify or Diffbot
  - Augment with Glassdoor employee count changes (Macrotrends/Statista)
  - Add sector-adjusted hiring momentum (subtract sector median each quarter)
  - Test on out-of-sample period (train 2019-2022, test 2023-present)
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run_full_analysis():
    print("[momentum] Loading data...")
    counts, revenue = load_data()

    print("[momentum] Computing hiring momentum index...")
    momentum = compute_hiring_momentum(counts)
    momentum.to_csv(OUTPUT_DIR / "hiring_momentum.csv", index=False)

    print("[momentum] Running lag correlation analysis...")
    lag_results = lag_correlation_analysis(momentum, revenue)
    lag_results.to_csv(OUTPUT_DIR / "lag_correlations.csv", index=False)
    print(lag_results.to_string(index=False))

    print("\n[momentum] Per-company correlations (lag=1)...")
    company_results = per_company_correlation(momentum, revenue, lag=1)
    company_results.to_csv(OUTPUT_DIR / "per_company_correlations.csv", index=False)
    print(company_results.to_string(index=False))

    print("\n[momentum] Constructing long/short signal...")
    signal = construct_signal(momentum, revenue)
    signal.to_csv(OUTPUT_DIR / "signal_backtest.csv", index=False)

    avg_spread = signal["long_minus_short"].mean()
    print(f"\nAverage long-minus-short revenue growth spread: {avg_spread:.2f}pp per quarter")

    print(methodology_notes())
    return momentum, lag_results, company_results, signal


if __name__ == "__main__":
    run_full_analysis()
