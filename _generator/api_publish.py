#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""API 外链发布：把站内文章逐篇镜像发布到 telegra.ph / graph.org（公开内容 API，无需账号密码）。
每页 1 篇文章 + 3 条回链（原文文章页、对应产品系列页、官网首页）。状态落盘 data/api_publish_state.json。
用法：python3 _generator/api_publish.py --site maichongdianyuan --per-run 120 [--platforms telegraph,graph] [--dry]
"""
import argparse
import html
import json
import os
import sys
import time

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BASE, 'data', 'api_publish_state.json')

SITES = {
    'maichongdianyuan': {'key': 'mc', 'domain': 'https://maichongdianyuan.nhpwr.com'},
    'gaoyamaichong': {'key': 'gy', 'domain': 'https://gaoyamaichong.nhpwr.com'},
    'maichongdiandu': {'key': 'dd', 'domain': 'https://maichongdiandu.nhpwr.com'},
}
PLATFORMS = {
    'telegraph': {'api': 'https://api.telegra.ph', 'host': 'telegra.ph'},
    'graph': {'api': 'https://api.graph.org', 'host': 'graph.org'},
}
AUTHOR = 'NH POWER'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'


def log(*a):
    print('[api]', *a, flush=True)


def load_state():
    if os.path.exists(STATE_PATH):
        try:
            return json.load(open(STATE_PATH, encoding='utf-8'))
        except Exception:
            pass
    return {'tokens': {}, 'items': [], 'updated': ''}


def save_state(st):
    st['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    tmp = STATE_PATH + '.tmp'
    json.dump(st, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, STATE_PATH)


def load_articles(key):
    p = os.path.join(BASE, 'data', 'extra_news_%s.json' % key)
    return json.load(open(p, encoding='utf-8'))


def link(href, text):
    return {'tag': 'a', 'attrs': {'href': href}, 'children': [text]}


def node(tag, children):
    return {'tag': tag, 'children': children}


def build_content(site, a, nxt):
    domain = site['domain']
    art_url = '%s/news/%s.html' % (domain, a['id'])
    sid = a.get('sid') or ''
    prod_url = '%s/products/%s.html' % (domain, sid) if sid else '%s/products/index.html' % domain
    home = domain + '/'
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
    lis = [node('li', [link(art_url, title)])]
    if sid:
        lis.append(node('li', [link(prod_url, '对应产品系列')]))
    lis.append(node('li', [link('%s/products/index.html' % domain, '脉冲电源产品中心')]))
    lis.append(node('li', [link(home, '济南能华机电 NH POWER 官网')]))
    nodes.append(node('ul', lis))
    if nxt:
        nodes.append(node('p', ['延伸阅读：', link('%s/news/%s.html' % (domain, nxt['id']), nxt['title'])]))
    if len(body) > 4:
        nodes.append(node('p', [body[4][:300]]))
    return nodes, art_url


def ensure_token(sess, st, platform):
    tok = (st.get('tokens') or {}).get(platform)
    if tok:
        return tok
    api = PLATFORMS[platform]['api']
    r = sess.get(api + '/createAccount', params={'short_name': 'nhpwr', 'author_name': AUTHOR}, timeout=30)
    j = r.json()
    if not j.get('ok'):
        raise RuntimeError('createAccount failed: %s' % j)
    tok = j['result']['access_token']
    st.setdefault('tokens', {})[platform] = tok
    log('created account', platform, 'token len', len(tok))
    return tok


def create_page(sess, st, platform, title, nodes):
    api = PLATFORMS[platform]['api']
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
            url = res.get('url') or ('https://%s/%s' % (PLATFORMS[platform]['host'], res.get('path', '')))
            return 'OK', url
        err = str(j.get('error') or '')
        if 'ACCESS_TOKEN' in err and attempt == 1:
            st.get('tokens', {}).pop(platform, None)
            continue
        return err, ''
    return 'ERR', ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True, choices=list(SITES))
    ap.add_argument('--per-run', type=int, default=120)
    ap.add_argument('--platforms', default='telegraph')
    ap.add_argument('--sleep', type=float, default=1.1)
    ap.add_argument('--dry', action='store_true')
    args = ap.parse_args()
    site = SITES[args.site]
    plats = [p.strip() for p in args.platforms.split(',') if p.strip() in PLATFORMS]
    arts = load_articles(site['key'])
    by_id = {a['id']: a for a in arts}
    ids = [a['id'] for a in arts]
    st = load_state()
    sess = requests.Session()
    sess.headers.update({'User-Agent': UA})
    for platform in plats:
        used = set(it['a'] for it in st.get('items', []) if it.get('t') == platform)
        todo = [i for i in ids if i not in used]
        log(args.site, platform, 'total', len(ids), 'used', len(used), 'todo', len(todo))
        n = 0
        for aid in todo:
            if n >= args.per_run:
                break
            a = by_id[aid]
            idx = ids.index(aid)
            nxt = by_id[ids[idx + 1]] if idx + 1 < len(ids) else None
            nodes, art_url = build_content(site, a, nxt)
            if args.dry:
                print(json.dumps({'title': a['title'], 'nodes': len(nodes)}, ensure_ascii=False))
                n += 1
                continue
            status, url = create_page(sess, st, platform, a['title'], nodes)
            if status == 'OK':
                st.setdefault('items', []).append({'t': platform, 'a': aid, 'u': url, 'd': time.strftime('%Y-%m-%d')})
                n += 1
                if n % 10 == 0:
                    save_state(st)
                    log('progress', platform, n, url)
                time.sleep(args.sleep)
            elif 'FLOOD_WAIT' in status:
                log('FLOOD_WAIT', platform, status, 'stop this platform for this run')
                st.setdefault('flood', {})[platform] = int(time.time()) + int(''.join(ch for ch in status if ch.isdigit()) or 3600)
                save_state(st)
                break
            else:
                log('ERR', platform, aid, status)
                time.sleep(3)
        save_state(st)
        log('done', platform, 'published_this_run', n)


if __name__ == '__main__':
    sys.exit(main() or 0)
