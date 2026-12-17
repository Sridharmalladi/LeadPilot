"""Small offline software directory. Matches are hypotheses, not customer claims."""
from urllib.parse import urlsplit
from storage import application_dir, read_json, write_json

# Offers and relevant software workflows, not asserted purchasing needs.
_ROWS = [
    ('Slack', 'slack.com', 'Collaboration', 'collaboration', 'development support'),
    ('Notion', 'notion.so', 'Workspace software', 'collaboration', 'development support'),
    ('Intercom', 'intercom.com', 'AI customer support', 'support', 'development analytics'),
    ('Zendesk', 'zendesk.com', 'Customer service software', 'support', 'collaboration development'),
    ('HubSpot', 'hubspot.com', 'CRM software', 'sales support', 'collaboration analytics'),
    ('GitLab', 'gitlab.com', 'Developer platform', 'development', 'analytics support collaboration'),
    ('GitHub', 'github.com', 'Developer platform', 'development', 'analytics support collaboration'),
    ('Atlassian', 'atlassian.com', 'Team software', 'development collaboration', 'analytics support'),
    ('Linear', 'linear.app', 'Product development', 'development', 'analytics support collaboration'),
    ('Automattic', 'automattic.com', 'Publishing software', 'publishing', 'collaboration analytics support'),
    ('Vercel', 'vercel.com', 'Web platform', 'infrastructure development', 'analytics support collaboration'),
    ('Cloudflare', 'cloudflare.com', 'Cloud infrastructure', 'infrastructure', 'development analytics support'),
    ('Render', 'render.com', 'Cloud platform', 'infrastructure', 'development analytics support'),
    ('Supabase', 'supabase.com', 'Developer infrastructure', 'infrastructure development', 'analytics support'),
    ('PostHog', 'posthog.com', 'Product analytics', 'analytics', 'development support collaboration'),
    ('Sentry', 'sentry.io', 'Application monitoring', 'analytics development', 'infrastructure support'),
    ('Retool', 'retool.com', 'Internal software tools', 'development', 'infrastructure support analytics'),
    ('Cohere', 'cohere.com', 'Enterprise AI', 'ai', 'infrastructure analytics collaboration'),
    ('Pinecone', 'pinecone.io', 'AI infrastructure', 'ai infrastructure', 'development support'),
    ('Weaviate', 'weaviate.io', 'AI database', 'ai infrastructure', 'development support'),
]
COMPANIES = [dict(name=n, url='https://'+d+'/', domain=d, category=c, offers=set(o.split()), workflows=set(w.split())) for n,d,c,o,w in _ROWS]


def domain(value):
    try:
        return (urlsplit(value if '://' in value else 'https://'+value).hostname or '').lower().removeprefix('www.')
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
    other = next((c for c in COMPANIES if c['domain']==domain(counterpart)), None)
    def score(company):
        fit = len((company['offers'] & other['workflows']) if seller else (other['offers'] & company['workflows'])) if other else 0
        recent = 20-list(recents).index(company['domain']) if company['domain'] in recents else 0
        return (-fit, -recent, company['name'].lower())
    return sorted([c for c in COMPANIES if (not needle or needle in c['name'].lower() or needle in c['domain']) and (not other or c!=other)], key=score)[:8]
