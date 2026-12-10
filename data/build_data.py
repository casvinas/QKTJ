# -*- coding: utf-8 -*-
"""汇总13张项目下单表【应付】视图（仅此视图） + 匹配飞书结款审批 → data/dataset.json"""
import json, glob, re, collections

RAW = 'data/raw2'
CUR_Y, CUR_M = 2026, 12

projects = ['马来自营','马来俏贝丽','泰国俏贝丽','越南俏贝丽','菲律宾俏贝丽',
            '菲律宾尔木萄','哈萨克','俄罗斯','墨西哥','智利','哥伦比亚','巴西','新顺顺']

records = []
for p in projects:
    seen = set()
    for f in sorted(glob.glob(f'{RAW}/{p}_p*.ndjson')):
        for l in open(f, encoding='utf-8'):
            l = l.strip()
            if not l: continue
            r = json.loads(l)
            rid = r['record_id']
            if rid in seen: continue
            seen.add(rid)
            pay = r.get('支付状态') or r.get('付款状态')
            if isinstance(pay, list): pay = ','.join(x for x in pay if x)
            fpay = r.get('财务支付时间') or r.get('财务支付日期')
            if fpay: fpay = str(fpay)[:10]   # 转款确认用：财务支付日期（空=未见转款）
            else: fpay = ''
            amt = r.get('总价')
            if amt is None: amt = r.get('总金额') or 0
            d = r.get('应付日期')
            if d: d = d[:10]
            od = r.get('采购日期')
            if od: od = od[:10]
            batch = r.get('采购批次') or ''
            if isinstance(batch, list): batch = ','.join(batch)
            extra = r.get('批次') or ''   # 哈萨克 B3xx，用于审批匹配
            if isinstance(extra, list): extra = ','.join(extra)
            sup = r.get('供应商')
            if isinstance(sup, list): sup = ','.join(x for x in sup if x)
            records.append({
                'proj': p, 'rid': rid, 'sup': sup or '',
                'sku': r.get('SKU号') or '', 'name': r.get('产品名称') or '',
                'qty': r.get('数量') or 0, 'amt': float(amt or 0),
                'date': d, 'odate': od or '', 'batch': (batch or '').strip(),
                'xbatch': (extra or '').strip(),
                'pay': pay or '', 'fpay': fpay or '',
            })

print('总记录（仅应付视图）:', len(records))
print('按项目:', dict(collections.Counter(r['proj'] for r in records)))

# ---------- 剔除金额为 0 的记录（空行/样品等，不进任何统计） ----------
n0 = len(records)
records = [r for r in records if float(r['amt'] or 0) != 0]
print('剔除金额为 0 的记录:', n0 - len(records))

# ---------- 供应商归组 ----------
# 规则：① 取 '-' 前的基名（嘉影-内裤 → 嘉影）；② 基名若以更短的供应商名开头
#      （祥晖外套 → 祥晖，极光贸易 → 极光，嘉影T恤 → 嘉影），归入该名；
#      ③ 别名归并（佰能电子已改名艾贝声电子，审批中写明同一家 → 统一为艾贝声电子(原佰能)）。
GROUP_ALIAS = {'佰能电子': '艾贝声电子(原佰能)'}
sups_all = sorted({r['sup'] for r in records if r['sup']})

def group_of(sup):
    if not sup: return ''
    if sup in GROUP_ALIAS: return GROUP_ALIAS[sup]
    base = sup.split('-')[0].strip()
    cands = [s for s in sups_all if s != sup and (base == s or base.startswith(s))]
    if cands:
        return max(cands, key=len)
    return base

for r in records:
    r['grp'] = group_of(r['sup'])

print('供应商 → 组:')
for s in sups_all:
    gname = group_of(s)
    if gname != s:
        print(f'   {s}  →  {gname}')
print('供应商组数:', len({r["grp"] for r in records if r["grp"]}))

# ---------- 结款审批匹配 ----------
appr = []
for f in ['data/appr_柏灵.ndjson', 'data/appr_俏贝丽.ndjson']:
    for l in open(f, encoding='utf-8'):
        if l.strip(): appr.append(json.loads(l))

def g(r, k):
    for s in r.get('summaries', []):
        if s['key'] == k: return s['value'] or ''
    return ''

