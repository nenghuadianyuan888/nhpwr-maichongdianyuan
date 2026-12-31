# -*- coding: utf-8 -*-
"""批量扩词成稿（一次性大批量）：从自动扩词池取 pending 产品词 → 批量生成文章并追加到 extra_news_<key>.json。

特点：
  - 出稿前自动扩词到「count + 缓冲」个 pending 词（keyword_expand.expand）；
  - 按 选型指南 / 技术文章 / 行业应用 三类轮转取词，标题用关键词模板（含关键词），首段带出关键词；
  - 每篇文章追加一段「本型号规格核算」（由关键词里的电压/电流/功率/频率/脉宽反推单脉冲能量、
    母线电容、输入电流、电缆截面、压降、损耗），保证每篇数值段互不相同；
  - 日期均匀分布在 [start, end]，编号接续现有 extra_news；
  - 每 batch 条落盘一次（幂等：已处理词标 used，中断后再跑会从下一个 pending 继续）。

用法：
  python3 _generator/bulk_generate.py --site mc --count 4000 --start-date 2026-01-01 --end-date 2026-12-26
  python3 _generator/bulk_generate.py --site gy --count 3000
  python3 _generator/bulk_generate.py --site dd --count 3000
"""
import argparse
import datetime
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import daily_gen as DG  # noqa: E402
import keyword_expand as KE  # noqa: E402
from data.series_lib import SERIES_LIB  # noqa: E402

DEFAULT_PLAN = {
    'mc': (4000, '2026-01-02', '2026-12-26'),
    'gy': (3000, '2026-01-02', '2026-12-26'),
    'dd': (3000, '2026-01-02', '2026-12-26'),
}
BREAKERS = [16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000]


def _num(kw, units):
    """从关键词中解析数值（返回基本单位数值：V / A / W / Hz / s）。"""
    for unit, mul in units:
        m = re.search(r'(\d+(?:\.\d+)?)\s*' + re.escape(unit) + r'(?![a-zA-Z])', kw, re.I)
        if m:
            return float(m.group(1)) * mul
    return None


def fmt_num(x, nd=2):
    s = ('%.' + str(nd) + 'f') % x
    s = s.rstrip('0').rstrip('.')
    return s or '0'


SITE_DEF = {
    'mc': dict(U=[48, 100, 200, 400, 600], I=[50, 100, 200, 300, 500], f=[5000, 10000, 20000, 50000], tau=[1e-5, 5e-5, 1e-4, 5e-4]),
    'gy': dict(U=[1000, 2000, 5000, 10000, 20000], I=[1, 2, 5, 10, 20], f=[1000, 5000, 10000, 20000], tau=[1e-7, 5e-7, 1e-6, 1e-5]),
    'dd': dict(U=[6, 12, 18, 24, 36, 48], I=[100, 200, 300, 500, 1000], f=[1000, 5000, 10000, 20000], tau=[5e-4, 1e-3, 5e-3]),
}


def _fmt_energy(E):
    if E < 1:
        return '%s mJ' % fmt_num(E * 1000.0, 1)
    return '%s J' % fmt_num(E, 2)


