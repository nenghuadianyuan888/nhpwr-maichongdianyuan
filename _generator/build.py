# -*- coding: utf-8 -*-
"""施乐德模板 · 脉冲电源三站生成器（zh + en 双语，纯静态）。"""
import os, sys, json, html, shutil, posixpath, datetime, re, urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from data import common, main as MC, gaoya as GY, diandu as DD
from data.series_lib import SERIES_LIB
from data.en_news import EN_NEWS

OUT_ROOT = os.path.join(os.path.dirname(BASE), 'dist')
ASSETS = os.path.join(BASE, 'assets')
STATIC = os.path.join(BASE, 'static')

COMPANY = common.COMPANY
NOW = datetime.date.today().isoformat()

# ---------------------------------------------------------------- 在线询盘（Web3Forms）
# access_key 不是机密：它是收件邮箱的公开别名，用于把访客提交转发到 18766446695@163.com
INQUIRY_ACCESS_KEY = 'YOUR_WEB3FORMS_ACCESS_KEY'
INQUIRY_ENDPOINT = 'https://api.web3forms.com/submit'

# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s), quote=True)


def money(n):
    return str(n)


T = {
 'zh': dict(
   home='首页', products='产品中心', solutions='解决方案', news='新闻中心', faq='常见问题',
   about='关于我们', contact='联系我们', all='全部产品', more='了解更多 >',
   viewall='查看全部产品 >', allsol='全部方案', allnews='全部', hot='热门搜索：',
   searchph='输入关键词搜索…', search='搜 索', service='服务热线', crumb_home='首页',
   trust=['源头厂家 · 支持定制', '出厂老化测试 · 资料齐全', '24 小时电话 / 微信响应', '中英文双语 · 支持出口配套'],
   cta_title='需要按工况选型？让我们帮您核算参数',
   cta_sub='提供工艺场景、电压、电流、频率与脉宽，我们 1 个工作日内给出选型建议与报价。',
   cta_btn='联系我们', cta_btn2='查看产品中心', ask='获取选型方案', tel='电话咨询',
   intro='产品介绍', specs='产品参数', rel='相关产品', faqtab='常见问题', models='型号与规格',
   model='型号', spec='规格', note=common.NOTE, related='相关产品', prev='上一个', next='下一个',
   sol_rec='推荐系列', art_rec='相关文章', contact_box='联系我们',
   form_title='在线询盘', form_sub='留下需求，1 个工作日内回复选型建议与报价。',
   form_name='您的称呼 *', form_contact='手机 / 微信 *', form_company='公司名称（选填）', form_email='邮箱（选填）',
   form_product='意向产品 / 型号（选填）', form_msg='工艺需求（电压、电流、频率、脉宽等）*',
   form_btn='提交询盘', form_tip='提交后直接发送至我们的邮箱，1 个工作日内回复；急单请直接致电 0531-68684888。',
   form_ok='提交成功！我们已收到您的询盘，将在 1 个工作日内回复。如需加急请致电 0531-68684888。',
   form_err='提交失败，请稍后重试；也可直接致电 0531-68684888 或发邮件至 18766446695@163.com。',
   form_req='请填写称呼、手机 / 微信和工艺需求，方便我们回复您。',
   form_bad_email='邮箱格式不正确，请检查（也可留空）。', form_sending='提交中…', form_subject='【官网询盘】',
   addr='地址', tel_label='电话', mobile_label='手机 / 微信', email_label='邮箱', whatsapp='WhatsApp', hours='工作时间',
   about_kicker='关于我们', about_ghost='ABOUT US', morebtn='更多',
   news_empty='暂无文章', products_n='个产品系列', results='条结果',
   en_link='EN', zh_link='中文', switch_to='English',
 ),
 'en': dict(
   home='Home', products='Products', solutions='Solutions', news='News', faq='FAQ',
   about='About Us', contact='Contact Us', all='All Products', more='Learn more >',
   viewall='View All Products >', allsol='All Solutions', allnews='All', hot='Popular: ',
   searchph='Search products…', search='Search', service='Hotline', crumb_home='Home',
   trust=['Factory direct · built to order', 'Burn-in tested before shipment', '24h phone / WeChat response', 'English documents · export support'],
   cta_title='Need help selecting the right pulse power supply?',
   cta_sub='Send us your process, voltage, current, frequency and pulse width — we will reply with a selection proposal within one working day.',
   cta_btn='Contact Us', cta_btn2='View Products', ask='Get a Proposal', tel='Call Us',
   intro='Overview', specs='Specifications', rel='Related Products', faqtab='FAQ', models='Models',
   model='Model', spec='Specification', note='Note: parameters are series typical values; final values follow the contract technical agreement.',
   related='Related Products', prev='Previous', next='Next',
   sol_rec='Recommended Series', art_rec='Related Articles', contact_box='Contact Us',
   form_title='Send an Inquiry', form_sub='Tell us your requirements — we reply with a selection proposal within one working day.',
   form_name='Your Name *', form_contact='Phone / WeChat *', form_company='Company (optional)', form_email='Email (optional)',
   form_product='Product / Model of interest (optional)', form_msg='Process requirements (voltage, current, frequency, pulse width…) *',
   form_btn='Submit Inquiry', form_tip='Sent straight to our sales mailbox; we reply within one working day. Or call +86 531 6868 4888.',
   form_ok='Thank you! Your inquiry has been sent. We will reply within one working day. For urgent needs call +86 531 6868 4888.',
   form_err='Submission failed, please try again later, or call +86 531 6868 4888 / email 18766446695@163.com.',
   form_req='Please fill in your name, phone/WeChat and requirements so we can reply.',
   form_bad_email='Please check the email address (or leave it blank).', form_sending='Sending…', form_subject='[Website Inquiry] ',
   addr='Address', tel_label='Tel', mobile_label='Mobile / WeChat', email_label='Email', whatsapp='WhatsApp', hours='Hours',
   about_kicker='About Us', about_ghost='ABOUT US', morebtn='More',
   news_empty='No articles', products_n=' product series', results=' results',
   en_link='中文', zh_link='中文', switch_to='中文',
 ),
}

EN_ADV = [
    ('Built to Your Process', 'Waveform, frequency, pulse width, cooling and interfaces are configured to your process and load — not a one-size-fits-all box.'),
    ('Full Range', 'From 1 kV to 150 kV, up to 500 kW and 10 kA, nanosecond to millisecond pulses.'),
    ('In-house Engineering', 'Solid-state Marx, bipolar reversing, high frequency topologies and arc protection are designed in-house.'),
    ('Factory Burn-in', 'Every unit is function, hipot, load and burn-in tested before shipment.'),
    ('Automation Ready', 'RS485/Modbus standard, Ethernet and analog optional, external trigger and sync supported.'),
    ('Fast Response', 'Phone, WeChat and email support; remote diagnosis and worldwide shipping.'),
]


class Site:
    def __init__(self, mod):
        self.mod = mod
        self.S = mod.SITE
        self.key = self.S['key']
        self.cats = mod.CATS
        self.adv = mod.ADV
        self.solutions = mod.SOLUTIONS
        self.news = mod.NEWS
        self.faqs = mod.FAQS
        self.about = mod.ABOUT
        self.series = []
        for i, sid in enumerate(mod.SERIES_IDS):
            s = dict(SERIES_LIB[sid])
            s['cat'] = next((c['id'] for c in self.cats if sid in c['series']), self.cats[0]['id'])
            s['order'] = i + 1
            bn = '%s-%s' % (self.key, sid)
            s['banner'] = bn if (os.path.exists(os.path.join(ASSETS, 'img', 'b', bn + '.jpg')) or
                                 os.path.exists(os.path.join(ASSETS, 'img', 'b', bn + '.webp'))) else '%s-products' % self.key
            s['cat_name'] = next((c['name'] for c in self.cats if sid in c['series']), '')
            s['models_full'] = []
            for m in s['models']:
                mm = dict(m)
                mm['code'] = '%s-%s' % (s['code'], m['suffix'])
                mm['slug'] = mm['code'].lower()
                mm['name'] = '%s %s' % (mm['code'], s['name'])
                mm['name_full'] = '%s %s %s' % (mm['code'], m['label'], s['name'])
                s['models_full'].append(mm)
            self.series.append(s)
        self.smap = {s['id']: s for s in self.series}
        # news ids：基础文章占 n01..，每日新增文章（data/extra_news_<key>.json）按 id 追加并排在最前（最新在前）
        base_news = list(mod.NEWS)
        for i, n in enumerate(base_news):
            n['id'] = 'n%02d' % (i + 1)
        extras = []
        ep = os.path.join(BASE, 'data', 'extra_news_%s.json' % self.key)
        if os.path.exists(ep):
            try:
                extras = [e for e in json.load(open(ep, encoding='utf-8')) if isinstance(e, dict) and e.get('id') and e.get('title')]
            except Exception:
                extras = []
        extras.sort(key=lambda e: (e.get('date', ''), e.get('id', '')), reverse=True)
        self.news = extras + base_news
        for i, n in enumerate(self.news):
            n.setdefault('id', 'n%02d' % (i + 1))
            n['day'] = n['date'][-2:]
            n['ym'] = n['date'][:7]
            if not n.get('en_title') and n['title'] in EN_NEWS:
                n['en_title'], n['en_summary'] = EN_NEWS[n['title']]
        self.nmap = {n['id']: n for n in self.news}
        self.nidx = {n['id']: i for i, n in enumerate(self.news)}
        self.solmap = {x['id']: x for x in self.solutions}

    def banner(self, name):
        base = os.path.join(ASSETS, 'img', 'b', '%s-%s' % (self.key, name))
        if os.path.exists(base + '.jpg') or os.path.exists(base + '.webp'):
            return 'img/b/%s-%s.jpg' % (self.key, name)
        return 'img/b/%s-products.jpg' % self.key

    def t(self, lang):
        return T[lang]

    def site_name(self, lang):
        if lang == 'en':
            return 'Pulse Power Supply' if self.key == 'mc' else ('High Voltage Pulse Power Supply' if self.key == 'gy' else 'Pulse Plating Power Supply')
        return self.S['short']


class Page:
    def __init__(self, site, lang, path):
        self.site = site
        self.lang = lang
        self.path = path  # logical path without en/ prefix, e.g. 'products/hv.html'
        self.full = ('en/' if lang == 'en' else '') + path
        self.dir = posixpath.dirname(self.full) or '.'
        t = T[lang]
        self.t = t

    def href(self, target, lang=None):
        lg = lang or self.lang
        t = ('en/' if lg == 'en' else '') + (target or 'index.html')
        return posixpath.relpath(t, self.dir)

    def asset(self, p):
        # 图片瘦身：同名 .webp 存在时优先引用（banner/hero 原 jpg 可保留作源图）
        if p.lower().endswith(('.jpg', '.jpeg', '.png')):
            alt = os.path.splitext(p)[0] + '.webp'
            if os.path.exists(os.path.join(ASSETS, alt)):
                p = alt
        if not os.path.exists(os.path.join(ASSETS, p)) and p.startswith('img/p/'):
            p = 'img/p/p7.webp'
        return posixpath.relpath('assets/' + p, self.dir)

    def root(self, rel):
        return posixpath.relpath(rel, self.dir)

    def url(self, target=None, lang=None):
        lg = lang or self.lang
        pre = 'en/' if lg == 'en' else ''
        t = target if target is not None else self.path
        if t == 'index.html':
            return 'https://%s/%s' % (self.site.S['domain'], pre)
        return 'https://%s/%s%s' % (self.site.S['domain'], pre, t)

    def url_for(self, target):
        return 'https://%s/%s' % (self.site.S['domain'], target)


# ---------------------------------------------------------------- shared html blocks
PHONE_SVG = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 2 .7 2.9a2 2 0 0 1-.5 2.1L8 10a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.5c.9.3 1.9.6 2.9.7a2 2 0 0 1 1.7 2z"/></svg>'
WECHAT_SVG = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M9.5 4C5.4 4 2 6.9 2 10.4c0 1.9 1 3.6 2.7 4.8L4 17.8l2.6-1.3c.9.3 1.9.4 2.9.4h.5c-.1-.4-.2-.8-.2-1.2 0-3.3 3.1-5.9 7-5.9h.5C16.6 6.4 13.4 4 9.5 4zm-2.4 4.4a1 1 0 1 1 0-2 1 1 0 0 1 0 2zm4.8 0a1 1 0 1 1 0-2 1 1 0 0 1 0 2z"/><path d="M22 15.6c0-2.8-2.7-5-6-5s-6 2.2-6 5 2.7 5 6 5c.8 0 1.5-.1 2.2-.3l2.1 1.1-.6-2c1.4-1 2.3-2.7 2.3-4.8zm-8-1a.9.9 0 1 1 0-1.8.9.9 0 0 1 0 1.8zm4 0a.9.9 0 1 1 0-1.8.9.9 0 0 1 0 1.8z"/></svg>'
MAIL_SVG = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>'


def _text_px(s):
    w = 0
    for ch in s:
        w += 14 if ord(ch) > 0x2E7F else 7.5
    return int(w)


