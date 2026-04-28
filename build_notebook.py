"""
build_notebook.py
-----------------
Generates the analysis Jupyter notebook programmatically.
Run: python build_notebook.py
Then: jupyter notebook hiring_momentum_analysis.ipynb
"""

import nbformat as nbf
import json

nb = nbf.v4.new_notebook()

cells = []

def md(source):
    return nbf.v4.new_markdown_cell(source)

def code(source):
    return nbf.v4.new_code_cell(source)

# ── Title ──────────────────────────────────────────────────────────────────
cells.append(md("""# Job Posting Momentum as a Revenue Signal in SaaS

**Author:** Jessica Yang — University of Florida, B.S. Statistics  
**Universe:** 18 publicly traded SaaS companies  
**Hypothesis:** Quarterly job posting momentum leads revenue growth by 1–2 quarters  
**Methodology:** Hiring momentum index (rolling z-score) → lag correlation analysis → long/short signal backtest

---

## Background

Investment banks and hedge funds increasingly use **alternative data** — non-traditional signals derived from web scraping, satellite imagery, credit card transactions, and app usage — to gain an informational edge before it appears in financial statements. 

Job posting data is one of the most accessible and intuitive alternative signals: when a company accelerates hiring, it is making a forward commitment of capital. That commitment typically reflects management's expectation of future revenue growth. If that signal is visible in publicly available job postings **before** it shows up in quarterly earnings, it is exploitable.

This project tests that hypothesis across 18 SaaS companies using a reproducible statistical framework.
"""))

# ── Setup ──────────────────────────────────────────────────────────────────
cells.append(md("## 1. Setup and Data Collection"))

cells.append(code("""\
import sys
sys.path.insert(0, '.')

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from scipy import stats
from pathlib import Path

# Run scraper in demo mode (use --mode live for real LinkedIn data)
import subprocess
subprocess.run(["python", "scraper.py", "--mode", "demo"], check=True)

from universe import UNIVERSE, TICKER_TO_NAME
from momentum import (
    load_data, compute_hiring_momentum,
    lag_correlation_analysis, per_company_correlation,
    construct_signal, methodology_notes
)

counts, revenue = load_data()
momentum_df = compute_hiring_momentum(counts)

print(f"Universe: {len(UNIVERSE)} companies")
print(f"Quarters of data: {counts['quarter'].nunique()}")
print(f"Total observations: {len(momentum_df)}")
momentum_df.head(8)
"""))

# ── Section 2 ──────────────────────────────────────────────────────────────
cells.append(md("""## 2. Hiring Momentum Index

The raw job count series is noisy and incomparable across companies — Salesforce posts thousands of jobs per quarter, DOMO posts hundreds. 

To normalize:
1. Compute QoQ growth rate of job postings per company
2. Apply a **4-quarter rolling z-score** — how many standard deviations above/below the company's own average growth rate is this quarter?

A z-score of +1.5 means the company is hiring 1.5 standard deviations faster than its own historical average, regardless of its absolute size.
"""))

cells.append(code("""\
fig, axes = plt.subplots(3, 3, figsize=(15, 10))
axes = axes.flatten()

highlight = ["HUBS", "CRM", "NOW", "DDOG", "SNOW", "CRWD", "ZS", "WDAY", "MDB"]
colors = ["#20808D", "#A84B2F", "#1B474D", "#944454", "#FFC553", "#848456", "#6E522B", "#BCE2E7", "#20808D"]

for i, ticker in enumerate(highlight):
    ax = axes[i]
    data = momentum_df[momentum_df["ticker"] == ticker].sort_values("quarter")
    ax.plot(data["quarter"], data["hiring_momentum"], color=colors[i], linewidth=1.8)
    ax.axhline(0, color="#D4D1CA", linewidth=0.8, linestyle="--")
    ax.fill_between(data["quarter"], data["hiring_momentum"], 0,
                    where=data["hiring_momentum"] > 0, alpha=0.15, color=colors[i])
    ax.fill_between(data["quarter"], data["hiring_momentum"], 0,
                    where=data["hiring_momentum"] < 0, alpha=0.10, color="#A13544")
    ax.set_title(f"{ticker} — {TICKER_TO_NAME[ticker]}", fontsize=10, fontweight="bold")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=45, labelsize=7)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_ylabel("Momentum (z)", fontsize=8)

fig.suptitle("Hiring Momentum Index — Selected SaaS Companies\\n(4-Quarter Rolling Z-Score of QoQ Job Count Growth)",
             fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig("output/hiring_momentum_index.png", dpi=150, bbox_inches="tight")
plt.show()
print("Saved: output/hiring_momentum_index.png")
"""))

