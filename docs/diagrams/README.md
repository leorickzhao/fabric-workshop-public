# 可编辑中文图示

两图均为原创文字节点与关系连线，不含第三方截图、产品图标或内部 PPT。
它们是**架构/业务示意，不是已部署证据**。

| 文件 | 用途 |
|---|---|
| [cc-retail-business.drawio.png](cc-retail-business.drawio.png) | 供应、配送、门店、会员销售、商品、库存损耗、车辆与冷柜温度 |
| [cc-retail-architecture.drawio.png](cc-retail-architecture.drawio.png) | 本机、Azure 订阅/RG/私网、Fabric SaaS，历史与实时两条路径 |

PNG 宽 3200 像素，含原生 draw.io XML；在 draw.io Desktop 中用 **File → Open** 打开 PNG，
即可选择和编辑各个节点及连接线。不要把它作为扁平图片导入空白画布。
每图只有这个 `.drawio.png` 是权威可编辑文件，不另行维护 `.drawio` 副本。
编辑后使用 **Export as → PNG → Include a copy of my diagram** 保留可编辑内容。

源码关系以 [场景](../scenario.md)、[架构事实源](../architecture.md) 为准。
图中的箭头不表示全部 Power BI 关系均启用双向过滤，也不表示跨引擎可以直接 SQL/KQL join。
实时 `LIVE-*` 行程按车辆/起仓/到店关联，不强连历史 Trips。
温控与损耗只构成调查线索，非因果；Ontology 规则不自动执行告警、权限或写回。

Azure 模板公网关闭、SAS 禁用；Private Endpoint 不能证明 Fabric Eventstream 或本机已连通。
实际连接器的网络和 Entra 支持仍是部署前门槛。Graph/外部 MCP 为可选，主图省略。
逐素材原创归属和发布裁定见 [资产表](../asset-register.json)。
