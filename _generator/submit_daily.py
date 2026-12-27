# -*- coding: utf-8 -*-
"""把当日新增 URL 推送给搜索引擎：IndexNow（Bing / Yandex / Seznam 等）必发；
若环境变量 BING_API_KEY 存在（仓库 Secret），再调用 Bing Webmaster SubmitUrlBatch。

用法：python3 submit_daily.py <new_urls_file>
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

INDEXNOW_KEY = '5adbe6984ff14f890d306a910093b863f4a22c9450a6ce3f8d325b631643bdcc'
HERE = os.path.dirname(os.path.abspath(__file__))


def post_json(url, payload, timeout=60):
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, data=data, method='POST', headers={'Content-Type': 'application/json; charset=utf-8'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode('utf-8', 'ignore')[:300]
        except urllib.error.HTTPError as e:
            last = (e.code, e.read().decode('utf-8', 'ignore')[:300])
            if e.code < 500 and e.code != 429:
                return last
        except Exception as e:
            last = ('err', '%s: %s' % (type(e).__name__, e))
        time.sleep(2 + 2 * i)
    return last


def main():
    if len(sys.argv) < 2:
        print('usage: submit_daily.py <new_urls_file>')
        return 0
    f = sys.argv[1]
    if not os.path.exists(f):
        print('no urls file: %s' % f)
        return 0
    urls = [x.strip() for x in open(f, encoding='utf-8') if x.strip()]
    if not urls:
        print('No new URLs to submit (already published today)')
        return 0
    host = urllib.parse.urlparse(urls[0]).netloc
    receipt = dict(host=host, urls=len(urls), indexnow={}, bing={})
    code, body = post_json('https://api.indexnow.org/indexnow', {
        'host': host, 'key': INDEXNOW_KEY,
        'keyLocation': 'https://%s/%s.txt' % (host, INDEXNOW_KEY), 'urlList': urls})
    receipt['indexnow'] = dict(status=code, body=body)
    print('[IndexNow] %s URLs=%d -> %s %s' % (host, len(urls), code, body.replace('\n', ' ')[:160]))
    bing_key = os.environ.get('BING_API_KEY', '').strip()
    if bing_key:
        code, body = post_json('https://ssl.bing.com/webmaster/api.svc/json/SubmitUrlBatch?apikey=%s' % urllib.parse.quote(bing_key), {
            'siteUrl': 'https://%s/' % host, 'urlList': urls})
        receipt['bing'] = dict(status=code, body=body)
        print('[Bing] %s URLs=%d -> %s %s' % (host, len(urls), code, body.replace('\n', ' ')[:160]))
    else:
        print('[Bing] BING_API_KEY secret not configured — IndexNow already notifies Bing.')
    logp = os.path.join(HERE, 'data', 'submit_log.json')
    try:
        log = json.load(open(logp, encoding='utf-8')) if os.path.exists(logp) else []
    except Exception:
        log = []
    receipt['time'] = time.strftime('%Y-%m-%d %H:%M:%S')
    log.append(receipt)
    json.dump(log[-200:], open(logp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if str(receipt['indexnow'].get('status')) in ('200', '202') else 1


if __name__ == '__main__':
    sys.exit(main())