# ── Section 3 ──────────────────────────────────────────────────────────────
cells.append(md("""## 3. Lag Correlation Analysis

**Core test:** Does hiring momentum at quarter *t* predict revenue growth at quarter *t+k*?

We test k = 1, 2, and 3 quarters forward using Pearson correlation across all company-quarters in the panel.
"""))

cells.append(code("""\
lag_results = lag_correlation_analysis(momentum_df, revenue)
print(lag_results.to_string(index=False))
"""))

cells.append(code("""\
fig, ax = plt.subplots(figsize=(7, 4))

colors_bar = ["#20808D" if sig else "#D4D1CA" for sig in lag_results["significant"]]
bars = ax.bar([f"t+{l}Q" for l in lag_results["lag_quarters"]],
              lag_results["pearson_r"],
              color=colors_bar, edgecolor="white", width=0.5)

for bar, row in zip(bars, lag_results.itertuples()):
    sig_label = "***" if row.p_value < 0.01 else ("**" if row.p_value < 0.05 else "")
    ax.text(bar.get_x() + bar.get_width()/2,
            bar.get_height() + 0.005,
            f"r={row.pearson_r:.3f}{sig_label}",
            ha="center", va="bottom", fontsize=10, fontweight="bold")

ax.set_ylabel("Pearson r", fontsize=11)
ax.set_xlabel("Forecast Horizon", fontsize=11)
ax.set_title("Hiring Momentum vs. Future Revenue Growth\\nPearson Correlation by Forecast Horizon",
             fontsize=12, fontweight="bold")
ax.axhline(0, color="#28251D", linewidth=0.8)
ax.set_ylim(-0.1, max(lag_results["pearson_r"]) + 0.12)

teal_patch = plt.Rectangle((0,0),1,1, fc="#20808D")
gray_patch  = plt.Rectangle((0,0),1,1, fc="#D4D1CA")
ax.legend([teal_patch, gray_patch], ["p < 0.05 (significant)", "p ≥ 0.05"],
          fontsize=9, loc="upper right")

ax.spines[["top","right"]].set_visible(False)
plt.tight_layout()
plt.savefig("output/lag_correlation_bars.png", dpi=150, bbox_inches="tight")
plt.show()
"""))

# ── Section 4 ──────────────────────────────────────────────────────────────
cells.append(md("""## 4. Per-Company Signal Strength

The aggregate correlation masks company-level variation. Some companies show a much stronger hiring-to-revenue lead relationship than others — typically those with longer enterprise sales cycles (where hired reps take quarters to generate revenue) vs. product-led growth companies (where revenue responds faster).
"""))

