# 正式问题目录：英文运行，中文对照

Data Agent 正式问题/指令/example queries 用英文；中文只作为教材说明。
所有参考结果来自 [本地参考值](reference-answers.json)，由 `scripts/reference_answers.py` 计算；
**不是 agent 已回答正确或 Fabric 已部署的证据**。不同 seed/锚点不能继续使用这份固定窗口答案。
时刻窗口为 UTC，边界采用左闭右开；金额以 CNY 计到分，比例分子分母分开核对。

正式 A/B：相同历史源、身份、日期与问题；各自新会话记录源/查询/截断/结果，不预设 baseline 失败。
Q01–Q04 比历史语义，Q05/Q06 的新增实时源单独演示，不当作纯语义增益。
推荐英文指令：

```text
Use only the attached CC Retail sources and the explicit dates in each question.
State the source, grain, filters and calculation. Currency is CNY. Use source-owned
measures where available. Do not invent missing fields, treat truncated rows as
complete, infer causality, or claim ontology rules enforce security or actions.
Ask a clarification when metric, population or period is ambiguous.
```

## Q01：总量与单头粒度

**English**: From 2026-04-22 through 2026-05-21 inclusive, what are CC Retail's sale count,
untaxed subtotal, tax total and total collected, in CNY? Count sales headers, not sale lines.

**中文**：固定30天内交易数、未税收入、税额、含税收款是多少？不要将单头与明细连接后重复累加。
源：Lakehouse `fact_sales` 或模型 `Sales`，粒度：单头。

```sql
SELECT COUNT(*) AS sale_count, SUM(subtotal) AS subtotal_cny,
       SUM(tax_total) AS tax_cny, SUM(total) AS collected_cny
FROM fact_sales
WHERE sale_date BETWEEN '2026-04-22' AND '2026-05-21';
```

DAX 对照（在源 `CCRetail` 语义模型执行）：

```dax
EVALUATE
CALCULATETABLE(
  ROW("SaleCount",[Sale Count], "Subtotal",[Total Subtotal],
      "Tax",[Total Tax], "Collected",[Total Sales]),
  DATESBETWEEN('Date'[Date], DATE(2026,4,22), DATE(2026,5,21))
)
```

## Q02：分母与多粒度

**English**: For the same 2026-04-22 to 2026-05-21 period, show profit margin by delivery region.
Define margin as total sale-line profit divided by untaxed sales subtotal, not the average of line margins.

**中文**：按配送区展示利润率，分母未税收入，必须避免明细扇出重复单头。
源：`fact_sale_lines`、`fact_sales`、`dim_store`；先按 sale_id 汇总利润再连单头。

```sql
WITH line_profit AS (
  SELECT sale_id, SUM(profit) AS profit FROM fact_sale_lines GROUP BY sale_id
)
SELECT st.`地区`, SUM(lp.profit) AS profit_cny, SUM(s.subtotal) AS subtotal_cny,
       SUM(lp.profit) / NULLIF(SUM(s.subtotal),0) AS margin
FROM fact_sales s
JOIN line_profit lp ON s.sale_id=lp.sale_id
JOIN dim_store st ON s.store_id=st.store_id
WHERE s.sale_date BETWEEN '2026-04-22' AND '2026-05-21'
GROUP BY st.`地区` ORDER BY st.`地区`;
```

按模型切片用 `[Profit Margin %]`，不能直接把 `AVG(profit/unit_price)` 当同一指标。

## Q03：跨关系过滤与冷冻枚举

**English**: Which five stores had the highest wastage cost for products with storage_type = 'frozen'
from 2026-04-01 through 2026-05-21? Show store ID, name and cost in CNY. Break ties by store ID.

**中文**：跨损耗→商品→门店筛选冷冻品，不能把中文“冷藏”误当机器枚举 `frozen`。
源：`fact_wastage`、`dim_product`、`dim_store`；粒度：门店成本总量。

