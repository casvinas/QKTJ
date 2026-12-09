#!/bin/bash
# 只拉取 13 张项目下单表「应付」视图（含 采购日期 / 采购批次）
BASE=HFsFb4qmpaSdMssdNH2c6gXmnae
OUT=data/raw2
rm -rf "$OUT"; mkdir -p "$OUT"

declare -A T=(
  [马来自营]=tblKJDIZPPKDgJ6U
  [马来俏贝丽]=tbljI4tGKC8NriOJ
  [泰国俏贝丽]=tbluL1B0ZftABOdk
  [越南俏贝丽]=tbloWCNvMSForCs8
  [菲律宾俏贝丽]=tbl11QFmH63StkVS
  [菲律宾尔木萄]=tblICoEn1RGb60vH
  [哈萨克]=tblojeq6S2zvfoVV
  [俄罗斯]=tblRrsgczAPm3iZw
  [墨西哥]=tbloJ4cCy9ZlkwTx
  [智利]=tblpDToHhG3hq494
  [哥伦比亚]=tblYq6jjeukMMkyH
  [巴西]=tbl5eUsO7EDUm9dU
  [新顺顺]=tblP5b1nhPcbYWKU
)

# 投影字段：供应商/SKU/产品/数量/总价/应付日期/支付状态/财务支付 + 采购日期 + 采购批次
# 哈萨克额外带「批次」(B3xx，用于结款审批匹配)
declare -A F=(
  [马来自营]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次"
  [马来俏贝丽]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次"
  [泰国俏贝丽]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次"
  [越南俏贝丽]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次"
  [菲律宾俏贝丽]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次"
  [菲律宾尔木萄]="供应商|SKU号|产品名称|数量|总金额|应付日期|支付状态|财务支付日期|采购日期|采购批次"
  [哈萨克]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付时间|采购日期|采购批次|批次"
  [俄罗斯]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付日期|采购日期|采购批次"
  [墨西哥]="供应商|SKU号|产品名称|数量|总价|应付日期|付款状态|财务支付日期|采购日期|采购批次"
  [智利]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付日期|采购日期|采购批次"
  [哥伦比亚]="供应商|SKU号|产品名称|数量|总价|支付状态|财务支付日期|采购日期|采购批次"
  [巴西]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付日期|采购日期|采购批次"
  [新顺顺]="供应商|SKU号|产品名称|数量|总价|应付日期|支付状态|财务支付日期|采购日期|采购批次"
)

for name in "${!T[@]}"; do
  echo "== $name"
  fields=()
  IFS='|' read -ra arr <<< "${F[$name]}"
  for f in "${arr[@]}"; do fields+=(--field-id "$f"); done
  offset=0; page=0
  while :; do
    res=$(lark-cli base +record-list --base-token "$BASE" --table-id "${T[$name]}" \
      --view-id 应付 --format ndjson --output "$OUT/${name}_p${page}.ndjson" \
      --limit 2000 --offset "$offset" --as user "${fields[@]}" 2>&1)
    cnt=$(echo "$res" | grep -o '"records_count": [0-9]*' | grep -o '[0-9]*')
    more=$(echo "$res" | grep -o '"has_more": [a-z]*' | grep -o '[a-z]*$')
    echo "  page$page count=$cnt has_more=$more"
    [ "$more" = "true" ] || break
    offset=$((offset + cnt)); page=$((page+1))
    [ $page -gt 30 ] && break
  done
done
echo DONE
