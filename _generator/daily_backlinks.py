#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""服务器侧每日外链发布器（GitHub Actions 运行，无需本机/云电脑/浏览器登录态）。

口径来自 GitHub 开源 skill：
  - Ce-Legend/ce-legend-skills 的 submit-backlinks
  - flaqai/backlink_skills 的 backlink-autopilot
只使用免费、免注册、无验证码、可在公开 HTML 中核验的通道：
  yeet.md（POST /api/share）、rentry.org（表单 + CSRF）、markdown.page（POST /api/publish）
每条外链只有在重新抓取公开页、确认存在指向本站的 <a href> 后才记为 published，并记录 rel。

用法：python3 daily_backlinks.py --site maichongdianyuan [--date YYYY-MM-DD] [--dry-run]
      环境变量 FORCE_BACKLINKS=true 可忽略当日已成功记录重发。
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # 仓库根目录（站点根目录）
TZ = dt.timezone(dt.timedelta(hours=8))
UA = ('Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0 Safari/537.36 NH-Power-Backlinks/1.0')
HEADERS = {'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'}
ANCHOR_RE = re.compile(r'<a\b([^>]*?)href=["\']([^"\']+)["\']([^>]*)>', re.I | re.S)

SITES = {
    'maichongdianyuan': dict(
        key='mc', domain='maichongdianyuan.nhpwr.com', label='脉冲电源',
        brand='济南能华机电（NH POWER）· 脉冲电源技术团队',
        anchors=['脉冲电源厂家', '脉冲电源', 'NH POWER 脉冲电源', '脉冲电源设备', 'pulse power supply']),
    'gaoyamaichong': dict(
        key='gy', domain='gaoyamaichong.nhpwr.com', label='高压脉冲电源',
        brand='济南能华机电（NH POWER）· 高压脉冲电源技术团队',
        anchors=['高压脉冲电源厂家', '高压脉冲电源', '高压脉冲电源设备', 'NH POWER 高压脉冲电源', 'high voltage pulse power supply']),
    'maichongdiandu': dict(
        key='dd', domain='maichongdiandu.nhpwr.com', label='脉冲电镀电源',
        brand='济南能华机电（NH POWER）· 脉冲电镀电源技术团队',
        anchors=['脉冲电镀电源厂家', '脉冲电镀电源', '电镀脉冲电源', '高频脉冲电镀电源', 'pulse plating power supply']),
}

PRODUCT_NAMES = {
    'hv': '高压脉冲电源', 'hp': '大功率脉冲电源', 'hc': '大电流脉冲电源', 'hf': '高频脉冲电源',
    'ns': '纳秒脉冲电源', 'us': '微秒脉冲电源', 'bp': '双极性脉冲电源', 'pg': '可编程脉冲电源',
    'up': '单极性脉冲电源', 'ss': '固态脉冲电源', 'hvg': '高压脉冲发生器', 'bphv': '双极性高压脉冲电源',
    'pl': '脉冲电镀电源', 'ha': '硬质阳极氧化脉冲电源',
}


def now_iso():
    return dt.datetime.now(TZ).strftime('%Y-%m-%dT%H:%M:%S+08:00')


def load_articles(key):
    p = HERE / 'data' / ('extra_news_%s.json' % key)
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return []


def pick_article(key, date_str):
    arts = [a for a in load_articles(key) if a.get('title') and a.get('body')]
    if not arts:
        return None
    todays = [a for a in arts if a.get('date') == date_str]
    pool = todays or arts
    pool.sort(key=lambda a: (a.get('date', ''), a.get('id', '')), reverse=True)
    return pool[0]


def build_content(site, art, date):
    dom = site['domain']
    base = 'https://%s' % dom
    ordinal = (date - dt.date(2026, 1, 1)).days
    anchor = site['anchors'][ordinal % len(site['anchors'])]
    title = art['title']
    sid = art.get('sid') or ''
    pname = PRODUCT_NAMES.get(sid, site['label'])
    art_url = '%s/news/%s.html' % (base, art['id'])
    prod_url = '%s/products/%s.html' % (base, sid) if sid else base + '/products/index.html'
    paras = [p.strip() for p in art['body'] if p.strip()]
    lines = [
        '# %s' % title,
        '',
        '> %s · 技术笔记 · %s' % (site['brand'], date.isoformat()),
        '',
        paras[0] if paras else art.get('summary', ''),
        '',
        '## 核心要点',
        '',
    ]
    for p in paras[1:4]:
        lines.append('- %s' % p)
    lines += [
        '',
        '## 延伸阅读',
        '',
        '- [%s · 官网](%s/)' % (anchor, base),
        '- [完整技术文章：%s](%s)' % (title, art_url),
        '- [%s产品参数与选型](%s)' % (pname, prod_url),
        '',
        '资料日期：%s。本文由%s整理；设备参数与工艺指标以双方确认的技术协议为准。' % (date.isoformat(), site['brand']),
        '',
    ]
    return title, '\n'.join(lines), anchor