def fit_desc(desc, max_px=900):
    """把 meta description 收敛到 SERP 约 900px 内（中日韩字符按 14px、拉丁按 7.5px 估宽）。"""
    desc = re.sub(r'\s+', ' ', desc or '').strip()
    if _text_px(desc) <= max_px:
        return desc
    out = ''
    for ch in desc:
        if _text_px(out + ch + '…') > max_px:
            break
        out += ch
    return out.rstrip('，、,;； ').replace('–', '-') + '…'


def _title_px(s):
    return sum(19.2 if ord(ch) > 0x2E7F else 9.6 for ch in s)


def fit_title(title, max_px=580):
    """把 <title> 收敛到 SERP 约 580px 内：先去掉品牌后缀，再按标点/长度截断，保留前置关键词。"""
    title = re.sub(r'\s+', ' ', title or '').strip()
    if _title_px(title) <= max_px:
        return title
    for suf in (' - 能华机电', ' | NENHUA', ' - 济南能华机电设备有限公司', ' - 济南能华机电'):
        if title.endswith(suf) and _title_px(title[:-len(suf)]) <= max_px:
            return title[:-len(suf)]
    core = title
    for suf in (' - 能华机电', ' | NENHUA'):
        if core.endswith(suf):
            core = core[:-len(suf)]
    if _title_px(core) <= max_px:
        return core
    out = ''
    for ch in core:
        if _title_px(out + ch) > max_px - 10:
            break
        out += ch
    # 优先在靠后的标点处断开，避免把词切碎
    cut = max(out.rfind(x) for x in '：:，,、｜|；;—-（(')
    if cut >= len(out) * 0.45:
        return out[:cut].rstrip('：:，,、-—（( ')
    return out.rstrip('：:，,、-—（( ') + '…'


def abs_asset(site, rel):
    if rel.lower().endswith(('.jpg', '.jpeg', '.png')):
        alt = os.path.splitext(rel)[0] + '.webp'
        if os.path.exists(os.path.join(ASSETS, alt)):
            rel = alt
    return 'https://%s/assets/%s' % (site.S['domain'], rel.lstrip('/'))


_DIM_CACHE = {}


def _img_dims(rel):
    """返回 assets 下相对路径图片的 (宽, 高)；webp/png/jpg 用 PIL，svg 读 width/height/viewBox。"""
    if rel in _DIM_CACHE:
        return _DIM_CACHE[rel]
    fp = os.path.join(ASSETS, rel.replace('/', os.sep))
    d = None
    try:
        if rel.lower().endswith('.svg'):
            head_txt = open(fp, encoding='utf-8', errors='ignore').read(600)
            mw = re.search(r'\bwidth="([0-9.]+)', head_txt)
            mh = re.search(r'\bheight="([0-9.]+)', head_txt)
            if mw and mh:
                d = (int(float(mw.group(1))), int(float(mh.group(1))))
            else:
                mv = re.search(r'viewBox="[0-9.\-]+ [0-9.\-]+ ([0-9.]+) ([0-9.]+)"', head_txt)
                if mv:
                    d = (int(float(mv.group(1))), int(float(mv.group(2))))
        elif os.path.exists(fp):
            from PIL import Image
            with Image.open(fp) as im:
                d = im.size
    except Exception:
        d = None
    _DIM_CACHE[rel] = d
    return d


IMG_TAG_RE = re.compile(r'<img\b([^>]*)>', re.I)


def _img_attr(attrs, name):
    m = re.search(r'\b%s\s*=\s*"([^"]*)"' % name, attrs)
    return m.group(1) if m else None


def postprocess_imgs(html_text, lang='zh'):
    """给全站 <img> 补 width/height（防 CLS）与非首屏 loading=lazy/decoding=async。"""
    def repl(m):
        attrs = m.group(1)
        src = _img_attr(attrs, 'src') or ''
        new_attrs = attrs
        low = src.lower()
        if 'assets/' in src and 'width=' not in attrs:
            rel = src.split('assets/', 1)[1].split('?')[0]
            dims = _img_dims(rel)
            if dims:
                new_attrs += ' width="%d" height="%d"' % dims
        if 'loading=' not in new_attrs and 'logo' not in low and 'favicon' not in low:
            new_attrs += ' loading="lazy" decoding="async"'
        return '<img%s>' % new_attrs
    return IMG_TAG_RE.sub(repl, html_text)


def head(p, title, desc, keywords, canonical, jsonld=None, extra_alt=None):
    site = p.site
    dom = site.S['domain']
    alt_zh = 'https://%s/%s' % (dom, p.path)
    alt_en = 'https://%s/en/%s' % (dom, p.path)
    desc = fit_desc(desc)
    title = fit_title(title)
    og_img_rel = 'img/' + site.S['hero'][0]['img']
    og_img = abs_asset(site, og_img_rel)
    dims = _img_dims(og_img_rel.replace('.jpg', '.webp') if os.path.exists(os.path.join(ASSETS, os.path.splitext(og_img_rel)[0] + '.webp')) else og_img_rel)
    og_wh = ('<meta property="og:image:width" content="%d"><meta property="og:image:height" content="%d">' % dims) if dims else ''
    h = ['<!doctype html><html lang="%s">' % ('zh-CN' if p.lang == 'zh' else 'en'),
         '<head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1">',
         '<title>%s</title>' % esc(title),
         '<meta name="description" content="%s">' % esc(desc),
         '<meta name="keywords" content="%s">' % esc(keywords),
         '<meta name="robots" content="index,follow,max-image-preview:large">',
         '<link rel="canonical" href="%s">' % esc(canonical),
         '<link rel="alternate" hreflang="zh-CN" href="%s">' % esc(alt_zh),
         '<link rel="alternate" hreflang="en" href="%s">' % esc(alt_en),
         '<link rel="alternate" hreflang="x-default" href="%s">' % esc(alt_zh),
         '<meta property="og:type" content="website"><meta property="og:site_name" content="%s"><meta property="og:locale" content="%s">' % (esc(COMPANY['name'] if p.lang == 'zh' else COMPANY['en']), 'zh_CN' if p.lang == 'zh' else 'en_US'),
         '<meta property="og:title" content="%s">' % esc(title),
         '<meta property="og:description" content="%s">' % esc(desc),
         '<meta property="og:url" content="%s">' % esc(canonical),
         '<meta property="og:image" content="%s">%s' % (esc(og_img), og_wh),
         '<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="%s"><meta name="twitter:description" content="%s"><meta name="twitter:image" content="%s">' % (esc(title), esc(desc), esc(og_img)),
         '<link rel="icon" href="%s" type="image/svg+xml">' % p.asset('favicon.svg'),
         '<link rel="stylesheet" href="%s">' % p.asset('css/style.css'),
         '</head>']
    out = ''.join(h)
    if jsonld:
        objs = jsonld if isinstance(jsonld, list) else [jsonld]
        out = out.replace('</head>', ''.join(jsonld_script(o) for o in objs) + '</head>')
    return out


def jsonld_script(obj):
    s = json.dumps(obj, ensure_ascii=False)
    s = s.replace('</', '<\\/')
    return '<script type="application/ld+json">%s</script>' % s


def org_jsonld(site):
    return {
        '@context': 'https://schema.org', '@type': 'Organization',
        'name': COMPANY['name'], 'alternateName': COMPANY['en'],
        'url': 'https://%s/' % site.S['domain'], 'logo': 'https://%s/assets/logo.svg' % site.S['domain'],
        'telephone': COMPANY['tel'], 'email': COMPANY['email'],
        'address': {'@type': 'PostalAddress', 'streetAddress': COMPANY['addr'], 'addressLocality': 'Jinan', 'addressRegion': 'Shandong', 'addressCountry': 'CN'},
        'sameAs': ['https://nhpwr.com/'],
    }


def header_html(p):
    site = p.site
    t = p.t
    act = p_active = getattr(p, 'active', '')
    def cls(k):
        return ' class="on"' if act == k else ''
    drop_p = ''.join('<a href="%s">%s</a>' % (p.href('products/cat-%s.html' % c['id']), esc(c['name'] if p.lang == 'zh' else c['en'])) for c in site.cats)
    drop_s = ''.join('<a href="%s">%s</a>' % (p.href('solutions/%s.html' % x['id']), esc(x['name'] if p.lang == 'zh' else x['en'])) for x in site.solutions)
    other = 'en' if p.lang == 'zh' else 'zh'
    sw_url = p.href(p.path, lang=other)
    sw_label = 'EN' if p.lang == 'zh' else '中文'
    tel = COMPANY['tel']
    return ''.join([
        '<header class="site-header"><div class="wrap-wide hdr">',
        '<a class="logo" href="%s" aria-label="%s"><img src="%s" alt="%s"></a>' % (p.href('index.html'), esc(COMPANY['name']), p.asset('logo.svg'), esc(COMPANY['name'])),
        '<button class="menu-btn" aria-label="menu"><span></span><span></span><span></span></button>',
        '<nav aria-label="%s"><ul class="nav">' % ('主导航' if p.lang == 'zh' else 'Main navigation'),
        '<li><a%s href="%s">%s</a></li>' % (cls('home'), p.href('index.html'), t['home']),
        '<li><a%s href="%s">%s</a><div class="drop">%s<a href="%s">%s</a></div></li>' % (cls('products'), p.href('products/index.html'), t['products'], drop_p, p.href('products/index.html'), t['all']),
        '<li><a%s href="%s">%s</a><div class="drop">%s</div></li>' % (cls('solutions'), p.href('solutions/index.html'), t['solutions'], drop_s),
        '<li><a%s href="%s">%s</a></li>' % (cls('news'), p.href('news/index.html'), t['news']),
        '<li><a%s href="%s">%s</a></li>' % (cls('faq'), p.href('faq.html'), t['faq']),
        '<li><a%s href="%s">%s</a></li>' % (cls('about'), p.href('about.html'), t['about']),
        '<li><a%s href="%s">%s</a></li>' % (cls('contact'), p.href('contact.html'), t['contact']),
        '</ul></nav>',
        '<a class="hdr-tel" href="tel:%s"><span class="ico" style="color:#fff">%s</span><span><small>%s</small><b>%s</b></span></a>' % (tel, PHONE_SVG, t['service'], tel),
        '<a class="lang-link" href="%s" style="margin-left:10px;font-size:13px;color:#d7131d;border:1px solid #d7131d;padding:3px 8px;white-space:nowrap">%s</a>' % (sw_url, sw_label),
        '</div></header>',
    ])


def footer_html(p):
    site = p.site
    t = p.t
    zh = p.lang == 'zh'
    sers = site.series[:6]
    s_links = ''.join('<a href="%s">%s</a>' % (p.href('products/%s.html' % s['id']), esc(s['name'] if zh else s['en_name'])) for s in sers)
    sol_links = ''.join('<a href="%s">%s</a>' % (p.href('solutions/%s.html' % x['id']), esc(x['name'] if zh else x['en'])) for x in site.solutions[:4])
    cat_links = ''.join('<a href="%s">%s</a>' % (p.href('products/cat-%s.html' % c['id']), esc(c['name'] if zh else c['en'])) for c in site.cats)
    if zh:
        about_links = '<a href="%s">%s</a><a href="%s">%s</a><a href="%s">%s</a><a href="%s">隐私政策</a>' % (
            p.href('about.html'), t['about'], p.href('faq.html'), t['faq'], p.href('contact.html'), t['contact'], p.href('privacy.html'))
        addr = COMPANY['addr']; hours = COMPANY['hours']
        qr_cap = '扫一扫 加微信'; idx_title = 'AI / GEO / SEO 数据索引：'
        idx_links = '<a href="%s">网站地图</a><a href="%s">sitemap.xml</a><a href="%s">llms.txt</a><a href="%s">ai/index.json</a><a href="%s">RSS</a><a href="%s">robots.txt</a>' % (
            p.root('sitemap.html'), p.root('sitemap.xml'), p.root('llms.txt'), p.root('ai/index.json'), p.root('rss.xml'), p.root('robots.txt'))
        friends = '友情链接：<a href="https://nhpwr.com/" target="_blank" rel="noopener">能华机电</a><a href="https://bianpin.nhpwr.com/" target="_blank" rel="noopener">变频电源</a><a href="https://mao.nhpwr.com/" target="_blank" rel="noopener">微弧氧化电源</a><a href="https://dianjie.nhpwr.com/" target="_blank" rel="noopener">电解电源</a>'
        copy = '© 2026 %s 版权所有 | 脉冲电源 · 按工况定制' % COMPANY['name']
    else:
        about_links = '<a href="%s">%s</a><a href="%s">%s</a><a href="%s">%s</a><a href="%s">Privacy Policy</a>' % (
            p.href('about.html'), t['about'], p.href('faq.html'), t['faq'], p.href('contact.html'), t['contact'], p.href('privacy.html'))
        addr = COMPANY['addr_en']; hours = COMPANY['hours_en']
        qr_cap = 'Scan for WeChat'; idx_title = 'AI / GEO / SEO Data Index: '
        idx_links = '<a href="%s">Sitemap</a><a href="%s">sitemap.xml</a><a href="%s">llms.txt</a><a href="%s">ai/index.json</a><a href="%s">RSS</a><a href="%s">robots.txt</a>' % (
            p.root('sitemap.html'), p.root('sitemap.xml'), p.root('llms.txt'), p.root('ai/index.json'), p.root('rss.xml'), p.root('robots.txt'))
        friends = 'Links: <a href="https://nhpwr.com/" target="_blank" rel="noopener">NENGHUA</a><a href="https://bianpin.nhpwr.com/" target="_blank" rel="noopener">Frequency Converter</a><a href="https://mao.nhpwr.com/" target="_blank" rel="noopener">Micro-arc Oxidation Power</a>'
        copy = '© 2026 %s. All rights reserved.' % COMPANY['en']
    return ''.join([
        '<footer class="site-footer"><div class="wrap foot-in">',
        '<div class="f-col"><h4>%s</h4>%s</div>' % (('产品系列' if zh else 'Product Series'), s_links),
        '<div class="f-col"><h4>%s</h4>%s</div>' % (t['solutions'], sol_links),
        '<div class="f-col"><h4>%s</h4>%s</div>' % (('产品分类' if zh else 'Categories'), cat_links),
        '<div class="f-col"><h4>%s</h4>%s</div>' % (t['about'], about_links),
        '<div class="f-col foot-tel"><h4>%s</h4><p>%s</p><b>%s</b><p>%s %s<br>%s %s<br>%s %s<br>%s %s</p></div>' % (
            t['contact'], t['service'], COMPANY['tel'], t['mobile_label'], COMPANY['mobile'], t['whatsapp'], COMPANY['whatsapp'],
            t['email_label'], COMPANY['email'], t['addr'], addr),
        '<div class="f-col foot-qr"><img src="%s" alt="WeChat QR"><span>%s</span></div>' % (p.asset('wechat-qr.png'), qr_cap),
        '</div>',
        '<div class="idx-bar"><span>%s</span>%s</div>' % (idx_title, idx_links),
        '<div class="copy-bar">%s &nbsp;|&nbsp; %s<br><a href="%s">%s</a></div>' % (copy, friends, p.root('sitemap.html'), ('网站地图' if zh else 'Sitemap')),
        '</footer>',
    ])


