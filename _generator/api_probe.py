#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测可用的 API 内容发布平台：发布一条带外链的测试内容 → 取回 URL → 检查是否可访问/是否 noindex/是否保留链接。"""
import json, re, sys, time
import requests

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'
S = requests.Session(); S.headers.update({'User-Agent': UA})
TARGET = 'https://maichongdianyuan.nhpwr.com/'
TEXT = 'NH POWER pulse power supply test page. Official site: %s' % TARGET
LINK_HTML = 'NH POWER pulse power supply test page. <a href="%s">NH POWER pulse power supplies</a>' % TARGET

def check(url):
    try:
        r = S.get(url, timeout=30)
        h = r.text or ''
        return {'http': r.status_code, 'nofollow': bool(re.search(r'rel=["\'][^"\']*nofollow', h, re.I)),
                'noindex': bool(re.search(r'noindex', h, re.I)) or ('noindex' in (r.headers.get('X-Robots-Tag') or '').lower()),
                'has_link': ('maichongdianyuan.nhpwr.com' in h), 'len': len(h), 'ct': r.headers.get('content-type','')}
    except Exception as e:
        return {'err': str(e)[:100]}

def probe(c):
    k = c['kind']; name = c['name']; out = {'name': name, 'kind': k}
    try:
        if k == 'telegraph':
            r = S.get(c['api'] + '/createAccount', params={'short_name': 'nhpwrprobe', 'author_name': 'NH POWER'}, timeout=30).json()
            if not r.get('ok'): out['err'] = 'createAccount ' + str(r)[:120]; return out
            tok = r['result']['access_token']
            content = [{'tag': 'p', 'children': ['NH POWER pulse power supply test page. ', {'tag': 'a', 'attrs': {'href': TARGET}, 'children': ['NH POWER pulse power supplies']}]}]
            r = S.post(c['api'] + '/createPage', data={'access_token': tok, 'title': 'NH POWER test %d' % int(time.time()), 'author_name': 'NH POWER', 'content': json.dumps(content), 'return_content': 'true'}, timeout=30).json()
            if r.get('ok'):
                out['url'] = r['result']['url']; out.update(check(out['url']))
            else: out['err'] = str(r.get('error'))[:120]
        elif k == 'glanote':
            r = S.post(c['url'], json={'title': 'NH POWER pulse power supply test', 'content': 'NH POWER pulse power supplies %s' % TARGET}, timeout=30)
            out['http_post'] = r.status_code; t = r.text[:500]; out['raw'] = t
            m = re.search(r'https?://[^\s"\']+', t); 
            if m: out['url'] = m.group(0); out.update(check(out['url']))
        elif k == 'rentry':
            s = requests.Session(); s.headers.update({'User-Agent': UA})
            s.get('https://rentry.co/', timeout=30)
            csrf = s.cookies.get('csrftoken') or ''
            r = s.post('https://rentry.co/api/new', json={'csrfmiddlewaretoken': csrf, 'url': 'nhpwr-probe-%d' % int(time.time()), 'edit_code': 'nhpwr1234', 'text': '# NH POWER test\n\n' + LINK_HTML}, headers={'Referer': 'https://rentry.co/', 'Origin': 'https://rentry.co', 'X-CSRFToken': csrf}, timeout=30)
            out['http_post'] = r.status_code
            try:
                j = r.json(); out['url'] = j.get('url') or ''
            except Exception: out['raw'] = r.text[:200]
            if out.get('url'): out.update(check(out['url']))
        elif k == 'rawpost':
            r = S.post(c['url'], data=c.get('data') or {'content': TEXT}, timeout=30)
            out['http_post'] = r.status_code; loc = r.headers.get('Location'); body = r.text.strip()[:300]; out['raw'] = body
            url = loc if loc and loc.startswith('http') else (body if body.startswith('http') else '')
            if url: out['url'] = url; out.update(check(url))
        elif k == 'envs':
            r = S.post('https://envs.sh', files={'file': ('p.txt', TEXT)}, timeout=30)
            out['http_post'] = r.status_code; b = r.text.strip()[:300]; out['raw'] = b
            if b.startswith('http'): out['url'] = b; out.update(check(b))
        elif k == '0x0':
            r = S.post('https://0x0.st', files={'file': ('p.txt', TEXT)}, timeout=30)
            out['http_post'] = r.status_code; b = r.text.strip()[:300]; out['raw'] = b
            if b.startswith('http'): out['url'] = b; out.update(check(b))
        elif k == 'ttm':
            r = S.post('https://ttm.sh', files={'file': ('p.txt', TEXT)}, timeout=30)
            out['http_post'] = r.status_code; b = r.text.strip()[:300]; out['raw'] = b
            if b.startswith('http'): out['url'] = b; out.update(check(b))
        elif k == 'writeas':
            r = S.post('https://write.as/api/posts', json={'body': 'NH POWER pulse power supplies ' + TARGET}, timeout=30)
            out['http_post'] = r.status_code; out['raw'] = r.text[:300]
        elif k == 'txtfyi':
            r = S.post('https://txt.fyi/', data={'text': LINK_HTML}, timeout=30)
            out['http_post'] = r.status_code; out['loc'] = r.headers.get('Location', ''); out['raw'] = r.text[:200]
            if r.headers.get('Location'): out['url'] = r.headers['Location']; out.update(check(out['url']))
        elif k == 'pastebincom':
            r = S.post('https://pastebin.com/api/api_post.php', data={'api_dev_key': 'x', 'api_option': 'paste', 'api_paste_code': TEXT}, timeout=30)
            out['http_post'] = r.status_code; out['raw'] = r.text[:160]
        elif k == 'telegraph_alt':
            r = S.get(c['api'], timeout=15); out['http_get'] = r.status_code; out['len'] = len(r.text)
        else:
            out['err'] = 'unknown kind'
    except Exception as e:
        out['err'] = '%s: %s' % (type(e).__name__, str(e)[:120])
    return out

CASES = [
    {'name': 'telegra.ph', 'kind': 'telegraph', 'api': 'https://api.telegra.ph'},
    {'name': 'graph.org', 'kind': 'telegraph', 'api': 'https://api.graph.org'},
    {'name': 'glanote.com', 'kind': 'glanote', 'url': 'https://glanote.com/api/articles'},
    {'name': 'rentry.co', 'kind': 'rentry'},
    {'name': 'dpaste.com', 'kind': 'rawpost', 'url': 'https://dpaste.com/api/v2/', 'data': {'content': LINK_HTML, 'expiry_days': '365'}},
    {'name': 'dpaste.org', 'kind': 'rawpost', 'url': 'https://dpaste.org/api/', 'data': {'content': LINK_HTML}},
    {'name': 'paste.rs', 'kind': 'rawpost', 'url': 'https://paste.rs/', 'data': {'content': LINK_HTML}},
    {'name': 'envs.sh', 'kind': 'envs'},
    {'name': '0x0.st', 'kind': '0x0'},
    {'name': 'ttm.sh', 'kind': 'ttm'},
    {'name': 'write.as', 'kind': 'writeas'},
    {'name': 'txt.fyi', 'kind': 'txtfyi'},
    {'name': 'pastebin.com', 'kind': 'pastebincom'},
]

if __name__ == '__main__':
    res = [probe(c) for c in CASES]
    for r in res:
        print('PROBE', json.dumps(r, ensure_ascii=False))
    json.dump(res, open('api_probe_results.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