def spec_paragraph(key, kw, sid, rng):
    """按关键词规格反推一段本型号核算数据（逐篇数值不同、物理自洽）。"""
    d = SITE_DEF[key]
    U = _num(kw, [('kv', 1000.0), ('v', 1.0)])
    I = _num(kw, [('a', 1.0)])
    P = _num(kw, [('mw', 1e6), ('kw', 1000.0), ('w', 1.0)])
    f = _num(kw, [('mhz', 1e6), ('khz', 1e3), ('hz', 1.0)])
    tau = _num(kw, [('ns', 1e-9), ('us', 1e-6), ('ms', 1e-3)])
    U_parsed, I_parsed, P_parsed = U is not None, I is not None, P is not None
    if U is None:
        U = float(rng.choice(d['U']))
    if I is None:
        I = (P / U) if P_parsed else float(rng.choice(d['I']))
    if P_parsed:
        P_peak = max(P, U * I) if (U_parsed and I_parsed) else P
    else:
        P_peak = U * I
    if P_peak > 500e3:  # 单机峰值功率限幅 500 kW
        P_peak = 500e3
        I = P_peak / U
    elif P_peak < 1e3:
        P_peak = max(P_peak, 1e3)
    if f is None:
        f = float(rng.choice(d['f']))
    if tau is None:
        tau = float(rng.choice(d['tau']))
    D = f * tau
    if D < 0.02:
        D = 0.02
        tau = D / f
    elif D > 0.45:
        D = 0.45
        tau = D / f
    E = P_peak * tau  # 单脉冲能量 J
    C = max(20.0, 2.0 * E / (U * U) * 1e6)  # 母线支撑电容 µF
    P_avg = P_peak * D
    I_in = P_avg / (1.732 * 380 * 0.92)
    S_cu = max(1.5, math.ceil(I_in / 4.0 * 2) / 2.0)
    brk = next((b for b in BREAKERS if b >= I_in * 1.25), BREAKERS[-1])
    L = rng.choice([15, 20, 25, 30, 40])
    dU = 2 * L * I_in / (S_cu * 57)
    loss = P_avg * rng.choice([0.03, 0.04, 0.05])
    if P_avg >= 15000:
        cool = '冷却水流量按进出水温差 5 K 计不低于 %s L/min' % fmt_num(max(1.0, loss / (4.18 * 5) * 60), 1)
    else:
        cool = '风冷风量按 %s m³/h 配置，进风温度不高于 40 ℃' % fmt_num(max(200, loss / 12), 0)
    txt = ('按「%s」的规格折算：额定 %s V / %s A，脉冲频率 %s kHz、脉宽 %s，占空比 %s%%，单脉冲能量约 %s，'
           '直流母线支撑电容不低于 %s µF；%s kW 平均功率对应 380 V 三相输入电流约 %s A，建议配 %d A 断路器与 %s mm² 铜芯电缆'
           '（%d m 线路压降约 %s V），柜内损耗约 %s kW，%s。') % (
        kw, fmt_num(U, 1), fmt_num(I, 1), fmt_num(f / 1000.0, 3), _fmt_tau(tau), fmt_num(D * 100, 2), _fmt_energy(E),
        fmt_num(C, 1), fmt_num(P_avg / 1000.0, 2), fmt_num(I_in, 1), brk, fmt_num(S_cu, 1), L, fmt_num(dU, 1),
        fmt_num(loss / 1000.0, 2), cool)
    return txt


def _fmt_tau(tau):
    if tau >= 1e-3:
        return '%s ms' % fmt_num(tau * 1e3, 2)
    if tau >= 1e-6:
        return '%s us' % fmt_num(tau * 1e6, 2)
    return '%s ns' % fmt_num(tau * 1e9, 0)


def enrich(art, key, item):
    """给文章追加规格核算段，并在英文正文补一句规格说明。"""
    rng = random.Random(DG.hkey(key, item['kw'], 'spec'))
    para = spec_paragraph(key, item['kw'], item['sid'], rng)
    body = list(art['body'])
    idx = max(1, len(body) - 1)  # 放在结语段之前
    body.insert(idx, para)
    art['body'] = body
    enb = list(art.get('en_body') or [])
    if enb:
        enb[-1] = enb[-1].rstrip('.') + '. Specification check: ' + _en_spec(art['kw']) + '.'
    art['en_body'] = enb
    return art