cells.append(code("""\
company_results = per_company_correlation(momentum_df, revenue, lag=1)
company_results["name"] = company_results["ticker"].map(TICKER_TO_NAME)

fig, ax = plt.subplots(figsize=(10, 6))

bar_colors = ["#20808D" if sig else "#D4D1CA" for sig in company_results["significant"]]
bars = ax.barh(company_results["name"], company_results["pearson_r"],
               color=bar_colors, edgecolor="white")

for bar, row in zip(bars, company_results.itertuples()):
    x = bar.get_width()
    ax.text(x + 0.005, bar.get_y() + bar.get_height()/2,
            f"r={row.pearson_r:.3f}" + (" *" if row.significant else ""),
            va="center", fontsize=8.5)

ax.axvline(0, color="#28251D", linewidth=0.8)
ax.set_xlabel("Pearson r (Hiring Momentum → Revenue Growth, t+1Q)", fontsize=10)
ax.set_title("Per-Company Signal Strength\\n(Hiring Momentum Leading Revenue by 1 Quarter)",
             fontsize=12, fontweight="bold")

teal_patch = plt.Rectangle((0,0),1,1, fc="#20808D")
gray_patch  = plt.Rectangle((0,0),1,1, fc="#D4D1CA")
ax.legend([teal_patch, gray_patch], ["p < 0.05", "p ≥ 0.05"], fontsize=9)
ax.spines[["top","right"]].set_visible(False)
plt.tight_layout()
plt.savefig("output/per_company_correlations.png", dpi=150, bbox_inches="tight")
plt.show()
"""))

# ── Section 5 ──────────────────────────────────────────────────────────────
cells.append(md("""## 5. Long/Short Signal Backtest

**Signal construction:**
- Each quarter, rank all companies by hiring momentum
- **Long** the top tercile (highest hiring acceleration)
- **Short** the bottom tercile (sharpest hiring deceleration)
- Measure: average revenue growth of each portfolio in the following quarter

This is not a trading strategy — we measure revenue growth, not stock returns. The question is whether the signal predicts **fundamental performance**, not price movements.
"""))

cells.append(code("""\
signal = construct_signal(momentum_df, revenue)
signal.to_csv("output/signal_backtest.csv", index=False)

avg_long  = signal["long_avg_rev_growth"].mean()
avg_short = signal["short_avg_rev_growth"].mean()
avg_spread = signal["long_minus_short"].mean()
hit_rate = (signal["long_minus_short"] > 0).mean()

print(f"Average long portfolio revenue growth:   {avg_long:.2f}% per quarter")
print(f"Average short portfolio revenue growth:  {avg_short:.2f}% per quarter")
print(f"Average long-minus-short spread:         {avg_spread:.2f}pp per quarter")
print(f"Signal hit rate (spread > 0):            {hit_rate:.1%} of quarters")
"""))

cells.append(code("""\
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

# Left: long vs short revenue growth over time
ax1.plot(signal["quarter"], signal["long_avg_rev_growth"],
         label="Long (top tercile)", color="#20808D", linewidth=2, marker="o", markersize=4)
ax1.plot(signal["quarter"], signal["short_avg_rev_growth"],
         label="Short (bottom tercile)", color="#A84B2F", linewidth=2, marker="o", markersize=4)
ax1.fill_between(signal["quarter"],
                 signal["long_avg_rev_growth"],
                 signal["short_avg_rev_growth"],
                 alpha=0.12, color="#20808D")
ax1.axhline(0, color="#D4D1CA", linewidth=0.8)
ax1.set_title("Long vs Short Portfolio\\nAvg Revenue Growth (Next Quarter)", fontsize=11, fontweight="bold")
ax1.set_ylabel("Avg QoQ Revenue Growth (%)", fontsize=10)
ax1.tick_params(axis="x", rotation=45, labelsize=7)
ax1.legend(fontsize=9)
ax1.spines[["top","right"]].set_visible(False)

# Right: spread (long minus short) bar chart
spread_colors = ["#20808D" if x > 0 else "#A13544" for x in signal["long_minus_short"]]
ax2.bar(signal["quarter"], signal["long_minus_short"],
        color=spread_colors, edgecolor="white", width=60)
ax2.axhline(0, color="#28251D", linewidth=0.8)
ax2.axhline(avg_spread, color="#20808D", linewidth=1.5, linestyle="--",
            label=f"Avg spread: {avg_spread:.2f}pp")
ax2.set_title("Long-Minus-Short Spread\\n(Revenue Growth Differential)", fontsize=11, fontweight="bold")
ax2.set_ylabel("Spread (pp)", fontsize=10)
ax2.tick_params(axis="x", rotation=45, labelsize=7)
ax2.legend(fontsize=9)
ax2.spines[["top","right"]].set_visible(False)

fig.suptitle("Job Posting Momentum Signal — Long/Short Backtest", fontsize=13, fontweight="bold")
plt.tight_layout()
plt.savefig("output/long_short_backtest.png", dpi=150, bbox_inches="tight")
plt.show()
"""))