PROJ_MAP = {
    '哈萨克斯坦': ['哈萨克'], '俄罗斯': ['俄罗斯'], '墨西哥': ['墨西哥'],
    '巴西': ['巴西'], '智利': ['智利'], '哥伦比亚': ['哥伦比亚'],
    '马来': ['马来自营','马来俏贝丽','菲律宾尔木萄'],
    '泰国': ['泰国俏贝丽'], '泰国- Kleenit': ['泰国俏贝丽'], '泰国- PV': ['泰国俏贝丽'],
    '越南': ['越南俏贝丽'], '菲律宾': ['菲律宾俏贝丽','菲律宾尔木萄'],
    '新供应链': ['新顺顺'],
    '俏贝丽（东南亚）': ['马来俏贝丽','泰国俏贝丽','越南俏贝丽','菲律宾俏贝丽'],
    '俏贝丽（墨西哥）': ['墨西哥'],
    '俏贝丽': ['马来俏贝丽','泰国俏贝丽','越南俏贝丽','菲律宾俏贝丽','哈萨克'],
    '极光': ['墨西哥','俄罗斯','哈萨克','巴西'],
}
TOKEN_RE = re.compile(r'\b(?:[A-Z]{2,6}\d{2,6}(?:-\d{1,3})?|B\d{3}|cw\d{4}|XFX\d{3}|df\d{3}|PHE\d{3})\b', re.I)
# 审批事由头部：『…结款-祥晖：』『…结款-祥晖/嘉影：』『…结款-佰能电子』
HDR_RE = re.compile(r'结款[-—–]?\s*([^\s：:（(]+)')
SEG_SPLIT = re.compile(r'[；;\n]+')
# 品类词（对应子供应商名里的品类，用于组内细分：卫衣B328 只应命中嘉影-卫衣）
CATS = ['卫衣', '内裤', 'T恤', '饰品', '棉衣', '外套', '睡衣']

def tokens(text):
    return set(m.strip().upper() for m in TOKEN_RE.findall(text or ''))

sups_set = set(sups_all)
groups_set = {group_of(s) for s in sups_all}

def resolve_name(nm):
    """审批里出现的供应商写法 → 供应商组名"""
    nm = (nm or '').strip()
    if not nm: return None
    if nm in sups_set: return group_of(nm)
    if nm in groups_set: return nm
    for gnm in sorted(groups_set, key=len, reverse=True):
        if gnm.startswith(nm) or nm.startswith(gnm):
            return gnm
    return None

def seg_sups(seg):
    out = set()
    for nm in sorted(sups_set | groups_set, key=len, reverse=True):
        if nm and nm in seg:
            out.add(group_of(nm) if nm in sups_set else nm)
    return out

def seg_cats(seg):
    low = seg.lower()
    return [c for c in CATS if c.lower() in low]

def build_constraints(reason):
    """把付款事由拆成若干段：每段 = 批次token + 该段的供应商/品类约束。
    无token但带供应商名的段（如『…元；祥晖』）并入上一段。"""
    cons, prev = [], None
    for seg in SEG_SPLIT.split(reason):
        seg = seg.strip()
        if not seg or '结款' in seg:   # 头部行单独解析
            continue
        toks = tokens(seg)
        if toks:
            c = {'toks': toks, 'sups': seg_sups(seg), 'cats': seg_cats(seg)}
            cons.append(c)
            prev = c
        else:
            s = seg_sups(seg)
            if s and prev is not None:
                prev['sups'] |= s
    return cons

idx = collections.defaultdict(list)
for i, r in enumerate(records):
    for t in tokens(r['batch']) | tokens(r['xbatch']):
        idx[t].append(i)

settled = collections.defaultdict(list)
matched = set()
rejected = collections.Counter()
unconstrained = []

