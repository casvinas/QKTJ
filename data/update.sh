#!/bin/bash
# 每日更新流水线：飞书应付视图 + 结款审批 → 重建数据 → 生成 HTML → 校验 → 推送 GitHub
# 用法: bash data/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "[1/5] 拉取应付视图（13 张项目下单表）"
bash data/pull.sh

echo "[2/5] 拉取结款审批（柏灵/俏贝丽付款申请）"
bash data/pull_appr.sh

echo "[3/5] 构建数据（归组/审批匹配/零值剔除）"
python data/build_data.py

echo "[4/5] 生成 HTML"
python data/make_html.py
cp 供应商欠款统计.html index.html

echo "[5/5] 校验"
node data/validate.js index.html

if git remote get-url origin >/dev/null 2>&1; then
  echo "[推送] 提交并推送到 GitHub"
  git add index.html \
    data/pull.sh data/pull_appr.sh data/build_data.py data/make_html.py \
    data/template.html data/validate.js data/update.sh
  if git diff --cached --quiet && [ "$(git rev-list origin/main..main --count 2>/dev/null || echo 0)" -eq 0 ]; then
    echo "[推送] 数据无变化，跳过"
  else
    if ! git diff --cached --quiet; then
      git commit -m "data update $(date '+%F %R')"
    fi
    # 代理偶发 502，推送失败自动重试 3 次
    push_ok=0
    for i in 1 2 3; do
      if git push; then push_ok=1; break; fi
      echo "[推送] 第 $i 次失败，5 秒后重试"
      sleep 5
    done
    if [ "$push_ok" -ne 1 ]; then
      echo "[推送] 失败：GitHub 连接不可用（代理 502），数据已本地提交，下次运行会自动补推"
      exit 1
    fi
    echo "[推送] 完成"
  fi
else
  echo "[推送] 未配置 origin 远程，跳过（仅本地生成）"
fi

echo "DONE $(date '+%F %R')"
