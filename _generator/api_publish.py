#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""API 外链发布：把站内文章逐篇镜像发布到多个公开 API 平台（无需账号密码）：
  telegraph / graph  —— 富文本 HTML 页（链接 nofollow，页面可收录）
  dpaste      —— 纯文本页，实测 dofollow（https://dpaste.com）
  glanote     —— Markdown 文章页（noindex=false，链接 nofollow）
  envs        —— 纯文本页，dofollow（https://envs.sh）
每页 1 篇文章 + 回链（原文文章页、产品系列页、产品中心、官网首页、延伸阅读）。状态落盘 data/api_publish_state.json。
用法：python3 _generator/api_publish.py --site maichongdianyuan --per-run 100 [--platforms telegraph,graph,dpaste,glanote] [--dry]
"""
import argparse
import json
import os
import sys
import time

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(BASE, 'data')

def state_path(platform):
    return os.path.join(STATE_DIR, 'api_publish_state_%s.json' % platform)

SITES = {
    'maichongdianyuan': {'key': 'mc', 'domain': 'https://maichongdianyuan.nhpwr.com'},
    'gaoyamaichong': {'key': 'gy', 'domain': 'https://gaoyamaichong.nhpwr.com'},
    'maichongdiandu': {'key': 'dd', 'domain': 'https://maichongdiandu.nhpwr.com'},
}
TELEGRAPH = {
    'telegraph': {'api': 'https://api.telegra.ph', 'host': 'telegra.ph'},
    'graph': {'api': 'https://api.graph.org', 'host': 'graph.org'},
}
RAW_PLATFORMS = ('dpaste', 'glanote', 'envs', 'pasters')
PLATFORMS = list(TELEGRAPH) + list(RAW_PLATFORMS)
AUTHOR = 'NH POWER'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'
DEFAULT_PLATFORMS = 'telegraph,graph,dpaste,glanote,envs,pasters'
SLEEP_MIN = {'dpaste': 6.0, 'glanote': 2.0, 'envs': 3.0, 'pasters': 1.5}


def log(*a):
    print('[api]', *a, flush=True)


def load_state(platform):
    p = state_path(platform)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            pass
    return {'tokens': {}, 'items': [], 'updated': ''}


def save_state(st, platform):
    st['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    target = state_path(platform)
    tmp = target + '.tmp'
    json.dump(st, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, target)


def load_articles(key):
    p = os.path.join(BASE, 'data', 'extra_news_%s.json' % key)
    return json.load(open(p, encoding='utf-8'))


def link(href, text):
    return {'tag': 'a', 'attrs': {'href': href}, 'children': [text]}


def node(tag, children):
    return {'tag': tag, 'children': children}


def urls_of(site, a, nxt):
    domain = site['domain']
    sid = a.get('sid') or ''
    return {
        'domain': domain,
        'art': '%s/news/%s.html' % (domain, a['id']),
        'prod': ('%s/products/%s.html' % (domain, sid)) if sid else ('%s/products/index.html' % domain),
        'plist': '%s/products/index.html' % domain,
        'home': domain + '/',
        'nxt': ('%s/news/%s.html' % (domain, nxt['id']), nxt['title']) if nxt else None,
    }


def build_content(site, a, nxt):
    u = urls_of(site, a, nxt)
    title = a['title']
    summary = a.get('summary') or ''
    body = [b for b in (a.get('body') or []) if b]
    nodes = []
    if summary:
        nodes.append(node('p', [summary]))
    if body:
        nodes.append(node('p', [body[0]]))
    if len(body) > 1:
        nodes.append(node('h3', ['工程要点']))
        nodes.append(node('ul', [node('li', [b[:180]]) for b in body[1:4]]))
    nodes.append(node('h3', ['相关资料']))
    lis = [node('li', [link(u['art'], title)])]
    if a.get('sid'):
        lis.append(node('li', [link(u['prod'], '对应产品系列')]))
    lis.append(node('li', [link(u['plist'], '脉冲电源产品中心')]))
    lis.append(node('li', [link(u['home'], '济南能华机电 NH POWER 官网')]))
    nodes.append(node('ul', lis))
    if u['nxt']:
        nodes.append(node('p', ['延伸阅读：', link(u['nxt'][0], u['nxt'][1])]))
    if len(body) > 4:
        nodes.append(node('p', [body[4][:300]]))
    return nodes, u['art']


def build_markdown(site, a, nxt, variant=False):
    u = urls_of(site, a, nxt)
    title = a['title'] if not variant else ('选型参考｜' + a['title'])
    summary = a.get('summary') or ''
    body = [b for b in (a.get('body') or []) if b]
    if variant:
        body = (body[2:] + body[:2])[:5]
        summary = '（选型参考版）' + summary + ' 本文侧重工况匹配、参数核算与现场调试要点。'
    body = body[:5]
    out = ['# ' + title, '']
    if summary:
        out += [summary, '']
    for b in body:
        out += [b[:400], '']
    out += ['## 相关资料', '']
    out.append('- [%s](%s)' % (title, u['art']))
    if a.get('sid'):
        out.append('- [对应产品系列](%s)' % u['prod'])
    out.append('- [脉冲电源产品中心](%s)' % u['plist'])
    out.append('- [济南能华机电 NH POWER 官网](%s)' % u['home'])
    if u['nxt']:
        out += ['', '延伸阅读：[%s](%s)' % (u['nxt'][1], u['nxt'][0])]
    return '\n'.join(out), u['art']


def ensure_token(sess, st, platform):
    tok = (st.get('tokens') or {}).get(platform)
    if tok:
        return tok
    api = TELEGRAPH[platform]['api']
    r = sess.get(api + '/createAccount', params={'short_name': 'nhpwr', 'author_name': AUTHOR}, timeout=30)
    j = r.json()
    if not j.get('ok'):
        raise RuntimeError('createAccount failed: %s' % j)
    tok = j['result']['access_token']
    st.setdefault('tokens', {})[platform] = tok
    log('created account', platform, 'token len', len(tok))
    return tok


def create_page(sess, st, platform, title, nodes):
    api = TELEGRAPH[platform]['api']
    for attempt in (1, 2):
        tok = ensure_token(sess, st, platform)
        data = {
            'access_token': tok,
            'title': title[:120],
            'author_name': AUTHOR,
            'content': json.dumps(nodes, ensure_ascii=False),
            'return_content': 'true',
        }
        r = sess.post(api + '/createPage', data=data, timeout=40)
        try:
            j = r.json()
        except Exception:
            return 'ERR http_%s' % r.status_code, ''
        if j.get('ok'):
            res = j['result']
            url = res.get('url') or ('https://%s/%s' % (TELEGRAPH[platform]['host'], res.get('path', '')))
            return 'OK', url
        err = str(j.get('error') or '')
        if 'ACCESS_TOKEN' in err and attempt == 1:
            st.get('tokens', {}).pop(platform, None)
            continue
        return err, ''
    return 'ERR', ''


def create_raw(sess, platform, title, text, md):
    """纯文本 / Markdown 类平台。返回 (status, url)，status 为 OK 或 ERR 描述。"""
    try:
        if platform == 'dpaste':
            r = sess.post('https://dpaste.com/api/v2/', data={'content': text, 'title': title[:100], 'expiry_days': '365'}, timeout=40)
            if r.status_code in (200, 201) and r.text.strip().startswith('http'):
                return 'OK', r.text.strip()
            return 'ERR dpaste http_%s %s' % (r.status_code, r.text[:80]), ''
        if platform == 'glanote':
            r = sess.post('https://glanote.com/api/articles', json={'title': title[:120], 'content': md}, timeout=40)
            if r.status_code in (200, 201):
                j = r.json()
                if j.get('url'):
                    return 'OK', j['url']
            return 'ERR glanote http_%s %s' % (r.status_code, r.text[:80]), ''
        if platform == 'envs':
            r = sess.post('https://envs.sh', files={'file': ('article.txt', text.encode('utf-8'))}, timeout=40)
            b = r.text.strip()
            if r.status_code in (200, 201) and b.startswith('http'):
                return 'OK', b
            return 'ERR envs http_%s %s' % (r.status_code, b[:80]), ''
        if platform == 'pasters':
            r = sess.post('https://paste.rs/', data=text.encode('utf-8'), headers={'Content-Type': 'text/plain; charset=utf-8'}, timeout=40)
            b = r.text.strip()
            if r.status_code in (200, 201) and b.startswith('http'):
                return 'OK', b
            return 'ERR pasters http_%s %s' % (r.status_code, b[:80]), ''
    except Exception as e:
        return 'ERR %s %s' % (type(e).__name__, str(e)[:100]), ''
    return 'ERR unknown platform', ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True, choices=list(SITES))
    ap.add_argument('--per-run', type=int, default=100)
    ap.add_argument('--platforms', default=DEFAULT_PLATFORMS)
    ap.add_argument('--rounds', type=int, default=1)
    ap.add_argument('--sleep', type=float, default=1.1)
    ap.add_argument('--dry', action='store_true')
    args = ap.parse_args()
    site = SITES[args.site]
    plats = [p.strip() for p in args.platforms.split(',') if p.strip() in PLATFORMS]
    arts = load_articles(site['key'])
    by_id = {a['id']: a for a in arts}
    ids = [a['id'] for a in arts]
    pos = {aid: i for i, aid in enumerate(ids)}
    sess = requests.Session()
    sess.headers.update({'User-Agent': UA})
    for platform in plats:
        st = load_state(platform)
        used = set((it['a'], it.get('r', 1)) for it in st.get('items', []) if it.get('t') == platform)
        plan = [(aid, r) for r in range(1, args.rounds + 1) for aid in ids]
        todo = [(aid, r) for (aid, r) in plan if (aid, r) not in used]
        log(args.site, platform, 'total', len(ids), 'rounds', args.rounds, 'used', len(used), 'todo', len(todo))
        n = 0
        for aid, rnd in todo:
            if n >= args.per_run:
                break
            a = by_id[aid]
            idx = pos[aid]
            nxt = by_id[ids[idx + 1]] if idx + 1 < len(ids) else None
            ttl = a['title'] if rnd == 1 else ('选型参考｜' + a['title'])
            if args.dry:
                if platform in TELEGRAPH:
                    nodes, _ = build_content(site, a, nxt)
                    print(json.dumps({'p': platform, 'title': ttl, 'r': rnd, 'nodes': len(nodes)}, ensure_ascii=False))
                else:
                    t, _ = build_markdown(site, a, nxt, variant=(rnd > 1))
                    print(json.dumps({'p': platform, 'title': ttl, 'r': rnd, 'len': len(t)}, ensure_ascii=False))
                n += 1
                continue
            if platform in TELEGRAPH:
                nodes, _ = build_content(site, a, nxt)
                status, url = create_page(sess, st, platform, ttl, nodes)
            else:
                md, _ = build_markdown(site, a, nxt, variant=(rnd > 1))
                status, url = create_raw(sess, platform, ttl, md, md)
            if status == 'OK':
                st.setdefault('items', []).append({'t': platform, 'a': aid, 'r': rnd, 'u': url, 'd': time.strftime('%Y-%m-%d')})
                n += 1
                if n % 10 == 0:
                    save_state(st, platform)
                    log('progress', platform, n, url)
                time.sleep(max(args.sleep, SLEEP_MIN.get(platform, 0)))
            elif 'FLOOD_WAIT' in status:
                log('FLOOD_WAIT', platform, status, 'stop this platform for this run')
                st.setdefault('flood', {})[platform] = int(time.time()) + int(''.join(ch for ch in status if ch.isdigit()) or 3600)
                save_state(st, platform)
                break
            else:
                log('ERR', platform, aid, status)
                if '429' in status or 'http_5' in status:
                    log('rate-limited, stop this platform for this run')
                    break
                time.sleep(3)
        save_state(st, platform)
        log('done', platform, 'published_this_run', n)


if __name__ == '__main__':
    sys.exit(main() or 0)
