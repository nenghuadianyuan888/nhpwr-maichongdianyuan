# -*- coding: utf-8 -*-
"""每日发布编排（GitHub Actions 调用）：生成当日文章 → 重建本站 → 输出新增 URL 清单。

用法：python3 daily_publish.py --site maichongdianyuan [--date YYYY-MM-DD] [--count N]
环境变量：NEW_URLS_FILE（默认 dist/new_urls_<key>.txt）
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import daily_gen  # noqa: E402
import keyword_expand  # noqa: E402

SUBS = {
    'maichongdianyuan': ('mc', 'maichongdianyuan.nhpwr.com', 4),
    'gaoyamaichong': ('gy', 'gaoyamaichong.nhpwr.com', 3),
    'maichongdiandu': ('dd', 'maichongdiandu.nhpwr.com', 3),
    'mc': ('mc', 'maichongdianyuan.nhpwr.com', 4),
    'gy': ('gy', 'gaoyamaichong.nhpwr.com', 3),
    'dd': ('dd', 'maichongdiandu.nhpwr.com', 3),
}
BJ = datetime.timezone(datetime.timedelta(hours=8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default=os.environ.get('SITE_SUB', 'maichongdianyuan'))
    ap.add_argument('--date', default='')
    ap.add_argument('--count', type=int, default=0)
    args = ap.parse_args()
    key, domain, default_count = SUBS[args.site]
    sub = {'mc': 'maichongdianyuan', 'gy': 'gaoyamaichong', 'dd': 'maichongdiandu'}[key]
    date_str = args.date or datetime.datetime.now(BJ).date().isoformat()
    count = args.count or default_count

    # 1) 生成文章（幂等：当天已生成则跳过）
    new_items = daily_gen.generate(key, date_str, count)

    # 2) 只重建本站
    os.environ['SITE_ONLY'] = sub
    import build  # noqa: E402
    build.main()

    # 3) 新增 URL（文章页中英文 + 新闻列表页中英文）
    base = 'https://%s' % domain
    urls = []
    for it in sorted(new_items, key=lambda x: x['id']):
        urls.append('%s/news/%s.html' % (base, it['id']))
        urls.append('%s/en/news/%s.html' % (base, it['id']))
    if new_items:
        urls += [base + '/news/index.html', base + '/en/news/index.html']
    out_file = os.environ.get('NEW_URLS_FILE') or os.path.join(build.OUT_ROOT, 'new_urls_%s.txt' % key)
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    open(out_file, 'w', encoding='utf-8').write('\n'.join(urls) + ('\n' if urls else ''))
    print('NEW_URLS_FILE=%s count=%d' % (out_file, len(urls)))
    for u in urls:
        print('  ' + u)

    if not new_items:
        print('today already published — ledger untouched')
        return

    # 4) 运行台账（入库，便于核对每日发布）
    log_path = os.path.join(HERE, 'data', 'daily_log.json')
    try:
        log = json.load(open(log_path, encoding='utf-8')) if os.path.exists(log_path) else []
    except Exception:
        log = []
    log = [x for x in log if not (x.get('date') == date_str and x.get('site') == key)]
    kw_stats = keyword_expand.stats(key)
    log.append(dict(date=date_str, site=key, count=len(new_items), ids=[x['id'] for x in new_items],
                    titles=[x['title'] for x in new_items],
                    keywords=[x.get('kw', '') for x in new_items], urls=urls, kw=kw_stats,
                    run_at=datetime.datetime.now(BJ).strftime('%Y-%m-%d %H:%M:%S +0800')))
    log.sort(key=lambda x: (x.get('date', ''), x.get('site', '')))
    json.dump(log, open(log_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 供 Actions summary 使用的当日摘要
    json.dump(dict(site=key, date=date_str, added=len(new_items), ids=[x['id'] for x in new_items],
                   titles=[x['title'] for x in new_items], keywords=[x.get('kw', '') for x in new_items],
                   kw=kw_stats),
              open(os.path.join(HERE, 'data', 'last_run_%s.json' % key), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()