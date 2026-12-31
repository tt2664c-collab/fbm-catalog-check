# FBM 商品资料检查器

## Shopify：批量导入库存之前，先看看会改到哪里

```sh
python3 shopify_preflight.py examples/shopify-planned.csv --fresh-export examples/shopify-fresh.csv --only-location East
```

支持 Shopify **库存 → All states（所有状态）** 的 UTF-8 CSV，不支持 Available 简表或商品目录。
导入前能查是否改到了不打算动的仓库、库存是否会归零、当前库存值是否被清空。
还可以拿同一店铺、同一批仓库的最新未编辑导出核对，提前发现库存已变化或对象已经对不上的行。

按商品 Handle、规格、仓库和可选货位匹配，不拿 SKU 当唯一键。新数量空白不会改库存，
负整数和 `Not stocked` 是合法输入。重复目标、非整数、缺必要标识报错。
退出码 0 正常、1 需复核、2 输入有误。加 `--summary-only` 时，正常输出只含计数。

全部在本地检查，不连后台也不修改文件。它只核对库存数量，不校验货位修改、商品尺寸、
报关编码等其他字段；最新导出的数据也可能在正式导入前变化。示例使用虚构商品。
[Shopify 官方格式说明](https://help.shopify.com/en/manual/inventory-and-locations/setup/inventory-csv)

## 30 秒看懂一次库存对比

```sh
python3 catalog_diff.py examples/before.txt examples/after.txt
```

模拟样例会提醒两处：价格从 19.99 掉到 12.99，库存从 7 变成 0。
只在其中一份表出现的 SKU 会单列，这不等同于在亚马逊被添加或下架。
换成自己文件时，要使用**同一店铺、同一站点、同一种报表、同样筛选范围**的两份完整导出。
缺少币种列时无法确认币种。工具只读文件，不会在亚马逊上执行改价或库存变更。

- 默认提醒涨跌绝对幅度达到 20% 的价格变化，可用 `--price-alert-pct 10` 自定义。
- 空白不等于零，会单独计数。缺库存列、SKU 重复、数据行错列、显式币种冲突或没有重合 SKU 时，会停止对比。
- `--summary-only` 的正常输出只给计数，不含 SKU 和商品数据；`--json` 含明细。
- 退出码：0 无提醒（可能仍有普通变更），1 有提醒，2 输入无效。

目前验证基于合成样例和自动测试，尚未有真实卖家试用结果。想试用可以参照[试用清单](PILOT.md)。

## 检查单份文件

上架前，把商品工作表另存为 UTF-8 CSV，在本地跑一遍。工具会标出必填项缺失、SKU 重复、价格格式不对、币种格式不对、图片链接格式不对和列数错位。不联网，不修改原表。

```sh
python3 catalog_check.py examples/catalog.csv
python3 catalog_check.py 你的商品表.csv --json > report.json
```

需要 Python 3.10 或更新版本，不用安装第三方包。表头至少包含 `sku,title,price,currency,image_url`，顺序不限。报告的行号对应原 CSV，含换行的记录按起始行计算。示例故意放了 6 个问题，涉及 2 行。

这不是亚马逊官方模板；只查资料格式，不校验平台规则、类目、权限或图片能否打开。遇到问题，提交虚构的最小复现，不要上传真实商品表和店铺数据。

## v0.2：直接检查导出的文本表

支持逗号、Tab、分号分隔文本，自动识别 UTF-8 和带 BOM 的 UTF-16。看到 `seller-sku` / `Seller SKU` 则按导出表模式，只要求有 SKU 和价格；例如没有币种或主图列时，会明确列为「未检查」，不会替你猜。其他表默认用原来的五列检查模式。

```sh
python3 catalog_check.py examples/listing-export.txt
python3 catalog_check.py 你原来的导出.txt --schema-only
python3 catalog_check.py 你的商品表.csv --profile listing-export --column 'sku=店内编号'
```

`--schema-only` 只显示表头识别结果，不输出商品行。不支持直接读取 XLSX 工作簿；如已有 CSV/TXT 导出，不用另存。示例是模拟数据，尚未用实际店铺数据验证。要报告兼容性问题，只需提供脱敏表头和虚构的一行数据，不要发订单、客户或店铺资料。

## v0.2.1：亚马逊库存报表兼容性

按 [Amazon 官方报表字段](https://developer-docs.amazon.com/sp-api/docs/report-type-values-inventory) 验证了三种英文结构：Inventory Report、Open Listings Report Lite、All Listings Report。直接读带 UTF-8 BOM 的 Tab 文本，不必在 Excel 里重命名列。库存数量存在且非空时，检查是否为非负整数；零库存不是异常，空库存不在此检查中。

```sh
python3 catalog_check.py 你的库存报表.txt --summary-only
python3 -m unittest discover -s tests -v
```

汇总模式只打印分类计数，不输出 SKU 或价格。测试按公开字段生成样本，并不代表有人用真实卖家报表验证过。币种/格式、不同语言表头和其他报表仍需按实际情况核对；工具未覆盖 Amazon 上架规则。
