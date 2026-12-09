"""Stage 2: auditable review queue from Stage 1 source records. No invented corroboration."""
import argparse
import datetime as dt
import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse


def official(url):
    try:
        p = urlparse(url)
        host = (p.hostname or '').lower()
        return p.scheme == 'https' and not p.username and not p.password and (host == 'federalregister.gov' or host.endswith('.federalregister.gov'))
    except ValueError:
        return False


def safe_text(value, limit=500):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(str(value or '')))).strip()[:limit]


def valid_date(value):
    try:
        return dt.date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def normalize(record):
    if not isinstance(record, dict):
        return None
    url = record.get('url', '')
    if not isinstance(url, str) or not official(url):
        return None
    published = valid_date(record.get('published'))
    title = safe_text(record.get('title'), 250)
    if not title or not published:
        return None
    return {
        'title': title, 'url': url, 'published': published,
        'effective': valid_date(record.get('effective')),
        'publisher': safe_text(record.get('source') or 'US Federal Register', 100),
        'agency': safe_text(record.get('agency'), 150),
        'summary': safe_text(record.get('summary') or record.get('abstract'), 550),
        'verification': 'primary_source_link_only',
        'independent_corroboration': 'not_checked',
        'company_impact': 'not_assessed',
        'editorial_status': 'needs_review',
    }


def build(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get('items'), list):
        raise ValueError('Expected Stage 1 latest.json with items array')
    as_of = payload.get('as_of', '')
    if not isinstance(as_of, str) or not as_of:
        raise ValueError('Missing Stage 1 as_of timestamp')
    try:
        dt.datetime.fromisoformat(as_of.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('Invalid Stage 1 timestamp') from exc
    unique = {}
    for raw in payload['items']:
        item = normalize(raw)
        if item:
            unique[item['url']] = item
    items = list(unique.values())
    items.sort(key=lambda x: (x['published'], x['title']), reverse=True)
    return {'stage1_as_of': as_of, 'total_candidates': len(payload['items']),
            'accepted_primary_links': len(items), 'records': items,
            'coverage': 'US Federal Register plus any Stage 1 feeds; additional feed domains require an explicit allowlist update',
            'notice': 'Primary-source provenance only; independent corroboration and financial implications are not verified.'}


def markdown(ledger):
    lines = ['# Semiconductor Geopolitics | Editorial review queue', '',
             f'**Stage 1 as of:** {ledger["stage1_as_of"]}',
             '**Status:** Not approved for publication. Primary-source screening is not independent fact-checking.', '',
             f'**Candidates:** {ledger["total_candidates"]} | **Accepted first-party links:** {ledger["accepted_primary_links"]}', '',
             '## Documents requiring editorial review', '']
    if not ledger['records']:
        lines.append('No eligible records were available. This is not proof that no geopolitical news occurred.')
    for i, item in enumerate(ledger['records'], 1):
        title = item['title'].replace('\\', '\\\\').replace('[', '\\[').replace(']', '\\]')
        lines.extend([f'### {i}. [{title}]({item["url"]})', '',
                      f'- **Published:** {item["published"]} | **Effective:** {item["effective"] or "Not specified"}',
                      f'- **Source:** {item["publisher"]} | **Agency:** {item["agency"] or "Not specified"}',
                      f'- **Source abstract:** {item["summary"] or "Not supplied"}',
                      '- **Independent corroboration:** Not checked',
                      '- **Company financial exposure:** Not assessed',
                      '- **Editor actions:** Read original document; confirm scope/status; obtain independent corroboration; check relevant company filings; quantify only supported impacts.', ''])
    lines.extend(['## Source verification checklist', '',
                  '- [ ] Read original legal or government document, not only the abstract.',
                  '- [ ] Verify publication date, effective date, covered products and jurisdictions.',
                  '- [ ] Corroborate material claims using independent reporting or direct company disclosures.',
                  '- [ ] Distinguish confirmed facts, interpretation, and conditional scenarios.',
                  '- [ ] Check financial exposure against dated filings and comparable definitions.',
                  '- [ ] Approve claims and figures manually before newsletter publication.', '',
                  '> **[TABLE PLACEHOLDER]** Company revenue and order exposure with filing URLs, reporting periods, and definitions.',
                  '> **[CHART PLACEHOLDER]** Timeline of announcement, effective dates, and verified operating/market observations.', ''])
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', default='docs/latest.json')
    ap.add_argument('--output', default='docs')
    args = ap.parse_args()
    path = Path(args.input)
    if not path.is_file():
        raise SystemExit('Stage 1 output missing: docs/latest.json. Run the original daily workflow first.')
    ledger = build(json.loads(path.read_text(encoding='utf-8')))
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'evidence_ledger.json').write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (out / 'editorial_review.md').write_text(markdown(ledger), encoding='utf-8')
    print(f'Stage 2: {ledger["accepted_primary_links"]} documents queued; no automatic publication approval')

if __name__ == '__main__':
    main()
