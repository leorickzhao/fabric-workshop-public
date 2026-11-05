# 19 条规则：英文运行、中文释义

权威英文样例见 [ontology/rules.json](../ontology/rules.json)，`lineageTag` 用于追溯规则标识。
**这是业务语义参考，不是通用可执行验证语言或已完成部署的 Ontology 导出文件。**
规则、同义词、源权限、告警与动作是不同职责。校验器只检查明确的数据契约，
不是声称执行了 Ontology 规则。具体导入格式/实体名按新版 UI/API 核对。

| # | 英文规则名（与 JSON 对照） | 中文释义与边界 |
|---|---|---|
| 1 | Customer ID required | 客户键必填且可引用，唯一性由数据校验另查 |
| 2 | Sales customer reference must exist | 非空客户键必须存在；空值代表未关联交易，不是孤立外键 |
| 3 | Sale line sale reference must exist | 销售明细必须属于已存在的单头 |
| 4 | Sale line product reference must exist | 销售明细的商品必须存在 |
| 5 | Campaign start date must precede end date | 营销起始日期不能晚于结束日 |
| 6 | Promotion start date must precede end date | 促销日期范围有序 |
| 7 | Non-negative numeric values | 数量/金额/用量非负；金额字段为 budget_cny/revenue_cny/cost_cny |
| 8 | Fridge telemetry values must be valid | 湿度0–100、事件有日期；温度越界是调查线索，模拟异常保留，不自动丢弃/告警 |
| 9 | PII must be masked before exposure | 描述隐私目标；必须配置并验证实际源权限/脱敏，标签和语句本身不执行保护 |
| 10 | Store stock should not be negative | 在库量和补货阈值非负 |
| 11 | Sales total must reconcile | 含税 total=subtotal+tax_total；本教学税率0，不代表税法 |
| 12 | Sale line quantity must be positive | 销售明细数量大于0 |
| 13 | Employee cannot report to self | 员工不能是自己的经理；根员工经理键允许空 |
| 14 | Employee skill certification dates must be ordered | 技能起始日期≤到期日期；模拟标签不代表真实资质 |
| 15 | Product supplier reference must exist | 商品供应商外键存在 |
| 16 | Inwards goods references must exist | 入库引用商品、供应商和仓库均存在 |
| 17 | Store and warehouse managers must exist | 门店与仓库经理来自真实生成的员工维度 |
| 18 | Operational event dates must be present | 销售/入库/拣货/损耗日期必填，ISO 格式另由校验器检查 |
| 19 | Performance KPI score must be between 0 and 100 | 规范化 KPI 范围0–100，生成器据此限制 |

规则名含 must/should 不表示引擎会强制。PII 注解不替代 RLS/OLS/CLS；
新体验不直接连 Activator；Operations Agent 是独立产品，不是这些规则自动执行的后端。
同义词示例 `Cold Unit`→`Fridge` 只帮助解释，不改变数据、权限或温度阈值。

[官方规则说明](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-rules) /
[补充 metadata](../ontology/custom_attributes.json)。
