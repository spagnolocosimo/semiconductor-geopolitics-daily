"""First-party evidence monitor. No AI-generated claims or unverifiable citations."""
import argparse
import datetime as dt
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo('Europe/Amsterdam')
FR_API = 'https://www.federalregister.gov/api/v1/documents.json'
HEADERS = {'User-Agent': 'SemiconductorGeopoliticsMonitor/1.0 (research; source citations)'}


def trusted(url, hosts):
    try:
        u = urlparse(url)
        host = (u.hostname or '').lower()
        return u.scheme == 'https' and not u.username and not u.password and any(
            host == h or host.endswith('.' + h) for h in hosts
        )
    except ValueError:
        return False


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', html.unescape(str(s or '')))).strip()


def date_only(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def fetch_federal_register(session, today, days):
    """Federal Register is primary legal text, not proof of downstream company impact."""
    params = {
        'conditions[term]': 'semiconductor OR microelectronics OR advanced computing OR chip',
        'conditions[publication_date][gte]': (today - dt.timedelta(days=days)).isoformat(),
        'per_page': 100,
        'order': 'newest',
    }
    response = session.get(FR_API, params=params, timeout=25, headers=HEADERS)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data.get('results'), list):
        raise ValueError('Unexpected Federal Register API response')
    out = []
    for row in data['results']:
        url = row.get('html_url') or ''
        if not trusted(url, ['federalregister.gov']):
            continue
        out.append({
            'title': clean(row.get('title')),
            'summary': clean(row.get('abstract') or ''),
            'url': url,
            'published': row.get('publication_date'),
            'effective': row.get('effective_on'),
            'source': 'US Federal Register',
            'kind': row.get('type') or 'Document',
            'agency': ', '.join(a.get('name', '') for a in row.get('agencies', []) if isinstance(a, dict)),
        })
    return out


def fetch_feeds(session, feeds):
    import feedparser
    out = []
    for feed in feeds:
        url = feed.get('url', '')
        hosts = feed.get('allowed_hosts', [])
        if not hosts or not trusted(url, hosts):
            raise ValueError(f'Invalid feed configuration: {feed.get("name", "unnamed")}')
        response = session.get(url, timeout=25, headers=HEADERS)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            raise ValueError(f'Invalid feed: {feed["name"]}')
        for item in parsed.entries:
            link = item.get('link', '')
            if not trusted(link, hosts):
                continue  # No aggregators, redirects, or third-party URLs published.
            published = item.get('published_parsed') or item.get('updated_parsed')
            if not published:
                continue
            date = dt.date(*published[:3]).isoformat()
            out.append({
                'title': clean(item.get('title')), 'summary': clean(item.get('summary')),
                'url': link, 'published': date, 'effective': None,
                'source': feed['name'], 'kind': 'Official agency post', 'agency': feed['name'],
            })
    return out


def select(items, today, config):
    selected, seen = [], set()
    terms = [t.lower() for t in config['keywords']]
    policy = [t.lower() for t in config['policy_terms']]
    for item in items:
        day = date_only(item.get('published'))
        if day is None or not 0 <= (today - day).days <= config['max_age_days']:
            continue
        text = (item.get('title', '') + ' ' + item.get('summary', '')).lower()
        if not any(t in text for t in terms) or not any(t in text for t in policy):
            continue
        key = item['url'].split('#')[0]
        if key in seen:
            continue
        seen.add(key)
        score = 2 * sum(t in item['title'].lower() for t in terms) + sum(t in text for t in policy)
        item = dict(item, score=score)
        selected.append(item)
    return sorted(selected, key=lambda x: (-x['score'], x['published'], x['url']))[:config['max_items']]


def esc(text):
    return html.escape(str(text), quote=True)


def md_escape(text):
    return str(text).replace('\\', '\\\\').replace('|', '\\|').replace('[', '\\[').replace(']', '\\]').replace('\n', ' ')


