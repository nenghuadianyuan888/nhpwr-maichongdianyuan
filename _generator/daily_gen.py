# -*- coding: utf-8 -*-
"""每日文章生成器（服务器侧 / GitHub Actions 使用）。

用法：
  python3 daily_gen.py --site mc --date 2026-12-27 --count 4
  python3 daily_gen.py --site mc --simulate 365        # 模拟多年，只检查选题是否耗尽，不落盘

生成结果追加写入 data/extra_news_<key>.json（每个站点一个文件），并打印：
  DAILY_GEN site=mc date=2026-12-27 added=4 ids=n011,n012,n013,n014 total_extra=4
同一日期重复执行不会重复追加（幂等）。
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from data import main as MC, gaoya as GY, diandu as DD  # noqa: E402
from data.series_lib import SERIES_LIB  # noqa: E402
from daily_content import MC_SCENARIOS, GY_SCENARIOS, DD_SCENARIOS  # noqa: E402
import keyword_expand  # noqa: E402

MODS = {'mc': MC, 'gy': GY, 'dd': DD}
SCENARIOS = {'mc': MC_SCENARIOS, 'gy': GY_SCENARIOS, 'dd': DD_SCENARIOS}
SITE_LABEL = {'mc': '脉冲电源', 'gy': '高压脉冲电源', 'dd': '脉冲电镀电源'}
BRAND = '济南能华机电'

# ------------------------------------------------------------------ 焦点参数
FOCUS_LIST = ['峰值电流', '占空比', '脉冲频率', '脉宽', '平均电流', '冷却方式', '换向时间',
              '保护阈值', '上升沿', '输出波形', '功率余量', '回路压降']
FOCUS_EN = {'峰值电流': 'peak current', '占空比': 'duty cycle', '脉冲频率': 'pulse frequency',
            '脉宽': 'pulse width', '平均电流': 'average current', '冷却方式': 'cooling method',
            '换向时间': 'reversal time', '保护阈值': 'protection threshold',
            '上升沿': 'rise time', '输出波形': 'output waveform', '功率余量': 'power margin',
            '回路压降': 'loop voltage drop', '效率': 'energy efficiency'}

# ------------------------------------------------------------------ 文章类型（角度）
# (id, 分类, 标题模板, 焦点候选)
ANGLES = [
    ('select', '选型指南', [
        '{sc}用什么{pn}？{p}按这几步算',
        '{sc}选{pn}：{p}、{p2}与冷却方式怎么定',
        '给{sc}配{pn}：从工况表到型号的选型清单',
        '{pn}选型答疑：{sc}的{p}到底留多少余量',
    ], ['峰值电流', '占空比', '功率余量', '平均电流']),
    ('param', '技术文章', [
        '{pn}的{p}怎么设？结合{sc}工况讲清计算与边界',
        '{sc}中{p}怎么调：{pn}参数设置思路',
        '为什么{sc}的{p}不能照搬？{pn}调试顺序说明',
        '读懂{pn}的{p}：从波形到工艺窗口',
    ], ['脉冲频率', '占空比', '脉宽', '峰值电流']),
    ('apply', '行业应用', [
        '{pn}在{sc}产线上的应用：配置、节拍与验收',
        '{sc}案例：用{code}系列{pn}改善{pain}',
        '{sc}电源改造：从直流到{pn}的收益与注意点',
        '{pn}落地{sc}：安装、调试与日常维护要点',
    ], ['输出波形', '功率余量', '峰值电流', '效率']),
    ('trouble', '技术文章', [
        '{sc}用{pn}常见报警与排查：从{pain}说起',
        '{pn}在{sc}中{p}异常怎么办？现场排查顺序',
        '{sc}出现{pain}，怎么判断是不是{pn}的问题',
        '{pn}过流、过温、打火：{sc}现场的排查思路',
    ], ['保护阈值', '峰值电流', '回路压降', '冷却方式']),
    ('compare', '技术文章', [
        '{pn}和传统直流电源在{sc}中的区别：从{p}看收益',
        '{sc}该用{pn}还是普通直流电源？对比适用边界',
        '{sc}电源升级：{pn}值不值得换？算清{p}这笔账',
        '{pn}与普通脉冲方案的差异：{sc}选型别只看价格',
    ], ['输出波形', '峰值电流', '占空比', '平均电流']),
    ('spec', '选型指南', [
        '{sc}采购{pn}：技术协议里要写清的参数',
        '{pn}到厂验收：{sc}工况下怎么测{p}与波形',
        '{sc}项目验收{pn}：空载、带载与连续运行清单',
        '签合同前确认：{sc}用{pn}的{p}、接口与保护要求',
    ], ['保护阈值', '输出波形', '功率余量', '占空比']),
    ('maint', '技术文章', [
        '{sc}车间{pn}日常保养：周期、项目与记录',
        '{pn}在{sc}长期运行：{p}漂移与散热检查方法',
        '{sc}产线预防性维护：{pn}该多久查一次',
        '{pn}换季与高湿环境维护：{sc}现场注意点',
    ], ['冷却方式', '回路压降', '保护阈值', '脉冲频率']),
    ('energy', '行业应用', [
        '{sc}用{pn}节能吗？从{p}与槽液温升算一笔账',
        '{pn}在{sc}中的能耗构成与降本空间',
        '{sc}电源升级为{pn}：电费、药剂与良率的综合账',
        '占空比与能耗：{pn}在{sc}的省电逻辑',
    ], ['占空比', '平均电流', '功率余量', '脉冲频率']),
    ('comm', '技术文章', [
        '{pn}怎么接入{sc}产线PLC？RS485、以太网与触发接口',
        '{sc}产线数字化：{pn}的通讯、配方与数据记录',
        '{pn}多段程序在{sc}中的应用：分段参数与切换逻辑',
        '{sc}自动化改造：{pn}外部触发与联锁信号说明',
    ], ['脉冲频率', '输出波形', '保护阈值', '占空比']),
    ('safety', '技术文章', [
        '{sc}现场{pn}的接地、绝缘与打火保护怎么配',
        '{pn}安全巡检：{sc}车间必须确认的电气与冷却项目',
        '{sc}高湿环境用{pn}：绝缘、防凝露与保护阈值',
        '{pn}输出线缆与母排选型：{sc}的{p}核算',
    ], ['回路压降', '冷却方式', '保护阈值', '上升沿']),
    ('expand', '选型指南', [
        '{sc}扩产时{pn}怎么扩容？模块并联与余量核算',
        '{pn}从一台到多台：{sc}产线扩容的电源配置思路',
        '{sc}产能提升后{pn}不够用？先算{p}再决定',
        '{pn}选大不选小？{sc}的余量、冷却与进线平衡',
    ], ['功率余量', '峰值电流', '冷却方式', '平均电流']),
    ('wave', '技术文章', [
        '{pn}输出波形怎么看？{sc}现场示波器与探头要点',
        '{sc}用{pn}：示波器测{p}的接线、衰减与安全距离',
        '{pn}波形失真、过冲与振铃：{sc}调试中怎么判断',
        '从波形判断工艺状态：{pn}在{sc}中的读图方法',
    ], ['上升沿', '输出波形', '脉宽', '脉冲频率']),
]
ANGLES = [dict(id=a, cat=c, titles=t, focuses=f) for a, c, t, f in ANGLES]
ANGLE_BY_ID = {a['id']: a for a in ANGLES}
ANGLE_IDX = {a['id']: i for i, a in enumerate(ANGLES)}


def norm_title(t):
    return re.sub(r'[\s，。：？、！,.?:!"“”()（）]', '', t)


def grams(s):
    s = norm_title(s)
    return {s[i:i + 4] for i in range(max(0, len(s) - 3))}


def jaccard(a, b):
    return len(a & b) / float(len(a | b) or 1)


class SafeDict(dict):
    def __missing__(self, key):
        return ''


# ------------------------------------------------------------------ 文本库：开头
OPEN = {
    'select': [
        '在{sc}项目里，{pn}的选型往往决定了后期工艺窗口能不能调得开。围绕{focus}，下面把工况核算、参数确认和型号选择串成一条线。',
        '不少用户给{sc}配电源时先问价格，其实更应先确认{focus}。本文以{pn}为例，说明{sc}的选型抓手。',
        '{sc}用{pn}，最常见的分歧集中在{focus}上。把这一步算清楚，选型和验收都会顺畅很多。',
    ],
    'param': [
        '{pn}的{p}不是越高或越低越好，它需要和{sc}的实际工况匹配。本文结合现场常见做法，把{p}的设置逻辑讲清楚。',
        '在{sc}中调{pn}，{p}是调试人员最先动、也最容易动错的参数。理解它的边界，比记一组经验数字更重要。',
        '谈到{pn}在{sc}中的应用，{p}总是绕不开的话题。下面从波形和工艺两个角度说明它该怎么定。',
    ],
    'apply': [
        '{pn}在{sc}产线上的价值，不只体现在参数表上，更体现在良率、节拍和能耗的综合表现。',
        '把{pn}用在{sc}，设备能不能发挥效果，取决于工艺配套与日常管理。本文从配置、调试到验收梳理要点。',
        '{sc}是{pn}的典型应用之一。下面结合产线配置，说明电源与工艺如何协同。',
    ],
    'trouble': [
        '{sc}现场出现{pain}时，第一时间怀疑{pn}并不总是对的，但电源确实是最需要系统排查的一环。',
        '{pn}在{sc}中报出异常，原因可能来自负载、接触或电源本身。按正确顺序排查，能少走很多弯路。',
        '遇到{sc}的{pain}，建议先别急着换设备。结合{pn}的保护机制与输出特性，可以快速缩小问题范围。',
    ],
    'compare': [
        '{sc}到底该用{pn}还是传统直流电源？这个问题没有统一答案，关键看{focus}的要求。',
        '同样是给{sc}供电，{pn}和普通直流电源输出的是完全不同的波形，工艺结果自然也不同。',
        '做{sc}电源升级前，先弄清楚{pn}带来的改变到底在哪里，再判断投入是否值得。',
    ],
    'spec': [
        '{sc}采购{pn}，技术协议写得越具体，到货后越少扯皮。以下是围绕{focus}需要写清的条款。',
        '{pn}到厂后怎么验收？结合{sc}的实际工况，建议从空载、带载到连续运行分三步确认。',
        '签合同前把{pn}的关键参数、接口和保护要求落到纸面上，是{sc}项目顺利交付的前提。',
    ],
    'maint': [
        '{pn}在{sc}车间长期运行，定期维护比故障后抢修更重要。',
        '{sc}产线的节拍很紧，{pn}的预防性维护可以安排在什么时间、查哪些项目？',
        '{pn}的寿命和稳定性，很大程度上取决于日常的清洁、散热与连接检查。',
    ],
    'energy': [
        '{sc}改造为{pn}后到底能省多少电？需要把电源损耗、槽液温升和药剂消耗放在一起算。',
        '{pn}在{sc}中的能耗，不只取决于效率数字，还与{p}的设置直接相关。',
        '谈{pn}的节能效果，离不开{sc}的实际负载特性。下面从能耗构成说起。',
    ],
    'comm': [
        '{sc}产线要接入 PLC 或 MES 时，{pn}的通讯接口和信号定义是集成能否顺利的关键。',
        '{pn}与{sc}产线自动化系统的对接，通常涉及模拟量、RS485、以太网和外部触发几类信号。',
        '{sc}进行数字化改造时，{pn}能提供哪些数据、如何上传，需要提前确认。',
    ],
    'safety': [
        '{sc}现场使用{pn}，电气安全、冷却和联锁保护缺一不可。',
        '{pn}功率或电压等级较高时，{sc}车间的接线、接地和防护必须按规范执行。',
        '很多{pn}的早期故障，来源不是器件本身，而是{sc}现场的散热、绝缘或接线问题。',
    ],
    'expand': [
        '{sc}扩产时，原有{pn}不够用怎么办？先算清{focus}，再决定并联扩容还是换型。',
        '产线加机、加槽之后，{pn}的容量和冷却是否还够，需要重新核算。',
        '{sc}产能提升后，{pn}的选型余量、进线容量和冷却方式都要跟着重新评估。',
    ],
    'wave': [
        '{pn}在{sc}中的输出波形，是判断电源与工艺是否匹配最直接的依据。',
        '用示波器观察{pn}的{p}，需要正确的接线方式和量程设置，否则读数没有意义。',
        '{pn}波形上的过冲、振铃或平顶跌落，往往对应着{sc}现场的负载或参数问题。',
    ],
}

SCENE = [
    '{sc}对电源的核心要求是{focus}，现场常见的问题是{pain}。',
    '在{sc}中，工艺人员最关心的指标是{focus}；一旦参数与负载不匹配，容易出现{pain}。',
    '{sc}的典型难点在于{focus}。如果处理不好，通常会表现为{pain}。',
    '做好{sc}的关键，是围绕{focus}把电源参数与负载特性、冷却及外部条件放在一起考虑，否则{pain}就会反复出现。',
]

SERIES_T = [
    '针对这类需求，可参考{code}系列：{lead1}该系列在结构上强调{feat1}与{feat2}，典型参数如「{spec1}」「{spec2}」。',
    '以{code}系列{pn}为例：{lead1}其特点包括{feat1}、{feat2}；参数方面，{spec1}，{spec2}。具体型号可按工况进一步确认。',
    '{code}系列的定位可以概括为：{lead1}选型时重点核对{feat1}与{feat2}，并对照「{spec1}」「{spec2}」等指标。',
]

ANGLE_BODY = {
    'select': [
        '选型建议分四步走：① 列出工件面积、目标电流密度或目标功率，算出平均电流与峰值电流；② 按工艺确定{p}的大致范围；③ 核对电压、冷却方式和保护功能；④ 把「{tip}」写进工艺方案再谈报价。',
        '落到{pn}的选择上，先看容量再看波形：容量按{focus}的核算值取，波形按工艺要求选单极性、双极性或可编程多段。{tip}，这一步最好由工艺与设备人员共同确认。',
        '实际操作中，可按“算需求—定波形—核冷却—签协议”的顺序推进。需要提醒的是，{tip}；同时给{pn}的{p}留出调整余量，避免量产时没有优化空间。',
    ],
    'param': [
        '设置{p}时建议按“先算后调”的顺序：先根据{focus}估算理论值，再在试片或试产中逐步逼近。{tip}，记录每次变化对应的结果，固化成配方。',
        '从调试经验看，{p}的调整要一次只改一个变量，并观察三到五个批次。{tip}；若必须同时改动多个参数，建议做正交试验，避免结果无法归因。',
        '现场常见误区是只盯着{p}一个数字，忽略了它与负载、温度的关系。{tip}，并把每次调整记录在参数表中，长期看更有参考价值。',
    ],
    'apply': [
        '在{sc}产线落地{pn}，通常按三步推进：先确认工艺窗口和工件条件，再匹配电源规格，最后用小批量试产验证。{tip}，是控制风险的关键一步。',
        '从配置上看，{pn}需要与槽体或电极、挂具、冷却和控制系统一并考虑。{tip}；同时根据产能确定是否需要多路输出或母排连接。',
        '应用经验表明，{sc}的良率提升往往来自参数稳定而不是一味加大功率。{tip}，再借{pn}的配方或程序功能把稳定工艺固定下来。',
    ],
    'trouble': [
        '排查顺序可以分五步：① 看报警代码与记录，区分是电源侧保护还是负载异常；② 检查输出线缆、母排、挂具或电极的接触与绝缘；③ 核对槽液或气路、温度、流量等外部条件；④ 用示波器确认{p}与波形；⑤ 最后再判断是否是电源内部故障。{tip}，能避免重复烧毁或误判。',
        '现场遇到{pain}，建议先断开负载做空载测试，确认{pn}输出正常；再逐步带上负载，观察{p}是否在预期范围。{tip}，多数问题在这一步就能定位。',
        '如果电源报过流、过温或打火保护，不要简单复位后继续运行，应记录发生时的{p}、负载状态和冷却条件。{tip}；必要时联系厂家读取保护记录，再决定处理方式。',
    ],
    'compare': [
        '与传统直流电源相比，{pn}多了频率、脉宽、占空比等可调量，能把能量按时间切开，对{focus}更有利，但电源成本、调试要求和维护能力也要相应跟上。',
        '判断值不值得换，可以看三点：现有工艺是否受{pain}困扰；目标指标能否量化；换电源后有没有人能调参数、管维护。{tip}，再做出决定更稳妥。',
        '选直流还是{pn}，本质是工艺需求与投入的匹配。对于{focus}要求高的{sc}来说，{pn}的可调性和波形优势通常能转化为良率与节拍收益；对工艺单一的场景，则可以先评估单极性或直流方案。',
    ],
    'spec': [
        '技术协议建议写明：额定功率、输出电压、平均与峰值电流、{p}范围、波形与极性、冷却方式、保护功能、通讯接口、验收方法与质保期。{tip}；并注明参数以合同技术协议为准。',
        '到厂验收可按三步做：① 空载通电，检查面板、保护与通讯；② 带假负载或实际负载，核对{p}与波形；③ 连续运行数小时，记录温升与稳定性。{tip}，验收记录由双方签字确认。',
        '验收时容易被忽略的是保护动作与恢复：建议在停电、缺水（水冷机型）或模拟打火时观察保护是否及时动作、恢复是否正常。{tip}；同时确认资料齐全，包括说明书、合格证与接线图。',
    ],
    'maint': [
        '建议每周检查：风机滤网和散热风道是否积灰；输出线缆、铜排、挂具或电极是否松动氧化；水冷机型的水路、水温与流量是否正常。每月用示波器复测{p}与波形，并记录与环境温度对应的变化。',
        '日常维护可以按“日看、周清、月测、年检”执行：日看运行声音与指示灯；周清滤网与表面灰尘；月测{p}与保护功能；年检电容、风机等易损件。{tip}，停机维护应安排在工艺窗口空档。',
        '高湿、粉尘或腐蚀性气体环境下，{pn}的维护周期要缩短。除了清洁滤网，还应检查端子绝缘和柜内干燥情况；长期停机前建议做一次空载运行和除湿。{tip}，能有效降低故障率。',
    ],
    'energy': [
        '算节电账时，除了{pn}自身的转换效率，还要算槽液温升减少带来的冷却电费、添加剂消耗下降以及良率提升。{tip}，再按每月运行小时数折算回收期。',
        '能耗的大头往往在平均电流和槽压上，{p}的合理设置能减少无效发热。把{pn}的平均功率、冷却电费与药剂消耗放在同一张表里比较，才能看出真实收益。',
        '脉冲电源并非在任何工况都省电，它对能耗的改善来自{focus}的优化。建议先做小批量对比测试，记录相同产量下的用电量和药剂用量，再评估改造范围。',
    ],
    'comm': [
        '对接前需要确认：模拟量接口是 0–10 V 还是 4–20 mA；RS485 的波特率、站号和寄存器表；是否需要以太网；外部启动、停止、报警联锁分别接在哪些端子。{tip}，并让电源与 PLC 双方交换点表。',
        '多段程序或配方功能可以把工艺参数固化在电源中，PLC 只需下发配方编号或启动信号。{tip}；调试时应先手动确认每一段的{p}与波形，再交给自动流程。',
        '如果产线需要记录每件产品的电流、电压与报警，建议选择带历史数据或通讯上传功能的机型，并明确数据刷新周期。{tip}，避免上 MES 时才发现接口不够用。',
    ],
    'safety': [
        '安全上要做三件事：电源与柜体可靠接地；输出线缆、铜排截面按峰值电流与温升核算并保留余量；高湿或高粉尘环境定期检查绝缘电阻。{tip}，保护阈值不要随意放宽。',
        '输出线缆的压降会直接吃掉工艺余量。按峰值电流、线路长度和允许压降反推截面，并让正负极线缆对称布置，减少回路电感。{tip}，线缆端子定期复紧。',
        '许多停机和故障由散热引起：确保进出风口不被遮挡、水冷机型水温与流量在范围内、环境温度不超过设备要求值。{tip}，并将报警信号接入产线的停机联锁。',
    ],
    'expand': [
        '扩容前先算三笔账：现有{pn}的额定容量与峰值能力还能不能覆盖新增产能；{focus}是否仍然满足；冷却、进线和配电容量是否跟得上。{tip}，再选择并联一台、更换大机型或分区供电。',
        '多台{pn}并联时要注意均流与同步：输出线缆长度与阻抗尽量一致，触发信号统一分配；若工艺需要多槽独立控制，则优先按槽分开供电，避免相互干扰。',
        '扩产常见误区是只看平均功率而忽略峰值电流。新增工件后先按{focus}复核峰值需求，如已接近现有电源上限，应提前规划扩容并保留 20% 左右余量。',
    ],
    'wave': [
        '观察{pn}的{p}与波形时，建议使用高压差分探头或合适的衰减器，并注意示波器带宽、采样率与安全距离。先看空载波形，再带负载对比，能快速判断波形异常来自电源还是负载。',
        '常见波形问题有三种：过冲或振铃多与回路电感、线缆过长有关；平顶跌落多与储能或输入容量不足有关；上升沿变缓则可能是负载或探头带宽的影响。{tip}，再针对性处理。',
        '波形读数要结合工艺看：比如{p}对应的峰值电流会随负载状态变化，只有在同一工况和同一接线方式下比较才有意义。{tip}；建议把正常波形截图存档，作为日后比对基准。',
    ],
}

CLOSERS = [
    '以上方法可按现场条件调整，具体参数以试片或试产结果为准。济南能华机电（NH POWER）可结合{sc}工况提供选型核算与技术协议支持。',
    '如果项目正在选型或改造阶段，建议先把{focus}相关的工况数据整理成表，再与厂家逐项确认。济南能华机电脉冲电源团队可按实际负载给出配置建议。',
    '文中给出的区间为工程经验参考，最终参数以双方确认的技术协议为准。需要进一步核算时，可提供工件面积、电压、电流与节拍等条件，由济南能华机电工程师协助确认。',
]

# ------------------------------------------------------------------ 英文标题模板 + 通用句
EN_TITLES = {
    'select': ['How to choose a {en_s} for {sc_en}: {p_en} explained',
               'Selecting a {en_s} for {sc_en}: duty cycle, frequency and cooling'],
    'param': ['{p_en} of a {en_s} in {sc_en}: how to set it',
              'Setting {p_en} for {sc_en}: waveform and process window'],
    'apply': ['Applying a {en_s} to {sc_en}: configuration and acceptance',
              '{en_s} for {sc_en}: what to check before and after installation'],
    'trouble': ['Troubleshooting a {en_s} in {sc_en}: protection alarms and checks',
                'When {sc_en} goes wrong: is the {en_s} the cause?'],
    'compare': ['{en_s} vs DC power supply for {sc_en}: key differences',
                'Is a {en_s} worth upgrading for {sc_en}?'],
    'spec': ['Specifying a {en_s} for {sc_en}: contract and acceptance checklist',
             'Acceptance testing of a {en_s} for {sc_en}'],
    'maint': ['Preventive maintenance of a {en_s} in {sc_en}',
              'Daily care of a {en_s}: cooling, wiring and records'],
    'energy': ['Energy saving with a {en_s} in {sc_en}',
               'Where the energy goes with a {en_s} in {sc_en}'],
    'comm': ['Connecting a {en_s} to PLC systems in {sc_en} lines',
             'RS485, Ethernet and trigger signals for a {en_s}'],
    'safety': ['Safety, grounding and protection for a {en_s} in {sc_en}',
               'Cable, busbar and cooling checks for a {en_s}'],
    'expand': ['Scaling up a {en_s} for {sc_en}: parallel and margin planning',
               'Adding capacity with a {en_s} in {sc_en}'],
    'wave': ['Reading the output waveform of a {en_s} in {sc_en}',
             'Overshoot, ringing and rise time on a {en_s}'],
}
EN_PAIN = ['uneven results between batches', 'process drift and extra heat in the tank',
           'reproducibility problems when parameters are copied from another line']
EN_TIP = ['run a coupon test before fixing the production recipe',
          'change one parameter at a time and record the result',
          'keep at least 20% margin on current or voltage']
EN_CLOSE = 'Jinan Nenghua Mechanical & Electrical (NH POWER) provides selection support and technical agreements based on actual load data.'


# ------------------------------------------------------------------ 数值核算
def fmt_pct(x):
    """x 为百分数数值。"""
    if x < 0.01:
        return '不足 0.01'
    if x < 1:
        return ('%.2f' % x).rstrip('0').rstrip('.')
    return ('%.1f' % x).rstrip('0').rstrip('.')


def series_max_kv(series):
    vals = []
    for m in (series or {}).get('models') or []:
        cap = str(m.get('cap', ''))
        if 'kV' in cap:
            mm = re.search(r'([\d.]+)', cap)
            if mm:
                vals.append(float(mm.group(1)))
    return max(vals) if vals else 150.0


def series_max_amp(series):
    vals = []
    for m in (series or {}).get('models') or []:
        cap = str(m.get('cap', ''))
        mm = re.search(r'([\d.]+)\s*(k?A)\b', cap)
        if mm:
            v = float(mm.group(1)) * (1000 if mm.group(2) == 'kA' else 1)
            vals.append(v)
    return max(vals) if vals else 0.0


def calc_block(calc, rng, series=None):
    if calc == 'plating':
        J = round(rng.uniform(1.2, 6.0), 1)
        S = rng.randint(30, 600)
        D = rng.choice([.2, .25, .3, .35, .4, .5, .6, .7, .8])
        f = rng.choice([200, 300, 500, 800, 1000, 1500, 2000])
        Iavg = round(J * S)
        Ipk = round(Iavg / D)
        max_a = series_max_amp(series)
        if max_a and Ipk > max_a * 0.9:
            S = max(12, int(S * max_a * 0.82 / Ipk))
            Iavg = round(J * S)
            Ipk = round(Iavg / D)
        pw = round(D / f * 1e6)
        U = rng.choice([6, 8, 10, 12, 15, 18, 24])
        P = round(U * Iavg / 1000, 1)
        zh = ('按本工况核算：有效面积 {S} dm²、电流密度 {J} A/dm² 时，平均电流约 {Iavg} A；占空比 {Dp}% 对应的峰值电流约 {Ipk} A，'
              '脉冲频率 {f} Hz 时脉宽约 {pw} μs（脉宽 = 占空比 ÷ 频率）。按槽压 {U} V 估算平均功率约 {P} kW；选型时用峰值电流校核输出能力、'
              '用平均电流核算发热与线缆，并预留 20% 左右余量。').format(S=S, J=J, Iavg=Iavg, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw, U=U, P=P)
        en = ('As a worked example, a {S} dm² load at {J} A/dm² draws about {Iavg} A average; at {Dp}% duty the peak current is about {Ipk} A '
              'at {f} Hz ({pw} µs pulse width), roughly {P} kW average at {U} V.').format(S=S, J=J, Iavg=Iavg, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw, P=P, U=U)
        return dict(zh=zh, en=en, kind='I', val=Ipk)
    if calc == 'anod':
        Ps = [20, 30, 45, 60, 90, 120, 160, 200]
        max_p = 0.0
        for m in (series or {}).get('models') or []:
            cap = str(m.get('cap', ''))
            mm = re.search(r'([\d.]+)\s*kW', cap)
            if mm:
                max_p = max(max_p, float(mm.group(1)))
        if max_p:
            Ps = [x for x in Ps if x <= max_p] or [int(max_p)]
        P = rng.choice(Ps)
        U = rng.choice([450, 480, 520, 550, 600, 650, 700])
        Iavg = round(P * 1000 / U)
        D = rng.choice([.4, .5, .6, .7, .75, .8])
        Ipk = round(Iavg / D)
        f = rng.choice([100, 200, 300, 500, 800, 1000])
        pw = round(D / f * 1e6)
        zh = ('以 {P} kW 级负载、成膜电压 {U} V 为例：平均电流约 {Iavg} A，占空比 {Dp}% 时峰值电流约 {Ipk} A；频率取 {f} Hz 对应脉宽约 {pw} μs。'
              '双极性或换向脉冲下，正脉冲负责成膜、负脉冲负责修复与降温，正负幅值与脉宽需由试片确定。').format(P=P, U=U, Iavg=Iavg, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw)
        en = ('For a {P} kW load at {U} V, the average current is about {Iavg} A and the peak current about {Ipk} A at {Dp}% duty ({f} Hz, {pw} µs). '
              'Under bipolar pulsing the positive pulse builds the film and the negative pulse repairs and cools it.').format(P=P, U=U, Iavg=Iavg, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw)
        return dict(zh=zh, en=en, kind='P', val=P)
    if calc == 'hv':
        max_kv = series_max_kv(series)
        Us = [x for x in [5, 10, 20, 30, 40, 50, 60, 80, 100] if x <= max_kv] or [int(max_kv)]
        U = rng.choice(Us)
        pw = rng.choice([1, 2, 5, 10, 20, 50])
        fs = [x for x in [20, 50, 100, 200, 500, 1000, 2000, 5000] if 1e-4 <= x * pw * 1e-6 <= 0.5]
        f = rng.choice(fs or [500])
        D = f * pw * 1e-6
        # 峰值电流按平均功率不超过 30 kW 选，保证数值合理
        cands = [x for x in [5, 10, 20, 50, 100, 200, 500] if U * x * D <= 30] or [5]
        Ipk = rng.choice(cands)
        Pavg = round(U * Ipk * D, 2)
        EJ = round(U * Ipk * pw * 1e-3, 2)
        Dp = fmt_pct(D * 100)
        zh = ('以输出 {U} kV、重复频率 {f} Hz、脉宽 {pw} μs 为例：占空比约 {Dp}%，若峰值电流 {Ipk} A，则平均功率约 {Pavg} kW、单脉冲能量约 {EJ} J。'
              '选型时额定电压留 10%–20% 绝缘余量，并确认打火保护的检测阈值、关断速度与自动重投间隔。').format(U=U, f=f, pw=pw, Dp=Dp, Ipk=Ipk, Pavg=Pavg, EJ=EJ)
        en = ('With a {U} kV output at {f} Hz and {pw} µs pulses ({Dp}% duty), a {Ipk} A peak gives about {Pavg} kW average and {EJ} J per pulse. '
              'Keep 10–20% voltage insulation margin and define arc detection, shutdown speed and retry settings.').format(U=U, f=f, pw=pw, Dp=Dp, Ipk=Ipk, Pavg=Pavg, EJ=EJ)
        return dict(zh=zh, en=en, kind='U', val=U)
    if calc == 'ns':
        max_kv = series_max_kv(series)
        Us = [x for x in [5, 10, 20, 30, 40, 60] if x <= max_kv] or [int(max_kv)]
        U = rng.choice(Us)
        pw = rng.choice([10, 20, 50, 100, 200, 300])
        f = rng.choice([10, 50, 100, 200, 500, 1000])
        Ipk = rng.choice([20, 50, 100, 200, 500])
        EmJ = round(U * Ipk * pw * 1e-3, 1)
        PkW = round(EmJ * 1e-3 * f / 1000, 3)
        Dp = fmt_pct(pw * 1e-9 * f * 100)
        zh = ('以 {U} kV、脉宽 {pw} ns、重复频率 {f} Hz 为例：若峰值电流 {Ipk} A，单脉冲能量约 {EmJ} mJ，平均功率约 {PkW} kW，占空比约 {Dp}%。'
              '纳秒脉冲对上升沿、回路电感和测量带宽都更敏感，选型时需同时确认上升沿指标与同轴输出方式。').format(U=U, pw=pw, f=f, Ipk=Ipk, EmJ=EmJ, PkW=PkW, Dp=Dp)
        en = ('A {U} kV, {pw} ns pulse at {f} Hz with {Ipk} A peak carries about {EmJ} mJ per pulse and {PkW} kW average ({Dp}% duty). '
              'Nanosecond pulses demand attention to rise time, loop inductance and measurement bandwidth.').format(U=U, pw=pw, f=f, Ipk=Ipk, EmJ=EmJ, PkW=PkW, Dp=Dp)
        return dict(zh=zh, en=en, kind='U', val=U)
    if calc == 'pulse':
        U = rng.choice([800, 1000, 1200, 1500, 2000])
        C = rng.choice([500, 800, 1000, 1500, 2000, 3000, 5000, 10000])
        E = round(0.5 * C * 1e-6 * U * U / 1000, 1)
        f = rng.choice([6, 10, 12, 15, 20, 30])
        P = round(E * f / 60, 1)
        zh = ('按单次脉冲能量 E = ½·C·U² 核算：电容 {C} μF 充到 {U} V 时能量约 {E} kJ；若每分钟放电 {f} 次，平均功率约 {P} kW。'
              '峰值电流由回路阻抗与电压决定，母排、线缆与接触电阻都会直接影响波形与能量利用率。').format(C=C, U=U, E=E, f=f, P=P)
        en = ('Using E = ½·C·U², a {C} µF bank charged to {U} V stores about {E} kJ; at {f} discharges per minute the average power is about {P} kW. '
              'Peak current depends on loop impedance, so busbars and contact resistance matter.').format(C=C, U=U, E=E, f=f, P=P)
        return dict(zh=zh, en=en, kind='P', val=P)
    if calc == 'plasma':
        P = rng.choice([1, 2, 3, 5, 10, 20, 30, 50])
        U = rng.choice([300, 400, 500, 600, 800, 1000])
        I = round(P * 1000 / U)
        f = rng.choice([10000, 20000, 40000, 50000, 100000])
        D = rng.choice([.3, .4, .5, .6, .7, .8])
        pw = round(D / f * 1e6, 1)
        zh = ('以 {P} kW 功率、{U} V 工作电压为例：平均电流约 {I} A；频率 {f_k} kHz、占空比 {Dp}% 时脉宽约 {pw} μs，峰值电流约 {Ipk} A。'
              '等离子体负载属于动态阻抗，电源需要具备限流、打火检测与阻抗匹配能力。').format(P=P, U=U, I=I, f_k=f // 1000, Dp=int(D * 100), pw=pw, Ipk=round(I / D))
        en = ('For {P} kW at {U} V the average current is about {I} A; at {f_k} kHz and {Dp}% duty the pulse width is about {pw} µs and the peak current about {Ipk} A. '
              'Plasma loads are dynamic, so current limiting, arc detection and impedance matching are required.').format(P=P, U=U, I=I, f_k=f // 1000, Dp=int(D * 100), pw=pw, Ipk=round(I / D))
        return dict(zh=zh, en=en, kind='P', val=P)
    if calc == 'water':
        I = rng.choice([200, 300, 500, 800, 1000, 1500, 2000])
        U = rng.choice([8, 10, 12, 15, 18, 24, 36])
        D = rng.choice([.5, .6, .7, .8, .9])
        f = rng.choice([500, 800, 1000, 2000, 3000, 4000])
        Ipk = round(I / D)
        pw = round(D / f * 1e6)
        P = round(U * I / 1000, 1)
        zh = ('按处理量核算：平均电流取 {I} A、槽压约 {U} V 时，平均功率约 {P} kW；占空比 {Dp}% 对应峰值电流约 {Ipk} A，频率 {f} Hz 时脉宽约 {pw} μs。'
              '连续运行时需同步评估极板或电极寿命以及冷却余量。').format(I=I, U=U, P=P, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw)
        en = ('At {I} A average and about {U} V, the average power is about {P} kW; {Dp}% duty means about {Ipk} A peak and {pw} µs pulses at {f} Hz. '
              'Check electrode life and cooling margin for continuous duty.').format(I=I, U=U, P=P, Dp=int(D * 100), Ipk=Ipk, f=f, pw=pw)
        return dict(zh=zh, en=en, kind='I', val=Ipk)
    # generic
    rng2 = rng
    return calc_block('plating', rng2)


# ------------------------------------------------------------------ 型号匹配
def cap_parse(cap):
    """返回 (量纲, 数值)：I=A, P=kW, U=kV, F=Hz；无法识别返回 ('', 0)。"""
    cap = str(cap or '')
    mm = re.search(r'([\d.]+)', cap)
    if not mm:
        return '', 0.0
    v = float(mm.group(1))
    if 'kV' in cap:
        return 'U', v
    if 'kW' in cap:
        return 'P', v
    if 'kA' in cap:
        return 'I', v * 1000
    if 'kHz' in cap:
        return 'F', v * 1000
    if re.search(r'\bA\b', cap):
        return 'I', v
    if re.search(r'\bHz\b', cap):
        return 'F', v
    return '', v


def pick_model(series, kind, val):
    """返回 (标签, 最大档标签, ok, 是否同量纲)。"""
    models = series.get('models') or []
    if not models:
        return '', '', True, False
    parsed = [(cap_parse(x.get('cap', '')), x.get('label', '')) for x in models]
    same = [(c[1], lab) for c, lab in parsed if c[0] == kind]
    first_lab, last_lab = models[0].get('label', ''), models[-1].get('label', '')
    if not same:
        return '', last_lab, True, False
    for num, lab in same:
        if num >= val:
            return lab, last_lab, True, True
    return last_lab, last_lab, False, True


# ------------------------------------------------------------------ 候选枚举
def load_mod(key):
    return MODS[key]


def build_candidates(key):
    """返回该站所有可用的 (key, ctx-parts) 组合。"""
    mod = MODS[key]
    scen = SCENARIOS[key]
    cands = []
    for ai, a in enumerate(ANGLES):
        for si, sc in enumerate(scen):
            for sid in sc['ser']:
                if sid not in SERIES_LIB or sid not in mod.SERIES_IDS:
                    continue
                for ti in range(len(a['titles'])):
                    for fi, p in enumerate(a['focuses']):
                        ck = '%s|%d|%s|%d|%d' % (a['id'], si, sid, ti, fi)
                        cands.append(dict(ck=ck, ai=ai, si=si, sid=sid, ti=ti, fi=fi, cat=a['cat']))
    return cands


def hkey(*parts):
    return int(hashlib.md5(('||'.join(map(str, parts))).encode('utf-8')).hexdigest()[:12], 16)


def make_article(key, cand, date_str, new_id, rng):
    mod = MODS[key]
    a = ANGLES[cand['ai']]
    sc = SCENARIOS[key][cand['si']]
    s = SERIES_LIB[cand['sid']]
    ti, fi = cand['ti'], cand['fi']
    p = a['focuses'][fi]
    p2 = a['focuses'][(fi + 1) % len(a['focuses'])]
    label = SITE_LABEL[key]
    title = a['titles'][ti].format(sc=sc['zh'], pn=s['name'], code=s['code'], p=p, p2=p2, st=label, pain=sc['pain'])
    title = re.sub(r'\s+', ' ', title).strip()
    num = calc_block(sc['calc'], rng, s)
    model, maxlabel, ok, same_unit = pick_model(s, num['kind'], num['val'])
    feats = [f[0] for f in s.get('features', [])]
    specs = s.get('specs', [])
    f1, f2 = rng.sample(feats, 2) if len(feats) >= 2 else ((feats + ['模块化结构', '多重保护'])[:2])
    sp = rng.sample(specs, 2) if len(specs) >= 2 else names_two(specs)
    lead1 = s['lead'].split('。')[0] + '。'
    ctx = SafeDict(dict(
        sc=sc['zh'], pn=s['name'], code=s['code'], p=p, p2=p2, pain=sc['pain'], tip=sc['tip'],
        focus=sc['focus'], st=label, feat1=f1, feat2=f2, spec1='%s：%s' % tuple(sp[0]), spec2='%s：%s' % tuple(sp[1]), lead1=lead1, model=model,
    ))
    rng_model = rng.randrange(3)
    if not same_unit:
        ranges = '%s–%s' % ((s['models'][0].get('label', ''), s['models'][-1].get('label', ''))) if s.get('models') else ''
        model_line = [
            '该系列按{p}等参数分档（{ranges}），具体档位需结合峰值电流、槽压与负载性质向厂家确认。'.format(p=s.get('specs', [['参数']])[0][0], ranges=ranges),
            '{code} 系列的产品谱系为 {ranges}，本工况的峰值与连续容量需按实际负载折算后再选定具体型号。'.format(code=s['code'], ranges=ranges),
            '该系列提供 {ranges} 等多个规格，具体选型需把本工况的峰值需求与冷却条件一并提交厂家核算。'.format(ranges=ranges),
        ][rng_model]
    elif ok:
        model_line = ('按上述核算，可在 {code} 系列中选择 {model} 档位；考虑 20% 左右余量时，建议结合扩产计划确认是否再上调一档。'
                      .format(code=s['code'], model=model))
    else:
        model_line = ('该工况已接近或超过 {code} 系列单机该量纲的最大档（{maxlabel}），建议采用多机并联或按工况定制方案，并在技术协议中写明峰值与连续工作制。'
                      .format(code=s['code'], maxlabel=maxlabel))
    body = [
        OPEN[a['id']][rng.randrange(len(OPEN[a['id']]))].format_map(ctx),
        SCENE[rng.randrange(len(SCENE))].format_map(ctx),
        SERIES_T[rng.randrange(len(SERIES_T))].format_map(ctx),
        num['zh'] + model_line,
        ANGLE_BODY[a['id']][rng.randrange(len(ANGLE_BODY[a['id']]))].format_map(ctx),
        CLOSERS[rng.randrange(len(CLOSERS))].format_map(ctx),
    ]
    summary = body[0]
    if len(summary) > 118:
        summary = summary[:summary.rfind('。', 0, 118) + 1] or summary[:116] + '…'
    # English mirror
    en_tpl = EN_TITLES[a['id']]
    en_title = en_tpl[(ti + cand['si']) % len(en_tpl)].format(sc_en=sc['en'], en_s=s['en_name'], p_en=FOCUS_EN.get(p, 'key parameters'))
    en_summary = ('%s is a typical application for the %s. The main requirement is %s, while common field issues include %s.'
                  % (sc['en'], s['en_name'], FOCUS_EN.get(p, 'key parameters'), EN_PAIN[rng.randrange(len(EN_PAIN))]))
    en_body = [
        en_summary,
        s['en_lead'],
        num['en'] + ' Practical tip: ' + EN_TIP[rng.randrange(len(EN_TIP))] + '. ' + EN_CLOSE,
    ]
    imgs = IMG_POOL
    return dict(
        id=new_id, date=date_str, cat=a['cat'], img=imgs[rng.randrange(len(imgs))], title=title, summary=summary,
        body=body, en_title=en_title, en_summary=en_summary, en_body=en_body, ck=cand['ck'], sid=cand['sid'], scene=sc['zh'],
    )


def article_from_item(key, item, date_str, new_id, rng=None):
    """由关键词池 item（kw/cat/angle/si/sid/fi）生成一篇文章：标题走关键词模板，首段带出关键词，摘要同步。"""
    ai = ANGLE_IDX.get(item.get('angle'), 0)
    cand = dict(ck='kw|' + item['kw'], ai=ai, si=item['si'], sid=item['sid'], ti=0, fi=item['fi'],
                cat=item.get('cat', '技术文章'), kw=item['kw'])
    if rng is None:
        rng = random.Random(hkey(key, date_str, new_id, item['kw']))
    art = make_article(key, cand, date_str, new_id, rng)
    kw = item['kw']
    art['title'] = keyword_expand.article_title(key, item)
    b0 = art['body'][0]
    if kw not in b0:
        art['body'][0] = '%s：%s' % (kw, b0)
    sm = art['body'][0]
    if len(sm) > 118:
        sm = sm[:sm.rfind('。', 0, 118) + 1] or sm[:116] + '…'
    art['summary'] = sm
    art['kw'] = kw
    return art


def names_two(specs):
    sp = list(specs[:2])
    while len(sp) < 2:
        sp.append(('保护功能', '过压 / 过流 / 过温'))
    return sp


IMG_POOL = ['p%d' % i for i in range(2, 27)]


def extra_path(key):
    return os.path.join(HERE, 'data', 'extra_news_%s.json' % key)


def load_extras(key):
    p = extra_path(key)
    if os.path.exists(p):
        try:
            data = json.load(open(p, encoding='utf-8'))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def save_extras(key, data):
    p = extra_path(key)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    json.dump(data, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def generate(key, date_str, count, persist=True, verbose=True):
    """生成 count 篇 date_str 当天的文章，返回新增列表。幂等：同一天已有则跳过。

    流程（自动扩词→出稿→标记词库已用）：
      1) keyword_expand.expand：pending 关键词不足时自动补词（核心词×需求意图×场景组合）；
      2) 从 pending 关键词池按分类轮转取词，用关键词生成标题（去重后）并套用 make_article 成稿；
      3) persist 时把用掉的词标记 used、跳过重词的标记 skipped，并回写 keywords_<key>.json。
    """
    mod = MODS[key]
    extras = load_extras(key) if persist else []
    base_count = len(mod.NEWS)
    if any(x.get('date') == date_str for x in extras):
        if verbose:
            print('DAILY_GEN site=%s date=%s already published (%d today), skipped' % (key, date_str, sum(1 for x in extras if x.get('date') == date_str)))
        return []
    used_ck = {x.get('ck') for x in extras if x.get('ck')}
    used_titles = {norm_title(x['title']) for x in extras}
    used_titles |= {norm_title(n['title']) for n in mod.NEWS}
    used_grams = [grams(x['title']) for x in extras[-120:]]
    # 1) 自动扩词
    kw_store = keyword_expand.load_store(key)
    kw_added = keyword_expand.expand(key, date_str, save=persist, store=kw_store)
    # 2) 用关键词池组候选（pending 词）
    pool = []
    for it in kw_store.get('items', []):
        if it.get('status') != 'pending':
            continue
        pool.append(dict(ck='kw|' + it['kw'], ai=ANGLE_IDX.get(it.get('angle'), 0), si=it['si'], sid=it['sid'],
                         ti=0, fi=it['fi'], cat=it.get('cat', '技术文章'), kw=it['kw'], _item=it))
    rng_seed = hkey(key, date_str, 'pool')
    pool.sort(key=lambda c: hkey(rng_seed, c['ck']))
    cats = ['选型指南', '技术文章', '行业应用']
    by_cat = {c: [x for x in pool if x['cat'] == c] for c in cats}
    start = hkey(key, date_str, 'cat') % 3
    order = cats[start:] + cats[:start]
    picked, idx = [], {c: 0 for c in cats}
    skipped = []
    guard = 0
    while len(picked) < count and guard < 200000:
        guard += 1
        progressed = False
        for c in order:
            if len(picked) >= count:
                break
            lst = by_cat[c]
            while idx[c] < len(lst):
                cand = lst[idx[c]]
                idx[c] += 1
                if cand['ck'] in used_ck:
                    skipped.append(cand)
                    continue
                # 预生成标题做去重（关键词标题模板）
                t = keyword_expand.article_title(key, cand['_item'])
                nt = norm_title(t)
                if nt in used_titles:
                    skipped.append(cand)
                    continue
                g = grams(t)
                if any(jaccard(g, ug) > 0.6 for ug in used_grams):
                    skipped.append(cand)
                    continue
                used_titles.add(nt); used_ck.add(cand['ck']); used_grams.append(g)
                picked.append(cand); progressed = True
                break
        if not progressed:
            break
    if len(picked) < count:
        raise SystemExit('DAILY_GEN insufficient candidates: wanted %d got %d' % (count, len(picked)))
    new_items = []
    used_marks = []
    for i, cand in enumerate(picked):
        new_id = 'n%02d' % (base_count + len(extras) + i + 1)
        art = article_from_item(key, cand['_item'], date_str, new_id)
        new_items.append(art)
        it = cand['_item']
        it['used_date'] = date_str
        used_marks.append((it, new_id))
    if persist:
        extras = extras + new_items
        save_extras(key, extras)
        keyword_expand.mark(key, used_marks, [c['_item'] for c in skipped])
    if verbose:
        print('DAILY_GEN site=%s date=%s kw_added=%d kw_used=%d kw_skipped=%d added=%d ids=%s total_extra=%d' % (
            key, date_str, kw_added, len(used_marks), len(skipped), len(new_items),
            ','.join(x['id'] for x in new_items), len(extras) + len(new_items)))
        for x in new_items:
            print('  + %s [%s] kw=%s | %s' % (x['id'], x['cat'], x.get('kw', ''), x['title']))
    return new_items


def simulate(key, days, start='2026-12-28'):
    """模拟连续运行 days 天：只推进状态在内存中，不落盘。返回统计。"""
    mod = MODS[key]
    extras = load_extras(key)
    counts = {'mc': 4, 'gy': 3, 'dd': 3}[key]
    used_ck = {x.get('ck') for x in extras if x.get('ck')}
    used_titles = {norm_title(x['title']) for x in extras} | {norm_title(n['title']) for n in mod.NEWS}
    used_grams = [grams(x['title']) for x in extras[-120:]]
    pool = build_candidates(key)
    day0 = datetime.date.fromisoformat(start)
    total = 0
    for d in range(days):
        date_str = (day0 + datetime.timedelta(days=d)).isoformat()
        rng_seed = hkey(key, date_str, 'pool')
        cands = sorted(pool, key=lambda c: hkey(rng_seed, c['ck']))
        cats = ['选型指南', '技术文章', '行业应用']
        by_cat = {c: [x for x in cands if x['cat'] == c] for c in cats}
        order = cats[hkey(key, date_str, 'cat') % 3:] + cats[:hkey(key, date_str, 'cat') % 3]
        picked = []
        idx = {c: 0 for c in cats}
        while len(picked) < counts:
            progressed = False
            for c in order:
                if len(picked) >= counts:
                    break
                lst = by_cat[c]
                while idx[c] < len(lst):
                    cand = lst[idx[c]]; idx[c] += 1
                    if cand['ck'] in used_ck:
                        continue
                    a = ANGLES[cand['ai']]; sc = SCENARIOS[key][cand['si']]; s = SERIES_LIB[cand['sid']]
                    p = a['focuses'][cand['fi']]; p2 = a['focuses'][(cand['fi'] + 1) % len(a['focuses'])]
                    t = re.sub(r'\s+', ' ', a['titles'][cand['ti']].format(sc=sc['zh'], pn=s['name'], code=s['code'], p=p, p2=p2, st=SITE_LABEL[key], pain=sc['pain'])).strip()
                    nt = norm_title(t)
                    if nt in used_titles or any(jaccard(grams(t), ug) > 0.6 for ug in used_grams):
                        continue
                    used_titles.add(nt); used_ck.add(cand['ck']); used_grams.append(grams(t)); del used_grams[:-120]; picked.append(cand)
                    progressed = True
                    break
            if not progressed:
                return dict(site=key, days_run=d, ok=False, total=total, pool=len(pool), fallback=total)
        total += len(picked)
    return dict(site=key, days_run=days, ok=True, total=total, pool=len(pool), fallback=total)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True, choices=['mc', 'gy', 'dd'])
    ap.add_argument('--date', default='')
    ap.add_argument('--count', type=int, default=0)
    ap.add_argument('--simulate', type=int, default=0)
    args = ap.parse_args()
    if args.simulate:
        print(json.dumps(simulate(args.site, args.simulate), ensure_ascii=False))
        return
    date_str = args.date or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()
    count = args.count or {'mc': 4, 'gy': 3, 'dd': 3}[args.site]
    generate(args.site, date_str, count)


if __name__ == '__main__':
    main()