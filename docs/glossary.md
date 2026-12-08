# 中英术语与边界

| 术语 | 中文解释与使用约定 |
|---|---|
| Fabric IQ | Fabric 中让业务语义供 AI 理解和使用的能力组合，不是另一个数仓 |
| Ontology / Entity type | 本体 / 实体类型：业务对象的定义、属性、关系与绑定 |
| Binding | 源绑定：连接现有数据，不意味着把所有数据复制进 Ontology |
| Semantic model / Measure | 语义模型 / 度量；Power BI DAX 仍由源模型拥有 |
| Business rule | 业务规则；描述性语义，不会自动执行校验、脱敏、授权或告警 |
| Lakehouse / OneLake | 湖仓 / Fabric 数据湖；示例目标 `CCLakehouse` |
| Eventhouse / KQL | 实时分析存储 / 查询语言，与 Lakehouse 的 SQL 分开 |
| Eventstream / Event Hubs | Fabric 流处理 / Azure 消息摄取；不是同一资源 |
| Data Agent | 正式运行问题和示例使用英文；中文教材不改变产品语言支持边界 |
| Ontology Agent / MCP | 本体引导创建/使用体验及模型上下文协议；按各自身份与支持矩阵验证 |
| Graph / GQL | 可选图模型 / 图查询；只有 schema 不等于有图实例，需 GraphModel |
| RLS / OLS / CLS | 行/对象/列级源权限；不是写一条本体规则就自动强制 |
| Warehouse / Region | 配送仓 / 地区；CSV 列名为 `province`，值为完整中文省级行政区名称（包括直辖市） |
| Subtotal / Total | 未税收入 / 含税收款；本示例模型税率为 0，不作真实税务解释 |
| CNY / UTC | 人民币 / 协调世界时；展示时区与事件存储时区分开 |
| Dry-run / Deploy | 只生成本地事件 / 实际创建云资源；前者不证明后者成功 |
