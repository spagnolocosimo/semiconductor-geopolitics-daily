"""Content layer: date-bucketed official records, with optional attributed news discovery.
Does not claim independent verification. Runs independently of existing Stage 1/2 files.
"""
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
API = 'https://www.federalregister.gov/api/v1/documents.json'
HEADERS = {'User-Agent': 'SemiconductorGeopoliticsDigest/1.0'}


def valid_link(url, hosts):
    try:
        p = urlparse(url)
        host = (p.hostname or '').lower()
        return p.scheme == 'https' and not p.username and not p.password and any(host == h or host.endswith('.'+h) for h in hosts)
    except (ValueError, TypeError):
        return False


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(str(s or '')))).strip()


def day(s):
    try: return dt.date.fromisoformat(str(s)[:10])
    except ValueError: return None


def search_official(session, today, terms, lookback):
    found, failures, success = {}, [], 0
    for term in terms:
        params = {'conditions[term]': term, 'conditions[publication_date][gte]': (today-dt.timedelta(days=lookback)).isoformat(), 'per_page': 100, 'order': 'newest'}
        try:
            r = session.get(API, params=params, headers=HEADERS, timeout=25)
            r.raise_for_status()
            body = r.json()
            if not isinstance(body, dict) or not isinstance(body.get('results'), list):
                raise ValueError('Response did not contain a results array')
            success += 1
            for x in body['results']:
                if not isinstance(x,dict): continue
                link = x.get('html_url','')
                if not valid_link(link,['federalregister.gov']): continue
                date = day(x.get('publication_date'))
                if date is None or not 0 <= (today-date).days <= lookback: continue
                agencies = x.get('agencies') or []
                if isinstance(agencies,dict): agencies = [agencies]
                found[link] = {'title':clean(x.get('title')),'url':link,'date':date.isoformat(),
                               'summary':clean(x.get('abstract'))[:700], 'publisher':'US Federal Register',
                               'kind':x.get('type','Document'),'effective':x.get('effective_on'),
                               'agency':', '.join(a.get('name','') for a in agencies if isinstance(a,dict)),
                               'evidence':'official_document'}
        except (requests.RequestException,ValueError) as exc:
            failures.append(f'{term}: {str(exc)[:120]}')
    if not success:
        raise RuntimeError('All official queries failed: '+'; '.join(failures))
    return list(found.values()), failures


def fetch_rss(session, feed):
    import feedparser
    hosts = feed.get('allowed_hosts') or []
    if not hosts or not valid_link(feed.get('url',''),hosts):
        raise ValueError('Invalid official feed domain configuration')
    r = session.get(feed['url'], headers=HEADERS, timeout=25);r.raise_for_status()
    parsed = feedparser.parse(r.content)
    if parsed.bozo and not parsed.entries: raise ValueError('Unparseable RSS feed')
    items=[]
    for entry in parsed.entries:
        url=entry.get('link','')
        stamp=entry.get('published_parsed') or entry.get('updated_parsed')
        if not valid_link(url,hosts) or not stamp: continue
        items.append({'title':clean(entry.get('title')),'url':url,
                      'date':dt.date(*stamp[:3]).isoformat(),'summary':clean(entry.get('summary'))[:700],
                      'publisher':feed['name'],'kind':'Official announcement','effective':None,
                      'agency':feed['name'],'evidence':'official_announcement'})
    return items


def classify(items, today, config):
    keywords=[x.lower() for x in config['semiconductor_terms']]
    policy=[x.lower() for x in config['policy_terms']]
    buckets={'Today':[],'Recent (2–7 days)':[],'Strategic (8–30 days)':[]}
    seen=set()
    for x in items:
        d=day(x.get('date'))
        if d is None: continue
        age=(today-d).days
        if not 0<=age<=30 or x['url'] in seen: continue
        text=(x['title']+' '+x['summary']).lower()
        if not any(k in text for k in keywords) or not any(k in text for k in policy): continue
        seen.add(x['url'])
        x=dict(x,age_days=age,score=2*sum(k in x['title'].lower() for k in keywords)+sum(k in text for k in policy))
        bucket='Today' if age<=1 else 'Recent (2–7 days)' if age<=7 else 'Strategic (8–30 days)'
        buckets[bucket].append(x)
    for key in buckets:
        buckets[key].sort(key=lambda x:(-x['score'], -dt.date.fromisoformat(x['date']).toordinal(),x['title']))
        buckets[key]=buckets[key][:config['max_per_section']]
    return buckets