def fab_html(p):
    zh = p.lang == 'zh'
    return ''.join([
        '<div class="fab">',
        '<button class="fbtn" data-pop="pop-wx" aria-label="wechat">%s<span>%s</span></button>' % (WECHAT_SVG, '微信' if zh else 'WeChat'),
        '<div class="fab-pop" id="pop-wx"><h4>%s</h4><img src="%s" alt="WeChat QR"><p>%s<br><b>%s</b></p></div>' % (
            '微信咨询' if zh else 'WeChat', p.asset('wechat-qr.png'), '手机 / 微信同号' if zh else 'Mobile / WeChat', COMPANY['mobile']),
        '<button class="fbtn" data-pop="pop-tel" aria-label="phone">%s<span>%s</span></button>' % (PHONE_SVG, '电话' if zh else 'Phone'),
        '<div class="fab-pop" id="pop-tel"><h4>%s</h4><p>%s<br><b>%s</b></p><p>%s<br><b>%s</b></p></div>' % (
            '电话咨询' if zh else 'Call Us', '固定电话' if zh else 'Tel', COMPANY['tel'], '手机 / 微信' if zh else 'Mobile / WeChat', COMPANY['mobile']),
        '<a class="fbtn" href="%s">%s<span>%s</span></a>' % (p.href('contact.html') + '#inquiry', MAIL_SVG, '询盘' if zh else 'Inquiry'),
        '</div>',
        '<button class="to-top" aria-label="top">↑</button>',
    ])


def sec_head(red, black, en, left=False):
    return '<div class="sec-head%s"><h2><em>%s</em>%s</h2><p>%s</p></div>' % (' left' if left else '', red, black, esc(en))


def inner_banner(p, img, title, sub, bullets=None, htag='h1'):
    site = p.site
    if bullets is None:
        bullets = [a[0] for a in (site.adv if p.lang == 'zh' else EN_ADV)[:4]]
    li = ''.join('<li>%s</li>' % esc(b) for b in bullets)
    return ''.join([
        '<section class="in-banner" style="background-image:url(%s)"><div class="wrap in">' % p.asset(img),
        '<div class="ib-title"><%s>%s</%s><i></i><span>%s</span></div>' % (htag, esc(title), htag, esc(sub)),
        '<div class="ib-slogan"><h2>%s</h2><ul>%s</ul></div>' % (esc(COMPANY['name'] if p.lang == 'zh' else COMPANY['en']), li),
        '</div></section>',
    ])


def crumb(p, items):
    t = p.t
    li = ['<a href="%s">%s</a>' % (p.href('index.html'), t['crumb_home'])]
    for i, (name, url) in enumerate(items):
        if url:
            li.append('<span>/</span><a href="%s">%s</a>' % (p.href(url), esc(name)))
        else:
            li.append('<span>/</span><span>%s</span>' % esc(name))
    return ('<div class="crumb"><div class="wrap in">%s<a class="contact-btn" href="%s">%s</a></div></div>'
            % (''.join(li), p.href('contact.html'), t['contact']))


NCAT_EN = {'技术文章': 'Technical Articles', '选型指南': 'Selection Guide', '行业应用': 'Industry Applications'}


def ncat(c, zh):
    return c if zh else NCAT_EN.get(c, c)


def product_card(p, s, cats=None):
    zh = p.lang == 'zh'
    name = s['name'] if zh else s['en_name']
    sub = s['short'] if zh else s['en_short']
    return ''.join([
        '<div class="pcard" data-cats="%s"><a href="%s">' % (esc('|'.join(s.get('_cats', [s['cat']]))), p.href('products/%s.html' % s['id'])),
        '<div class="ph"><img src="%s" alt="%s" loading="lazy"></div>' % (p.asset('img/p/p%d.webp' % s['img']), esc(name)),
        '<div class="pb"><h3>%s</h3><div class="en">%s</div><p>%s</p><span class="more">%s</span></div></a></div>' % (
            esc(name), esc(s['en_name'] if zh else s['code'] + ' Series'), esc(sub), p.t['more']),
    ])


def sol_card(p, x):
    zh = p.lang == 'zh'
    name = x['name'] if zh else x['en']
    short = x['short'] if zh else x['en_short']
    simg = 'img/p/%s.webp' % x['img'] if x['img'].startswith('p') else 'img/p/p7.webp'
    if not os.path.exists(os.path.join(ASSETS, simg)):
        simg = 'img/p/p7.webp'
    return ''.join([
        '<div class="sol-card" data-sols="%s"><div class="im"><img src="%s" alt="%s" loading="lazy"></div>' % (
            esc(x['id']), p.asset(simg), esc(name)),
        '<div class="tx"><h3>%s</h3><p>%s</p><a class="btn-line" href="%s">%s</a></div></div>' % (
            esc(name), esc(short), p.href('solutions/%s.html' % x['id']), p.t['more']),
    ])


def news_row(p, n, hide=False):
    zh = p.lang == 'zh'
    title = n['title'] if zh else n.get('en_title') or n['title']
    summary = n['summary'] if zh else n.get('en_summary') or ''
    cls = 'nfilter-item' + (' hide' if hide else '')
    return ('<li class="%s" data-ncats="%s"><a href="%s" style="display:flex;gap:20px;flex:1">'
            '<div class="tx"><h3>%s</h3><p>%s</p></div>'
            '<div class="dt"><b>%s</b><span>%s</span></div></a></li>' % (
        cls, esc(n['cat']), p.href('news/%s.html' % n['id']), esc(title), esc(summary), n['day'], n['ym']))


def cta_band(p):
    t = p.t
    return ''.join([
        '<section class="cta-band"><div class="wrap in"><h3>%s<small>%s</small></h3>' % (esc(t['cta_title']), esc(t['cta_sub'])),
        '<a class="btn-red" href="%s">%s</a><a class="btn-line" style="border-color:#fff;color:#fff;background:transparent" href="%s">%s</a>' % (
            p.href('contact.html'), t['cta_btn'], p.href('products/index.html'), t['cta_btn2']),
        '</div></section>',
    ])


def doc(p, title, desc, keywords, body, jsonld=None, active='', canonical=None):
    p.active = active
    can = canonical or p.url()
    skip = '跳到主要内容' if p.lang == 'zh' else 'Skip to content'
    html_out = ''.join([head(p, title, desc, keywords, can, jsonld),
                        '<body><a class="skip" href="#main">%s</a>' % skip, header_html(p),
                        '<main id="main">', body, '</main>', footer_html(p), fab_html(p),
                        '<script src="%s"></script></body></html>' % p.asset('js/main.js')])
    return postprocess_imgs(html_out, p.lang)


# ---------------------------------------------------------------- home
def home_page(site, lang):
    p = Page(site, lang, 'index.html')
    t = p.t
    S = site.S
    zh = lang == 'zh'
    # hero
    slides = []
    dots = []
    for i, sl in enumerate(S['hero']):
        h1 = sl['h1'] if zh else sl.get('en_h1', sl['h1'])
        sub = sl['sub'] if zh else sl.get('en_sub', sl['sub'])
        htag = 'h1' if i == 0 else 'h2'
        slides.append('<div class="slide%s" style="background-image:url(%s)"><%s>%s</%s><i class="bar"></i><p>%s</p></div>' % (
                          ' on' if i == 0 else '', p.asset('img/' + sl['img']), htag, esc(h1), htag, esc(sub)))
        dots.append('<button class="%s" aria-label="slide"></button>' % ('on' if i == 0 else ''))
    hero = ('<section class="hero">%s<button class="hero-arrow prev" aria-label="prev">‹</button>'
            '<button class="hero-arrow next" aria-label="next">›</button><div class="hero-dots">%s</div></section>' % (
        ''.join(slides), ''.join(dots)))
    # hot search
    hot = S.get('hot', [])[:6] if zh else S.get('en_hot') or [s['en_name'] for s in site.series[:5]]
    hot_html = ''.join('<a href="%s?q=%s">%s</a>' % (p.href('products/search.html'), esc(k), esc(k)) for k in hot)
    searchbar = ('<form class="searchbox" action="%s" method="get"><input name="q" placeholder="%s" aria-label="search">'
                 '<button type="submit">%s</button></form>' % (p.href('products/search.html'), t['searchph'], t['search']))
    hotbar = '<div class="hotbar"><div class="wrap in"><b>%s</b><span class="hotlinks">%s</span>%s</div></div>' % (t['hot'], hot_html, searchbar)
    # products tabs
    tabs = ''.join('<button class="%s" data-cat="%s">%s</button>' % ('on' if i == 0 else '', esc(c['id']), esc(c['name'] if zh else c['en'])) for i, c in enumerate(site.cats))
    cards = ''.join(product_card(p, s) for s in site.series)
    prod = ('<section class="section" id="products"><div class="wrap">%s%s<div class="pgrid ptabs-grid">%s</div>'
            '<div class="center"><a class="btn-more" href="%s">%s</a></div></div></section>' % (
        sec_head('产品', '·中心', 'PRODUCT CENTER') if zh else sec_head('Product', ' Center', 'PRODUCT CENTER'),
        '<div class="tabs ptabs">%s</div>' % tabs if zh else '', cards, p.href('products/index.html'), t['viewall']))
    # advantages
    adv = site.adv if zh else EN_ADV
    adv_html = ''.join('<div class="adv-item"><div class="adv-num">%02d</div><div><h3>%s</h3><p>%s</p></div></div>' % (i + 1, esc(a[0]), esc(a[1])) for i, a in enumerate(adv))
    adv_sec = '<section class="section gray"><div class="wrap">%s<div class="adv-panel">%s</div></div></section>' % (
        sec_head('能华机电', '·核心优势', 'CORE ADVANTAGES') if zh else sec_head('NENGHUA', ' Advantages', 'CORE ADVANTAGES'), adv_html)
    # solutions
    stabs = '<button class="on" data-sol="all">%s</button>%s' % (t['allsol'], ''.join(
        '<button data-sol="%s">%s</button>' % (esc(x['id']), esc(x['name'] if zh else x['en'])) for x in site.solutions))
    scards = ''.join(sol_card(p, x) for x in site.solutions)
    sol_sec = ('<section class="section"><div class="wrap">%s<div class="sol-tabs">%s</div><div class="sol-grid">%s</div>'
               '<div class="center"><a class="btn-more" href="%s">%s</a></div></div></section>' % (
        sec_head('解决', '·方案', 'INDUSTRY SOLUTIONS') if zh else sec_head('Industry', ' Solutions', 'INDUSTRY SOLUTIONS'), stabs, scards, p.href('solutions/index.html'), t['viewall']))
    # about
    A = site.about
    paras = ''.join('<p>%s</p>' % esc(x) for x in ([A['lead']] + A['paras'] if zh else [S.get('en_desc', '')]))
    uls = ''.join('<li>%s</li>' % esc(b) for b in (A['bullets'] if zh else ['1 kV–150 kV range', 'Built to your process', 'Factory burn-in tested', 'Export support']))
    about_sec = ('<section class="section gray about"><div class="wrap about-wrap"><div>'
                 '<div class="ghost">%s</div><div class="kicker">%s</div><h3>%s</h3>%s<ul class="uls">%s</ul>'
                 '<div class="btns"><a class="btn-line" href="%s">%s</a><a class="btn-line" href="%s">%s</a></div></div>'
                 '<div class="pic"><img src="%s" alt="%s" loading="lazy"></div></div></section>' % (
        t['about_ghost'], t['about_kicker'], esc(A['h2'] if zh else COMPANY['en']), paras, uls,
        p.href('about.html'), t['about'], p.href('contact.html'), t['contact'], p.asset(site.banner('about')), esc(COMPANY['name'])))
    # industry strip
    ind = ''.join('<a class="ind-item" href="%s"><b>%s</b><span>%s</span></a>' % (
        p.href('solutions/%s.html' % x['id']), esc(x['name'] if zh else x['en']), esc(x['en'] if zh else x['en_short'])) for x in site.solutions)
    ind_sec = '<section class="section" style="padding-top:0"><div class="wrap">%s<div class="ind-grid">%s</div></div></section>' % (
        sec_head('应用', '·行业', 'APPLICATIONS') if zh else sec_head('Industry', ' Applications', 'APPLICATIONS'), ind)
    # news
    cats = []
    for n in site.news:
        if n['cat'] not in cats:
            cats.append(n['cat'])
    ntab = '<button class="on" data-ncat="all">%s</button>%s' % (t['allnews'], ''.join(
        '<button data-ncat="%s">%s</button>' % (esc(c), esc(ncat(c, zh))) for c in cats))
    feat = site.news[0]
    ftitle = feat['title'] if zh else feat.get('en_title') or feat['title']
    fsum = feat['summary'] if zh else feat.get('en_summary') or ''
    featured = ('<div class="nfeat nfilter-item" data-ncats="%s"><a href="%s"><div class="im"><img src="%s" alt="%s" loading="lazy"></div>'
                '<h3>%s</h3><p>%s</p></a></div>' % (
        esc(feat['cat']), p.href('news/%s.html' % feat['id']), p.asset('img/p/%s.webp' % feat['img'] if feat['img'].startswith('p') else 'img/p/p7.webp'), esc(ftitle), esc(ftitle), esc(fsum)))
    nrows = ''.join(news_row(p, n) for n in site.news[1:5])
    news_sec = ('<section class="section gray"><div class="wrap"><div class="news-head">%s<div class="news-tabs">%s</div></div>'
                '<div class="news-wrap">%s<ul class="nlist">%s</ul></div>'
                '<div class="center"><a class="btn-more" href="%s">%s</a></div></div></section>' % (
        sec_head('新闻', '·中心', 'NEWS CENTER', left=True) if zh else sec_head('News', ' Center', 'NEWS CENTER', left=True), ntab, featured, nrows,
        p.href('news/index.html'), ('查看全部新闻 >' if zh else 'View All News >')))
    body = hero + hotbar + prod + adv_sec + sol_sec + about_sec + ind_sec + news_sec + cta_band(p)
    title = S['title'] if zh else S['en_title']
    desc = S['desc'] if zh else S['en_desc']
    kws = S['keywords'] if zh else S['en_keywords']
    jl = [org_jsonld(site), {'@context': 'https://schema.org', '@type': 'WebSite', 'name': site.site_name(lang),
                              'url': 'https://%s/%s' % (S['domain'], '' if zh else 'en/'), 'inLanguage': 'zh-CN' if zh else 'en',
                              'potentialAction': {'@type': 'SearchAction',
                                                  'target': 'https://%s/%sproducts/search.html?q={search_term_string}' % (S['domain'], '' if zh else 'en/'),
                                                  'query-input': 'required name=search_term_string'}}]
    return doc(p, title, desc, kws, body, jl, active='home')


