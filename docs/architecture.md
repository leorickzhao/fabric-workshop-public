# 系统与业务关系：代码交付边界

本说明是图示/PPT 的架构事实源；配套[可编辑业务图与系统架构图](diagrams/README.md)含原生 draw.io XML。
代码、配置、图示和中文课件均已提供；云端链路尚未部署和试走。

## 三个边界

1. **本机**：标准库生成器→27 历史 CSV/2 静态遥测，校验器；默认 dry-run 的有界 producer。
2. **用户 Azure subscription / 专用 RG**：Bicep 新建两个 Event Hub 的 namespace、VNet/subnet、
   private endpoint、私有 DNS/link。Entra-only，公网关闭，无 keys/secret 输出、无自动 RBAC。
3. **Fabric 租户 / 容量 / workspace SaaS**：Lakehouse、Power BI semantic model、Eventstream、
   Eventhouse/KQL、Ontology、Data Agent。**这些 SaaS 对象不画进用户 RG/VNet**；
   Event Hubs 的 private endpoint 不等于 Fabric 已接入该 VNet。

## 数据与语义流

| 流向 | 契约/注意事项 |
|---|---|
| 生成器 → `data/*.csv` → `CCLakehouse` | 27 表，`Files/CC/raw`；严格类型、ISO 日期、CNY decimal、先确认替换 |
| Lakehouse → `CCRetail` Power BI 模型 | DAX 由源模型拥有；英文显示名，CNY 格式；新建目标不覆盖同名模型 |
| 本机 producer → Event Hubs | `cc-fridge-telemetry` / `cc-truck-telemetry`；Entra；5/30 分钟业务间隔 |
| Event Hubs → Fabric Eventstream | 两条源、每 hub 独立 `cg-eventstream`；网络/认证仍是上线阻塞项 |
| Eventstream → `CCEventhouse` KQL | `fridge_telemetry` / `truck_telemetry`；按字段名映射、UTC；附加字段可不映射 |
| 模型 + Lakehouse/KQL → Ontology | 实体/关系/属性/源 bindings；不是把全部数据复制成新数仓 |
| Ontology → agent | 英文正式问题；保持源授权；展示语言不等于查询语言受支持 |

静态 CSV 可以作为历史 KQL 样本，但它不是连续 live ingestion 成功的证据。
图模型/GraphModel 与外部 MCP 消费者为可选虚线分支，不是主线必购。
Operations Agent/Activator 不由本课程 Ontology rule 自动启动。

## 核心业务关系

Warehouse → Shipments → Shipment Lines → Product；Warehouse → Inwards Goods ← Supplier。
Store → Sales → Sale Lines → Product；Store → Fridge；Fridge → telemetry（按 fridge_id 与 event_time）。
Warehouse → Truck → Trips；Route 连接 origin warehouse / destination store；
live truck telemetry 按 truck_id、origin warehouse、destination store 接历史维度。
实时 `LIVE-*` trip ID 不强连历史 Trips，坐标直线插值不代表道路。
Employee 被经理/销售员/拣货员/司机角色引用，Customer 可为空的销售关联不代表丢失会员。

关系方向用于说明业务，不等于 Power BI 全部启用双向过滤。为避免星型模型歧义，
notebook 的部分候选关系未激活；创建 Ontology 后人工核对需要的业务关系和键。
源码补充 JSON 只含 Fridge/Customer，**不是完整本体导入包**。

## 安全、口径与能力边界

- 本体 rule/PII 注解是描述，不执行脱敏、授权、告警或写回；源 RLS/OLS/CLS 和消费端行为另测。
- 源拥有 DAX、历史与实时统一业务对象、OneLake 及多消费者是 Fabric 的组合价值；
  不宣称竞品没有本体/语义/动作，也无性能/准确率/成本 benchmark。
- A/B 比较保持相同数据、身份、时间窗、问题，新增实时数据单独演示。
- Ontology/Ontology Agent/MCP 的 preview 状态与 Data Agent 概念页 GA 分开。
  Data Agent 不支持非英语正式问题，中文探索单列；具体集成状态按使用时文档核对。
- 新体验旧版迁移窗口：旧 Ontology 体验计划于 2027-01-31 退役；
  迁移复制 item 后需重连消费者/监控，不能假定 endpoint 不变。

公开能力依据见 [产品资料与竞争边界](product-notes.md)；云配置门槛见 [环境准备](environment-setup.md)。