def request_retry(method, url, **kwargs):
    last = None
    for attempt in range(3):
        try:
            resp = requests.request(method, url, timeout=kwargs.pop('timeout', 45), **kwargs)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            return resp
        except requests.RequestException as exc:
            last = exc
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    raise RuntimeError('request failed: %s' % last)


# ---------------------------------------------------------------- 通道
def publish_yeet(title, body):
    r = request_retry('POST', 'https://yeet.md/api/share',
                      headers={**HEADERS, 'Content-Type': 'application/json'}, json={'content': body})
    if r.status_code not in (200, 201):
        raise RuntimeError('yeet.md HTTP %s: %s' % (r.status_code, r.text[:160]))
    url = r.json().get('url')
    if not url:
        raise RuntimeError('yeet.md returned no url')
    return url


def publish_rentry(title, body):
    s = requests.Session()
    s.headers.update(HEADERS)
    g = s.get('https://rentry.org/', timeout=45)
    g.raise_for_status()
    m = re.search(r'name="csrfmiddlewaretoken"\s+value="([^"]+)"', g.text)
    if not m:
        raise RuntimeError('rentry.org csrf token not found')
    r = s.post('https://rentry.org/', data={'csrfmiddlewaretoken': m.group(1), 'text': body, 'edit_code': '', 'url': '', 'metadata': ''},
               headers={'Referer': 'https://rentry.org/'}, timeout=60, allow_redirects=True)
    if r.status_code >= 400:
        raise RuntimeError('rentry.org HTTP %s: %s' % (r.status_code, r.text[:160]))
    final = r.url
    if not re.match(r'https://rentry\.org/[A-Za-z0-9_-]+/?$', final) or final.rstrip('/') == 'https://rentry.org':
        raise RuntimeError('rentry.org redirect unexpected: %s' % final)
    return final


def publish_markdown_page(title, body):
    r = request_retry('POST', 'https://markdown.page/api/publish',
                      headers={**HEADERS, 'Content-Type': 'text/markdown; charset=utf-8', 'Accept': 'text/html,text/plain'},
                      data=body.encode('utf-8'), timeout=60)
    if r.status_code not in (200, 201):
        raise RuntimeError('markdown.page HTTP %s: %s' % (r.status_code, r.text[:160]))
    m = re.search(r'https://markdown\.page/[A-Za-z0-9_-]+', r.text)
    if not m:
        raise RuntimeError('markdown.page returned no URL: %s' % r.text[:160])
    return m.group(0)


CHANNELS = [('yeet.md', publish_yeet), ('rentry.org', publish_rentry), ('markdown.page', publish_markdown_page)]
# 每个通道每天可发 1 条；如需提高每日外链量，可让多个通道各发多条（topic 轮换）


# ---------------------------------------------------------------- 免登录目录站（每站一次性提交，提交后核验收录）
DIR_SHORT_DESC = {
    'maichongdianyuan': 'Pulse power supply manufacturer: high voltage, bipolar, programmable and plating pulse power supplies for industrial processes.',
    'gaoyamaichong': 'High voltage pulse power supply manufacturer for plasma, electrostatic precipitation, food processing and research applications.',
    'maichongdiandu': 'Pulse plating power supply manufacturer: high frequency, bipolar and reverse pulse rectifiers for electroplating and anodizing lines.',
}
DIR_NAME = {
    'maichongdianyuan': 'NH POWER Pulse Power Supply',
    'gaoyamaichong': 'NH POWER High Voltage Pulse Power Supply',
    'maichongdiandu': 'NH POWER Pulse Plating Power Supply',
}
DIR_EMAIL = '18766446695@163.com'


