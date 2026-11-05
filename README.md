# GCR Partner Fabric Ontology Workshop

以虚构的**澄川会员生鲜超市（CC Retail）**为例，用历史经营数据、Power BI 指标和冷链遥测构建 Fabric Ontology，再比较两种 Data Agent 查询路径。

22 家门店、8 个配送仓、42 种商品。所有数据均为合成数据，不包含真实个人信息或会费账务。

## 开始实验

1. 阅读[参会先决条件](docs/environment-setup.md#参会先决条件)，逐项确认。账号、容量、权限、网络和费用由学生自行准备，课程不提供共享资源。
2. 打开[学员指南](Instructions.md)，按步骤 ID 操作。Azure 创建说明见[环境准备](docs/environment-setup.md)，命令说明见[脚本与资源索引](docs/script-reference.md)。
3. 将各步骤的结果、查询与问题记入[实验记录](docs/workshop-trial-run.md)。

## 课程资料

| 资料 | 用途 |
|---|---|
| [学员指南](Instructions.md) | 本地数据、Lakehouse、模型、本体、实时、Agent 与收尾 |
| [环境准备](docs/environment-setup.md) | 条件清单、Azure 创建、资源关系和费用边界 |
| [脚本与资源索引](docs/script-reference.md) | 每个入口的作用、参数、输出和影响 |
| [一天议程](docs/agenda.md) | 360 分钟，不含午休与休息 |
| [场景与指标](docs/scenario.md) | CNY、日期窗口、设备与业务键 |
| [正式练习](docs/queries.md) | 英文问题、中文对照及 SQL/KQL/DAX |
| [架构](docs/architecture.md)与[可编辑图示](docs/diagrams/README.md) | 业务关系及本机/Azure/Fabric 边界 |
| [规则](docs/rules.md)与[术语](docs/glossary.md) | 业务上下文和能力边界 |
| [产品资料](docs/product-notes.md) | 公开来源与竞争比较 |
| [实验记录](docs/workshop-trial-run.md) | 记录操作结果、查询与问题 |

两张图示为内含 draw.io XML 的可编辑 PNG，可在 draw.io 中打开并修改。

## 本地工作目录

`<repo-path>` 表示本仓库在本机的根目录。Windows 使用 PowerShell，macOS 使用终端，先进入该目录：

```shell
cd "<repo-path>"
python --version
```

需要 Python 3.11+。macOS 若使用 `python3`，将后文命令中的 `python` 替换为 `python3`。后续本地命令均从仓库根执行；虚拟环境的解释器路径按 Windows/macOS 分别列出。

Azure 环境准备中的 PowerShell 命令使用 PowerShell 7（`pwsh`），Windows 和 macOS 均可运行。

不带 `--send` 的 producer 只输出 JSON。默认生成器会覆盖受管 CSV，操作前先读[脚本索引](docs/script-reference.md)。

## 实验约定

- 历史数据使用 seed 42、锚点 2026-05-21；正式销售问题使用固定日期，不使用运行当天的“最近 30 天”。
- 正式 Data Agent 问题与指令用英文，教材中文；中文问答单独探索。
- 本体规则不是权限、脱敏、告警或写回配置；温控与损耗相关不代表因果。
- 本课程保留第三方版权及 [MIT 许可](LICENSE)。