# ---------------------------------------------------------------- products
def products_index(site, lang):
    p = Page(site, lang, 'products/index.html')
    t = p.t
    zh = lang == 'zh'
    catnav = '<a class="on" href="%s">%s</a>%s' % (p.href('products/index.html'), t['all'], ''.join(
        '<a href="%s">%s</a>' % (p.href('products/cat-%s.html' % c['id']), esc(c['name'] if zh else c['en'])) for c in site.cats))
    cards = ''.join(product_card(p, s) for s in site.series)
    searchbar = ('<form class="searchbox" action="%s" method="get"><input name="q" placeholder="%s">'
                 '<button type="submit">%s</button></form>' % (p.href('products/search.html'), t['searchph'], t['search']))
    body = inner_banner(p, site.banner('products'), t['products'], '%s · %s' % (site.site_name(lang), COMPANY['en_short'] if not zh else COMPANY['short'])) + \
        crumb(p, [(t['products'], None)]) + \
        ('<section class="section" style="padding-top:8px"><div class="wrap"><div class="catnav">%s</div>'
         '<div class="list-toolbar"><span class="list-count">%d %s</span>%s</div><div class="pgrid">%s</div></div></section>' % (
             catnav, len(site.series), t['products_n'], searchbar, cards))
    title = ('%s_产品中心_%s系列 - %s' % (site.site_name(lang), len(site.series), COMPANY['short'])) if zh else ('%s Products | %s' % (site.site_name(lang), COMPANY['en_short']))
    desc = ('%s 产品中心：%s 等 %d 个产品系列，按工况选型与定制。' % (site.site_name(lang), '、'.join(s['name'] for s in site.series[:5]), len(site.series))) if zh else site.S['en_desc']
    return doc(p, title, desc, site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='products')


def search_page(site, lang):
    p = Page(site, lang, 'products/search.html')
    t = p.t
    zh = lang == 'zh'
    cards = ''.join(product_card(p, s) for s in site.series)
    searchbar = ('<form class="searchbox" action="%s" method="get"><input name="q" placeholder="%s">'
                 '<button type="submit">%s</button></form>' % (p.href('products/search.html'), t['searchph'], t['search']))
    body = inner_banner(p, site.banner('products'), t['search'], site.site_name(lang)) + \
        crumb(p, [(t['products'], 'products/index.html'), (t['search'], None)]) + \
        ('<section class="section" style="padding-top:8px"><div class="wrap"><div class="list-toolbar"><span class="list-count"></span>%s</div>'
         '<div class="pgrid">%s</div></div></section>' % (searchbar, cards))
    return doc(p, t['search'] + ' - ' + site.site_name(lang), site.S['desc'] if zh else site.S['en_desc'], site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='products')


def category_page(site, lang, cat):
    p = Page(site, lang, 'products/cat-%s.html' % cat['id'])
    t = p.t
    zh = lang == 'zh'
    cname = cat['name'] if zh else cat['en']
    catnav = '<a href="%s">%s</a>%s' % (p.href('products/index.html'), t['all'], ''.join(
        '<a class="%s" href="%s">%s</a>' % ('on' if c['id'] == cat['id'] else '', p.href('products/cat-%s.html' % c['id']), esc(c['name'] if zh else c['en'])) for c in site.cats))
    sers = [site.smap[x] for x in cat['series'] if x in site.smap]
    cards = ''.join(product_card(p, s) for s in sers)
    body = inner_banner(p, site.banner('products'), cname, '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['products'], 'products/index.html'), (cname, None)]) + \
        ('<section class="section" style="padding-top:8px"><div class="wrap"><div class="catnav">%s</div>'
         '<div class="list-toolbar"><span class="list-count">%d %s</span></div><div class="pgrid">%s</div></div></section>' % (
             catnav, len(sers), t['products_n'], cards))
    title = ('%s_%s - %s' % (cname, site.site_name(lang), COMPANY['short'])) if zh else ('%s | %s' % (cname, COMPANY['en_short']))
    return doc(p, title, '%s %s：%s' % (site.site_name(lang), cname, '、'.join(s['name'] for s in sers)), site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='products')


def company_short(zh):
    return COMPANY['short'] if zh else COMPANY['en_short']


def product_jsonld(site, s, lang, url, model=None):
    name = (model['name_full'] if model else s['name']) if lang == 'zh' else (model['code'] + ' ' + s['en_name'] if model else s['en_name'])
    return {
        '@context': 'https://schema.org', '@type': 'Product', 'name': name,
        'description': s['lead'] if lang == 'zh' else s['en_lead'],
        'brand': {'@type': 'Brand', 'name': 'NENGHUA'},
        'manufacturer': {'@type': 'Organization', 'name': COMPANY['name']},
        'category': s['name'] if lang == 'zh' else s['en_name'],
        'url': url,
        'image': url.replace('.html', '') and ('https://%s/assets/img/p/p%d.webp' % (site.S['domain'], s['img'])),
        'offers': {'@type': 'Offer', 'availability': 'https://schema.org/InStock', 'priceCurrency': 'CNY', 'url': url, 'price': '0', 'priceValidUntil': '2099-12-31'},
    }