def dir_terralink(site_key, site):
    url = 'https://%s/' % site['domain']
    r = request_retry('POST', 'https://rjcwild.xyz/add.php', headers=HEADERS, timeout=45,
                      data={'url': url, 'category_id': '12', 'title': DIR_NAME[site_key],
                            'description': DIR_SHORT_DESC[site_key], 'email': DIR_EMAIL})
    txt = r.text.lower()
    ok = r.status_code == 200 and ('now in the directory' in txt or 'entry added' in txt or 'already' in txt)
    public = 'https://rjcwild.xyz/sites/%s' % site['domain']
    if not ok:
        raise RuntimeError('terralink HTTP %s: no success marker' % r.status_code)
    v = requests.get(public, headers=HEADERS, timeout=45)
    verified = v.status_code == 200 and ('href="%s/"' % url.rstrip('/')) in v.text.replace('http://', 'https://')
    return public, verified, v.status_code, '' if verified else 'listing profile not yet showing target link'


def dir_develif(site_key, site):
    url = 'https://%s/' % site['domain']
    r = request_retry('POST', 'https://develif.com/api/submit',
                      headers={**HEADERS, 'Content-Type': 'application/json'}, timeout=45,
                      json={'url': url, 'email': DIR_EMAIL, 'name': DIR_NAME[site_key],
                            'description': DIR_SHORT_DESC[site_key] + ' Product series, selection guides and parameter tables in Chinese and English.',
                            'category': 'Manufacturing & Industry' if site_key != 'gaoyamaichong' else 'Energy & Utilities', 'locale': 'en'})
    if r.status_code not in (200, 201):
        raise RuntimeError('develif HTTP %s: %s' % (r.status_code, r.text[:160]))
    data = {}
    try:
        data = r.json()
    except Exception:
        pass
    public = data.get('listing_url') or data.get('url') or ''
    if not public:
        m = re.search(r'https://develif\.com/s/[A-Za-z0-9_-]+', r.text)
        public = m.group(0) if m else ''
    if not public:
        raise RuntimeError('develif response has no listing URL: %s' % r.text[:160])
    v = requests.get(public, headers=HEADERS, timeout=45)
    verified = v.status_code == 200 and site['domain'] in v.text
    return public, verified, v.status_code, '' if verified else 'listing page not showing target yet'


DIRECTORIES = [('terralink', dir_terralink), ('develif', dir_develif)]


def run_one_time_directories(site_key, site, state, date_str):
    site_url = 'https://%s/' % site['domain']
    done = {e.get('platform') for e in state['entries'] if e.get('platform') in dict(DIRECTORIES) and e.get('status') in ('published', 'submitted_unverified')}
    for platform, fn in DIRECTORIES:
        if platform in done and not os.environ.get('FORCE_DIRECTORIES'):
            continue
        entry = {'date': date_str, 'platform': platform, 'topic_title': DIR_NAME[site_key], 'article_url': site_url,
                 'target_url': site_url, 'public_url': '', 'status': 'failed', 'link_verified': False, 'rel': '',
                 'http_status': None, 'verified_at': '', 'error': '', 'kind': 'directory_one_time'}
        try:
            public, verified, code, err = fn(site_key, site)
            entry.update({'public_url': public, 'link_verified': bool(verified), 'http_status': code, 'error': err,
                          'verified_at': now_iso(), 'status': 'published' if verified else 'submitted_unverified'})
            print('[directory:%s] %s %s' % (entry['status'], platform, public))
        except Exception as exc:
            entry['error'] = '%s: %s' % (type(exc).__name__, exc)
            print('[directory:failed] %s: %s' % (platform, entry['error']), file=sys.stderr)
        state['entries'] = [e for e in state['entries'] if not (e.get('platform') == platform and e.get('kind') == 'directory_one_time')]
        state['entries'].append(entry)
        save_state(state)

STATE_PATH = ROOT / 'data' / 'backlinks.json'


def load_state(site_url):
    if STATE_PATH.exists():
        try:
            st = json.loads(STATE_PATH.read_text(encoding='utf-8'))
            if isinstance(st, dict) and isinstance(st.get('entries'), list):
                return st
        except Exception:
            pass
    return {'site': site_url, 'policy': {'free_only': True, 'no_signup_required': True, 'no_captcha_bypass': True,
                                         'public_page_verification_required': True,
                                         'credential_policy': 'no private tokens or cookies stored; public URLs only'},
            'updated_at': '', 'entries': []}


def save_state(state):
    state['updated_at'] = now_iso()
    es = state['entries']
    state['summary'] = {'total': len(es), 'published': sum(1 for e in es if e.get('status') == 'published'),
                        'submitted_unverified': sum(1 for e in es if e.get('status') == 'submitted_unverified'),
                        'failed': sum(1 for e in es if e.get('status') == 'failed'),
                        'platforms': sorted({e.get('platform', '') for e in es if e.get('platform')})}
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(STATE_PATH)


