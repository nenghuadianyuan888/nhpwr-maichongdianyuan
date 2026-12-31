#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外链冲刺：用现有免登录发布通道（rentry.org / markdown.page / yeet.md）批量发布
带独特内容的文章页，直到站点账本中成功外链数达到目标（默认 100）。

用法：python3 backlink_burst.py --site maichongdianyuan --target 100 [--max-posts 30] [--pilot 2]
"""
import argparse
import datetime as dt
import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent  # 脉冲电源网站/
REPOS = BASE / '长期托管仓库'
TZ = dt.timezone(dt.timedelta(hours=8))
SUBS = {'maichongdianyuan': 'mc', 'gaoyamaichong': 'gy', 'maichongdiandu': 'dd'}
OK = ('published', 'submitted_unverified')


def load_mod(sub):
    p = REPOS / ('nhpwr-%s' % sub) / '_generator' / 'daily_backlinks.py'
    spec = importlib.util.spec_from_file_location('dbk_' + sub, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def count_ok(state):
    return sum(1 for e in state['entries'] if e.get('status') in OK)


def build_body(site, art, today, idx):
    base = 'https://%s' % site['domain']
    anchor = site['anchors'][idx % len(site['anchors'])]
    title = art['title']
    sid = art.get('sid') or ''
    pname = None
    art_url = '%s/news/%s.html' % (base, art['id'])
    prod_url = '%s/products/%s.html' % (base, sid) if sid else base + '/products/index.html'
    paras = [p.strip() for p in art['body'] if p.strip()]
    lines = ['# %s' % title, '', '> %s · 技术笔记 · %s' % (site['brand'], today.isoformat()), '',
             paras[0] if paras else art.get('summary', ''), '', '## 核心要点', '']
    for p in paras[1:4]:
        lines.append('- %s' % p)
    lines += ['', '## 延伸阅读', '',
              '- [%s · 官网](%s/)' % (anchor, base),
              '- [完整技术文章：%s](%s)' % (title, art_url),
              '- [%s产品参数与选型](%s)' % (pname or site['label'], prod_url), '',
              '资料日期：%s。本文由%s整理；设备参数与工艺指标以双方确认的技术协议为准。' % (today.isoformat(), site['brand']), '']
    return title, '\n'.join(lines), art_url


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True)
    ap.add_argument('--target', type=int, default=100)
    ap.add_argument('--max-posts', type=int, default=200)
    ap.add_argument('--pilot', type=int, default=0, help='每个通道最多发几条（试点用）')
    ap.add_argument('--sleep', type=float, default=6.0)
    ap.add_argument('--channels', default='rentry.org,markdown.page,yeet.md')
    args = ap.parse_args()

    sub = args.site
    mod = load_mod(sub)
    site = mod.SITES[sub]
    state_path = REPOS / ('nhpwr-%s' % sub) / 'data' / 'backlinks.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    arts = [a for a in mod.load_articles(site['key']) if a.get('title') and a.get('body')]
    used_ids = set()
    for e in state['entries']:
        u = e.get('article_url') or ''
        if '/news/' in u:
            used_ids.add(u.rsplit('/', 1)[-1].replace('.html', ''))
    pool = [a for a in arts if a['id'] not in used_ids]
    today = dt.datetime.now(TZ).date()
    print('site=%s ok=%d target=%d pool=%d' % (sub, count_ok(state), args.target, len(pool)))

    allch = {'rentry.org': mod.publish_rentry, 'markdown.page': mod.publish_markdown_page, 'yeet.md': mod.publish_yeet}
    channels = [(c.strip(), allch[c.strip()]) for c in args.channels.split(',') if c.strip() in allch]
    per_channel = {}
    idx = 0
    posts = 0
    while count_ok(state) < args.target and posts < args.max_posts and pool:
        platform, fn = channels[posts % len(channels)]
        if args.pilot and per_channel.get(platform, 0) >= args.pilot:
            if all(per_channel.get(c, 0) >= args.pilot for c, _ in channels):
                break
            posts += 1
            continue
        art = pool[idx]
        idx += 1
        title, body, art_url = build_body(site, art, today, idx)
        site_url = 'https://%s/' % site['domain']
        entry = {'date': today.isoformat(), 'platform': platform, 'topic_title': title, 'article_url': art_url,
                 'target_url': site_url, 'public_url': '', 'status': 'failed', 'link_verified': False, 'rel': '',
                 'http_status': None, 'verified_at': '', 'error': '', 'kind': 'content_burst'}
        try:
            pub = fn(title, body)
            entry['public_url'] = pub
            time.sleep(1)
            v = mod.verify_public_link(pub, site_url)
            entry.update({'link_verified': v['link_verified'], 'rel': v.get('rel', ''), 'http_status': v.get('http_status'),
                          'error': '' if v['link_verified'] else v.get('error', ''),
                          'status': 'published' if v['link_verified'] else 'submitted_unverified'})
            entry['verified_at'] = mod.now_iso()
            print('[%s] %s %s ok=%d' % (platform, entry['status'], pub, count_ok(state) + (1 if entry['status'] in OK else 0)))
        except Exception as exc:
            entry['error'] = '%s: %s' % (type(exc).__name__, str(exc)[:200])
            entry['verified_at'] = mod.now_iso()
            print('[%s] FAILED %s' % (platform, entry['error']))
        per_channel[platform] = per_channel.get(platform, 0) + 1
        state['entries'].append(entry)
        es = state['entries']
        state['summary'] = {'total': len(es), 'published': sum(1 for e in es if e.get('status') == 'published'),
                            'submitted_unverified': sum(1 for e in es if e.get('status') == 'submitted_unverified'),
                            'failed': sum(1 for e in es if e.get('status') == 'failed'),
                            'platforms': sorted({e.get('platform', '') for e in es if e.get('platform')})}
        state['updated_at'] = mod.now_iso()
        tmp = state_path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(state_path)
        posts += 1
        time.sleep(args.sleep if platform == 'rentry.org' else max(2.0, args.sleep / 2))
    print('DONE site=%s ok=%d total=%d' % (sub, count_ok(state), len(state['entries'])))


if __name__ == '__main__':
    main()