for a in appr:
    if a['instance_status'] != 2: continue
    if g(a, '支出类别') != '货物采购付款': continue
    reason = g(a, '付款事由')
    cons = build_constraints(reason)
    if not cons: continue

    # 头部供应商
    hdr = set()
    m = HDR_RE.search(reason)
    if m:
        for part in re.split(r'[/、,，]', m.group(1)):
            rn = resolve_name(part)
            if rn: hdr.add(rn)

    code = a['instance_code'][:8]
    if not hdr and not any(c['sups'] for c in cons):
        unconstrained.append((code, reason.replace('\n', ' / ')[:80]))

    hits = set()
    for c in cons:
        sups_c = c['sups'] or hdr
        for t in c['toks']:
            for i in idx.get(t, ()):
                rec = records[i]
                proj_ok = PROJ_MAP.get(g(a, '项目'))
                if proj_ok and rec['proj'] not in proj_ok:
                    continue
                if sups_c and rec['grp'] not in sups_c:
                    rejected[(code, '供应商不符', rec['sup'])] += 1
                    continue
                if c['cats'] and not any(cc in rec['sup'] for cc in c['cats']):
                    rejected[(code, '品类不符', rec['sup'])] += 1
                    continue
                hits.add(i)
    if not hits:
        continue

    info = {'code': a['instance_code'], 'name': a['definition_name'],
            'proj': g(a, '项目'), 'payee': g(a, '收款单位'),
            'amount': g(a, '付款金额'),
            'reason': reason.replace('\n', ' / ')[:180],
            'has_att': bool(g(a, '附件'))}
    matched.add(a['instance_code'])
    for i in hits:
        settled[records[i]['rid']].append(info)
    print(f'匹配审批 {code} | 头部供应商:{sorted(hdr) or "【无→按段内供应商】"} | '
          f'命中 {len(hits)} 条: {dict(collections.Counter(records[i]["sup"] for i in hits))}')

print('匹配审批数:', len(matched), '| 已结款记录:', len(settled))
if unconstrained:
    print('!! 无供应商约束的审批（退回旧行为）:', unconstrained)
if rejected:
    print('被供应商/品类约束拒绝的命中:')
    for k, v in rejected.most_common(20):
        print('   ', k, v)

for r in records:
    r['settle'] = settled.get(r['rid'], [])

# 口径：审批通过 且 已实际转款 → settled（不计欠款）；审批通过但未转款 → 按日期计入欠款
PAY_OK = ['已全部支付', '已付款', '已支付', '已付']
def is_paid(r):
    if r.get('fpay'): return True
    return any(k in (r.get('pay') or '') for k in PAY_OK)

def status(r):
    if r['settle'] and is_paid(r): return 'settled'
    if not r['date']: return 'pending_ship'
    y, m = int(r['date'][:4]), int(r['date'][5:7])
    if (y, m) < (CUR_Y, CUR_M): return 'overdue'
    if (y, m) == (CUR_Y, CUR_M): return 'due_now'
    return 'future'

for r in records:
    r['st'] = status(r)
    r['od'] = ((CUR_Y - int(r['date'][:4])) * 12 + (CUR_M - int(r['date'][5:7]))) if r['st'] == 'overdue' else 0

print('状态:', dict(collections.Counter(r['st'] for r in records)))

# ---------- 剔除净额为 0 且无已结款的（项目×供应商） ----------
# 例：新顺顺·祥晖外套（+450/-450 等退货对冲，净欠款 0）→ 不进汇总
bysub = collections.defaultdict(list)
for i, r in enumerate(records):
    bysub[(r['proj'], r['sup'])].append(i)
drop_ids = set()
for k, ids in bysub.items():
    owe = sum(records[i]['amt'] for i in ids if records[i]['st'] != 'settled')
    sett = sum(records[i]['amt'] for i in ids if records[i]['st'] == 'settled')
    if abs(owe) < 1e-9 and sett == 0:
        drop_ids.update(ids)
if drop_ids:
    cnt = collections.Counter((records[i]['proj'], records[i]['sup']) for i in drop_ids)
    print('剔除净额为 0 的（项目/供应商）:',
          {f'{p}/{s or "未填"}': n for (p, s), n in cnt.items()})
    records = [r for i, r in enumerate(records) if i not in drop_ids]

print('欠款总额: %.2f | 已结款: %.2f' % (
    sum(r['amt'] for r in records if r['st'] != 'settled'),
    sum(r['amt'] for r in records if r['st'] == 'settled')))

json.dump({'records': records, 'cur': [CUR_Y, CUR_M]},
          open('data/dataset.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=0)
print('saved data/dataset.json')
