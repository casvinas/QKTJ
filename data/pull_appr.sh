#!/bin/bash
# 刷新两个付款审批定义的实例列表（全量；匹配时只取已通过+货物采购付款）
set -e
cd "$(dirname "$0")/.."

pull() {
  local code=$1 name=$2 out="data/appr_$2.ndjson"
  echo "== $name"
  lark-cli approval instances initiated \
    --definition-code "$code" \
    --page-all --page-limit 0 --page-size 100 \
    --format ndjson --as user > "$out.tmp"
  mv "$out.tmp" "$out"
}

pull 8AE32672-0809-42DB-8972-58E8A614E09F 柏灵
pull 4502576C-6719-45BE-9A7C-88536256418F 俏贝丽

echo "柏灵 $(wc -l < data/appr_柏灵.ndjson) 条 | 俏贝丽 $(wc -l < data/appr_俏贝丽.ndjson) 条"