def render(items, now, errors):
    date = now.date().isoformat()
    stamp = now.strftime('%d %B %Y, %H:%M %Z')
    lines = [f'# Semiconductor Geopolitics | {date}', '', f'**As of:** {stamp}  ',
             '**Status:** Automated primary-source document monitor, not an editor-verified news analysis.', '',
             '## The signal', '']
    if items:
        lines.append(f'{len(items)} potentially relevant first-party policy document(s) passed the automated date, domain, and keyword checks. '
                     'These checks **do not verify the interpretation or real-world impact** of any document.')
    else:
        lines.append('**No qualifying primary-source item was found in the configured feeds and search window.** '
                     'This does not mean no semiconductor geopolitical news occurred.')
    lines += ['', '## Official documents to review', '']
    for i, x in enumerate(items, 1):
        title = md_escape(x['title'])
        lines += [f'### {i}. [{title}]({x["url"]})', '',
                  f'**Published:** {x["published"]} | **Source:** {md_escape(x["source"])} | **Type:** {md_escape(x["kind"])}  ',
                  f'**Agency:** {md_escape(x.get("agency") or "Not specified")} | **Effective date:** {md_escape(x.get("effective") or "Not specified")}  ',
                  f'**Source description:** {md_escape(x["summary"][:550]) or "No abstract supplied."}', '',
                  '**Investment relevance:** Not assessed. Review full text, affected products, effective dates, and company disclosures before drawing conclusions.', '']
    lines += ['## Evidence table', '', '| Document | Publication date | Source | Effective date |',
              '|---|---|---|---|']
    for x in items:
        lines.append(f'| [{md_escape(x["title"][:65])}]({x["url"]}) | {x["published"]} | {md_escape(x["source"])} | {md_escape(x.get("effective") or "N/D")} |')
    if not items:
        lines.append('| No qualifying documents | — | — | — |')
    lines += ['', '## Data visualization slots', '',
              '> **[TABLE PLACEHOLDER]** Quantified company exposure, using cited filings and consistent reporting periods.', '',
              '> **[CHART PLACEHOLDER]** Policy-event timeline, with official announcement and effective dates.', '',
              '> **[CHART PLACEHOLDER]** Benchmark-relative market reaction, only after licensed/verified price data are added.', '',
              '## Coverage and limitations', '',
              '- First-party sources only. Default coverage is the **US Federal Register**; optional official RSS feeds can be configured.',
              '- A government-hosted document is authentic provenance, **not independent confirmation of its significance**.',
              '- The ranking is keyword-based, not an assessment of market materiality.',
              '- No stock prices, estimated financial impacts, quotes, or probabilistic forecasts are fabricated.',
              '- This monitor does not cover every government or news publisher and should not be presented as comprehensive.',
              '- For publication in *The Semiconductor Newsletter*, review the underlying documents and add independent reporting and company disclosures.', '']
    if errors:
        lines += ['**Collection warnings:** ' + '; '.join(errors), '']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', help='YYYY-MM-DD; defaults to Europe/Amsterdam today')
    parser.add_argument('--output', default=str(ROOT / 'docs'))
    parser.add_argument('--config', default=str(ROOT / 'config/sources.yml'))
    args = parser.parse_args()
    now = dt.datetime.now(TZ)
    if args.date:
        requested = dt.date.fromisoformat(args.date)
        now = dt.datetime.combine(requested, dt.time(12), TZ)
    config = yaml.safe_load(Path(args.config).read_text(encoding='utf-8'))
    today = now.date()
    errors, candidates = [], []
    session = requests.Session()
    try:
        candidates += fetch_federal_register(session, today, config['max_age_days'])
    except (requests.RequestException, ValueError, KeyError) as exc:
        errors.append('Federal Register retrieval failed: ' + str(exc)[:160])
    for feed in config.get('feeds', []):
        try:
            candidates += fetch_feeds(session, [feed])
        except (requests.RequestException, ValueError, KeyError) as exc:
            errors.append(f'{feed.get("name", "feed")} retrieval failed: {str(exc)[:160]}')
    if errors and not candidates:
        raise RuntimeError('No usable evidence sources. ' + '; '.join(errors))
    chosen = select(candidates, today, config)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    article = render(chosen, now, errors)
    (output / f'{today.isoformat()}.md').write_text(article, encoding='utf-8')
    (output / 'latest.md').write_text(article, encoding='utf-8')
    (output / 'index.html').write_text(make_html(chosen, now, errors), encoding='utf-8')
    (output / 'latest.json').write_text(json.dumps({'as_of': now.isoformat(), 'items': chosen, 'warnings': errors}, indent=2), encoding='utf-8')
    print(f'Generated {len(chosen)} source-linked items for {today.isoformat()}')


def make_html(items, now, errors):
    cards = ''.join(f'<article><h2><a href="{esc(x["url"])}" rel="noopener noreferrer">{esc(x["title"])}</a></h2>'
                    f'<p>{esc(x["source"])} · {esc(x["published"])} · Effective: {esc(x.get("effective") or "N/D")}</p>'
                    f'<p>{esc(x["summary"][:550])}</p></article>' for x in items)
    if not cards:
        cards = '<p>No qualifying documents found. This is not a comprehensive news search.</p>'
    warning = '<p class="warning">Some feeds failed; coverage is incomplete.</p>' if errors else ''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Semiconductor Geopolitics Monitor</title><style>body{{font:17px/1.6 system-ui,sans-serif;max-width:820px;margin:3rem auto;padding:0 1.2rem;color:#172334;background:#f8fafc}}h1{{line-height:1.2}}article{{background:white;padding:1.2rem;margin:1rem 0;border:1px solid #dbe2e8;border-radius:12px}}a{{color:#075aa7}}small{{color:#516273}}.warning{{color:#9a3412}}footer{{border-top:1px solid #cbd5e1;margin-top:2rem;padding-top:1rem}}</style></head><body><header><h1>Semiconductor Geopolitics</h1><p>Primary-source policy document monitor · {esc(now.strftime('%d %B %Y %H:%M %Z'))}</p></header><p><strong>Automated screening, not editorial verification.</strong> Documents are from first-party sources but their impact has not been independently established.</p>{warning}<main>{cards}</main><footer><p>Default coverage: US Federal Register. No invented news, market data or company impacts.</p><p><a href="latest.md">Markdown edition</a> · <a href="latest.json">Structured data</a></p></footer></body></html>'''


if __name__ == '__main__':
    main()