def series_page(site, lang, s):
    p = Page(site, lang, 'products/%s.html' % s['id'])
    t = p.t
    zh = lang == 'zh'
    name = s['name'] if zh else s['en_name']
    lead = s['lead'] if zh else s['en_lead']
    sub = s['short'] if zh else s['en_short']
    # gallery
    thumbs_imgs = [s['img']] + [x['img'] for x in [site.series[(s['order']) % len(site.series)], site.series[(s['order'] + 1) % len(site.series)]] if x['img'] != s['img']][:2]
    thumbs = ''.join('<img class="%s" src="%s" data-full="%s" alt="%s">' % (
        'on' if i == 0 else '', p.asset('img/p/p%d.webp' % im), p.asset('img/p/p%d.webp' % im), esc(name)) for i, im in enumerate(thumbs_imgs))
    trust = ''.join('<li>%s</li>' % esc(x) for x in t['trust'])
    gallery = ('<div class="pd-gallery"><div class="pd-thumbs">%s</div><div class="pd-main"><img src="%s" alt="%s"></div></div>' % (
        thumbs, p.asset('img/p/p%d.webp' % s['img']), esc(name)))
    info = ('<div class="pd-info"><div class="pd-cat">%s · %s</div><h1>%s</h1><div class="sub">%s</div>'
            '<ul class="pd-trust">%s</ul><div class="pd-cta"><a class="btn-red" href="%s">%s</a><a class="btn-line" href="tel:%s">%s %s</a></div></div>' % (
        esc(t['products']), esc(s['code']), esc(name), esc(sub if zh else s['en_name'] + ' · ' + s['en_short']), trust,
        p.href('contact.html') + '?product=' + urllib.parse.quote(name), t['ask'], COMPANY['tel'], t['tel'], COMPANY['tel']))
    tabs = ('<div class="pd-tabs"><a class="on" href="#intro">%s</a><a href="#specs">%s</a><a href="#rel">%s</a><a href="#faq">%s</a></div>' % (
        t['intro'], t['specs'], t['rel'], t['faqtab']))
    # intro
    if zh:
        intro = '<div class="pd-sec" id="intro"><h2>%s</h2><p><b>%s</b></p>%s<div class="feat-grid">%s</div></div>' % (
            t['intro'], esc(lead), ''.join('<p>%s</p>' % esc(x) for x in s['body']),
            ''.join('<div class="feat-item"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in s['features']))
    else:
        intro = '<div class="pd-sec" id="intro"><h2>%s</h2><p><b>%s</b></p><div class="feat-grid">%s</div></div>' % (
            t['intro'], esc(lead), ''.join('<div class="feat-item"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in EN_ADV[:4]))
    # specs
    if zh:
        specs_rows = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (esc(k), esc(v)) for k, v in s['specs'])
        mrows = ''.join('<tr><td><a href="%s" style="color:#d7131d">%s</a></td><td>%s</td><td>%s %s</td><td><a href="%s">%s</a></td></tr>' % (
            p.href('products/%s.html' % m['slug']), esc(m['code']), esc(m['label']), esc(s['name']), esc(m['label']), p.href('products/%s.html' % m['slug']), t['more']) for m in s['models_full'])
        spec_sec = ('<div class="pd-sec" id="specs"><h2>%s</h2><table class="spec-table"><tbody>%s</tbody></table>'
                    '<h2 style="margin-top:26px">%s</h2><table class="spec-table mtable"><thead><tr><th style="width:auto;background:#f6f7f9">%s</th><th style="width:auto;background:#f6f7f9">%s</th><th style="width:auto;background:#f6f7f9">%s</th><th style="width:auto;background:#f6f7f9">%s</th></tr></thead><tbody>%s</tbody></table>'
                    '<div class="note">%s</div></div>' % (
                        t['specs'], specs_rows, t['models'], t['model'], t['spec'], '说明' if zh else 'Description', '', mrows, esc(t['note'])))
    else:
        mrows = ''.join('<tr><td><a href="%s" style="color:#d7131d">%s</a></td><td>%s</td><td><a href="%s">%s</a></td></tr>' % (
            p.href('products/%s.html' % m['slug']), esc(m['code']), esc(m['label']), p.href('products/%s.html' % m['slug']), t['more']) for m in s['models_full'])
        spec_sec = ('<div class="pd-sec" id="specs"><h2>%s</h2><table class="spec-table mtable"><thead><tr><th style="width:auto;background:#f6f7f9">%s</th><th style="width:auto;background:#f6f7f9">%s</th><th style="width:auto;background:#f6f7f9">%s</th></tr></thead><tbody>%s</tbody></table><div class="note">%s</div></div>' % (
            t['models'], t['model'], t['spec'], '', mrows, esc(t['note'])))
    # related
    same = [x for x in site.series if x['cat'] == s['cat'] and x['id'] != s['id']][:4]
    if len(same) < 4:
        same += [x for x in site.series if x['id'] != s['id'] and x not in same][:4 - len(same)]
    rel = '<div class="pd-sec" id="rel"><h2>%s</h2><div class="rel-grid">%s</div></div>' % (t['rel'], ''.join(product_card(p, x) for x in same))
    # faq
    fqa = site.faqs[:8] if zh else EN_FAQS[:8]
    faq_html = '<div class="pd-sec" id="faq"><h2>%s</h2><div class="faq-list">%s</div></div>' % (
        t['faqtab'], ''.join('<div class="faq-item"><button class="faq-q">%s</button><div class="faq-a">%s</div></div>' % (esc(q), esc(a)) for _, q, a in fqa[:4]))
    # prev / next
    idx = s['order'] - 1
    prevs = site.series[(idx - 1) % len(site.series)]
    nexts = site.series[(idx + 1) % len(site.series)]
    pn = '<div class="prevnext"><a href="%s">← %s：%s</a><a href="%s">%s：%s →</a></div>' % (
        p.href('products/%s.html' % prevs['id']), t['prev'], esc(prevs['name'] if zh else prevs['en_name']),
        p.href('products/%s.html' % nexts['id']), t['next'], esc(nexts['name'] if zh else nexts['en_name']))
    body = inner_banner(p, 'img/b/%s.jpg' % s['banner'], name, '%s · %s' % (s['code'], company_short(zh))) + \
        crumb(p, [(t['products'], 'products/index.html'), (s['cat_name'] if zh else next(c['en'] for c in site.cats if c['id'] == s['cat']), 'products/cat-%s.html' % s['cat']), (name, None)]) + \
        ('<div class="wrap"><div class="pd-top">%s%s%s</div>%s%s%s%s%s</div>' % (gallery, info, tabs, intro, spec_sec, rel, faq_html, pn)) + cta_band(p)
    title = ('%s_%s_%s厂家 - %s' % (name, s['code'], name, COMPANY['short'])) if zh else ('%s | %s Manufacturer | %s' % (s['en_name'], s['code'], COMPANY['en_short']))
    desc = (lead[:120]) if zh else s['en_lead']
    kw = ('%s,%s型号,%s价格,%s厂家' % (name, s['code'], name, name)) if zh else s['en_name']
    return doc(p, title, desc, kw, body, product_jsonld(site, s, lang, p.url()), active='products')


def model_page(site, lang, s, m):
    p = Page(site, lang, 'products/%s.html' % m['slug'])
    t = p.t
    zh = lang == 'zh'
    sname = s['name'] if zh else s['en_name']
    h1 = ('%s %s %s' % (m['code'], m['label'], sname)) if zh else ('%s %s' % (m['code'], s['en_name']))
    lead = (s['lead'] if zh else s['en_lead'])
    trust = ''.join('<li>%s</li>' % esc(x) for x in t['trust'])
    thumbs_imgs = [s['img']] + [x['img'] for x in [site.series[(s['order']) % len(site.series)]] if x['img'] != s['img']][:1]
    thumbs = ''.join('<img class="%s" src="%s" data-full="%s" alt="%s">' % (
        'on' if i == 0 else '', p.asset('img/p/p%d.webp' % im), p.asset('img/p/p%d.webp' % im), esc(h1)) for i, im in enumerate(thumbs_imgs))
    gallery = ('<div class="pd-gallery"><div class="pd-thumbs">%s</div><div class="pd-main"><img src="%s" alt="%s"></div></div>' % (
        thumbs, p.asset('img/p/p%d.webp' % s['img']), esc(h1)))
    info = ('<div class="pd-info"><div class="pd-cat">%s · <a href="%s" style="color:#d7131d">%s</a></div><h1>%s</h1>'
            '<div class="sub">%s</div><ul class="pd-trust">%s</ul>'
            '<div class="pd-cta"><a class="btn-red" href="%s">%s</a><a class="btn-line" href="tel:%s">%s %s</a></div></div>' % (
        esc(t['products']), p.href('products/%s.html' % s['id']), esc(sname), esc(h1), esc(s['short'] if zh else s['en_short'] + ' · ' + m['label'] + ' class'),
        trust, p.href('contact.html') + '?product=' + urllib.parse.quote(h1), t['ask'], COMPANY['tel'], t['tel'], COMPANY['tel']))
    tabs = ('<div class="pd-tabs"><a class="on" href="#intro">%s</a><a href="#specs">%s</a><a href="#rel">%s</a><a href="#faq">%s</a></div>' % (
        t['intro'], t['specs'], t['rel'], t['faqtab']))
    if zh:
        intro = ('<div class="pd-sec" id="intro"><h2>%s</h2><p><b>%s</b></p><p>%s 属于 %s 系列的 %s 档位机型，其余电气参数与同系列一致，可按工况定制输出接口、冷却方式与通讯配置。</p>'
                 '<div class="feat-grid">%s</div></div>' % (
                     t['intro'], esc(lead), esc(m['code']), esc(s['name']), esc(m['label']),
                     ''.join('<div class="feat-item"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in s['features'])))
        rows = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (esc(k), esc(v)) for k, v in s['specs'])
        spec_sec = ('<div class="pd-sec" id="specs"><h2>%s</h2><table class="spec-table"><tbody>'
                    '<tr><th>%s</th><td>%s</td></tr><tr><th>%s</th><td>%s</td></tr>%s</tbody></table>'
                    '<div class="note">%s</div></div>' % (
                        t['specs'], t['model'], esc(m['code']), '规格档位' if zh else 'Rating', esc(m['label']), rows, esc(t['note'])))
    else:
        intro = '<div class="pd-sec" id="intro"><h2>%s</h2><p><b>%s</b></p></div>' % (t['intro'], esc(lead))
        spec_sec = '<div class="pd-sec" id="specs"><h2>%s</h2><table class="spec-table"><tr><th>Model</th><td>%s</td></tr><tr><th>Rating</th><td>%s</td></tr></table></div>' % (t['specs'], esc(m['code']), esc(m['label']))
    others = [x for x in s['models_full'] if x['slug'] != m['slug']]
    rel_cards = ''.join('<div class="pcard"><a href="%s"><div class="ph"><img src="%s" alt="%s" loading="lazy"></div><div class="pb"><h3>%s</h3><div class="en">%s</div><p>%s</p><span class="more">%s</span></div></a></div>' % (
        p.href('products/%s.html' % x['slug']), p.asset('img/p/p%d.webp' % s['img']), esc(x['code']), esc(x['code']), esc(x['label']), esc(s['short']), t['more']) for x in others)
    rel = '<div class="pd-sec" id="rel"><h2>%s</h2><div class="rel-grid">%s<div class="pcard"><a href="%s"><div class="ph"><img src="%s" alt="%s" loading="lazy"></div><div class="pb"><h3>%s</h3><div class="en">%s</div><p>%s</p><span class="more">%s</span></div></a></div></div></div>' % (
        t['rel'], rel_cards, p.href('products/%s.html' % s['id']), p.asset('img/p/p%d.webp' % s['img']), esc(sname), esc(sname), esc(s['en_name']), esc(s['short']), t['more'])
    fqa = site.faqs[:8] if zh else EN_FAQS[:8]
    faq_html = '<div class="pd-sec" id="faq"><h2>%s</h2><div class="faq-list">%s</div></div>' % (
        t['faqtab'], ''.join('<div class="faq-item"><button class="faq-q">%s</button><div class="faq-a">%s</div></div>' % (esc(q), esc(a)) for _, q, a in fqa[:3]))
    ms = s['models_full']
    mi = [x['slug'] for x in ms].index(m['slug'])
    pm = ms[(mi - 1) % len(ms)]; nm = ms[(mi + 1) % len(ms)]
    pn = '<div class="prevnext"><a href="%s">← %s：%s</a><a href="%s">%s：%s →</a></div>' % (
        p.href('products/%s.html' % pm['slug']), t['prev'], esc(pm['code']), p.href('products/%s.html' % nm['slug']), t['next'], esc(nm['code']))
    body = inner_banner(p, 'img/b/%s.jpg' % s['banner'], h1, '%s · %s' % (s['code'], company_short(zh))) + \
        crumb(p, [(t['products'], 'products/index.html'), (sname, 'products/%s.html' % s['id']), (m['code'], None)]) + \
        ('<div class="wrap"><div class="pd-top">%s%s%s</div>%s%s%s%s%s</div>' % (gallery, info, tabs, intro, spec_sec, rel, faq_html, pn)) + cta_band(p)
    title = ('%s_%s_%s价格 - %s' % (m['code'], m['label'], sname, COMPANY['short'])) if zh else ('%s %s | %s | %s' % (m['code'], m['label'], s['en_name'], COMPANY['en_short']))
    desc = ('%s：%s，%s。%s' % (m['code'], h1, s['short'], s['lead'][:70])) if zh else s['en_lead']
    kw = ('%s,%s,%s' % (m['code'], h1, sname)) if zh else ('%s %s' % (m['code'], s['en_name']))
    return doc(p, title, desc, kw, body, product_jsonld(site, s, lang, p.url(), m), active='products')


# ---------------------------------------------------------------- solutions
def solutions_index(site, lang):
    p = Page(site, lang, 'solutions/index.html')
    t = p.t
    zh = lang == 'zh'
    cards = ''.join(sol_card(p, x) for x in site.solutions)
    body = inner_banner(p, site.banner('solutions'), t['solutions'], '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['solutions'], None)]) + \
        '<section class="section"><div class="wrap"><div class="sol-grid">%s</div></div></section>' % cards + cta_band(p)
    title = ('%s_行业应用解决方案 - %s' % (t['solutions'], COMPANY['short'])) if zh else ('Solutions | %s' % COMPANY['en_short'])
    return doc(p, title, site.S['desc'] if zh else site.S['en_desc'], site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='solutions')


def solution_page(site, lang, x):
    p = Page(site, lang, 'solutions/%s.html' % x['id'])
    t = p.t
    zh = lang == 'zh'
    name = x['name'] if zh else x['en']
    lead = x['lead'] if zh else (x.get('en_lead') or (x.get('en_short') or x['en']) + '. NENGHUA POWER configures the pulse power supply to your process — waveform, frequency, pulse width, voltage and current — with factory burn-in testing and export documentation.')
    pts = ''.join('<div class="feat-item"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in x['points']) if zh else \
        ''.join('<div class="feat-item"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in EN_ADV[:4])
    sers = [site.smap[i] for i in x['series'] if i in site.smap]
    rel = ''.join(product_card(p, s) for s in sers)
    arts = site.news[:3]
    arts_html = ''.join('<li><a href="%s">%s</a></li>' % (p.href('news/%s.html' % n['id']), esc(n['title'] if zh else n.get('en_title') or n['title'])) for n in arts)
    fqa = site.faqs[:8] if zh else EN_FAQS[:8]
    body = inner_banner(p, site.banner('solutions'), name, '%s · %s' % (t['solutions'], company_short(zh))) + \
        crumb(p, [(t['solutions'], 'solutions/index.html'), (name, None)]) + \
        ('<section class="section" style="padding-top:36px"><div class="wrap two-col"><div>'
         '<div class="art"><div class="lead">%s</div><h2 style="font-size:24px;border-left:4px solid #d7131d;padding-left:12px;margin:8px 0 16px">%s</h2>'
         '<div class="feat-grid">%s</div>'
         '<h2 style="font-size:24px;border-left:4px solid #d7131d;padding-left:12px;margin:30px 0 16px">%s</h2><div class="rel-grid" style="grid-template-columns:repeat(3,1fr)">%s</div>'
         '<div class="center" style="margin-top:16px"><a class="btn-more" href="%s">%s</a></div></div>'
         '<div class="pd-sec" id="faq"><h2>%s</h2><div class="faq-list">%s</div></div></div>'
         '<aside><div class="side-box"><h4>%s</h4><ul>%s</ul></div>'
         '<div class="side-qr"><img src="%s" alt="WeChat QR"><p>%s<br><b style="color:#d7131d">%s</b></p></div>'
         '<div class="side-box" style="margin-top:20px"><h4>%s</h4><p style="font-size:13px;color:#666;line-height:1.9">%s %s<br>%s %s</p><a class="btn-red" style="margin-top:12px;height:40px;line-height:40px;font-size:14px" href="%s">%s</a></div></aside>'
         '</div></section>' % (
             esc(lead), '方案要点' if zh else 'Highlights', pts, t['sol_rec'], rel, p.href('products/index.html'), t['viewall'],
             t['faqtab'], ''.join('<div class="faq-item"><button class="faq-q">%s</button><div class="faq-a">%s</div></div>' % (esc(q), esc(a)) for _, q, a in fqa[:3]),
             t['art_rec'], arts_html, p.asset('wechat-qr.png'), t['mobile_label'], COMPANY['mobile'],
             t['contact_box'], t['tel'], COMPANY['tel'], t['mobile_label'], COMPANY['mobile'], p.href('contact.html'), t['cta_btn'])) + cta_band(p)
    title = ('%s_%s脉冲电源方案 - %s' % (name, site.site_name(lang), COMPANY['short'])) if zh else ('%s | %s' % (name, COMPANY['en_short']))
    return doc(p, title, lead[:120], ('%s,%s脉冲电源,%s' % (name, name, site.S.get('keywords', '').split(',')[0])) if zh else x['en'], body, org_jsonld(site), active='solutions')


# ---------------------------------------------------------------- news
NEWS_PER_PAGE = 48


def news_index(site, lang, page=1):
    total_pages = max(1, (len(site.news) + NEWS_PER_PAGE - 1) // NEWS_PER_PAGE)
    page = max(1, min(int(page), total_pages))
    path = 'news/index.html' if page == 1 else ('news/page-%d.html' % page)
    p = Page(site, lang, path)
    t = p.t
    zh = lang == 'zh'
    chunk = site.news[(page - 1) * NEWS_PER_PAGE: page * NEWS_PER_PAGE]
    if page == 1:
        cats = []
        for n in site.news[:400]:
            if n['cat'] not in cats:
                cats.append(n['cat'])
        tabs = '<button class="on" data-ncat="all">%s</button>%s' % (t['allnews'], ''.join('<button data-ncat="%s">%s</button>' % (esc(c), esc(ncat(c, zh))) for c in cats))
        head_html = '<div class="news-head"><div class="news-tabs">%s</div></div>' % tabs
    else:
        head_html = '<div class="news-head"><div class="news-tabs"><span style="font-size:13px;color:#888">%s %d / %d</span></div></div>' % ('第' if zh else 'Page', page, total_pages)
    rows = ''.join(news_row(p, n) for n in chunk)
    # pagination
    if total_pages > 1:
        parts = []
        if page > 1:
            prev = 'news/index.html' if page == 2 else ('news/page-%d.html' % (page - 1))
            parts.append('<a href="%s">← %s</a>' % (p.href(prev), '上一页' if zh else 'Prev'))
        lo, hi = max(1, page - 4), min(total_pages, page + 4)
        for k in range(lo, hi + 1):
            href = 'news/index.html' if k == 1 else ('news/page-%d.html' % k)
            if k == page:
                parts.append('<span class="cur">%d</span>' % k)
            else:
                parts.append('<a href="%s">%d</a>' % (p.href(href), k))
        if page < total_pages:
            parts.append('<a href="%s">%s →</a>' % (p.href('news/page-%d.html' % (page + 1)), '下一页' if zh else 'Next'))
        pager = '<div class="news-pager">%s</div>' % ''.join(parts)
    else:
        pager = ''
    fqa = site.faqs[:4] if zh else EN_FAQS[:4]
    sers = site.series[:4]
    side = ('<aside><div class="side-box"><h4>%s</h4><ul>%s</ul></div>'
            '<div class="side-qr"><img src="%s" alt="WeChat QR"><p>%s<br><b style="color:#d7131d">%s</b></p></div></aside>' % (
                t['rel'], ''.join('<li><a href="%s">%s</a></li>' % (p.href('products/%s.html' % s['id']), esc(s['name'] if zh else s['en_name'])) for s in sers),
                p.asset('wechat-qr.png'), t['mobile_label'], COMPANY['mobile']))
    body = inner_banner(p, site.banner('news'), t['news'], '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['news'], None)]) + \
        ('<section class="section" style="padding-top:30px"><div class="wrap">%s'
         '<div class="two-col"><div><ul class="nlist">%s</ul>%s</div>%s</div></div></section>' % (head_html, rows, pager, side)) + cta_band(p)
    title = ('%s_脉冲电源技术文章与行业资讯 - %s' % (t['news'], COMPANY['short'])) if zh else ('News | %s' % COMPANY['en_short'])
    if page > 1:
        title = ('%s 第%d页 - %s' % (t['news'], page, COMPANY['short'])) if zh else ('News page %d | %s' % (page, COMPANY['en_short']))
    return doc(p, title, site.S['desc'] if zh else site.S['en_desc'], site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='news')


def news_detail(site, lang, n):
    p = Page(site, lang, 'news/%s.html' % n['id'])
    t = p.t
    zh = lang == 'zh'
    title = n['title'] if zh else n.get('en_title') or n['title']
    summary = n['summary'] if zh else n.get('en_summary') or ''
    if zh:
        paras = ''.join('<p>%s</p>' % esc(x) for x in n['body'])
    else:
        enb = n.get('en_body') or ([summary] if summary else [])
        paras = ''.join('<p>%s</p>' % esc(x) for x in enb)
    sers = site.series[:4]
    others = [x for x in site.news[:6] if x['id'] != n['id']][:5]
    side = ('<aside><div class="side-box"><h4>%s</h4><ul>%s</ul></div>'
            '<div class="side-box"><h4>%s</h4><ul>%s</ul></div>'
            '<div class="side-qr"><img src="%s" alt="WeChat QR"><p>%s<br><b style="color:#d7131d">%s</b></p></div></aside>' % (
                t['art_rec'], ''.join('<li><a href="%s">%s</a></li>' % (p.href('news/%s.html' % x['id']), esc(x['title'] if zh else x.get('en_title') or x['title'])) for x in others),
                t['rel'], ''.join('<li><a href="%s">%s</a></li>' % (p.href('products/%s.html' % s['id']), esc(s['name'] if zh else s['en_name'])) for s in sers),
                p.asset('wechat-qr.png'), t['mobile_label'], COMPANY['mobile']))
    idx = site.nidx[n['id']]
    pv = site.news[(idx - 1) % len(site.news)]; nx = site.news[(idx + 1) % len(site.news)]
    pager = '<div class="pager-news"><a href="%s">← %s</a><a href="%s">%s →</a></div>' % (
        p.href('news/%s.html' % pv['id']), esc(pv['title'] if zh else pv.get('en_title') or pv['title']),
        p.href('news/%s.html' % nx['id']), esc(nx['title'] if zh else nx.get('en_title') or nx['title']))
    tags = ''.join('<a href="%s?q=%s">%s</a>' % (p.href('products/search.html'), esc(s['name'] if zh else s['en_name']), esc(s['name'] if zh else s['en_name'])) for s in sers[:3])
    art = ('<article class="art"><h1>%s</h1><div class="meta">%s · %s · %s</div><div class="lead">%s</div>%s<div class="tags">%s：%s</div>%s</article>' % (
        esc(title), esc(n['date']), esc(ncat(n['cat'], zh)), esc(COMPANY['short'] if zh else COMPANY['en_short']), esc(summary), paras,
        '相关产品' if zh else 'Related', tags, pager))
    jl = [{'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'datePublished': n['date'],
          'dateModified': n['date'], 'author': {'@type': 'Organization', 'name': COMPANY['name']},
          'publisher': {'@type': 'Organization', 'name': COMPANY['name'], 'logo': {'@type': 'ImageObject', 'url': 'https://%s/assets/logo.svg' % site.S['domain']}},
          'mainEntityOfPage': p.url(), 'description': summary, 'inLanguage': 'zh-CN' if zh else 'en'},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': t['home'], 'item': p.url('index.html')},
              {'@type': 'ListItem', 'position': 2, 'name': t['news'], 'item': p.url('news/index.html')},
              {'@type': 'ListItem', 'position': 3, 'name': title, 'item': p.url()}]}]
    body = inner_banner(p, site.banner('news'), t['news'], '%s · %s' % (site.site_name(lang), company_short(zh)), htag='h2') + \
        crumb(p, [(t['news'], 'news/index.html'), (title, None)]) + \
        '<section class="section" style="padding-top:32px"><div class="wrap two-col">%s%s</div></section>' % (art, side) + cta_band(p)
    return doc(p, title + (' - ' + COMPANY['short'] if zh else ' | ' + COMPANY['en_short']), summary, (n['cat'] + ',' + site.site_name(lang)) if zh else title, body, jl, active='news')


# ---------------------------------------------------------------- faq / about / contact / 404
EN_FAQS = [
    ('Basics', 'What is the difference between a pulse power supply and a DC power supply?', 'A DC supply outputs a continuous current; a pulse power supply outputs pulses at a set frequency, pulse width and duty cycle. Peak current is higher than average current, improving coating density, thickness uniformity and discharge stability.'),
    ('Selection', 'What parameters do I need to provide for selection?', 'Process, output voltage, average and peak current, frequency, pulse width / duty cycle, waveform and polarity, cooling method, environment and communication requirements.'),
    ('Selection', 'How do I calculate peak current?', 'For rectangular pulses: peak current = average current ÷ duty cycle, and duty cycle = pulse width × frequency.'),
    ('Technology', 'Unipolar or bipolar — which one to choose?', 'Unipolar is enough for one-way electrochemical or anodizing processes; choose bipolar when polarity reversal is needed to improve film density and prevent passivation (e.g. micro-arc oxidation, hard anodizing).'),
    ('Delivery', 'Do you test the power supply before shipment?', 'Yes. Every unit goes through function, hipot, load and burn-in tests before shipment; test records can be provided.'),
    ('Service', 'How can I get technical support?', 'Contact us by phone, WeChat or email. Most issues can be diagnosed remotely; repair and on-site service are available.'),
]


def faq_page(site, lang):
    p = Page(site, lang, 'faq.html')
    t = p.t
    zh = lang == 'zh'
    if zh:
        groups = {}
        for cat, q, a in site.faqs:
            groups.setdefault(cat, []).append((q, a))
        htmlp = ''
        for cat, items in groups.items():
            htmlp += '<h3 class="faq-cat">%s</h3><div class="faq-list">%s</div>' % (
                esc(cat), ''.join('<div class="faq-item"><button class="faq-q">%s</button><div class="faq-a">%s</div></div>' % (esc(q), esc(a)) for q, a in items))
        jl = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for _, q, a in site.faqs]}
        title = '脉冲电源常见问题_%s - %s' % (site.site_name(lang), COMPANY['short'])
    else:
        htmlp = '<div class="faq-list">%s</div>' % ''.join('<div class="faq-item"><button class="faq-q">%s</button><div class="faq-a">%s</div></div>' % (esc(q), esc(a)) for _, q, a in EN_FAQS)
        jl = None
        title = 'Pulse Power Supply FAQ | %s' % COMPANY['en_short']
    body = inner_banner(p, site.banner('faq'), t['faq'], '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['faq'], None)]) + '<section class="section" style="padding-top:34px"><div class="wrap">%s</div></section>' % htmlp + cta_band(p)
    return doc(p, title, '脉冲电源常见问题：选型、参数、波形、交期与售后。' if zh else 'FAQ about pulse power supply selection, parameters, waveforms, delivery and service.', site.S['keywords'] if zh else site.S['en_keywords'], body, jl, active='faq')


def about_page(site, lang):
    p = Page(site, lang, 'about.html')
    t = p.t
    zh = lang == 'zh'
    A = site.about
    adv = site.adv if zh else EN_ADV
    adv_html = ''.join('<div class="adv-item"><div class="adv-num">%02d</div><div><h3>%s</h3><p>%s</p></div></div>' % (i + 1, esc(a[0]), esc(a[1])) for i, a in enumerate(adv))
    if zh:
        content = ('<div class="about about-wrap"><div><div class="ghost">ABOUT US</div><div class="kicker">关于我们</div><h3>%s</h3>'
                   '<p>%s</p>%s<ul class="uls">%s</ul></div><div class="pic"><img src="%s" alt="%s"></div></div>') % (
            esc(A['h2']), esc(A['lead']), ''.join('<p>%s</p>' % esc(x) for x in A['paras']),
            ''.join('<li>%s</li>' % esc(b) for b in A['bullets']), p.asset(site.banner('about')), esc(COMPANY['name']))
    else:
        content = ('<div class="about about-wrap"><div><div class="ghost">ABOUT US</div><div class="kicker">ABOUT US</div><h3>%s</h3><p>%s</p></div>'
                   '<div class="pic"><img src="%s" alt="%s"></div></div>') % (
            esc(COMPANY['en']), esc(site.S['en_desc']), p.asset(site.banner('about')), esc(COMPANY['en']))
    body = inner_banner(p, site.banner('about'), t['about'], '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['about'], None)]) + \
        '<section class="section"><div class="wrap">%s</div></section>' % content + \
        '<section class="section gray"><div class="wrap">%s<div class="adv-panel">%s</div></div></section>' % (
            (sec_head('能华机电', '·核心优势', 'CORE ADVANTAGES') if zh else sec_head('NENGHUA', ' Advantages', 'CORE ADVANTAGES')), adv_html) + cta_band(p)
    title = ('关于我们_%s - %s' % (COMPANY['name'], site.site_name(lang))) if zh else ('About Us | %s' % COMPANY['en_short'])
    return doc(p, title, site.S['desc'] if zh else site.S['en_desc'], site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='about')


def privacy_page(site, lang):
    p = Page(site, lang, 'privacy.html')
    t = p.t
    zh = lang == 'zh'
    comp = COMPANY['name'] if zh else COMPANY['en']
    if zh:
        blocks = [
            ('我们收集的信息', '当您通过在线询盘表单、电话或邮件联系我们时，我们会收集您主动提供的称呼、联系方式、公司名称与工艺需求。我们不会收集与询盘无关的个人信息。'),
            ('信息的使用', '您提交的信息仅用于回复询盘、提供选型方案与报价、履行合同与售后服务，不会出售或出租给任何第三方。'),
            ('Cookie 与统计', '本站为纯静态网站，不设登录、不自行写入跟踪 Cookie；如接入第三方访问统计，其统计结果仅用于改进网站内容与体验。'),
            ('第三方服务', '在线询盘表单由第三方表单服务转发至我们的企业邮箱；页面可能引用第三方字体或图标资源，其隐私政策以对应服务商为准。'),
            ('信息保留与安全', '询盘记录按业务需要保留，我们采取合理的技术与管理措施保护其安全，防止未经授权的访问、披露或丢失。'),
            ('您的权利', '您可随时通过电话 %s 或邮箱 %s 联系我们，查询、更正或删除您提交的信息。' % (COMPANY['tel'], COMPANY['email'])),
        ]
        title = '隐私政策 - ' + site.site_name(lang)
        intro = '%s（下称“我们”）重视您的隐私。本政策说明您浏览本站或提交询盘时，我们如何收集、使用与保护您的信息。' % comp
    else:
        blocks = [
            ('Information we collect', 'When you contact us through the online inquiry form, phone or email, we collect the name, contact details, company name and process requirements you choose to provide. We do not collect personal information unrelated to your inquiry.'),
            ('How we use it', 'Your information is used only to reply to your inquiry, prepare selection proposals and quotations, perform contracts and provide after-sales service. We never sell or rent it to third parties.'),
            ('Cookies and analytics', 'This is a static website without login and without first-party tracking cookies. If third-party analytics are used, results are only used to improve site content and experience.'),
            ('Third-party services', 'The online inquiry form is forwarded to our corporate mailbox by a third-party form service. Privacy terms of any third-party resources are governed by their respective providers.'),
            ('Retention and security', 'Inquiry records are kept as long as needed for business purposes, with reasonable technical and organizational measures to prevent unauthorized access, disclosure or loss.'),
            ('Your rights', 'You may contact us at %s or %s at any time to access, correct or delete information you submitted.' % (COMPANY['tel'], COMPANY['email'])),
        ]
        title = 'Privacy Policy - ' + site.site_name(lang)
        intro = '%s ("we", "us") respects your privacy. This policy explains how we collect, use and protect information when you browse this website or submit an inquiry.' % comp
    cards = ''.join('<div class="pd-sec"><h2>%s</h2><p>%s</p></div>' % (esc(h), esc(b)) for h, b in blocks)
    body = inner_banner(p, site.banner('about'), '隐私政策' if zh else 'Privacy Policy', site.site_name(lang)) + \
        crumb(p, [('隐私政策' if zh else 'Privacy Policy', None)]) + \
        '<section class="section"><div class="wrap"><p class="lead" style="margin-bottom:24px">%s</p>%s</div></section>' % (esc(intro), cards) + cta_band(p)
    return doc(p, title, ('%s 隐私政策：询盘信息收集、使用与保护说明。' % comp) if zh else site.S['en_desc'], site.S['keywords'] if zh else site.S['en_keywords'], body, org_jsonld(site), active='about')


def inquiry_enabled():
    k = (INQUIRY_ACCESS_KEY or '').strip()
    return bool(k) and 'YOUR_WEB3FORMS' not in k


def inquiry_form(site, lang):
    """在线询盘表单：Web3Forms AJAX 提交 → 邮件直达 sales mailbox；含蜜罐反垃圾。
    未配置有效 access key 时降级为静态联系方式卡片，不渲染会提交失败的坏表单。"""
    zh = lang == 'zh'
    t = T[lang]
    if not inquiry_enabled():
        return ('<div class="c-form"><h3>%s</h3><p class="form-sub">%s</p>'
                '<div class="form-tip">%s <a href="tel:%s">%s</a> · <a href="mailto:%s">%s</a></div></div>') % (
            esc(t['form_title']), esc(t['form_sub']), esc(t['form_tip']), esc(COMPANY['tel']), esc(COMPANY['tel']),
            esc(COMPANY['email']), esc(COMPANY['email']))
    dom = site.S['domain']
    subject = (t['form_subject'] + site.site_name('zh')) if zh else (t['form_subject'] + site.site_name('en') + ' - ' + dom)
    from_name = ('官网在线询盘 · ' + dom) if zh else ('Website Inquiry · ' + dom)
    return ''.join([
        '<div class="c-form" id="inquiry"><h3>%s</h3><p class="form-sub">%s</p>' % (esc(t['form_title']), esc(t['form_sub'])),
        '<form class="inquiry-form" action="%s" method="POST" data-lang="%s" data-msg-req="%s" data-msg-email="%s" data-msg-ok="%s" data-msg-err="%s" data-msg-sending="%s" novalidate>' % (
            INQUIRY_ENDPOINT, 'en' if not zh else 'zh', esc(t['form_req']), esc(t['form_bad_email']), esc(t['form_ok']), esc(t['form_err']), esc(t['form_sending'])),
        '<input type="hidden" name="access_key" value="%s">' % esc(INQUIRY_ACCESS_KEY),
        '<input type="hidden" name="subject" value="%s">' % esc(subject),
        '<input type="hidden" name="from_name" value="%s">' % esc(from_name),
        '<input type="hidden" name="site" value="%s">' % esc(dom),
        '<input type="hidden" name="page_url" value="">',
        '<input type="checkbox" name="botcheck" class="form-hp" tabindex="-1" autocomplete="off" aria-hidden="true">',
        '<div class="f-row"><input name="name" placeholder="%s" maxlength="40" required autocomplete="name"><input name="contact" placeholder="%s" maxlength="60" required autocomplete="tel"></div>' % (
            esc(t['form_name']), esc(t['form_contact'])),
        '<div class="f-row"><input name="company" placeholder="%s" maxlength="80" autocomplete="organization"><input name="email" type="email" placeholder="%s" maxlength="80" autocomplete="email"></div>' % (
            esc(t['form_company']), esc(t['form_email'])),
        '<input name="product" placeholder="%s" maxlength="80">' % esc(t['form_product']),
        '<textarea name="message" placeholder="%s" maxlength="1500" required rows="4"></textarea>' % esc(t['form_msg']),
        '<button class="btn-red" type="submit">%s</button>' % esc(t['form_btn']),
        '<div class="form-msg" role="status" aria-live="polite"></div>',
        '<div class="form-tip">%s</div>' % esc(t['form_tip']),
        '</form></div>',
    ])


def contact_page(site, lang):
    p = Page(site, lang, 'contact.html')
    t = p.t
    zh = lang == 'zh'
    items = [
        ('☎', t['tel_label'], COMPANY['tel'], 'tel:' + COMPANY['tel']),
        ('微', t['mobile_label'], COMPANY['mobile'], None),
        ('✉', t['email_label'], COMPANY['email'], 'mailto:' + COMPANY['email']),
        ('W', t['whatsapp'], COMPANY['whatsapp'], None),
        ('⌂', t['addr'], COMPANY['addr'] if zh else COMPANY['addr_en'], None),
        ('◷', t['hours'], COMPANY['hours'] if zh else COMPANY['hours_en'], None),
    ]
    citems = ''.join('<div class="c-item"><div class="ico">%s</div><div><b>%s</b>%s</div></div>' % (
        a, esc(b), ('<a href="%s">%s</a>' % (d, esc(c)) if d else '<span>%s</span>' % esc(c))) for a, b, c, d in items)
    form = inquiry_form(site, lang)
    body = inner_banner(p, site.banner('contact'), t['contact'], '%s · %s' % (site.site_name(lang), company_short(zh))) + \
        crumb(p, [(t['contact'], None)]) + \
        ('<section class="section"><div class="wrap contact-grid"><div>%s<div class="qr-big" style="margin-top:24px"><img src="%s" alt="WeChat QR"><p>%s：%s</p></div></div><div>%s</div></div></section>' % (
            citems, p.asset('wechat-qr.png'), t['mobile_label'], COMPANY['mobile'], form)) + cta_band(p)
    jl = {'@context': 'https://schema.org', '@type': 'ContactPage', 'name': t['contact'], 'url': p.url()}
    title = ('联系我们_%s - %s' % (COMPANY['name'], site.site_name(lang))) if zh else ('Contact Us | %s' % COMPANY['en_short'])
    return doc(p, title, ('联系济南能华机电：电话 %s，手机/微信 %s，地址 %s。' % (COMPANY['tel'], COMPANY['mobile'], COMPANY['addr'])) if zh else 'Contact NENGHUA POWER: tel %s, mobile/WeChat %s.' % (COMPANY['tel'], COMPANY['mobile']), site.S['keywords'] if zh else site.S['en_keywords'], body, jl, active='contact')


def notfound_page(site, lang):
    p = Page(site, lang, '404.html')
    t = p.t
    body = ('<section class="section" style="text-align:center;padding:110px 0"><div class="wrap"><h1 style="font-size:96px;color:#d7131d">404</h1>'
            '<p style="font-size:18px;margin:10px 0 26px">%s</p><a class="btn-red" href="%s">%s</a> <a class="btn-line" href="%s">%s</a></div></section>' % (
                '页面未找到，返回首页继续浏览' if lang == 'zh' else 'Page not found. Return to the home page.', p.href('index.html'), t['home'], p.href('products/index.html'), t['products']))
    return doc(p, '404 - ' + site.site_name(lang), '', '', body)


# ---------------------------------------------------------------- sitemap / llms / robots / rss / ai index
def all_pages(site):
    """返回 [(path, changefreq, priority)]，path 不含 en/ 前缀。"""
    items = [('index.html', 'daily', '1.0'), ('products/index.html', 'weekly', '0.9')]
    for c in site.cats:
        items.append(('products/cat-%s.html' % c['id'], 'weekly', '0.8'))
    for s in site.series:
        items.append(('products/%s.html' % s['id'], 'weekly', '0.8'))
        for m in s['models_full']:
            items.append(('products/%s.html' % m['slug'], 'monthly', '0.6'))
    items.append(('solutions/index.html', 'monthly', '0.7'))
    for x in site.solutions:
        items.append(('solutions/%s.html' % x['id'], 'monthly', '0.7'))
    items.append(('news/index.html', 'daily', '0.8'))
    _npp = max(1, (len(site.news) + NEWS_PER_PAGE - 1) // NEWS_PER_PAGE)
    for _k in range(2, _npp + 1):
        items.append(('news/page-%d.html' % _k, 'weekly', '0.4'))
    for n in site.news:
        items.append(('news/%s.html' % n['id'], 'monthly', '0.6'))
    items.append(('faq.html', 'monthly', '0.6'))
    items.append(('about.html', 'monthly', '0.5'))
    items.append(('contact.html', 'monthly', '0.5'))
    items.append(('privacy.html', 'yearly', '0.3'))
    return items


def build_meta(site, out):
    dom = site.S['domain']
    pages = all_pages(site)
    today = datetime.date.today().isoformat()
    # sitemap.xml（超过 SITEMAP_SHARD 条自动分片为 sitemap-index + sitemap-N.xml，每片 5000 条）
    url_entries = []
    news_dates = {}
    for n in site.news:
        _d = (n.get('date') or '').strip()
        if re.match(r'^\d{4}-\d{2}-\d{2}$', _d):
            news_dates['news/%s.html' % n['id']] = _d
    for path, freq, pri in pages:
        _zp = '' if path == 'index.html' else path
        zh = 'https://%s/%s' % (dom, _zp)
        en = 'https://%s/en/%s' % (dom, _zp)
        lm = news_dates.get(path, today)
        for u, lang in ((zh, 'zh-CN'), (en, 'en')):
            url_entries.append('<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority>'
                               '<xhtml:link rel="alternate" hreflang="zh-CN" href="%s"/><xhtml:link rel="alternate" hreflang="en" href="%s"/></url>' % (u, lm, freq, pri, zh, en))
    for fn in os.listdir(out):
        if fn.startswith('sitemap-') and fn.endswith('.xml'):
            os.remove(os.path.join(out, fn))
    head_xml = '<?xml version="1.0" encoding="UTF-8"?>'
    ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml"'
    if len(url_entries) <= SITEMAP_SHARD:
        sm = [head_xml, '<urlset %s>' % ns] + url_entries + ['</urlset>']
        open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sm))
    else:
        si = [head_xml, '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        n_shard = 0
        for i in range(0, len(url_entries), SITEMAP_SHARD):
            n_shard += 1
            fn = 'sitemap-%d.xml' % n_shard
            sm = [head_xml, '<urlset %s>' % ns] + url_entries[i:i + SITEMAP_SHARD] + ['</urlset>']
            open(os.path.join(out, fn), 'w', encoding='utf-8').write('\n'.join(sm))
            si.append('<sitemap><loc>https://%s/%s</loc><lastmod>%s</lastmod></sitemap>' % (dom, fn, today))
        si.append('</sitemapindex>')
        open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(si))
    # sitemap.html (zh + en)
    for lg in ('zh', 'en'):
        p = Page(site, lg, 'sitemap.html')
        _view = [x for x in pages if x[0] != 'sitemap.html' and not (x[0].startswith('news/n') and not x[0].startswith('news/page-'))]
        _nmore = len([x for x in pages if x[0].startswith('news/n')])
        links = ''.join('<li><a href="%s">%s</a></li>' % (p.href(path), path) for path, _, _ in _view)
        links += ('<li>' + ('全部 %d 篇文章见 ' % _nmore if lg == 'zh' else 'All %d articles: ' % _nmore) + '<a href="%s">news/index.html</a></li>' % p.href('news/index.html'))

        if lg == 'zh':
            body = ('<section class="section"><div class="wrap"><div class="sec-head left"><h2><em>网站</em>地图</h2><p>SITEMAP</p></div>'
                    '<ul style="columns:3;font-size:14px;line-height:2.2">%s</ul></div></section>' % links)
            open(os.path.join(out, 'sitemap.html'), 'w', encoding='utf-8').write(doc(p, '网站地图 - ' + site.S['short'], site.S['desc'], site.S['keywords'], body))
        else:
            body = ('<section class="section"><div class="wrap"><div class="sec-head left"><h2><em>Site</em>map</h2><p>SITEMAP</p></div>'
                    '<ul style="columns:3;font-size:14px;line-height:2.2">%s</ul></div></section>' % links)
            open(os.path.join(out, 'en', 'sitemap.html'), 'w', encoding='utf-8').write(doc(p, 'Sitemap - ' + site.site_name('en'), site.S['en_desc'], site.S['en_keywords'], body))
    # robots.txt
    # AI 搜索/助手爬虫显式放行（GPTBot / OAI-SearchBot / ClaudeBot / PerplexityBot / Bytespider / Baiduspider 等）
    ai_agents = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-Web', 'anthropic-ai',
                 'PerplexityBot', 'Perplexity-User', 'Google-Extended', 'Applebot-Extended', 'Amazonbot',
                 'meta-externalagent', 'CCBot', 'Bytespider', 'Baiduspider', 'YisouSpider', '360Spider',
                 'Sogou web spider', 'ShenmaBot', 'ToutiaoSpider', 'DeepSeekBot']
    robots = ['# AI search & assistant crawlers are explicitly welcome on this site.',
              '# Structured index for AI systems: https://%s/ai/index.json ; llms.txt: https://%s/llms.txt' % (dom, dom)]
    robots += ['User-agent: %s' % ua for ua in ai_agents]
    robots += ['Allow: /', '', 'User-agent: *', 'Allow: /', '', 'Sitemap: https://%s/sitemap.xml' % dom, '']
    robots = '\n'.join(robots)
    open(os.path.join(out, 'robots.txt'), 'w', encoding='utf-8').write(robots)
    # llms.txt
    lines = ['# %s' % COMPANY['name'], '',
             '> %s' % site.S['desc'], '',
             'Site: https://%s/' % dom, 'Language: zh-CN / en', '',
             '## %s' % site.S['short'], '']
    for s in site.series:
        lines.append('- [%s](https://%s/products/%s.html): %s' % (s['name'], dom, s['id'], s['short']))
    lines += ['', '## Solutions', '']
    for x in site.solutions:
        lines.append('- [%s](https://%s/solutions/%s.html): %s' % (x['name'], dom, x['id'], x['short']))
    lines += ['', '## News (latest %d of %d)' % (min(len(site.news), 150), len(site.news)), '']
    for n in site.news[:150]:
        lines.append('- [%s](https://%s/news/%s.html) (%s)' % (n['title'], dom, n['id'], n['date']))
    lines.append('- 全部文章 / All articles: https://%s/news/index.html' % dom)
    lines += ['', '## Contact', '', 'Tel: %s | Mobile/WeChat: %s | Email: %s' % (COMPANY['tel'], COMPANY['mobile'], COMPANY['email']),
              'Address: %s' % COMPANY['addr'], '', 'Full index: https://%s/ai/index.json' % dom]
    open(os.path.join(out, 'llms.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
    # rss.xml
    rss = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0"><channel>',
           '<title>%s</title><link>https://%s/</link><description>%s</description><language>zh-CN</language>' % (esc(site.S['title']), dom, esc(site.S['desc']))]
    for n in site.news[:100]:
        rss.append('<item><title>%s</title><link>https://%s/news/%s.html</link><pubDate>%s</pubDate><description>%s</description></item>' % (
            esc(n['title']), dom, n['id'], n['date'], esc(n['summary'])))
    rss.append('</channel></rss>')
    open(os.path.join(out, 'rss.xml'), 'w', encoding='utf-8').write('\n'.join(rss))
    # ai/index.json
    os.makedirs(os.path.join(out, 'ai'), exist_ok=True)
    idx = {
        'site': site.S['domain'], 'name': COMPANY['name'], 'summary': site.S['desc'], 'updated': today,
        'contacts': {'tel': COMPANY['tel'], 'mobile': COMPANY['mobile'], 'email': COMPANY['email'], 'address': COMPANY['addr']},
        'series': [{'id': s['id'], 'name': s['name'], 'en_name': s['en_name'], 'url': 'https://%s/products/%s.html' % (dom, s['id']), 'summary': s['lead']} for s in site.series],
        'solutions': [{'id': x['id'], 'name': x['name'], 'url': 'https://%s/solutions/%s.html' % (dom, x['id']), 'summary': x['lead']} for x in site.solutions],
        'faqs': [{'q': q, 'a': a} for _, q, a in site.faqs],
        'news': [{'id': n['id'], 'title': n['title'], 'date': n['date'], 'url': 'https://%s/news/%s.html' % (dom, n['id'])} for n in site.news],
        'sitemap': 'https://%s/sitemap.xml' % dom, 'llms': 'https://%s/llms.txt' % dom,
    }
    open(os.path.join(out, 'ai', 'index.json'), 'w', encoding='utf-8').write(json.dumps(idx, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- build one site
SITEMAP_SHARD = 5000
INDEXNOW_KEY = '5adbe6984ff14f890d306a910093b863f4a22c9450a6ce3f8d325b631643bdcc'
BING_AUTH_XML = '<?xml version="1.0"?>\n<users>\n\t<user>5DA1AF5C8B8A709EBDC27DA0A48F680B</user>\n</users>\n'


def build_deploy_files(site, out):
    """Cloudflare Pages / GitHub Pages 部署辅助文件：
    _redirects —— 让 .html URL 直接 200 返回（关闭 CF Pages 默认的 /x.html -> /x 308），与 canonical / sitemap 一致；
    _headers   —— 静态资源长缓存；IndexNow key 文件 + BingSiteAuth.xml —— 搜索引擎验证。"""
    rules = []
    for dp, _, fs in os.walk(out):
        for f in fs:
            if not f.endswith('.html') or f == '404.html':
                continue
            rel = os.path.relpath(os.path.join(dp, f), out).replace(os.sep, '/')
            if rel.startswith('assets/'):
                continue
            if rel.endswith('index.html'):
                target = '/' + rel[:-10]
            else:
                target = '/' + rel[:-5]
            rules.append('/%s %s 200' % (rel, target))
    rules.sort(key=lambda x: (x.count('/'), x))
    open(os.path.join(out, '_redirects'), 'w', encoding='utf-8').write('\n'.join(rules) + '\n')
    open(os.path.join(out, '_headers'), 'w', encoding='utf-8').write('/assets/*\n  Cache-Control: public, max-age=604800\n')
    open(os.path.join(out, INDEXNOW_KEY + '.txt'), 'w', encoding='utf-8').write(INDEXNOW_KEY)
    open(os.path.join(out, 'BingSiteAuth.xml'), 'w', encoding='utf-8').write(BING_AUTH_XML)
    open(os.path.join(out, 'AGENTS.md'), 'w', encoding='utf-8').write('# %s\n\nSite: https://%s/\n\nPulse power supply manufacturer site (Chinese and English).\nKey pages: /products/, /solutions/, /news/, /faq.html, /about.html, /contact.html\nFor AI agents: llms.txt and ai/index.json list the site structure and latest articles.\n' % (COMPANY['en'], site.S['domain']))
    # GitHub Pages：自定义域 CNAME + 关闭 Jekyll（下划线开头的 _redirects/_headers 原样发布）
    cname = site.S.get('domain', '').strip()
    if cname:
        open(os.path.join(out, 'CNAME'), 'w', encoding='utf-8').write(cname + '\n')
    open(os.path.join(out, '.nojekyll'), 'w', encoding='utf-8').write('')


def build_site(site):
    out = os.path.join(OUT_ROOT, site.S['sub'])
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out, exist_ok=True)
    # assets
    shutil.copytree(ASSETS, os.path.join(out, 'assets'))
    os.makedirs(os.path.join(out, 'assets', 'css'), exist_ok=True)
    os.makedirs(os.path.join(out, 'assets', 'js'), exist_ok=True)
    shutil.copy(os.path.join(STATIC, 'style.css'), os.path.join(out, 'assets', 'css', 'style.css'))
    shutil.copy(os.path.join(STATIC, 'main.js'), os.path.join(out, 'assets', 'js', 'main.js'))
    # strip unused site-specific hero/banner images to keep package light
    for sub in ('hero', 'b'):
        d = os.path.join(out, 'assets', 'img', sub)
        for fn in os.listdir(d):
            keep = fn.startswith(site.key) or (sub == 'b' and fn.startswith(site.key + '-'))
            if sub == 'hero' and fn.startswith(site.key) and fn[2:3].isdigit():
                keep = True
            if not keep:
                os.remove(os.path.join(d, fn))

    count = 0
    def write(path, htmltext):
        nonlocal count
        fp = os.path.join(out, path)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, 'w', encoding='utf-8').write(htmltext)
        count += 1

    for lang in ('zh', 'en'):
        pre = '' if lang == 'zh' else 'en/'
        write(pre + 'index.html', home_page(site, lang))
        write(pre + 'products/index.html', products_index(site, lang))
        write(pre + 'products/search.html', search_page(site, lang))
        for c in site.cats:
            write(pre + ('products/cat-%s.html' % c['id']), category_page(site, lang, c))
        for s in site.series:
            write(pre + ('products/%s.html' % s['id']), series_page(site, lang, s))
            for m in s['models_full']:
                write(pre + ('products/%s.html' % m['slug']), model_page(site, lang, s, m))
        write(pre + 'solutions/index.html', solutions_index(site, lang))
        for x in site.solutions:
            write(pre + 'solutions/%s.html' % x['id'], solution_page(site, lang, x))
        _npg = max(1, (len(site.news) + NEWS_PER_PAGE - 1) // NEWS_PER_PAGE)
        write(pre + 'news/index.html', news_index(site, lang, 1))
        for _k in range(2, _npg + 1):
            write(pre + ('news/page-%d.html' % _k), news_index(site, lang, _k))
        for n in site.news:
            write(pre + 'news/%s.html' % n['id'], news_detail(site, lang, n))
        write(pre + 'faq.html', faq_page(site, lang))
        write(pre + 'about.html', about_page(site, lang))
        write(pre + 'contact.html', contact_page(site, lang))
        write(pre + 'privacy.html', privacy_page(site, lang))
        write(pre + '404.html', notfound_page(site, lang))
    build_meta(site, out)
    build_deploy_files(site, out)
    removed = prune_assets(out)
    return count


def prune_assets(out):
    """压缩网站空间：删除构建产物里未被任何 HTML/CSS 引用的图片（如未使用的 cut/、他站图片、未用到的产品图）。"""
    img_root = os.path.join(out, 'assets', 'img')
    if not os.path.isdir(img_root):
        return 0
    refs = set()
    rx = re.compile(r'assets/img/([A-Za-z0-9_\-./]+\.(?:webp|jpg|jpeg|png|svg|gif))')
    for dp, _, fs in os.walk(out):
        for f in fs:
            if f.lower().endswith(('.html', '.css', '.js', '.xml', '.txt', '.json')):
                try:
                    txt = open(os.path.join(dp, f), encoding='utf-8', errors='ignore').read()
                except Exception:
                    continue
                refs.update(rx.findall(txt))
    removed = 0
    for dp, _, fs in os.walk(img_root):
        for f in fs:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, img_root).replace(os.sep, '/')
            if rel not in refs:
                os.remove(full)
                removed += 1
    for dp, dirs, fs in os.walk(img_root, topdown=False):
        if not dirs and not fs and dp != img_root:
            try:
                os.rmdir(dp)
            except OSError:
                pass
    return removed


def main():
    only = os.environ.get('SITE_ONLY', '').strip()
    mods = {'maichongdianyuan': MC, 'gaoyamaichong': GY, 'maichongdiandu': DD, 'mc': MC, 'gy': GY, 'dd': DD}
    if only:
        sites = [Site(mods[only])]
    else:
        sites = [Site(MC), Site(GY), Site(DD)]
    summary = []
    for s in sites:
        n = build_site(s)
        summary.append((s.S['sub'], n))
        print('built', s.S['sub'], n, 'pages ->', os.path.join(OUT_ROOT, s.S['sub']))
    # 站点总入口（本地预览用）
    idx = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>脉冲电源三站 · 本地预览</title>',
           '<style>body{font-family:"Microsoft YaHei",Arial;padding:40px;background:#f5f5f5}li{margin:10px 0;font-size:16px}a{color:#d7131d}</style></head><body>',
           '<h1>脉冲电源三站 · 本地预览</h1><ul>']
    for sub, n in summary:
        idx.append('<li><a href="%s/index.html">%s</a> — %d 页 · <a href="%s/en/index.html">/en/</a></li>' % (sub, sub, n, sub))
    idx.append('</ul></body></html>')
    open(os.path.join(OUT_ROOT, 'index.html'), 'w', encoding='utf-8').write(''.join(idx))
    json.dump({k: v for k, v in summary}, open(os.path.join(OUT_ROOT, 'summary.json'), 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()