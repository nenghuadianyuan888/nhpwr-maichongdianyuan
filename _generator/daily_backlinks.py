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
# 通道沿用用户口径：TerraLink / MeWebLink / ChipJourney / Zearches / DevElif（全部免登录、免费）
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

# MeWebLink / ChipJourney / Zearches 三站共用一套富表单字段（英文；字段长度按表单限制校验）
DIR_RICH = {
    'maichongdianyuan': dict(
        title='NH POWER Pulse Power Supply',
        desc='Jinan Nenghua (NH POWER) makes pulse power supplies from 1 kV to 150 kV: high voltage, high power, high frequency, nanosecond, bipolar and programmable units for plating, plasma and research.',
        full=('Jinan Nenghua Electromechanical Equipment Co., Ltd. (NH POWER) designs and manufactures industrial pulse power supplies in Jinan, China. '
              'The range covers high voltage (1 kV to 150 kV), high power, high current, high frequency, nanosecond, microsecond, bipolar, unipolar, programmable, modular and solid-state pulse power supplies, plus pulse generators and turnkey cabinets. '
              'The website explains pulse power working principles, gives load-based selection guidance and published parameter windows, and includes application notes for pulse plating, plasma and coating, water treatment, battery formation, pulse magnetic fields, laser and research. '
              'Engineers can compare product series, read bilingual Chinese and English technical articles and send load data for a configuration and quotation.'),
        features=[
            'Pulse power supplies from 1 kV to 150 kV and up to 500 kW',
            'High voltage, high power, high frequency, nanosecond and bipolar topologies',
            'Programmable and modular units with CC/CV and multi-step programs',
            'Application notes for plating, plasma, coating, water treatment and research',
            'Bilingual Chinese and English product data and online inquiry',
        ],
        audience='Process engineers, equipment integrators and factory teams selecting pulse power supplies for plating, plasma, coating, water treatment or research.',
        use_case='An engineer checks the load type, peak voltage, current, frequency and pulse width, compares product series, reads application notes and sends load data for a quote.',
        differentiator='Dedicated pulse power manufacturer site with load-based sizing, published parameter windows, application notes and bilingual technical articles.',
    ),
    'gaoyamaichong': dict(
        title='NH POWER High Voltage Pulse',
        desc='Jinan Nenghua (NH POWER) makes high voltage pulse power supplies from 1 kV to 150 kV, nanosecond and solid-state Marx units and pulse generators for plasma, precipitators and research.',
        full=('Jinan Nenghua Electromechanical Equipment Co., Ltd. (NH POWER) designs and manufactures high voltage pulse power supplies in Jinan, China. '
              'The range covers high voltage pulse power supplies from 1 kV to 150 kV, nanosecond pulse power supplies with rise times below 50 ns, solid-state Marx modulators, bipolar high voltage pulse supplies and high voltage pulse generators. '
              'Units are air-cooled or oil-immersed with pulse widths from nanoseconds to milliseconds, arc detection and microsecond fast shutdown for plasma, dielectric barrier discharge, electrostatic precipitation, accelerator, ion implantation and laser pump applications. '
              'The website provides voltage-class selection tables, parameter windows, application notes and bilingual technical articles.'),
        features=[
            'High voltage pulse supplies from 1 kV to 150 kV, air or oil cooled',
            'Nanosecond pulse supplies with rise time below 50 ns',
            'Solid-state Marx modulators and high voltage pulse generators',
            'Arc detection and microsecond fast shutdown for plasma loads',
            'Application notes for plasma, electrostatic precipitation and accelerators',
        ],
        audience='Research institutes, universities, plasma and accelerator equipment builders, and electrostatic precipitator manufacturers.',
        use_case='A lab or equipment builder specifies voltage, pulse width, rise time, repetition rate and load type, reads the selection guide and requests a configuration.',
        differentiator='Dedicated high voltage pulse site with voltage class selection by kV, nanosecond and solid-state topologies, application notes and bilingual articles.',
    ),
    'maichongdiandu': dict(
        title='NH POWER Pulse Plating Supply',
        desc='Jinan Nenghua (NH POWER) makes pulse plating power supplies from 500 A to 5000 A, bipolar, high frequency and hard anodizing rectifiers for plating, PCB and anodizing lines.',
        full=('Jinan Nenghua Electromechanical Equipment Co., Ltd. (NH POWER) designs and manufactures pulse plating power supplies in Jinan, China. '
              'The range covers pulse plating rectifiers from 500 A to 5000 A, bipolar pulse power supplies with independent positive and negative settings, high frequency pulse power supplies from 10 kHz to 300 kHz, hard anodizing pulse power supplies from 30 kW to 200 kW and 0 to 750 V, plus reverse pulse units for micro-arc oxidation and electropolishing. '
              'The website explains pulse plating parameters such as current density, frequency, duty cycle and reverse time, and gives process notes for hardware plating, PCB through-hole copper, hard anodizing and micro-arc oxidation in Chinese and English.'),
        features=[
            'Pulse plating power supplies from 500 A to 5000 A',
            'Bipolar pulse supplies with independent positive and negative settings',
            'High frequency pulse rectifiers from 10 kHz to 300 kHz',
            'Hard anodizing pulse supplies from 30 kW to 200 kW, 0 to 750 V',
            'Guides for plating bath, PCB through-hole copper and anodizing lines',
        ],
        audience='Plating shop managers, surface treatment factories, PCB manufacturers and anodizing line engineers.',
        use_case='A plating or anodizing factory enters tank volume, current density, frequency and duty cycle, compares rectifier series and asks for a retrofittable unit.',
        differentiator='Dedicated pulse plating site with current rating selection by amperes, bipolar and reversing pulse options, process notes and bilingual articles.',
    ),
}