def verify_public_link(public_url, target):
    result = {'http_status': None, 'link_verified': False, 'rel': '', 'found_links': [], 'error': ''}
    try:
        r = requests.get(public_url, headers={**HEADERS, 'Accept': 'text/html,application/xhtml+xml'}, timeout=45, allow_redirects=True)
        result['http_status'] = r.status_code
        if r.status_code != 200:
            result['error'] = 'public page HTTP %s' % r.status_code
            return result
        target_host = urllib.parse.urlparse(target).netloc
        found = []
        for m in ANCHOR_RE.finditer(r.text):
            attrs = (m.group(1) + ' ' + m.group(3)).strip()
            href = m.group(2).replace('&amp;', '&')
            if urllib.parse.urlparse(href).netloc != target_host:
                continue
            found.append(href)
            rel_m = re.search(r'rel=["\']([^"\']*)["\']', attrs, re.I)
            if not result['rel']:
                result['rel'] = rel_m.group(1) if rel_m else ''
        result['found_links'] = found[:5]
        result['link_verified'] = bool(found)
        if not found:
            result['error'] = 'no <a href> to target host in public HTML'
    except Exception as exc:
        result['error'] = 'verify failed: %s: %s' % (type(exc).__name__, exc)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default=os.environ.get('SITE_SUB', 'maichongdianyuan'))
    ap.add_argument('--date', default='')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    site = SITES[args.site]
    today = dt.date.fromisoformat(args.date) if args.date else dt.datetime.now(TZ).date()
    date_str = today.isoformat()
    site_url = 'https://%s/' % site['domain']
    force = os.environ.get('FORCE_BACKLINKS', '').lower() in ('1', 'true', 'yes')
    art = pick_article(site['key'], date_str)
    if not art:
        print('no article available for backlinks yet (extra_news_%s.json empty) — skipping this run')
        return 0
    title, body, anchor = build_content(site, art, today)
    print('BACKLINK site=%s date=%s article=%s anchor=%s' % (args.site, date_str, art['id'], anchor))
    if args.dry_run:
        print(body)
        return 0

    state = load_state(site_url)
    run_one_time_directories(args.site, site, state, date_str)
    existing = {(e.get('date'), e.get('platform')): e for e in state['entries']}
    published_today = 0
    attempted = 0
    for platform, publisher in CHANNELS:
        old = existing.get((date_str, platform))
        if old and old.get('status') in ('published', 'submitted_unverified') and not force:
            if old.get('status') == 'published':
                published_today += 1
            print('[skip] %s already %s today: %s' % (platform, old.get('status'), old.get('public_url')))
            continue
        attempted += 1
        entry = {'date': date_str, 'platform': platform, 'topic_title': title, 'article_url': '%snews/%s.html' % (site_url, art['id']),
                 'target_url': site_url, 'public_url': '', 'status': 'failed', 'link_verified': False, 'rel': '',
                 'http_status': None, 'verified_at': '', 'error': ''}
        try:
            public_url = publisher(title, body)
            entry['public_url'] = public_url
            time.sleep(1.5)
            v = verify_public_link(public_url, site_url)
            entry.update({'http_status': v['http_status'], 'link_verified': v['link_verified'], 'rel': v['rel'],
                          'verified_at': now_iso(), 'error': v['error'],
                          'status': 'published' if v['link_verified'] else 'submitted_unverified'})
            if v['link_verified']:
                published_today += 1
            print('[%s] %s: %s rel=%r' % (entry['status'], platform, public_url, v['rel']))
        except Exception as exc:
            entry['error'] = '%s: %s' % (type(exc).__name__, exc)
            print('[failed] %s: %s' % (platform, entry['error']), file=sys.stderr)
        state['entries'] = [e for e in state['entries'] if not (e.get('date') == entry['date'] and e.get('platform') == platform)]
        state['entries'].append(entry)
        save_state(state)

    save_state(state)
    summary = state.get('summary', {})
    print('SUMMARY', json.dumps(summary, ensure_ascii=False))
    gh_summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if gh_summary:
        try:
            with open(gh_summary, 'a', encoding='utf-8') as fh:
                fh.write('### Daily backlinks %s\n\n- Published today: %d\n- Attempted today: %d\n- Total verified backlinks: %d\n'
                         % (date_str, published_today, attempted, summary.get('published', 0)))
        except Exception:
            pass
    return 0 if published_today > 0 else 1


if __name__ == '__main__':
    sys.exit(main())