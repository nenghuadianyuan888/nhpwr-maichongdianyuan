# -*- coding: utf-8 -*-
"""自动扩词：核心产品词 × 需求意图（选型/参数/价格/厂家/应用/故障/维护…）× 应用场景/地区

产出长尾关键词池，落盘到 data/keywords_<key>.json：
  {"updated": "YYYY-MM-DD",
   "items": [{"kw": "...", "cat": "选型指南|技术文章|行业应用", "angle": "select|param|apply|...",
              "si": 3, "sid": "bp", "fi": 1, "status": "pending|used|skipped",
              "created": "YYYY-MM-DD", "used_date": "", "id": ""}]}

每日文章生成器（daily_gen.generate）在出稿前调用 expand()：pending 词不足阈值时自动补词，
再按分类轮转取用 pending 词出稿；出稿后标记 used。词池耗尽时 continue 追加新组合。

CLI：
  python3 keyword_expand.py --site mc --expand --date 2027-01-01
  python3 keyword_expand.py --site mc --stats
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from daily_content import MC_SCENARIOS, GY_SCENARIOS, DD_SCENARIOS  # noqa: E402
from data.series_lib import SERIES_LIB  # noqa: E402

SCEN = {'mc': MC_SCENARIOS, 'gy': GY_SCENARIOS, 'dd': DD_SCENARIOS}

# ---------------------------------------------------------------- 种子产品词（每站）
CORES = {
    'mc': ['脉冲电源', '高频脉冲电源', '双极性脉冲电源', '可编程脉冲电源', '单脉冲电源', '脉冲直流电源',
           '脉冲稳压电源', '脉冲开关电源', '大功率脉冲电源', '窄脉冲电源', '微秒脉冲电源', '方波脉冲电源',
           '脉冲电源柜', '多段脉冲电源'],
    'gy': ['高压脉冲电源', '高压脉冲发生器', '高压双极性脉冲电源', '固态高压脉冲电源', '高压方波脉冲电源',
           '高压微秒脉冲电源', '高压脉冲调制电源', '大功率高压脉冲电源', '高压纳秒脉冲电源', 'Marx 高压脉冲电源'],
    'dd': ['脉冲电镀电源', '高频脉冲电镀电源', '双脉冲电镀电源', '双极性脉冲电镀电源', '换向脉冲电镀电源',
           '电镀脉冲电源', '脉冲电镀整流器', '硬质阳极氧化脉冲电源', '微弧氧化脉冲电源', '脉冲电镀设备'],
}

# ---------------------------------------------------------------- 需求意图（后缀 → 分类 → 对应文章角度）
INTENTS = [
    ('选型', '选型指南', 'select'), ('怎么选', '选型指南', 'select'), ('选型指南', '选型指南', 'select'),
    ('选型清单', '选型指南', 'select'), ('推荐', '选型指南', 'select'),
    ('价格', '选型指南', 'spec'), ('多少钱', '选型指南', 'spec'), ('报价', '选型指南', 'spec'),
    ('价格表', '选型指南', 'spec'), ('厂家', '选型指南', 'spec'), ('生产厂家', '选型指南', 'spec'),
    ('哪家好', '选型指南', 'spec'), ('品牌', '选型指南', 'spec'), ('定制', '选型指南', 'spec'),
    ('验收', '选型指南', 'spec'), ('扩容', '选型指南', 'expand'),
    ('技术参数', '选型指南', 'param'), ('参数', '技术文章', 'param'), ('工作原理', '技术文章', 'param'),
    ('原理', '技术文章', 'param'), ('作用', '技术文章', 'param'), ('波形', '技术文章', 'wave'),
    ('调试', '技术文章', 'trouble'), ('故障', '技术文章', 'trouble'), ('维修', '技术文章', 'trouble'),
    ('常见问题', '技术文章', 'trouble'), ('保养', '技术文章', 'maint'), ('维护', '技术文章', 'maint'),
    ('说明书', '技术文章', 'maint'), ('接线', '技术文章', 'comm'), ('通讯', '技术文章', 'comm'),
    ('PLC', '技术文章', 'comm'), ('区别', '技术文章', 'compare'), ('对比', '技术文章', 'compare'),
    ('安全', '技术文章', 'safety'),
    ('应用', '行业应用', 'apply'), ('案例', '行业应用', 'apply'), ('节能', '行业应用', 'energy'),
    ('好处', '行业应用', 'energy'),
]

# 地区/产地修饰（可选前缀）
REGIONS = ['', '国产', '济南', '山东']

# 场景组合模板：(模板, 分类, 角度)
SCENE_TF = [
    ('{sc}{core}', '行业应用', 'apply'),
    ('{sc}用{core}', '选型指南', 'select'),
    ('{core}在{sc}中的应用', '行业应用', 'apply'),
    ('{sc}{core}选型', '选型指南', 'select'),
    ('{sc}{core}价格', '选型指南', 'spec'),
    ('{sc}{core}参数', '技术文章', 'param'),
    ('{sc}{core}案例', '行业应用', 'apply'),
    ('{sc}用{core}怎么样', '选型指南', 'select'),
]

# 关键词文章标题模板（不含重复的疑问词，适配任意名词性关键词）
KW_TITLES = {
    '选型指南': [
        '{kw}：{sc}工况下的{p}核算与{code}系列选型要点',
        '{kw}：从{sc}工况表到{p}的选型清单',
        '{kw}选型要点：{sc}项目的{p}与{code}系列对照',
    ],
    '技术文章': [
        '{kw}：{sc}现场{p}的设置与调试要点',
        '{kw}解析：{sc}应用中的{p}、波形与保护',
        '{kw}：{sc}中的{p}与常见问题处理',
    ],
    '行业应用': [
        '{kw}：{code}系列在{sc}中的应用与配置',
        '{kw}：{sc}的工艺、节拍与验收要点',
        '{kw}：{sc}落地中的{p}与运行经验',
    ],
}

DEFAULT_TARGET_PENDING = 800
MAX_ADD_PER_RUN = 3000


def hkey(*parts):
    return int(hashlib.md5(('||'.join(map(str, parts))).encode('utf-8')).hexdigest()[:12], 16)


def store_path(key):
    return os.path.join(HERE, 'data', 'keywords_%s.json' % key)


def load_store(key):
    p = store_path(key)
    if os.path.exists(p):
        try:
            d = json.load(open(p, encoding='utf-8'))
            if isinstance(d, dict) and isinstance(d.get('items'), list):
                d.setdefault('updated', '')
                return d
        except Exception:
            pass
    return {'updated': '', 'items': []}


def save_store(key, store):
    p = store_path(key)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    json.dump(store, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _assign(key, kw, cat, angle_id, scene_idx=None, date_str=''):
    scen = SCEN[key]
    if scene_idx is None:
        scene_idx = hkey(key, kw, 'scene') % len(scen)
    sc = scen[scene_idx]
    sid = sc['ser'][hkey(key, kw, 'ser') % len(sc['ser'])]
    if sid not in SERIES_LIB:
        sid = sc['ser'][0]
    import daily_gen as DG  # 延迟导入，避免循环依赖
    angle = DG.ANGLE_BY_ID.get(angle_id) or DG.ANGLES[0]
    fi = hkey(key, kw, 'focus') % len(angle['focuses'])
    return dict(kw=kw, cat=cat, angle=angle['id'], si=scene_idx, sid=sid, fi=fi,
                status='pending', created=date_str, used_date='', id='')


def _candidate_keywords(key):
    """按确定性顺序产出候选长尾词：(kw, cat, angle, scene_idx)。"""
    scen = SCEN[key]
    seen = set()
    # 第一层：核心词 × 意图（× 地区前缀）
    for core in CORES[key]:
        for suf, cat, ang in INTENTS:
            for reg in REGIONS:
                kw = (reg + core + suf) if reg else (core + suf)
                kw = re.sub(r'\s+', ' ', kw).strip()
                if kw in seen:
                    continue
                seen.add(kw)
                yield kw, cat, ang, None
    # 第二层：场景 × 核心词 × 场景模板
    for si, sc in enumerate(scen):
        for core in CORES[key]:
            for tf, cat, ang in SCENE_TF:
                kw = re.sub(r'\s+', ' ', tf.format(sc=sc['zh'], core=core)).strip()
                if kw in seen:
                    continue
                seen.add(kw)
                yield kw, cat, ang, si
    # 第三层：场景 × 核心词 × 意图（长尾中的长尾）
    for si, sc in enumerate(scen):
        for core in CORES[key]:
            for suf, cat, ang in INTENTS[:24]:
                kw = '%s%s%s' % (sc['zh'], core, suf)
                kw = re.sub(r'\s+', ' ', kw).strip()
                if kw in seen:
                    continue
                seen.add(kw)
                yield kw, cat, ang, si


def expand(key, date_str, target_pending=DEFAULT_TARGET_PENDING, save=True, store=None):
    """自动扩词：pending 词不足 target_pending 时从候选组合中补充。返回本次新增数。"""
    if store is None:
        store = load_store(key)
    store.setdefault('updated', '')
    items = store.setdefault('items', [])
    have = {x.get('kw') for x in items}
    pending = sum(1 for x in items if x.get('status') == 'pending')
    added = 0
    if pending < target_pending:
        for kw, cat, ang, si in _candidate_keywords(key):
            if pending + added >= target_pending or added >= MAX_ADD_PER_RUN:
                break
            if kw in have:
                continue
            items.append(_assign(key, kw, cat, ang, si, date_str))
            have.add(kw)
            added += 1
    store['updated'] = date_str
    if save:
        save_store(key, store)
    return added


def pending_items(key):
    store = load_store(key)
    return [x for x in store['items'] if x.get('status') == 'pending']


def mark(key, used, skipped):
    """used: [(item, id)]；skipped: [item]"""
    store = load_store(key)
    by_kw = {x.get('kw'): x for x in store['items']}
    for item, new_id in used:
        it = by_kw.get(item['kw'])
        if it is not None:
            it['status'] = 'used'
            it['used_date'] = item.get('used_date', '')
            it['id'] = new_id
    for item in skipped:
        it = by_kw.get(item['kw'])
        if it is not None:
            it['status'] = 'skipped'
    save_store(key, store)


def article_title(key, item):
    import daily_gen as DG
    sc = SCEN[key][item['si']]
    s = SERIES_LIB[item['sid']]
    a = DG.ANGLE_BY_ID[item['angle']]
    p = a['focuses'][item['fi']]
    p2 = a['focuses'][(item['fi'] + 1) % len(a['focuses'])]
    cat = item['cat'] if item['cat'] in KW_TITLES else '技术文章'
    tpls = KW_TITLES[cat]
    tpl = tpls[hkey(key, item['kw'], 'tpl') % len(tpls)]
    return re.sub(r'\s+', ' ', tpl.format(kw=item['kw'], sc=sc['zh'], pn=s['name'], code=s['code'],
                                          p=p, p2=p2, st=DG.SITE_LABEL[key], pain=sc['pain'])).strip()


def stats(key):
    store = load_store(key)
    items = store['items']
    c = {}
    for x in items:
        c[x.get('status', '?')] = c.get(x.get('status', '?'), 0) + 1
    return dict(total=len(items), pending=c.get('pending', 0), used=c.get('used', 0),
                skipped=c.get('skipped', 0), updated=store.get('updated', ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True, choices=['mc', 'gy', 'dd'])
    ap.add_argument('--expand', action='store_true')
    ap.add_argument('--stats', action='store_true')
    ap.add_argument('--date', default=datetime.date.today().isoformat())
    ap.add_argument('--target-pending', type=int, default=DEFAULT_TARGET_PENDING)
    args = ap.parse_args()
    if args.expand:
        n = expand(args.site, args.date, args.target_pending)
        print('KW_EXPAND site=%s date=%s added=%d %s' % (args.site, args.date, n, json.dumps(stats(args.site), ensure_ascii=False)))
    if args.stats or not args.expand:
        print('KW_STATS site=%s %s' % (args.site, json.dumps(stats(args.site), ensure_ascii=False)))


if __name__ == '__main__':
    main()