def _input_value(html_text, name):
    """从表单 HTML 中取隐藏域值（兼容 value 在 name 前/后）。"""
    m = re.search(r'<input[^>]*name=["\']%s["\'][^>]*value=["\']([^"\']*)["\']' % re.escape(name), html_text, re.I)
    if not m:
        m = re.search(r'<input[^>]*value=["\']([^"\']*)["\'][^>]*name=["\']%s["\']' % re.escape(name), html_text, re.I)
    return m.group(1) if m else ''


def _checkbox_langs(html_text):
    vals = re.findall(r'name=["\']language_choices\[\]["\'][^>]*value=["\']([^"\']+)', html_text)
    if not vals:
        vals = re.findall(r'value=["\']([^"\']+)["\'][^>]*name=["\']language_choices\[\]"', html_text)
    out = [x for x in ('English', 'Chinese (Simplified)') if x in vals]
    return out or ['English']


def _plain(html_text):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html_text or '')).strip()


def _rich_payload(site_key, site):
    c = DIR_RICH[site_key]
    return {'url': 'https://%s/' % site['domain'], 'title': c['title'], 'description': c['desc'],
            'full_description': c['full'], 'features': '\n'.join(c['features']), 'audience': c['audience'],
            'use_case': c['use_case'], 'differentiator': c['differentiator'], 'pricing': 'contact',
            'access': 'none', 'contact_email': DIR_EMAIL}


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
    return {'status': 'published' if verified else 'submitted_unverified', 'public_url': public,
            'link_verified': verified, 'http_status': v.status_code,
            'error': '' if verified else 'listing profile not yet showing target link'}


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
    return {'status': 'published' if verified else 'submitted_unverified', 'public_url': public,
            'link_verified': verified, 'http_status': v.status_code,
            'error': '' if verified else 'listing page not showing target yet'}


def _success_marker(text):
    low = text.lower()
    for p in ['thank you for submitting', 'thank you for your submission', 'submission received',
              'submitted successfully', 'successfully submitted', 'added successfully',
              'listed successfully', 'is now listed', 'pending review', 'awaiting review',
              'under review', 'has been received', 'submission is sent', 'received your submission']:
        if p in low:
            return p
    return ''


def _form_error(text, resp):
    u = getattr(resp, 'url', '') or ''
    if 'status=error' in u:
        m = re.search(r'[?&]code=([a-z_]+)', u)
        return 'rejected: %s' % (m.group(1) if m else 'error')
    low = text.lower()
    for p in ['invalid url', 'invalid website', 'please enter a valid', 'not a valid url', 'submission failed',
              'submission rejected', 'security check failed', 'are you a bot', 'too many requests',
              'rate limit exceeded', 'already listed:', 'this site is already listed', 'already submitted:', 'throttle']:
        if p in low:
            return p
    return ''


