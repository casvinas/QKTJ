# -*- coding: utf-8 -*-
"""由 data/dataset.json 生成单文件欠款统计 HTML"""
import json, collections, datetime

d = json.load(open('data/dataset.json', encoding='utf-8'))
recs, (CY, CM) = d['records'], d['cur']

# 审批信息去重
apprs = {}
for r in recs:
    for s in r.get('settle', []):
        apprs[s['code']] = {k: s[k] for k in ('name','proj','payee','amount','reason','has_att')}
for r in recs:
    r['settle'] = [s['code'] for s in r.get('settle', [])]

# 状态
# 口径：只有「审批通过 且 已实际转款」才算已结款（不计欠款）；
#       审批通过但未见转款（无财务支付日期/付款状态非已支付）→ 仍按应付日期计入欠款，明细标「待转款」。
PAY_OK = ['已全部支付', '已付款', '已支付', '已付']
def is_paid(r):
    if r.get('fpay'): return True
    pay = r.get('pay') or ''
    return any(k in pay for k in PAY_OK)

def status(r):
    if r['settle'] and is_paid(r): return 'settled'
    if not r['date']: return 'pending_ship'
    y, m = int(r['date'][:4]), int(r['date'][5:7])
    if (y, m) < (CY, CM): return 'overdue'
    if (y, m) == (CY, CM): return 'due_now'
    return 'future'
for r in recs:
    r['st'] = status(r)
    r['od'] = 0
    if r['st'] == 'overdue':
        r['od'] = (CY - int(r['date'][:4])) * 12 + (CM - int(r['date'][5:7]))

PROJ_ORDER = ['马来自营','马来俏贝丽','泰国俏贝丽','越南俏贝丽','菲律宾俏贝丽',
              '菲律宾尔木萄','哈萨克','俄罗斯','墨西哥','智利','哥伦比亚','巴西','新顺顺']

# 聚合
def agg(rows, keyf):
    m = collections.OrderedDict()
    for r in rows:
        k = keyf(r)
        if k not in m: m[k] = {'n':0,'qty':0,'amt':0.0,'sett_n':0,'sett_amt':0.0,'sup':set(),'projs':set()}
        a = m[k]
        if r['st'] == 'settled':
            a['sett_n'] += 1; a['sett_amt'] += r['amt']
        else:
            a['n'] += 1; a['amt'] += r['amt']; a['qty'] += r['qty']
        a['sup'].add(r['sup']); a['projs'].add(r['proj'])
    return m

proj_agg = agg(recs, lambda r: r['proj'])
sup_agg  = agg(recs, lambda r: r['sup'])
ps_agg   = agg(recs, lambda r: (r['proj'], r['sup']))

tot_owe = sum(r['amt'] for r in recs if r['st'] != 'settled')
tot_sett = sum(r['amt'] for r in recs if r['st'] == 'settled')
due_now = sum(r['amt'] for r in recs if r['st'] == 'due_now')
ovd = sum(r['amt'] for r in recs if r['st'] == 'overdue')      # 之前逾期欠款
td = ovd + due_now                                              # 累计到本月为止的待付货款
settn = sum(1 for r in recs if r['st'] == 'settled')
# 审批通过但未转款（待转款）：仍计入欠款
pset = sum(r['amt'] for r in recs if r['settle'] and r['st'] != 'settled')
psetn = sum(1 for r in recs if r['settle'] and r['st'] != 'settled')
pend_n = sum(1 for r in recs if r['st'] == 'pending_ship')
sup_n = len(set(r['sup'] for r in recs if r['sup'] and r['st'] != 'settled'))
supg_n = len(set(r.get('grp') or r['sup'] for r in recs if r['sup'] and r['st'] != 'settled'))

data = {
    'cur': [CY, CM],
    'kpi': {'owe': tot_owe, 'sett': tot_sett, 'due': due_now, 'ovd': ovd, 'td': td,
            'settn': settn, 'pset': pset, 'psetn': psetn, 'pend': pend_n,
            'sup': sup_n, 'supg': supg_n,
            'n': sum(1 for r in recs if r['st']!='settled')},
    'apprs': apprs,
    'records': [{k: r.get(k, '') for k in ('proj','sup','grp','sku','name','qty','amt','date','odate','st','od','batch','settle','pay','fpay')} for r in recs],
    'proj_order': PROJ_ORDER,
}

TPL = open('data/template.html', encoding='utf-8').read()
html = TPL.replace('/*__DATA__*/null', json.dumps(data, ensure_ascii=False, separators=(',',':')))
open('供应商欠款统计.html', 'w', encoding='utf-8').write(html)
print('生成 供应商欠款统计.html', len(html)//1024, 'KB')
print('欠款总额 %.2f | 累计待付(逾期+本月) %.2f | 逾期 %.2f | 本月应付 %.2f | 已转款 %.2f/%d条 | 待转款(计入欠款) %.2f/%d条 | 待发货 %d | 供应商组 %d / 供应商 %d'
      % (tot_owe, td, ovd, due_now, tot_sett, settn, pset, psetn, pend_n, supg_n, sup_n))