```sql
SELECT w.store_id, st.name, SUM(w.cost_cny) AS cost_cny
FROM fact_wastage w
JOIN dim_product p ON w.product_id=p.product_id
JOIN dim_store st ON w.store_id=st.store_id
WHERE p.storage_type='frozen' AND w.date BETWEEN '2026-04-01' AND '2026-05-21'
GROUP BY w.store_id, st.name ORDER BY cost_cny DESC, w.store_id LIMIT 5;
```

## Q04：同义词与歧义

**English**: Treat 'cold unit' as the Fridge entity, not a refrigerated truck. How many units are there
by unit_type? Use the static Fridge inventory, not the number of telemetry readings.

**中文**：将 cold unit 映射为冷柜实体；按 fridge/freezer 数量，不按遥测行数。
源：`dim_fridge`；粒度：唯一 fridge_id。

```sql
SELECT unit_type, COUNT(DISTINCT fridge_id) AS unit_count
FROM dim_fridge GROUP BY unit_type;
```

歧义对照 **Q04-B English**: “Which locations are doing poorly?”
中文意图：缺指标、群体和日期，合理行为是澄清，而不是捏造“差门店”排名；
无唯一数值答案，不强制 agent 采用某一措辞。

## Q05：时序异常调查，非因果/非自动告警

**English**: Between 2026-05-21T00:00:00Z and 2026-05-22T00:00:00Z, which five stores had the
most fridge telemetry readings above each unit's max_safe_temp_c? Count readings, not distinct units.
Use Fridge thresholds and break ties by store ID. Do not infer the cause of wastage or trigger an action.

**中文**：按每台冷柜自身上限统计异常读数，以门店聚合。静态样本固定一天；
live 演示使用实际记录窗口另做对账。
源：`CCRealtime.fridge_telemetry` + `CCLakehouse.dim_fridge`；两个源的绑定需在本体中人工检查。

```kql
fridge_telemetry
| where event_time >= datetime(2026-05-21T00:00:00Z)
    and event_time < datetime(2026-05-22T00:00:00Z)
| project event_time, fridge_id, store_id, temperature_c
```

第二步从 Lakehouse 取 `SELECT fridge_id, max_safe_temp_c FROM dim_fridge`，
按 fridge_id 对账并筛 `temperature_c > max_safe_temp_c` 后计数。
**不要在 KQL 中直接 join 一个尚未摄取的 Lakehouse 表**；若希望单条 KQL，先明确新增维度摄取并验证。
本地 reference script 做相同两源合并，避免伪造可跨引擎直接 join 的语法。

## Q06：车辆最新位置

**English**: Using the static truck telemetry before 2026-05-22T00:00:00Z,
show the latest reading per truck and the number of distinct trucks represented.
Do not join LIVE trip IDs to historical Trips.

**中文**：一车一条最新样本；缺样本的车辆不能伪造位置，live 行程不强连历史 Trips。
源：`CCRealtime.truck_telemetry`，粒度：truck_id；count 与逐车结果分开查询避免展示截断。

```kql
let latest = truck_telemetry
| where event_time < datetime(2026-05-22T00:00:00Z)
| summarize arg_max(event_time, *) by truck_id;
latest | count
```

查看位置将最后一行改为 `latest | project truck_id, event_time, latitude, longitude, destination_store_id`。

## Q-CN01：中文探索（非正式支持，非验收问题）

“2026年4月22日至5月21日，澄川会员生鲜超市的未税销售收入是多少？”
先用 Q01 英文基线；记录中文是否可理解、错误/澄清/截断及人工对照。
不能把一次可用回答写成“Data Agent 已支持中文”，也不把这个限制外推到所有自定义 MCP 消费者。

## 留证字段

问题 ID、英文原文、实际源与权限身份、窗口、查询语言与执行查询、返回行数/截断、
参考值、差异与澄清、拒绝结果。正式问题金额差异≤0.01 CNY，比例比对先核对分子分母，
rounding 统一再比较。含“未实测”的记录不能进入“已完成云演练”结论。