def dir_meweblink(site_key, site):
    url = 'https://meweblink.com/submit/'
    s = requests.Session()
    s.headers.update({**HEADERS, 'Origin': 'https://meweblink.com', 'Referer': url})
    r = s.get(url, timeout=45)
    if r.status_code != 200:
        raise RuntimeError('meweblink GET HTTP %s' % r.status_code)
    csrf = _input_value(r.text, 'csrf')
    if not csrf:
        raise RuntimeError('meweblink csrf not found')
    data = _rich_payload(site_key, site)
    data.update({'csrf': csrf, 'category_id': '2', 'website_type': 'business', 'region': 'Worldwide',
                 'social_links': '', 'company_website': '', 'language_choices[]': _checkbox_langs(r.text)})
    time.sleep(3)
    r2 = s.post(url, data=data, timeout=60, allow_redirects=True)
    text = _plain(r2.text)
    pub = ''
    m = re.search(r'href=["\'](/site/[^"\']+)["\']', r2.text, re.I)
    if m:
        pub = urllib.parse.urljoin('https://meweblink.com', m.group(1).replace('&amp;', '&'))
    elif '/site/' in r2.url:
        pub = r2.url
    if not pub:
        try:
            rq = s.get('https://meweblink.com/directory/', params={'q': site['domain'].split('.')[0]}, timeout=45)
            ms = re.search(r'href=["\'](/site/[^"\']*%s[^"\']*)["\']' % re.escape(site['domain'].replace('.', '-')), rq.text, re.I)
            if ms:
                pub = urllib.parse.urljoin('https://meweblink.com', ms.group(1))
        except Exception:
            pass
    if pub:
        v = verify_public_link(pub, 'https://%s/' % site['domain'])
        ok = v['link_verified']
        return {'status': 'published' if ok else 'submitted_unverified', 'public_url': pub, 'link_verified': ok,
                'http_status': v['http_status'] or r2.status_code, 'error': '' if ok else (v['error'] or 'listing link not yet visible')}
    err = _form_error(text, r2)
    if err or r2.status_code >= 400:
        raise RuntimeError('meweblink HTTP %s: %s' % (r2.status_code, err or text[:160]))
    if _success_marker(text):
        return {'status': 'submitted_unverified', 'public_url': r2.url, 'link_verified': False,
                'http_status': r2.status_code, 'error': 'submitted; listing page not yet public: %s' % short_plain(text)}
    raise RuntimeError('meweblink unexpected response HTTP %s: %s' % (r2.status_code, text[:160]))


def dir_chipjourney(site_key, site):
    url = 'https://chipjourney.com/directory/submit/'
    s = requests.Session()
    s.headers.update({**HEADERS, 'Origin': 'https://chipjourney.com', 'Referer': url})
    r = s.get(url, timeout=45)
    if r.status_code != 200:
        raise RuntimeError('chipjourney GET HTTP %s' % r.status_code)
    csrf = _input_value(r.text, 'csrf')
    if not csrf:
        raise RuntimeError('chipjourney csrf not found')
    data = _rich_payload(site_key, site)
    data.update({'csrf': csrf, 'website_company': '', 'category': 'technology', 'website_type': 'business',
                 'region': 'Worldwide', 'social_links': '', 'agree': 'yes', 'language_choices[]': _checkbox_langs(r.text)})
    time.sleep(4)
    r2 = s.post(url, data=data, timeout=60, allow_redirects=True)
    text = _plain(r2.text)
    m = re.search(r'href=["\'](/directory/[^"\']+)["\']', r2.text, re.I)
    if m and 'submit' not in m.group(1):
        pub = urllib.parse.urljoin('https://chipjourney.com', m.group(1).replace('&amp;', '&'))
        v = verify_public_link(pub, 'https://%s/' % site['domain'])
        ok = v['link_verified']
        return {'status': 'published' if ok else 'submitted_unverified', 'public_url': pub, 'link_verified': ok,
                'http_status': v['http_status'] or r2.status_code, 'error': '' if ok else (v['error'] or 'listing link not yet visible')}
    err = _form_error(text, r2)
    if err or r2.status_code >= 400:
        raise RuntimeError('chipjourney HTTP %s: %s' % (r2.status_code, err or text[:160]))
    if 'received=1' in r2.url or _success_marker(text):
        return {'status': 'submitted_unverified', 'public_url': r2.url, 'link_verified': False,
                'http_status': r2.status_code, 'error': 'submitted; pending editorial review: %s' % short_plain(text)}
    raise RuntimeError('chipjourney unexpected response HTTP %s: %s' % (r2.status_code, text[:160]))