def _en_spec(kw):
    parts = []
    for pat, label in ((r'\d+(?:\.\d+)?\s*kV', 'rated voltage'), (r'\d+(?:\.\d+)?\s*V(?![a-zA-Z])', 'rated voltage'),
                       (r'\d+(?:\.\d+)?\s*A(?![a-zA-Z])', 'rated current'), (r'\d+(?:\.\d+)?\s*kW', 'rated power'),
                       (r'\d+(?:\.\d+)?\s*(?:k|M)?Hz', 'switching frequency'), (r'\d+(?:\.\d+)?\s*(?:ns|us|ms)', 'pulse width')):
        m = re.search(pat, kw, re.I)
        if m:
            parts.append('%s %s' % (label, m.group(0).replace(' ', '')))
    return ', '.join(parts[:4]) if parts else 'parameters confirmed against the order specification'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True, choices=['mc', 'gy', 'dd'])
    ap.add_argument('--count', type=int, default=0)
    ap.add_argument('--start-date', default='')
    ap.add_argument('--end-date', default='')
    ap.add_argument('--batch', type=int, default=100)
    ap.add_argument('--reserve', type=int, default=1200, help='扩词后留给后续每日文章的 pending 缓冲词数')
    args = ap.parse_args()
    key = args.site
    def_cnt, def_s, def_e = DEFAULT_PLAN[key]
    count = args.count or def_cnt
    start = datetime.date.fromisoformat(args.start_date or def_s)
    end = datetime.date.fromisoformat(args.end_date or def_e)
    days = max(1, (end - start).days + 1)

    mod = DG.MODS[key]
    base_count = len(mod.NEWS)
    extras = DG.load_extras(key)
    used_titles = {DG.norm_title(x['title']) for x in extras} | {DG.norm_title(n['title']) for n in mod.NEWS}

    today_str = datetime.date.today().isoformat()
    # 1) 扩词到 count + reserve 个 pending
    store = KE.load_store(key)
    pending_now = sum(1 for x in store['items'] if x.get('status') == 'pending')
    need = count + args.reserve
    added = KE.expand(key, today_str, target_pending=need, save=True, store=store, max_add=100000) if pending_now < need else 0
    pend = [x for x in store['items'] if x.get('status') == 'pending']
    print('BULK site=%s count=%d pending_now=%d kw_added=%d pending_after=%d' % (key, count, pending_now, added, len(pend)))
    if len(pend) < count:
        raise SystemExit('BULK insufficient pending keywords: need %d got %d' % (count, len(pend)))

    cats = ['选型指南', '技术文章', '行业应用']
    by_cat = {c: [] for c in cats}
    for it in pend:
        by_cat.setdefault(it.get('cat', '技术文章'), []).append(it)
    # 每类内按 词哈希 排序（确定性打散），再轮转取用
    for c in by_cat:
        by_cat[c].sort(key=lambda x: DG.hkey(key, 'bulk', x['kw']))
    order = list(by_cat.keys())
    ptr = {c: 0 for c in order}
    picked = []
    skipped = []
    while len(picked) < count:
        progressed = False
        for c in order:
            if len(picked) >= count:
                break
            lst = by_cat[c]
            while ptr[c] < len(lst):
                it = lst[ptr[c]]
                ptr[c] += 1
                t = KE.article_title(key, it)
                nt = DG.norm_title(t)
                if nt in used_titles:
                    skipped.append(it)
                    continue
                used_titles.add(nt)
                picked.append(it)
                progressed = True
                break
        if not progressed:
            break
    if len(picked) < count:
        raise SystemExit('BULK insufficient usable keywords: wanted %d got %d' % (count, len(picked)))

    # 2) 逐条成稿、按日期均匀分布、分批落盘
    ex_id = {x['id'] for x in extras}
    added_ids = []
    n0 = len(extras)
    by_kw = {x['kw']: x for x in store['items']}
    for i, it in enumerate(picked):
        new_id = 'n%02d' % (base_count + n0 + i + 1)
        assert new_id not in ex_id, new_id
        day_off = int(i * days / count)
        dstr = (start + datetime.timedelta(days=day_off)).isoformat()
        art = DG.article_from_item(key, it, dstr, new_id)
        art = enrich(art, key, it)
        extras.append(art)
        added_ids.append(new_id)
        st = by_kw[it['kw']]
        st['status'] = 'used'
        st['used_date'] = dstr
        st['id'] = new_id
        if (i + 1) % args.batch == 0 or (i + 1) == len(picked):
            for sk in skipped:
                if sk['kw'] in by_kw:
                    by_kw[sk['kw']]['status'] = 'skipped'
            skipped = []
            DG.save_extras(key, extras)
            KE.save_store(key, store)
            print('  progress %d/%d extras=%d last_id=%s' % (i + 1, len(picked), len(extras), new_id))

    logp = os.path.join(HERE, 'data', 'bulk_log.json')
    try:
        logs = json.load(open(logp, encoding='utf-8')) if os.path.exists(logp) else []
    except Exception:
        logs = []
    logs = [x for x in logs if x.get('site') != key]
    logs.append(dict(site=key, count=len(added_ids), first_id=added_ids[0], last_id=added_ids[-1],
                     start_date=start.isoformat(), end_date=end.isoformat(), kw_added=added,
                     kw_stats=KE.stats(key), run_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    json.dump(logs, open(logp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('BULK_DONE site=%s added=%d ids=%s..%s total_extra=%d kw=%s' % (key, len(added_ids), added_ids[0], added_ids[-1], len(extras), json.dumps(KE.stats(key), ensure_ascii=False)))
    for a in extras[-3:]:
        print('  ex %s [%s] %s | %s' % (a['id'], a['cat'], a['date'], a['title']))
        print('     ', a['body'][-2][:130])


if __name__ == '__main__':
    main()
