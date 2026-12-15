"""Candidate company -> applicant-tracking-system board mappings, and the URL forms we accept.

Every candidate is a GUESS until the archived board itself confirms it: the
download step keeps a candidate only when a parsed snapshot's page title or
board name matches the company (see `firm_research.download.verify_identity`).
Names, failures and reasons are written to data/firm/universe_log.csv.
"""
import re

# ticker: (company name words used for identity checks, [(ats, token), ...])
CANDIDATES = {
    # v1 names
    'ADBE': ('adobe', [('greenhouse', 'adobe'), ('lever', 'adobe')]),
    'CRM': ('salesforce', [('greenhouse', 'salesforce'), ('lever', 'salesforce')]),
    'NOW': ('servicenow', [('greenhouse', 'servicenow'), ('lever', 'servicenow')]),
    'HUBS': ('hubspot', [('greenhouse', 'hubspot'), ('greenhouse', 'hubspotjobs'), ('lever', 'hubspot')]),
    'DDOG': ('datadog', [('greenhouse', 'datadog')]),
    'SNOW': ('snowflake', [('greenhouse', 'snowflake'), ('lever', 'snowflake'), ('greenhouse', 'snowflakecomputing'), ('ashby', 'snowflake')]),
    'WDAY': ('workday', [('greenhouse', 'workday'), ('lever', 'workday')]),
    'VEEV': ('veeva', [('lever', 'veeva'), ('greenhouse', 'veeva')]),
    'CRWD': ('crowdstrike', [('greenhouse', 'crowdstrike'), ('lever', 'crowdstrike')]),
    'NET': ('cloudflare', [('greenhouse', 'cloudflare')]),
    'MDB': ('mongodb', [('greenhouse', 'mongodb')]),
    'ZS': ('zscaler', [('greenhouse', 'zscaler'), ('lever', 'zscaler')]),
    # expansion
    'OKTA': ('okta', [('greenhouse', 'okta')]),
    'TWLO': ('twilio', [('greenhouse', 'twilio')]),
    'DOCU': ('docusign', [('greenhouse', 'docusign'), ('lever', 'docusign')]),
    'ESTC': ('elastic', [('greenhouse', 'elastic'), ('lever', 'elastic')]),
    'PATH': ('uipath', [('greenhouse', 'uipath'), ('lever', 'uipath')]),
    'GTLB': ('gitlab', [('greenhouse', 'gitlab'), ('lever', 'gitlab')]),
    'S': ('sentinel', [('greenhouse', 'sentinellabs'), ('greenhouse', 'sentinelone'), ('lever', 'sentinelone')]),
    'CFLT': ('confluent', [('greenhouse', 'confluent'), ('lever', 'confluent'), ('ashby', 'confluent')]),
    'BILL': ('bill', [('greenhouse', 'billcom'), ('lever', 'bill'), ('lever', 'billcom')]),
    'TEAM': ('atlassian', [('lever', 'atlassian'), ('greenhouse', 'atlassian')]),
    'ZM': ('zoom', [('greenhouse', 'zoom'), ('lever', 'zoom'), ('greenhouse', 'zoomvideo')]),
    'BOX': ('box', [('greenhouse', 'boxinc'), ('greenhouse', 'box')]),
    'DT': ('dynatrace', [('greenhouse', 'dynatrace'), ('lever', 'dynatrace')]),
    'FROG': ('jfrog', [('greenhouse', 'jfrog'), ('lever', 'jfrog')]),
    'ASAN': ('asana', [('greenhouse', 'asana'), ('lever', 'asana')]),
    'PD': ('pagerduty', [('greenhouse', 'pagerduty'), ('lever', 'pagerduty')]),
    'U': ('unity', [('greenhouse', 'unity3d'), ('lever', 'unity')]),
    'DOCN': ('digitalocean', [('greenhouse', 'digitalocean98'), ('greenhouse', 'digitalocean'), ('lever', 'digitalocean')]),
    'BRZE': ('braze', [('greenhouse', 'braze'), ('lever', 'braze')]),
    'AMPL': ('amplitude', [('greenhouse', 'amplitude'), ('lever', 'amplitude'), ('ashby', 'amplitude')]),
    'FSLY': ('fastly', [('greenhouse', 'fastly'), ('lever', 'fastly')]),
    'TOST': ('toast', [('greenhouse', 'toast'), ('lever', 'toast')]),
    'IOT': ('samsara', [('greenhouse', 'samsara'), ('lever', 'samsara')]),
    'KVYO': ('klaviyo', [('greenhouse', 'klaviyo'), ('lever', 'klaviyo')]),
    'RBRK': ('rubrik', [('greenhouse', 'rubrik'), ('lever', 'rubrik')]),
    'DUOL': ('duolingo', [('greenhouse', 'duolingo'), ('lever', 'duolingo')]),
    'ZI': ('zoominfo', [('greenhouse', 'zoominfo'), ('lever', 'zoominfo')]),
    'PLTR': ('palantir', [('lever', 'palantir'), ('greenhouse', 'palantir')]),
    'AI': ('c3', [('greenhouse', 'c3iot'), ('lever', 'c3iot'), ('lever', 'c3ai')]),
    'YEXT': ('yext', [('greenhouse', 'yext'), ('lever', 'yext')]),
    'ZUO': ('zuora', [('greenhouse', 'zuora'), ('lever', 'zuora')]),
    'APPN': ('appian', [('greenhouse', 'appian'), ('lever', 'appian')]),
    'NCNO': ('ncino', [('greenhouse', 'ncino'), ('lever', 'ncino')]),
    'PCOR': ('procore', [('greenhouse', 'procoretechnologies'), ('greenhouse', 'procore'), ('lever', 'procore')]),
    'APPF': ('appfolio', [('greenhouse', 'appfolio'), ('lever', 'appfolio'), ('ashby', 'appfolio')]),
    'TENB': ('tenable', [('greenhouse', 'tenableinc'), ('greenhouse', 'tenable'), ('lever', 'tenable')]),
    'RPD': ('rapid7', [('greenhouse', 'rapid7'), ('lever', 'rapid7')]),
    'WK': ('workiva', [('greenhouse', 'workiva'), ('lever', 'workiva')]),
    'SPT': ('sprout', [('greenhouse', 'sproutsocial'), ('lever', 'sproutsocial')]),
    'DBX': ('dropbox', [('greenhouse', 'dropbox'), ('lever', 'dropbox')]),
    'FIVN': ('five9', [('greenhouse', 'five9'), ('lever', 'five9')]),
    'BIGC': ('bigcommerce', [('greenhouse', 'bigcommerce'), ('lever', 'bigcommerce')]),
    'ZETA': ('zeta', [('greenhouse', 'zetaglobal'), ('lever', 'zetaglobal')]),
    'SEMR': ('semrush', [('greenhouse', 'semrush'), ('lever', 'semrush')]),
    'DV': ('doubleverify', [('greenhouse', 'doubleverify'), ('lever', 'doubleverify')]),
    'IAS': ('integral', [('greenhouse', 'integralads'), ('lever', 'integralads')]),
    'CWAN': ('clearwater', [('greenhouse', 'clearwateranalytics'), ('lever', 'clearwateranalytics')]),
    'ALKT': ('alkami', [('greenhouse', 'alkami'), ('lever', 'alkami')]),
    'JAMF': ('jamf', [('greenhouse', 'jamf'), ('lever', 'jamf')]),
    'NTNX': ('nutanix', [('greenhouse', 'nutanix'), ('lever', 'nutanix')]),
    'RNG': ('ringcentral', [('greenhouse', 'ringcentral'), ('lever', 'ringcentral')]),
    'INTA': ('intapp', [('greenhouse', 'intapp'), ('lever', 'intapp')]),
    'BL': ('blackline', [('greenhouse', 'blackline'), ('lever', 'blackline')]),
    'DOMO': ('domo', [('greenhouse', 'domo'), ('lever', 'domo')]),
    'QLYS': ('qualys', [('greenhouse', 'qualys'), ('lever', 'qualys')]),
    'VRNS': ('varonis', [('greenhouse', 'varonis'), ('lever', 'varonis')]),
    'CXM': ('sprinklr', [('greenhouse', 'sprinklr'), ('lever', 'sprinklr')]),
    'BAND': ('bandwidth', [('greenhouse', 'bandwidth'), ('lever', 'bandwidth')]),
    'CVLT': ('commvault', [('greenhouse', 'commvault'), ('lever', 'commvault')]),
    'TTD': ('trade desk', [('greenhouse', 'thetradedesk'), ('lever', 'thetradedesk')]),
    'VERX': ('vertex', [('greenhouse', 'vertexinc'), ('lever', 'vertexinc')]),
    'EXFY': ('expensify', [('greenhouse', 'expensify'), ('lever', 'expensify'), ('ashby', 'expensify')]),
    'SAIL': ('sailpoint', [('greenhouse', 'sailpoint'), ('lever', 'sailpoint')]),
    'OLO': ('olo', [('greenhouse', 'olo'), ('lever', 'olo')]),
    'APP': ('applovin', [('greenhouse', 'applovin'), ('lever', 'applovin')]),
    'PAYC': ('paycom', [('greenhouse', 'paycom'), ('lever', 'paycom')]),
    'PCTY': ('paylocity', [('greenhouse', 'paylocity'), ('lever', 'paylocity')]),
    'AVPT': ('avepoint', [('greenhouse', 'avepoint'), ('lever', 'avepoint')]),
    'PEGA': ('pega', [('greenhouse', 'pegasystems'), ('lever', 'pegasystems')]),
    'MQ': ('marqeta', [('greenhouse', 'marqeta'), ('lever', 'marqeta')]),
    'WEAV': ('weave', [('greenhouse', 'weave'), ('greenhouse', 'weavehq'), ('lever', 'weave')]),
    'FRSH': ('freshworks', [('greenhouse', 'freshworks'), ('lever', 'freshworks')]),
    'MNDY': ('monday', [('greenhouse', 'mondaycom'), ('lever', 'mondaycom')]),
    'GWRE': ('guidewire', [('greenhouse', 'guidewire'), ('lever', 'guidewire')]),
    'ADSK': ('autodesk', [('greenhouse', 'autodesk'), ('lever', 'autodesk')]),
    'PANW': ('palo alto', [('greenhouse', 'paloaltonetworks'), ('lever', 'paloaltonetworks')]),
    'FTNT': ('fortinet', [('greenhouse', 'fortinet'), ('lever', 'fortinet')]),
    'CYBR': ('cyberark', [('greenhouse', 'cyberark'), ('lever', 'cyberark')]),
    'TYL': ('tyler', [('greenhouse', 'tylertech'), ('lever', 'tylertech')]),
    'MANH': ('manhattan', [('greenhouse', 'manhattanassociates'), ('lever', 'manhattanassociates')]),
    'INTU': ('intuit', [('greenhouse', 'intuit'), ('lever', 'intuit')]),
}

