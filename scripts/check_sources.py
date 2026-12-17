"""Check every curated research source with the real collector; no model calls."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from companies import COMPANIES, research_url
from research import fetch_pages
from storage import now_iso


def main():
    failed = False
    print('Fresh source check:', now_iso(), flush=True)
    for company in COMPANIES:
        url = research_url(company['url'])
        try:
            result = fetch_pages(url, 'S' if company['role'] == 'seller' else 'P', use_cache=False)
            count = sum(len(source['text']) for source in result['sources'])
            print(f"PASS {company['name']}: {len(result['sources'])} pages, {count} characters — {url}", flush=True)
            for warning in result['warnings']:
                print('  Limitation:', warning, flush=True)
        except ValueError as error:
            failed = True
            print(f"FAIL {company['name']}: {error}", flush=True)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
