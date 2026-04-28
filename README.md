# Job Posting Momentum as a Revenue Signal in SaaS

**Author:** Jessica Yang — University of Florida, B.S. Statistics  
**Universe:** 18 publicly traded SaaS companies  
**Language:** Python 3.10+

---

## Hypothesis

When a SaaS company accelerates its hiring, it is making a forward commitment of capital that typically reflects management's expectation of future revenue growth. If that signal is visible in publicly available job postings **before** it appears in quarterly earnings, it is exploitable as an alternative data signal.

This project tests that hypothesis using a reproducible statistical framework:
- Hiring momentum index (rolling z-score of QoQ job count growth)
- Lag correlation analysis at t+1, t+2, t+3 quarters
- Long/short portfolio backtest measuring fundamental revenue performance

---

## Project Structure

```
hiring-momentum/
├── universe.py           # 18-company SaaS universe definition
├── scraper.py            # LinkedIn job data collector (Apify) + synthetic fallback
├── momentum.py           # Core analytics: momentum index, lag correlation, signal
├── build_notebook.py     # Generates the analysis Jupyter notebook
├── requirements.txt
├── data/                 # Generated data files (gitignored)
│   ├── job_counts_quarterly.csv
│   └── revenue_quarterly.csv
└── output/               # Generated charts and results (gitignored)
    ├── hiring_momentum.csv
    ├── lag_correlations.csv
    ├── per_company_correlations.csv
    ├── signal_backtest.csv
    ├── hiring_momentum_index.png
    ├── lag_correlation_bars.png
    ├── per_company_correlations.png
    ├── long_short_backtest.png
    └── hubs_case_study.png
```

---

## Quickstart

```bash
# Install dependencies
pip install -r requirements.txt

# Run in demo mode (synthetic data, works offline)
python scraper.py --mode demo

# Run the full analysis
python momentum.py

# Build and open the notebook
python build_notebook.py
jupyter notebook hiring_momentum_analysis.ipynb
```

### Live mode (real LinkedIn data via Apify)

```bash
python scraper.py --mode live
```

Live mode queries the [Apify LinkedIn Jobs Search actor](https://apify.com/curious_coder/linkedin-jobs-search). The free tier handles the full 18-company universe. Results are cached locally so subsequent runs do not re-query.

---

## Methodology

### Hiring Momentum Index

Raw job count series are noisy and incomparable across companies — Salesforce posts thousands of jobs per quarter, DOMO posts hundreds. To normalize:

1. Compute QoQ growth rate of job postings per company
2. Apply a **4-quarter rolling z-score**: how many standard deviations above/below the company's own historical average is this quarter's growth rate?

A z-score of +1.5 means the company is hiring 1.5 standard deviations faster than its own historical baseline, regardless of absolute size. This makes HUBS and CRM directly comparable.

### Lag Correlation Analysis

Pearson correlation between hiring momentum at quarter *t* and revenue growth at quarter *t+k*, tested for k = 1, 2, 3. p < 0.05 threshold for significance.

### Long/Short Signal

Each quarter:
- **Long:** top tercile by hiring momentum
- **Short:** bottom tercile by hiring momentum
- **Outcome:** average QoQ revenue growth of each portfolio in the following quarter

This measures **fundamental predictability**, not stock return alpha.

---

## Known Limitations

1. **Survivorship bias** — universe excludes failed/acquired companies that may have shown declining hiring before collapse
2. **Data snooping** — in production, universe must be defined before signal computation
3. **LinkedIn noise** — posting counts shift with hiring strategy changes, not just volume
4. **Lag variability** — enterprise sales cycles vary significantly across segments
5. **Demo mode** — synthetic data has an embedded signal by construction; live data required for real validation

---

## Universe

| Ticker | Company | Sector |
|--------|---------|--------|
| HUBS | HubSpot | CRM/Marketing |
| CRM | Salesforce | CRM/Marketing |
| NOW | ServiceNow | ITSM/Workflow |
| DDOG | Datadog | Observability |
| SNOW | Snowflake | Data Cloud |
| ADBE | Adobe | Creative/DX |
| WDAY | Workday | HCM/Finance |
| VEEV | Veeva Systems | Life Sciences |
| ZS | Zscaler | Cybersecurity |
| CRWD | CrowdStrike | Cybersecurity |
| MDB | MongoDB | Database |
| NET | Cloudflare | Networking |
| BILL | Bill.com | FinTech/SMB |
| ZI | ZoomInfo | GTM Intelligence |
| GTLB | GitLab | DevOps |
| DOMO | Domo | BI/Analytics |
| ESTC | Elastic | Search/Observability |
| S | SentinelOne | Cybersecurity |

---

## Next Steps

- Pull real LinkedIn data via Apify for historical validation
- Add Glassdoor employee count changes as a corroborating signal
- Sector-adjusted momentum (subtract sector median each quarter)
- Out-of-sample test: train 2019–2022, test 2023–present
- Extend to stock return prediction (vs. current fundamental focus)