# Strings that must appear in an archived board body for the mapping to count as verified.
# Deliberately NOT the bare ATS token when the token is a generic word (box, zoom, toast...).
IDENTITY = {
    'ADBE': r'adobe', 'CRM': r'salesforce', 'NOW': r'servicenow', 'HUBS': r'hubspot', 'DDOG': r'datadog',
    'SNOW': r'snowflake', 'WDAY': r'workday', 'VEEV': r'veeva', 'CRWD': r'crowdstrike', 'NET': r'cloudflare',
    'MDB': r'mongodb', 'ZS': r'zscaler', 'OKTA': r'okta', 'TWLO': r'twilio', 'DOCU': r'docusign',
    'ESTC': r'elastic\.co|elasticsearch|elastic n\.?v', 'PATH': r'uipath', 'GTLB': r'gitlab', 'S': r'sentinelone|sentinel labs',
    'CFLT': r'confluent', 'BILL': r'bill\.com|billcom|bill holdings', 'TEAM': r'atlassian', 'ZM': r'zoom\.us|zoom video',
    'BOX': r'box\.com|box, inc|boxinc', 'DT': r'dynatrace', 'FROG': r'jfrog', 'ASAN': r'asana', 'PD': r'pagerduty',
    'U': r'unity3d|unity technologies|unity\.com', 'DOCN': r'digitalocean', 'BRZE': r'braze', 'AMPL': r'amplitude',
    'FSLY': r'fastly', 'TOST': r'toasttab|toast, inc|toast inc', 'IOT': r'samsara', 'KVYO': r'klaviyo', 'RBRK': r'rubrik',
    'DUOL': r'duolingo', 'ZI': r'zoominfo', 'PLTR': r'palantir', 'AI': r'c3\.ai|c3iot|c3 ai|c3 iot', 'YEXT': r'yext',
    'ZUO': r'zuora', 'APPN': r'appian', 'NCNO': r'ncino', 'PCOR': r'procore', 'APPF': r'appfolio', 'TENB': r'tenable',
    'RPD': r'rapid7', 'WK': r'workiva', 'SPT': r'sprout social|sproutsocial', 'DBX': r'dropbox', 'FIVN': r'five9',
    'BIGC': r'bigcommerce', 'ZETA': r'zeta global|zetaglobal', 'SEMR': r'semrush', 'DV': r'doubleverify',
    'IAS': r'integral ad|integralads', 'CWAN': r'clearwater analytics|cwan', 'ALKT': r'alkami', 'JAMF': r'jamf',
    'NTNX': r'nutanix', 'RNG': r'ringcentral', 'INTA': r'intapp', 'BL': r'blackline', 'DOMO': r'domo',
    'QLYS': r'qualys', 'VRNS': r'varonis', 'CXM': r'sprinklr', 'BAND': r'bandwidth\.com|bandwidth inc', 'CVLT': r'commvault',
    'TTD': r'trade desk|thetradedesk', 'VERX': r'vertex inc|vertexinc', 'EXFY': r'expensify', 'SAIL': r'sailpoint',
    'OLO': r'olo\.com|olo inc', 'APP': r'applovin', 'PAYC': r'paycom', 'PCTY': r'paylocity', 'AVPT': r'avepoint',
    'PEGA': r'pegasystems|pega\.com', 'MQ': r'marqeta', 'WEAV': r'getweave|weave communications', 'FRSH': r'freshworks',
    'MNDY': r'monday\.com', 'GWRE': r'guidewire', 'ADSK': r'autodesk', 'PANW': r'palo alto networks|paloaltonetworks',
    'FTNT': r'fortinet', 'CYBR': r'cyberark', 'TYL': r'tyler tech', 'MANH': r'manhattan associates', 'INTU': r'intuit',
}