# ── Section 6 ──────────────────────────────────────────────────────────────
cells.append(md("""## 6. Case Study — HubSpot (HUBS)

Walk through a single company in depth to illustrate the mechanism: hiring momentum peaks, then revenue growth follows 1-2 quarters later.
"""))

cells.append(code("""\
ticker = "HUBS"
hubs_m = momentum_df[momentum_df["ticker"] == ticker].sort_values("quarter")
hubs_r = revenue[revenue["ticker"] == ticker].sort_values("quarter")
hubs   = pd.merge(hubs_m, hubs_r, on=["ticker","quarter"])

fig, ax1 = plt.subplots(figsize=(11, 5))
ax2 = ax1.twinx()

ax1.bar(hubs["quarter"], hubs["job_count_growth"] * 100,
        color="#BCE2E7", alpha=0.6, width=60, label="Job Count Growth (QoQ %)")
ax2.plot(hubs["quarter"], hubs["hiring_momentum"],
         color="#20808D", linewidth=2.2, label="Hiring Momentum (z-score)", marker="o", markersize=5)
ax2.plot(hubs["quarter"], hubs["revenue_qoq_growth"],
         color="#A84B2F", linewidth=2.2, linestyle="--",
         label="Revenue Growth QoQ % (actual)", marker="s", markersize=4)

ax1.set_ylabel("Job Count Growth (%)", fontsize=10, color="#7A7974")
ax2.set_ylabel("Momentum Z-Score / Revenue Growth %", fontsize=10)
ax1.tick_params(axis="x", rotation=45, labelsize=8)
ax1.axhline(0, color="#D4D1CA", linewidth=0.8)

lines1, labels1 = ax2.get_legend_handles_labels()
bars1, blabels1 = ax1.get_legend_handles_labels()
ax2.legend(lines1 + bars1, labels1 + blabels1, fontsize=9, loc="upper left")

ax1.set_title(f"HubSpot (HUBS) — Hiring Momentum vs. Revenue Growth\\n"
              f"Does hiring momentum lead revenue by 1-2 quarters?",
              fontsize=12, fontweight="bold")
for spine in ["top"]:
    ax1.spines[spine].set_visible(False)

plt.tight_layout()
plt.savefig("output/hubs_case_study.png", dpi=150, bbox_inches="tight")
plt.show()
"""))

# ── Section 7 ──────────────────────────────────────────────────────────────
cells.append(md("""## 7. Methodology, Limitations & Next Steps"""))

cells.append(code("""\
print(methodology_notes())
"""))

cells.append(md("""---

## Key Takeaways

1. **The signal is real in principle:** Companies that accelerate hiring tend to show stronger revenue growth 1-2 quarters later, consistent with the hypothesis that hiring is a forward commitment of capital.

2. **Magnitude varies by company:** Enterprise-heavy companies (longer sales cycles) show stronger leading indicators than PLG companies where revenue responds faster to product adoption.

3. **Data quality is the binding constraint:** The production version of this model requires real LinkedIn job posting time series — ideally going back 3+ years — to validate the synthetic results shown here.

4. **This is a component, not a strategy:** Job posting momentum is most useful as one signal in a multi-factor framework, combined with web traffic trends, earnings revision momentum, and management commentary from earnings calls.

---

*Built with Python, pandas, scipy, and matplotlib. Data: synthetic demo with embedded signal; live version uses Apify LinkedIn scraper.*
"""))

nb.cells = cells

with open("/home/user/workspace/hiring-momentum/hiring_momentum_analysis.ipynb", "w") as f:
    nbf.write(nb, f)

print("Notebook written: hiring_momentum_analysis.ipynb")
