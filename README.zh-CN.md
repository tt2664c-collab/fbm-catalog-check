# FBM 商品资料检查器

上架前，把商品工作表另存为 UTF-8 CSV，在本地跑一遍。工具会标出必填项缺失、SKU 重复、价格格式不对、币种格式不对、图片链接格式不对和列数错位。不联网，不修改原表。

```sh
python3 catalog_check.py examples/catalog.csv
python3 catalog_check.py 你的商品表.csv --json > report.json
```

需要 Python 3.10 或更新版本，不用安装第三方包。表头至少包含 `sku,title,price,currency,image_url`，顺序不限。报告的行号对应原 CSV，含换行的记录按起始行计算。示例故意放了 6 个问题，涉及 2 行。

这不是亚马逊官方模板；只查资料格式，不校验平台规则、类目、权限或图片能否打开。遇到问题，提交虚构的最小复现，不要上传真实商品表和店铺数据。