# Exact Wayback lookups (CDX canonicalizes scheme, port, www and a trailing slash). Prefix scans of a
# whole board host are avoided on purpose: they walk every archived job page and time out.
ATS_LOOKUPS = {
    'greenhouse': ['boards.greenhouse.io/{t}', 'boards.greenhouse.io/embed/job_board?for={t}', 'job-boards.greenhouse.io/{t}',
                   *[f'{h}/v1/boards/{{t}}/{e}' for h in ('api.greenhouse.io', 'boards-api.greenhouse.io') for e in ('jobs', 'departments')],
                   'api.greenhouse.io/v1/boards/{t}/departments?render_as=tree'],
    'lever': ['jobs.lever.co/{t}', 'api.lever.co/v0/postings/{t}', 'api.lever.co/v0/postings/{t}?mode=json'],
    'ashby': ['jobs.ashbyhq.com/{t}', 'api.ashbyhq.com/posting-api/job-board/{t}'],
}


def listing_regexes(ats, token):
    """URL forms that show the WHOLE board (not one job, not a filtered view)."""
    t = re.escape(token)
    host = r'(?:https?://)?(?:www\.)?'
    port = r'(?::\d+)?'
    if ats == 'greenhouse':
        return {
            'gh_html': host + r'boards\.greenhouse\.io' + port + '/' + t + r'/?(?:\?(?:t=[^&]*|gh_src=[^&]*|&)*)?$',
            'gh_embed': host + r'boards\.greenhouse\.io' + port + r'/embed/job_board\?for=' + t + r'(?:&(?:b|t|gh_src)=[^&]*)*$',
            'gh_api_jobs': host + r'(?:boards-)?api\.greenhouse\.io' + port + '/v1/boards/' + t + r'/(?:embed/)?jobs/?(?:\?content=true)?$',
            'gh_api_departments': host + r'(?:boards-)?api\.greenhouse\.io' + port + '/v1/boards/' + t + r'/(?:embed/)?departments/?(?:\?render_as=tree)?$',
            'gh_job_boards': host + r'job-boards\.greenhouse\.io' + port + '/' + t + r'/?$',
        }
    if ats == 'lever':
        return {
            'lever_html': host + r'jobs\.lever\.co' + port + '/' + t + r'/?$',
            'lever_api': host + r'api\.lever\.co' + port + '/v0/postings/' + t + r'/?(?:\?mode=json)?$',
        }
    if ats == 'ashby':
        return {
            'ashby_html': host + r'jobs\.ashbyhq\.com' + port + '/' + t + r'/?$',
            'ashby_api': host + r'api\.ashbyhq\.com' + port + '/posting-api/job-board/' + t + r'/?(?:\?includeCompensation=(?:true|false))?$',
        }
    raise ValueError(ats)


def listing_kind(ats, token, url):
    for kind, rx in listing_regexes(ats, token).items():
        if re.match(rx, url, flags=re.I):
            return kind
    return None
