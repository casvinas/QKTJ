#!/usr/bin/env node
// 校验生成页面：DATA占位符 / JS语法 / 内嵌数据完整性 / DOM桩运行 / 关键渲染结构
// 用法: node data/validate.js [文件]   默认 index.html
const fs = require('fs');
const file = process.argv[2] || 'index.html';
const fail = m => { console.error('VALIDATE FAIL: ' + m); process.exit(1); };

const html = fs.readFileSync(file, 'utf8');
if (html.includes('/*__DATA__*/')) fail('DATA 占位符未替换');

const m = html.match(/<script>([\s\S]*)<\/script>/);
if (!m) fail('找不到 <script>');
const src = m[1];

try { new Function(src); } catch (e) { fail('JS 语法错误: ' + e.message); }

const dm = src.match(/const DATA = ([\s\S]*?);\s*\nconst \{cur/);
if (!dm) fail('找不到 DATA 边界');
let data;
try { data = JSON.parse(dm[1]); } catch (e) { fail('DATA JSON 解析失败: ' + e.message); }

if (!data.records || data.records.length < 1000) fail('records 数量异常: ' + (data.records || []).length);
if (data.records.some(r => r.grp === undefined)) fail('存在缺失 grp 的记录');
if (!data.kpi || !(data.kpi.owe > 0)) fail('kpi.owe 异常');
if (!data.kpi.supg || !data.kpi.sup) fail('kpi 供应商统计异常');
// 新增：累计待付（逾期+本月）与已结款明细入口
if (!(data.kpi.ovd >= 0)) fail('kpi.ovd 异常');
if (!(data.kpi.td > 0)) fail('kpi.td 异常');
if (data.kpi.td > data.kpi.owe + 1e-6) fail('kpi.td 大于欠款总额');
if (!(data.kpi.settn > 0) || data.kpi.settn !== (data.records || []).filter(r => r.st === 'settled').length)
  fail('kpi.settn 与已结款记录数不一致');
if (!('pay' in (data.records[0] || {})) || !('fpay' in (data.records[0] || {})))
  fail('records 缺少 pay/fpay 字段（已结款转款核对需要）');
if (!/showSettled/.test(src)) fail('缺少已结款明细入口 showSettled');

// 口径：审批通过但未实际转款的「待转款」必须计入欠款
if (data.kpi.pset === undefined || data.kpi.psetn === undefined) fail('缺少 kpi.pset/psetn（待转款）');
const recs = data.records || [];
const pendRecs = recs.filter(r => (r.settle || []).length && r.st !== 'settled');
if (pendRecs.length !== data.kpi.psetn ||
    Math.abs(pendRecs.reduce((s, r) => s + r.amt, 0) - data.kpi.pset) > 0.01)
  fail('kpi.pset 与明细不一致');
const oweCalc = recs.filter(r => r.st !== 'settled').reduce((s, r) => s + r.amt, 0);
if (Math.abs(oweCalc - data.kpi.owe) > 0.01) fail('kpi.owe 与明细不一致（待转款未计入欠款？）');
// 已结款只能是「有审批标注 且 已实际转款」的记录
const PAY_OK = ['已全部支付', '已付款', '已支付', '已付'];
const settledRecs = recs.filter(r => r.st === 'settled');
if (settledRecs.some(r => !(r.settle || []).length)) fail('存在无审批标注的 settled 记录');
if (settledRecs.some(r => !r.fpay && !PAY_OK.some(k => (r.pay || '').includes(k))))
  fail('存在未实际转款却计为已结款的记录');

// DOM 桩运行（渲染视图1/视图2/KPI/chips）
const store = {};
function El(id) {
  return { id, _h: '', get innerHTML() { return this._h; }, set innerHTML(v) { this._h = v; store[id] = v; },
    textContent: '', style: {}, dataset: {},
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    addEventListener() {}, querySelectorAll() { return []; }, querySelector() { return null; },
    appendChild() {}, parentElement: null, onclick: null };
}
const els = {};
global.document = { getElementById: id => (els[id] = els[id] || El(id)), querySelectorAll: () => [], addEventListener() {}, body: El('body') };
try { new Function(src)(); } catch (e) { fail('DOM 桩运行错误: ' + e.message); }

const v1 = store['v1'] || '', v2 = store['v2'] || '', chips = store['chips'] || '';
if (!v1) fail('视图1 未渲染');
if (!v2) fail('视图2 未渲染');
if (!/<th>采购批次<\/th>/.test(v2)) fail('视图2 缺少采购批次列');
if (/<th>SKU<\/th>/.test(v2)) fail('视图2 不应含 SKU 逐行列');
if (!/class="subtot"/.test(v1)) fail('视图1 缺少小计行');
if (!chips) fail('项目 chips 未渲染');

const yuan = n => '¥' + Math.round(n).toLocaleString('zh-CN');
console.log(`VALIDATE OK: ${file} | records=${data.records.length} | 欠款=${yuan(data.kpi.owe)} | ` +
  `累计待付=${yuan(data.kpi.td)}(逾期${yuan(data.kpi.ovd)}+本月${yuan(data.kpi.due)}) | ` +
  `已转款=${yuan(data.kpi.sett)}/${data.kpi.settn}条 | 待转款(计入欠款)=${yuan(data.kpi.pset)}/${data.kpi.psetn}条 | ` +
  `待发货=${data.kpi.pend} | 供应商组=${data.kpi.supg}/${data.kpi.sup} 家 | 审批=${Object.keys(data.apprs).length} 笔`);
