# Seller pilot / 卖家试用清单

真实试用尚未完成。先用样例确认你看到两条提醒，再在你自己的电脑上试。
The examples are fictional. No seller pilot results are claimed yet.

1. 在同一站点，用相同报表和筛选范围导出两份表。不要给测试专门改一个线上价格。
   Use existing snapshots from the same marketplace, report type and filters; note each export time and do not change a live offer just to test.
2. 先记两份报表的导出时间。用平时的方法先核对一小批变更，记下分钟数和需要复核的问题；再用工具跑相同样本，对照结果。
   Time your usual method and then this tool on the same small set of changes. Note false alarms and misses.
3. 库存归零也可能是正常售罄，报表也可能滞后。不要把提示当成误操作；核对原计划、上传处理结果或卖家后台。
   A fall to zero can reflect normal sales, and reports can lag. Verify alerts against intended edits, processing results, or Seller Central.
4. 只反馈报表类型、表头语言、粗略行数、耗时和确认的问题类型。不要上传原始报表、店铺资料或可辨认的 SKU。
   Share only report type, header language, approximate row count, time and issue categories. Never send real exports or identifiers.

```sh
python3 catalog_diff.py before.txt after.txt --summary-only
```

| Metric / 指标 | Your observations / 你的记录 |
| --- | --- |
| Report type, header language / 报表类型与表头语言 | |
| Approximate row count / 大致行数 | |
| Manual minutes, tool minutes / 人工与工具各耗时 | |
| Confirmed issues, false alarms, misses / 确认异常、误报、漏报 | |
| Would you use it again? Why? / 下次是否还愿意用？原因？ | |