def dir_zearches(site_key, site):
    url = 'https://zearches.com/submit-website-free.php'
    s = requests.Session()
    s.headers.update({**HEADERS, 'Origin': 'https://zearches.com', 'Referer': url})
    r = s.get(url, timeout=45)
    if r.status_code != 200:
        raise RuntimeError('zearches GET HTTP %s' % r.status_code)
    csrf = _input_value(r.text, 'csrf_token')
    started = _input_value(r.text, 'form_started_at')
    origin = _input_value(r.text, 'form_origin') or 'submit-page'
    if not csrf or not started:
        raise RuntimeError('zearches csrf_token/form_started_at not found')
    data = _rich_payload(site_key, site)
    data.update({'csrf_token': csrf, 'form_started_at': started, 'form_origin': origin, 'directory': 'business-company',
                 'website_type': 'business', 'service_area': 'Worldwide', 'social_links': '', 'website': '',
                 'language_choices[]': _checkbox_langs(r.text)})
    time.sleep(12)  # 表单要求停留 >= 10s，否则 too_fast
    r2 = s.post('https://zearches.com/submit.php', data=data, timeout=60, allow_redirects=True)
    text = _plain(r2.text)
    if 'booking.php' in r2.url.lower():
        return {'status': 'awaiting_email', 'public_url': r2.url, 'link_verified': False, 'http_status': r2.status_code,
                'error': 'email verification pending: code sent to %s, confirm at zearches.com/booking.php' % DIR_EMAIL}
    if 'status=success' in r2.url.lower() or _success_marker(text):
        pub = r2.url.split('?')[0]
        return {'status': 'submitted_unverified', 'public_url': pub, 'link_verified': False,
                'http_status': r2.status_code, 'error': 'submitted; listing pending review'}
    err = _form_error(text, r2)
    raise RuntimeError('zearches %s: %s' % (err or ('HTTP %s' % r2.status_code), text[:160]))


def short_plain(text, n=160):
    return (text or '')[:n]


VIE_DESC = {
    'maichongdianyuan': DIR_RICH['maichongdianyuan']['desc'],
    'gaoyamaichong': DIR_RICH['gaoyamaichong']['desc'].replace('nanosecond and solid-state Marx units', 'nanosecond and solid-state switching pulse units'),
    'maichongdiandu': DIR_RICH['maichongdiandu']['desc'],
}


def dir_asr(site_key, site):
    """Active Search Results：免登录表单提交，提交后由目录排期索引。"""
    url = 'https://www.activesearchresults.com/addwebsite.php'
    site_url = 'https://%s/' % site['domain']
    s = requests.Session()
    s.headers.update({**HEADERS, 'Referer': url})
    r = s.post(url, data={'url': site_url, 'email': DIR_EMAIL, 'submiturl': 'Submit'}, timeout=45, allow_redirects=True)
    text = _plain(r.text)
    if 'urladdedconfirm' in r.url.lower() or 'thank you for adding' in text.lower():
        return {'status': 'submitted_unverified', 'public_url': r.url, 'link_verified': False,
                'http_status': r.status_code, 'error': 'submitted; scheduled for indexing by the directory'}
    raise RuntimeError('activesearchresults unexpected response HTTP %s: %s' % (r.status_code, text[:160]))


def dir_viesearch(site_key, site):
    """Viesearch：POST /submit 取 token 后进入 plan 页；免费档需邮箱确认，因此标记 awaiting_email。"""
    c = DIR_RICH[site_key]
    site_url = 'https://%s/' % site['domain']
    s = requests.Session()
    s.headers.update({**HEADERS, 'Origin': 'https://viesearch.com', 'Referer': 'https://viesearch.com/submit'})
    r = s.post('https://viesearch.com/submit', data={'url': site_url, 'title': c['title'], 'description': VIE_DESC[site_key],
                                                      'category_slug': 'business', 'email': DIR_EMAIL}, timeout=45)
    if r.status_code != 200:
        raise RuntimeError('viesearch submit HTTP %s: %s' % (r.status_code, _plain(r.text)[:160]))
    token = ''
    try:
        token = (r.json() or {}).get('token', '')
    except Exception:
        pass
    if not token:
        m = re.search(r'"token"\s*:\s*"([^"]+)"', r.text)
        token = m.group(1) if m else ''
    if not token:
        raise RuntimeError('viesearch token not found: %s' % _plain(r.text)[:160])
    plan_url = 'https://viesearch.com/%s/plan' % token
    return {'status': 'awaiting_email', 'public_url': plan_url, 'link_verified': False, 'http_status': r.status_code,
            'error': 'email confirmation pending: open confirm link sent to %s then choose the free plan at %s' % (DIR_EMAIL, plan_url)}