def render(buckets, now, warnings):
    total=sum(len(x) for x in buckets.values())
    lines=[f'# Semiconductor Geopolitics | {now.date().isoformat()}', '',
           f'**As of:** {now.isoformat()}  ',
           '**Editorial status:** Automated source discovery, not independently verified news.', '',
           '## The signal', '',
           f'{total} source-linked policy documents or official announcements were selected for review. '
           'These are **candidates**, not verified investment conclusions.' if total else
           'No relevant source-linked items were selected. Coverage is incomplete; this is not evidence that no developments occurred.', '',
           'The monitor separates newly published items from older policy context. It does not relabel old documents as breaking news.', '']
    for label, rows in buckets.items():
        lines += [f'## {label}', '']
        if not rows: lines += ['No qualifying items in this window.', '']
        for x in rows:
            title=x['title'].replace('[','\\[').replace(']','\\]')
            lines += [f'### [{title}]({x["url"]})', '',
                      f'**Published:** {x["date"]} | **Publisher:** {x["publisher"]} | **Document type:** {x["kind"]}', '',
                      x['summary'] or 'No abstract available.', '',
                      '**Investor interpretation:** Not assessed. Verify legal status, affected products and company exposure.', '']
    lines += ['## Visual and data slots', '',
              '> **[TABLE]** Policy event, publication date, effective date, legal status, source.', '',
              '> **[CHART]** Dated policy-event timeline. Add company data only from comparable disclosures.', '',
              '## Coverage and verification', '',
              '- Federal Register primary documents are the default. Additional official RSS feeds require configured working URLs.',
              '- A primary-source link verifies provenance, not independent corroboration or downstream financial impact.',
              '- No fabricated financial figures, price reactions, or geopolitical probabilities.', '']
    if warnings: lines += ['**Coverage warnings:** '+'; '.join(warnings), '']
    return '\n'.join(lines)+'\n'


def webpage(buckets, now, warnings):
    groups=[]
    for label,rows in buckets.items():
        cards=''.join('<article><h3><a href="{}" rel="noopener noreferrer">{}</a></h3><p class="meta">{} · {} · {}</p><p>{}</p><small>Financial impact not assessed</small></article>'.format(
            html.escape(x['url'],quote=True),html.escape(x['title']),html.escape(x['date']),html.escape(x['publisher']),html.escape(x['kind']),html.escape(x['summary'][:380])) for x in rows)
        groups.append('<section><h2>{} <span class="count">{}</span></h2>{}</section>'.format(html.escape(label),len(rows),cards or '<p class="empty">No qualifying items in this window.</p>'))
    warn='<p class="warn">Some sources failed; coverage is incomplete.</p>' if warnings else ''
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Semiconductor Geopolitics</title><style>
:root{{color-scheme:light dark}}body{{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:auto;padding:24px;background:#f5f8fc;color:#14243b}}header{{background:#102c50;color:#fff;padding:32px;border-radius:16px}}header p{{color:#d7e6f8}}h1{{margin:0;font-size:2rem}}section{{margin:28px 0}}h2{{border-bottom:2px solid #c5d4e6;padding-bottom:10px}}.count{{font-size:.8em;color:#476486}}article{{padding:20px;margin:14px 0;background:white;border:1px solid #dce5ee;border-radius:12px}}article h3{{margin:0 0 8px}}a{{color:#0762b2}}.meta,small{{color:#526479}}.empty{{color:#526479}}.warn{{color:#9b3d12}}footer{{border-top:1px solid #c5d4e6;padding:20px 0}}@media(prefers-color-scheme:dark){{body{{background:#111b29;color:#e7edf6}}article{{background:#1c2c40;border-color:#40556d}}a{{color:#8bc6ff}}.meta,small,.empty,.count{{color:#b4c8e2}}}}</style></head><body><header><h1>Semiconductor Geopolitics</h1><p>Policy intelligence · {} · Official-source discovery</p><p>Automated screening. No claim of independent verification or investment impact.</p></header>{}<main>{}</main><footer><a href="content_latest.md">Read Markdown edition</a> · <a href="content_latest.json">Structured evidence</a></footer></body></html>'''.format(html.escape(now.isoformat()),warn,''.join(groups))


def main():
    now=dt.datetime.now(TZ)
    config=yaml.safe_load((ROOT/'config/content_sources.yml').read_text(encoding='utf-8'))
    session=requests.Session()
    items, warnings=search_official(session,now.date(),config['search_terms'],30)
    for feed in config.get('official_feeds',[]):
        try: items.extend(fetch_rss(session,feed))
        except (requests.RequestException,ValueError) as exc: warnings.append(feed['name']+': '+str(exc)[:150])
    buckets=classify(items,now.date(),config)
    docs=ROOT/'docs';docs.mkdir(exist_ok=True)
    md=render(buckets,now,warnings)
    (docs/'content_latest.md').write_text(md,encoding='utf-8')
    (docs/f'content_{now.date().isoformat()}.md').write_text(md,encoding='utf-8')
    (docs/'content_latest.json').write_text(json.dumps({'as_of':now.isoformat(),'sections':buckets,'warnings':warnings},ensure_ascii=False,indent=2),encoding='utf-8')
    (docs/'index.html').write_text(webpage(buckets,now,warnings),encoding='utf-8')
    print('Generated',sum(map(len,buckets.values())),'dated source-linked candidates')
if __name__=='__main__':main()
