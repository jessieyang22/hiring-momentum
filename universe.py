"""
Universe definition for Job Posting Momentum Signal project.
15 SaaS companies with tickers, LinkedIn company IDs, and sector tags.
"""

UNIVERSE = [
    # Core 6 coverage universe
    {"ticker": "HUBS", "name": "HubSpot",        "linkedin_slug": "hubspot",          "sector": "CRM/Marketing"},
    {"ticker": "CRM",  "name": "Salesforce",      "linkedin_slug": "salesforce",       "sector": "CRM/Marketing"},
    {"ticker": "NOW",  "name": "ServiceNow",      "linkedin_slug": "servicenow",       "sector": "ITSM/Workflow"},
    {"ticker": "DDOG", "name": "Datadog",          "linkedin_slug": "datadog",          "sector": "Observability"},
    {"ticker": "SNOW", "name": "Snowflake",        "linkedin_slug": "snowflake-computing", "sector": "Data Cloud"},
    {"ticker": "ADBE", "name": "Adobe",            "linkedin_slug": "adobe",            "sector": "Creative/DX"},
    # Expanded universe
    {"ticker": "WDAY", "name": "Workday",          "linkedin_slug": "workday",          "sector": "HCM/Finance"},
    {"ticker": "VEEV", "name": "Veeva Systems",    "linkedin_slug": "veeva-systems",    "sector": "Life Sciences"},
    {"ticker": "ZS",   "name": "Zscaler",          "linkedin_slug": "zscaler",          "sector": "Cybersecurity"},
    {"ticker": "CRWD", "name": "CrowdStrike",      "linkedin_slug": "crowdstrike",      "sector": "Cybersecurity"},
    {"ticker": "MDB",  "name": "MongoDB",          "linkedin_slug": "mongodb",          "sector": "Database"},
    {"ticker": "NET",  "name": "Cloudflare",       "linkedin_slug": "cloudflare",       "sector": "Networking"},
    {"ticker": "BILL", "name": "Bill.com",         "linkedin_slug": "bill-com",         "sector": "FinTech/SMB"},
    {"ticker": "ZI",   "name": "ZoomInfo",         "linkedin_slug": "zoominfo",         "sector": "GTM Intelligence"},
    {"ticker": "GTLB", "name": "GitLab",           "linkedin_slug": "gitlab-com",       "sector": "DevOps"},
    {"ticker": "DOMO", "name": "Domo",             "linkedin_slug": "domo-inc-",        "sector": "BI/Analytics"},
    {"ticker": "ESTC", "name": "Elastic",          "linkedin_slug": "elastic-co",       "sector": "Search/Observability"},
    {"ticker": "S",    "name": "SentinelOne",      "linkedin_slug": "sentinelone",      "sector": "Cybersecurity"},
]

TICKERS = [c["ticker"] for c in UNIVERSE]
SLUG_TO_TICKER = {c["linkedin_slug"]: c["ticker"] for c in UNIVERSE}
TICKER_TO_NAME = {c["ticker"]: c["name"] for c in UNIVERSE}
