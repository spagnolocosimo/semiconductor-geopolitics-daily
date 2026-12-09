"""Daily first-party semiconductor policy monitor (v1-compatible replacement)."""
import datetime as dt
import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo('Europe/Amsterdam')
FR_API = 'https://www.federalregister.gov/api/v1/documents.json'
HEADERS = {'User-Agent': 'SemiconductorGeopoliticsMonitor/1.1 (source-monitor)'}


def trusted(url, hosts):
    try:
        u = urlparse(url)
        host = (u.hostname or '').lower()
        return u.scheme == 'https' and not u.username and not u.password and any(
            host == h.lower() or host.endswith('.' + h.lower()) for h in hosts
        )
    except (ValueError, TypeError):
        return False


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', html.unescape(str(s or '')))).strip()


def date_only(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def fetch_federal_register(session, today, days):
    """Separate simple queries; preserve errors rather than mislabel failures as no news."""
    terms = ('semiconductor', 'microelectronics', 'advanced computing', 'chip')
    seen, items, errors, successful = set(), [], [], 0
    for term in terms:
        params = {
            'conditions[term]': term,
            'conditions[publication_date][gte]': (today - dt.timedelta(days=days)).isoformat(),
            'per_page': 100,
            'order': 'newest',
        }
        try:
            response = session.get(FR_API, params=params, timeout=30, headers=HEADERS)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or not isinstance(data.get('results'), list):
                detail = clean(data.get('errors') or data.get('message') or data.get('error') or str(data)[:180]) if isinstance(data, dict) else 'non-object JSON'
                raise ValueError(f'Unexpected API response: {detail[:180]}')
            successful += 1
            for row in data['results']:
                if not isinstance(row, dict):
                    continue
                url = row.get('html_url') or ''
                if not trusted(url, ['federalregister.gov']) or url in seen:
                    continue
                seen.add(url)
                agencies = row.get('agencies') or []
                if isinstance(agencies, dict):
                    agencies = [agencies]
                items.append({
                    'title': clean(row.get('title')),
                    'summary': clean(row.get('abstract')),
                    'url': url,
                    'published': row.get('publication_date'),
                    'effective': row.get('effective_on'),
                    'source': 'US Federal Register',
                    'kind': row.get('type') or 'Document',
                    'agency': ', '.join(a.get('name', '') for a in agencies if isinstance(a, dict)),
                })
        except (requests.RequestException, ValueError, TypeError) as exc:
            errors.append(f'{term}: {str(exc)[:180]}')
    if not successful:
        raise RuntimeError('Federal Register retrieval failed for all terms. ' + '; '.join(errors))
    if errors:
        print('WARNING: Partial Federal Register coverage: ' + '; '.join(errors))
    return items


def fetch_feeds(session, feeds):
    import feedparser
    items = []
    for feed in feeds:
        url, hosts = feed.get('url', ''), feed.get('allowed_hosts', [])
        if not hosts or not trusted(url, hosts):
            raise ValueError('Invalid official feed configuration: ' + str(feed.get('name')))
        response = session.get(url, timeout=30, headers=HEADERS)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            raise ValueError('Invalid feed: ' + str(feed.get('name')))
        for entry in parsed.entries:
            link = entry.get('link', '')
            published = entry.get('published_parsed') or entry.get('updated_parsed')
            if not trusted(link, hosts) or not published:
                continue
            items.append({
                'title': clean(entry.get('title')),
                'summary': clean(entry.get('summary')),
                'url': link,
                'published': dt.date(*published[:3]).isoformat(),
                'effective': None,
                'source': feed.get('name', 'Official feed'),
                'kind': 'Official agency post',
                'agency': feed.get('name', ''),
            })
    return items


def select(items, today, config):
    terms = [str(t).lower() for t in config['keywords']]
    policy = [str(t).lower() for t in config['policy_terms']]
    selected, seen = [], set()
    for row in items:
        day = date_only(row.get('published'))
        if day is None or not 0 <= (today - day).days <= config['max_age_days']:
            continue
        title = row.get('title', '')
        text = (title + ' ' + row.get('summary', '')).lower()
        if not any(t in text for t in terms) or not any(t in text for t in policy):
            continue
        url = row.get('url', '')
        if url in seen:
            continue
        seen.add(url)
        selected.append(dict(row, score=2 * sum(t in title.lower() for t in terms) + sum(t in text for t in policy)))
    return sorted(selected, key=lambda x: (-x['score'], x['published'], x['url']))[:config['max_items']]


def md(s):
    return str(s or '').replace('\\', '\\\\').replace('|', '\\|').replace('[', '\\[').replace(']', '\\]').replace('\n', ' ')


def render(items, now, warnings):
    lines = [f'# Semiconductor Geopolitics | {now.date().isoformat()}', '',
             f'**As of:** {now.isoformat()}  ',
             '**Status:** Automated primary-source screening; not independently fact-checked.', '',
             '## Documents for editorial review', '']
    if not items:
        lines += ['No qualifying documents were found in the configured window. This is not evidence that no geopolitical news occurred.', '']
    for i, item in enumerate(items, 1):
        lines += [f'### {i}. [{md(item["title"])}]({item["url"]})', '',
                  f'**Published:** {item["published"]} | **Effective:** {md(item.get("effective") or "Not specified")} | **Source:** {md(item["source"])}', '',
                  md(item.get('summary') or 'No abstract supplied.'), '',
                  '**Investment relevance:** Not assessed; requires original document and company disclosures.', '']
    lines += ['## Evidence table', '', '| Document | Publication date | Source | Effective date |', '|---|---|---|---|']
    for item in items:
        lines.append(f'| [{md(item["title"][:65])}]({item["url"]}) | {item["published"]} | {md(item["source"])} | {md(item.get("effective") or "N/D")} |')
    if not items:
        lines.append('| No qualifying documents | — | — | — |')
    lines += ['', '> **[TABLE PLACEHOLDER]** Verified company exposure and source filings.',
              '> **[CHART PLACEHOLDER]** Policy event and effective-date timeline.', '',
              '## Limitations', '',
              '- A first-party document establishes provenance, not independent corroboration or financial impact.',
              '- Search is selective, not comprehensive. No market prices or company impacts are invented.', '']
    if warnings:
        lines += ['**Retrieval warnings:** ' + '; '.join(warnings), '']
    return '\n'.join(lines) + '\n'


def make_html(items, now, warnings):
    cards = ''.join(
        '<article><h2><a href="{}">{}</a></h2><p>{} · {}</p><p>{}</p></article>'.format(
            html.escape(x['url'], quote=True), html.escape(x['title']),
            html.escape(str(x['published'])), html.escape(x['source']),
            html.escape(x.get('summary', '')[:500])
        ) for x in items
    )
    return ("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Semiconductor Geopolitics</title>
<style>body{{font:17px/1.6 system-ui;max-width:820px;margin:3rem auto;padding:1rem;background:#f8fafc;color:#172334}}
article{{background:white;border:1px solid #ddd;border-radius:12px;padding:1rem;margin:1rem 0}}a{{color:#075aa7}}</style>
<h1>Semiconductor Geopolitics</h1><p>Updated: {}</p>
<p><strong>Automated screening, not independent verification.</strong></p>{}
<p><a href="latest.md">Markdown report</a></p></html>""").format(
        html.escape(now.isoformat()), cards or '<p>No qualifying documents found.</p>'
    )


def main():
    now = dt.datetime.now(TZ)
    config = yaml.safe_load((ROOT / 'config/sources.yml').read_text(encoding='utf-8'))
    session = requests.Session()
    warnings = []
    try:
        records = fetch_federal_register(session, now.date(), config['max_age_days'])
    except (requests.RequestException, ValueError, RuntimeError) as exc:
        records = []
        warnings.append('Federal Register: ' + str(exc)[:250])
    for feed in config.get('feeds', []):
        try:
            records.extend(fetch_feeds(session, [feed]))
        except (requests.RequestException, ValueError) as exc:
            warnings.append(str(feed.get('name', 'Feed')) + ': ' + str(exc)[:180])
    if not records and warnings:
        raise RuntimeError('No usable evidence sources. ' + '; '.join(warnings))
    chosen = select(records, now.date(), config)
    out = ROOT / 'docs'
    out.mkdir(parents=True, exist_ok=True)
    report = render(chosen, now, warnings)
    (out / (now.date().isoformat() + '.md')).write_text(report, encoding='utf-8')
    (out / 'latest.md').write_text(report, encoding='utf-8')
    (out / 'latest.json').write_text(json.dumps({'as_of': now.isoformat(), 'items': chosen, 'warnings': warnings}, indent=2), encoding='utf-8')
    (out / 'index.html').write_text(make_html(chosen, now, warnings), encoding='utf-8')
    print('Generated', len(chosen), 'source-linked items')


if __name__ == '__main__':
    main()
