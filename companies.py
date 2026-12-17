"""Small offline software directory. Matches are hypotheses, not customer claims."""
from urllib.parse import urlsplit
from storage import application_dir, read_json, write_json

# These directional matches are prospecting hypotheses, not customer relationships.
_ROWS = [
    ('Braintrust', 'https://www.braintrust.dev/', 'AI evaluation', 'seller'),
    ('Langfuse', 'https://langfuse.com/', 'AI observability', 'seller'),
    ('Modal', 'https://modal.com/', 'AI compute', 'seller'),
    ('Unstructured', 'https://unstructured.io/', 'Document processing', 'seller'),
    ('Gamma', 'https://gamma.app/', 'AI presentations', 'prospect'),
    ('Perplexity', 'https://www.perplexity.ai/', 'AI research', 'prospect'),
    ('Canva', 'https://www.canva.com/', 'AI design', 'prospect'),
    ('Notion', 'https://www.notion.com/', 'AI workspace', 'prospect'),
]
COMPANIES = [dict(name=n, url=u, domain=urlsplit(u).hostname.removeprefix('www.'), category=c, role=r) for n,u,c,r in _ROWS]
PAIRINGS = {
    ('braintrust.dev', 'gamma.app'): 'Evaluate generated presentations',
    ('braintrust.dev', 'perplexity.ai'): 'Evaluate AI research answers',
    ('langfuse.com', 'perplexity.ai'): 'Trace research latency and model costs',
    ('langfuse.com', 'notion.com'): 'Observe workspace-agent workflows',
    ('modal.com', 'gamma.app'): 'Explore compute for AI content generation',
    ('modal.com', 'canva.com'): 'Explore scalable image/video inference',
    ('unstructured.io', 'notion.com'): 'Parse documents for enterprise search',
    ('unstructured.io', 'canva.com'): 'Explore document ingestion for AI workflows',
}

# Public, official product documentation tested with LeadPilot's HTTP collector.
# These are deliberate sources, not proxies around a blocked homepage.
RESEARCH_URLS = {
    'gamma.app': 'https://developers.gamma.app/docs/getting-started',
    'perplexity.ai': 'https://docs.perplexity.ai/',
    'canva.com': 'https://www.canva.dev/docs/connect/',
}


def research_url(url):
    parts = urlsplit(url if '://' in url else 'https://'+url)
    if parts.path in ('', '/') and not parts.query:
        return RESEARCH_URLS.get(domain(url), url)
    return url


def domain(value):
    try:
        host = (urlsplit(value if '://' in value else 'https://'+value).hostname or '').lower().removeprefix('www.').rstrip('.')
        return 'notion.com' if host == 'notion.so' else host
    except ValueError:
        return ''


def load_recents(path=None):
    try:
        values = read_json(path or application_dir()/'recent_companies.json')
        return [v for v in values if isinstance(v, str) and any(c['domain']==v for c in COMPANIES)][:20] if isinstance(values, list) else []
    except (OSError, ValueError):
        return []


def remember(url, path=None):
    host = domain(url)
    if any(c['domain']==host for c in COMPANIES):
        write_json(path or application_dir()/'recent_companies.json', [host]+[v for v in load_recents(path) if v!=host][:19])


def suggestions(query='', counterpart='', seller=True, recents=()):
    needle = query.lower().strip().removeprefix('https://').removeprefix('http://').removeprefix('www.').rstrip('/')
    other = domain(counterpart)
    rows = []
    for company in COMPANIES:
        if company['role'] != ('seller' if seller else 'prospect'):
            continue
        if needle and needle not in company['name'].lower() and needle not in company['domain']:
            continue
        pair = (company['domain'], other) if seller else (other, company['domain'])
        if counterpart.strip() and pair not in PAIRINGS:
            continue
        rows.append({**company, 'reason': PAIRINGS.get(pair, company['category'])})
    def order(company):
        recent = list(recents).index(company['domain']) if company['domain'] in recents else 20
        return recent, company['name'].lower()
    return sorted(rows, key=order)
