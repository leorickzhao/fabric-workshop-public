# Fabric IQ / Ontology 讲师资料与竞争边界

核对日期：2026-11-02。以下只使用公开文档，特性和许可可能更新；本地研究不替代具体租户验证。
课件应原创表达，不复制内部 PPT、受限图片或竞争卡。

## 讲解主线

Fabric IQ 以业务对象/关系/指标表达跨分析源的业务语义；Ontology 保存定义与源 bindings，
不是另一套数仓或任意查询引擎。Power BI DAX 继续由源模型拥有，可把已治理的指标语义供 AI 使用。
本课程从门店、冷柜、商品与配送链切入，把历史经营和实时业务遥测放到同一调查语境。
Graph 是可选能力，只有新图 schema 不会自动产生实例；有 GraphModel 才讨论 GQL。

| 能力/限制 | 讲解口径与公开依据 |
|---|---|
| 新 Ontology 体验 | [总览](https://learn.microsoft.com/en-us/fabric/iq/ontology/overview)；Ontology 为 preview；旧体验 2027-01-31 退役 |
| guided build | [Ontology Agent](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-agent)；Plan/Act 和委托身份，不默认跨本体/多态查询 |
| 源拥有指标 | [从语义模型生成](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-generate-from-semantic-models)；需 Read+Build，键/关系/时序仍需人工核验 |
| Data Agent | [概念/限制](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent)；概念页 GA 不代表全部集成 GA；只读、最多 5 源，同区域，正式问题英文 |
| 返回截断 | Ontology Agent 默认 SQL/KQL/GQL 1000 行、DAX 200 行；Data Agent 聊天展示 25×25 不等于全量结果 |
| 用户委托 MCP | [Ontology MCP](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server)；preview、付费门槛，当前不支持 Service Principal |
| 规则与动作 | [业务规则](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-rules)；描述性，不直接执行校验/动作，新体验无直接 Activator 集成 |
| 非 US/EU 设置 | [Data Agent 租户设置](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-tenant-settings)；跨地理处理/存储由管理员合规决策 |

## 竞品不是“没有语义”

| 产品 | 已有能力（公开依据） | 本课程可比较什么 |
|---|---|---|
| Palantir | [Ontology](https://www.palantir.com/docs/foundry/ontology/overview/)、[Actions](https://www.palantir.com/docs/foundry/action-types/overview/)：对象、关系、动作、函数、writeback | Fabric 组合与现有 OneLake/Power BI 资产适配；不能把描述性 rule 等同执行型 action |
| Databricks | [UC metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views)、[Genie](https://docs.databricks.com/aws/en/genie/)：指标、关系、语义 metadata 和治理下问数 | 不否认对方治理/语义/问数；按已有数据平台和指标资产选择 |
| Snowflake | [Semantic Views](https://docs.snowflake.com/en/user-guide/views-semantic/overview)、[Power BI 导入](https://docs.snowflake.com/en/user-guide/views-semantic/power-bi-ingestion)：实体/关系/metrics，部分 DAX 转译 | 对照 Fabric source-owned DAX 与导入/转译路径；不能说只有 Fabric 能复用 Power BI |

Fabric 的适用优势可表述为：**原生 OneLake、复用源模型指标语义、结合历史与业务实时数据、面向多个 agent 消费入口**。
这不是唯一性、无条件更低成本、零幻觉或准确率提升百分比承诺。当前无实测基准，不给定量排名。
演示可观测的是查询/引用/结果对账及访问拒绝，不从一个好答案推断全局正确。