DIRECTORIES = [('terralink', dir_terralink), ('meweblink', dir_meweblink), ('chipjourney', dir_chipjourney),
               ('zearches', dir_zearches), ('develif', dir_develif),
               ('viesearch', dir_viesearch), ('activesearchresults', dir_asr)]
DIR_DONE = ('published', 'submitted_unverified', 'submitted', 'awaiting_email')
DIR_NO_RETRY = ('develif',)  # 平台策略性拒绝（只收主域），失败后不自动重试


def run_one_time_directories(site_key, site, state, date_str, skip_dirs=()):
    site_url = 'https://%s/' % site['domain']
    skip_dirs = set(skip_dirs or ())
    force_dirs = os.environ.get('FORCE_DIRECTORIES', '').lower() in ('1', 'true', 'yes')
    mine = [e for e in state['entries'] if e.get('platform') in dict(DIRECTORIES) and e.get('kind') == 'directory_one_time']
    done = {e.get('platform') for e in mine if e.get('status') in DIR_DONE}
    dead = {e.get('platform') for e in mine if e.get('status') == 'failed' and e.get('platform') in DIR_NO_RETRY}
    for platform, fn in DIRECTORIES:
        if platform in skip_dirs:
            continue
        if (platform in done or platform in dead) and not force_dirs:
            continue
        entry = {'date': date_str, 'platform': platform, 'topic_title': DIR_RICH[site_key]['title'], 'article_url': site_url,
                 'target_url': site_url, 'public_url': '', 'status': 'failed', 'link_verified': False, 'rel': '',
                 'http_status': None, 'verified_at': '', 'error': '', 'kind': 'directory_one_time'}
        try:
            res = fn(site_key, site)
            entry.update({'public_url': res.get('public_url', ''), 'link_verified': bool(res.get('link_verified')),
                          'http_status': res.get('http_status'), 'error': res.get('error', ''),
                          'verified_at': now_iso(), 'status': res.get('status', 'failed')})
            print('[directory:%s] %s %s' % (entry['status'], platform, entry['public_url']))
        except Exception as exc:
            entry['error'] = '%s: %s' % (type(exc).__name__, exc)
            print('[directory:failed] %s: %s' % (platform, entry['error']), file=sys.stderr)
        state['entries'] = [e for e in state['entries'] if not (e.get('platform') == platform and e.get('kind') == 'directory_one_time')]
        state['entries'].append(entry)
        save_state(state)


def validate_rich_copy():
    for key, c in DIR_RICH.items():
        checks = [('title', c['title'], 2, 30), ('desc', c['desc'], 50, 250), ('full', c['full'], 300, 1000),
                  ('audience', c['audience'], 30, 200), ('use_case', c['use_case'], 60, 260),
                  ('differentiator', c['differentiator'], 25, 280)]
        for name, val, lo, hi in checks:
            if not (lo <= len(val) <= hi):
                raise ValueError('%s %s length %d outside %d-%d' % (key, name, len(val), lo, hi))
        fl = c['features']
        if not (3 <= len(fl) <= 5):
            raise ValueError('%s features must have 3-5 lines' % key)
        for line in fl:
            if not (10 <= len(line) <= 120):
                raise ValueError('%s feature line length %d outside 10-120: %s' % (key, len(line), line))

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
    ap.add_argument('--skip-dirs', default=os.environ.get('SKIP_DIRS', ''))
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

    validate_rich_copy()
    state = load_state(site_url)
    run_one_time_directories(args.site, site, state, date_str, skip_dirs=[x.strip() for x in args.skip_dirs.split(',') if x.strip()])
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