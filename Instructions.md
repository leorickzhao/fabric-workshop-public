# Fabric IQ Ontology 操作指南

以澄川会员生鲜超市为例，完成历史数据、指标模型、本体、冷链遥测及 Agent 对照实验。

**开始前**：逐项确认[运行先决条件](docs/environment-setup.md#运行先决条件)，准备自己的账号、容量、权限和网络。

按 S01–S11 操作。每次新开本地终端，先按 [README](README.md#本地工作目录)进入 `<repo-path>`；脚本详解见[索引](docs/script-reference.md)。

## 名称约定

| 对象 | 本指南使用的名称 | 是否可以改 |
|---|---|---|
| workspace | `CCWorkshop-<your-suffix>` | 可以；创建后始终使用同一个 |
| Lakehouse / 模型 | `CCLakehouse` / `CCRetail` | 建议保留；改名必须同步 notebook 参数、提示和绑定 |
| Ontology | `CCOntology` | 可以；Agent 选择真实 item |
| Eventhouse / KQL database | `CCEventhouse` / `CCRealtime` | 建议保留；数据库名变更同步配置 |
| Eventstream | `CCFridgeStream` / `CCTruckStream` | 可以；两条源分别配置 |
| Data Agent | `CCBaseline` / `CCOntologyAgent` | 可以；两者用途不可混淆 |
| namespace / RG / subscription | 环境指南中的个人变量（命名空间 / 资源组 / 订阅） | 必须替换成自己的实际目标 |

`<your-suffix>` 等尖括号内容是待替换值，不是要原样输入的名称。实体 ID、字段名、`frozen` 等枚举不翻译。模型显示名保留英文，正式问题英文运行。

## S01：生成并校验本地数据

在仓库根执行：

```shell
python scripts/generate_data.py --seed 42 --anchor-date 2026-05-21
python scripts/validate_workshop.py --json
```

第一条覆盖生成受管 CSV；需保留自行修改的数据时先备份或使用独立 `--output-root`，见脚本索引。第二条只读校验，不连接 Azure。（使用独立输出时，校验命令也要加 `--root <相同输出目录>`；修改锚点日期时还要加 `--anchor-date <相同日期>`，否则校验的不是刚生成的数据或日期口径。完整 workshop 的 notebook 查询和参考值使用默认日期窗口，因此建议保留 `2026-05-21`；自定义锚点仅保证本地生成和校验口径一致，不会自动更新后续固定日期查询或预期结果。若将自定义数据用于后续步骤，必须同步调整 notebook 的 `ANCHOR_DATE`、相关查询窗口及预期结果。）

预期 `passed: true`、`errors: {}`，共 27 历史 CSV 与 2 静态遥测；22 店、8 仓、42 商品、248 冷柜、73 车辆。（`counts` 是校验结果 JSON 中按 CSV 文件名、不含扩展名列出的数据行数；车辆总数是 73，实时示例只发送状态为 Active 的 52 辆。）保存 `counts`，S03 将与 Delta 行数比较。失败时按 `errors/examples` 查文件，不上传不合格版本。销售 `customer_id` 空值表示未关联客户，不是孤立外键。

## S02：创建 workspace 与 Lakehouse

1. 浏览器打开 [Fabric Portal](https://app.fabric.microsoft.com)，检查右上角账号和租户。
2. 左侧 **Workspaces** → **New workspace**，填写自己的 `CCWorkshop-<your-suffix>`。（已有获准用于本示例的 workspace 时可复用；确认名称、容量及操作范围，不覆盖其他人的 item。）
3. 在创建面板 **Advanced** 中选择符合条件的已有容量；若当前界面将容量选择放在创建后，进入 **Workspace settings** 的 **License info / Capacity** 核对并关联同一容量，再继续。（复用 workspace 时无需重新创建；按授权核对已有容量，不擅自更改配置。）没有可用容量时停止，不选择购买或试用来替代未确认条件。
4. 选择 **Apply**。进入刚创建的 workspace，确认名称和容量符合记录。（复用时跳过创建和 Apply，直接进入已确认的 workspace。）
5. workspace → **New item**，搜索 **Lakehouse**，名称填 `CCLakehouse`，取消勾选 **Lakehouse schemas**，然后选择 **Create**。（本指南统一采用不启用 schemas 的路线，不代表 Fabric 必须关闭该功能；它与 notebook 中的表字段定义、按日期分区是不同概念，示例元数据中的 `dbo` 也不代表必须启用。若同名 Lakehouse 已存在，先核对归属及 Explorer 的 **Tables** 下是否有 `dbo` schema 分组，不要直接覆盖、删除或重建。）
6. 打开 Lakehouse，在 Explorer 的 **Files** 下创建文件夹 `CC`，再在其中创建 `raw`。打开 `raw` → **Upload** → **Upload files**，选择本地 `data` 目录里的全部 27 CSV。（若 S01 使用了 `--output-root`，这里选择该输出目录下的 `data`，而不是仓库根目录下的 `data`；若目标已有文件，先核对归属及覆盖影响。）
7. 核对位置是 **Files/CC/raw**，没有多一层 `data`，没有上传 `telemetry` 样本；检查文件名/数量。不要用 **Load to tables** 自动推断生成另一套表，下一步会显式建表。

预期 workspace 中有自己的 Lakehouse，Files 下有 27 CSV；此时还不是 Delta 表。无上传入口、容量不可用或组织要求额外上传服务时，先处理条件，不继续假定上传成功。

## S03：导入 notebook、建表与加载

1. 回到 workspace，用 **Import** → **Notebook** → **From this computer** 上传以下三个文件：`01_create_schema_nopart.ipynb`、`02_ingest_csvs.ipynb`、`03_build_semantic_model.ipynb`。（文件位于仓库的 `notebooks` 目录；`nopart` 是本示例使用的未分区版本，不要再对同一 Lakehouse 运行分区版。）
2. 打开第一份 notebook，在左侧 Lakehouse Explorer 用 **Add lakehouse** → **Existing lakehouse**，选择本 workspace 的 `CCLakehouse`，用图钉设为默认 Lakehouse。另两份 notebook 也执行相同挂载操作；若已启动 session 后更换默认目标，先重启 session 再执行，避免写向旧挂载。
3. 第一份 notebook 的参数单元确认 `LAKEHOUSE="CCLakehouse"`、`ANCHOR_DATE="2026-05-21"`，并与 S01 生成数据时使用的锚点一致。（完整 workshop 的固定查询和参考值按默认锚点编写；使用自定义锚点时，须先同步调整相关日期窗口及预期结果。）核对专用目标后，仅将 `CONFIRM_DEDICATED_WORKSHOP` 改为 `True`。首次运行保留 `ALLOW_REBUILD_DATE_DIMENSION=False`。
4. 逐单元运行到日期维度结束，等待 Spark 启动和每个单元完成。不要执行尾部 Markdown 中的 KQL 命令；它们留给 S06。
5. 回 Lakehouse 刷新 **Tables**，应有 27 张历史业务表及额外 `dim_date`。（此时尚未由本次 `02_ingest_csvs` 导入 CSV；复用的业务表可能已有数据，首次建表成功后 `dim_date` 已由第一份 notebook 填充。）若日期表已存在触发停止，先核对是否重复执行；不要为绕过错误直接允许重建。
6. 打开 `02_ingest_csvs`，确认默认 Lakehouse 与 `RAW_PATH="Files/CC/raw"`。它会**逐表覆盖** 27 张业务表，确认目标是专用示例资源后才把 `ALLOW_TABLE_REPLACE` 从默认的 `False` 改为 `True`。重跑前无需先清空表；此 notebook 不修改 `dim_date` 或原始 CSV。
7. 从参数单元开始逐段运行。默认 `VERIFY_FULL_CONTENT=False` 时，只比较每张表转换后的 CSV 与写入表的行数，输出 `count only verified`；行数相同不代表内容相同。需要核对完整内容时，在运行前设为 `True`，会比较全部行（包括重复行），但会增加 Spark 负载和容量消耗。无论哪种方式，都要将导入行数与 S01 的 `counts` 比较；`stores` 对应 `dim_store` 等映射见[脚本索引](docs/script-reference.md#notebook)。
8. 运行末尾固定窗口商品查询，检查有商品名、数量、收入。（查询中的 `units` 是销售数量，`revenue` 是明细未税收入；窗口为 2026-04-22 至 2026-05-21。）可选 OPTIMIZE/Z-ORDER 单元不属于必做项，不为此实验额外消耗容量。（它用于整理 Delta 文件布局以优化查询，不是导入数据的必要步骤。）

字段缺失、多列或顺序不符、日期/金额转换异常，或行数、已启用的内容核对不匹配时立即停止。导入不是 27 表的整体事务：已成功表不会回滚；行数和内容在写入后核对，失败也不会撤销当前表已提交的覆盖。先记录失败表与已完成表，再修复输入并确认覆盖范围。`CREATE TABLE IF NOT EXISTS` 也不是更新已有 schema 的迁移操作。

默认使用未分区路线；`01_create_schema.ipynb` 是替代方案，不能紧接着在同一 Lakehouse 运行。金额为 `DECIMAL(18,2)`；`sale_time` 是时刻字符串，行程中如 `2026-05-21T09:30+00:00` 的带偏移时间按 UTC timestamp 解析，秒和 1–9 位小数秒可选，Spark 保留微秒精度。

## S04：生成并检查 CCRetail 模型

1. 打开 `03_build_semantic_model`，确认 S03 已完成且默认 Lakehouse 正确。
2. 运行依赖单元 `%pip install semantic-link-labs`，记录实际版本。（安装后可在新 Python 单元运行 `import importlib.metadata as m; print(m.version("semantic-link-labs"))`。）安装失败先处理 Fabric 环境，不在本机安装 Spark 冒充运行。
3. 参数设 `DATASET="CCRetail"`、`LAKEHOUSE="CCLakehouse"`、`WORKSPACE=None`。（默认优先使用挂载 Lakehouse 所在的 workspace；未挂载时才使用 notebook 所在的 workspace，需确认它是目标空间。显式填写 `WORKSPACE` 时，本 notebook 同时用它指定源 Lakehouse 和模型的工作区；源和模型分处不同 workspace 需另行调整代码及权限。）
4. 确认新建目标后，将 `CONFIRM_NEW_WORKSHOP_MODEL=True`，从参数单元开始依次执行模型创建、显示名称、分类、关系、度量及视图单元。
5. 回 workspace 打开 `CCRetail` semantic model，查看关系与 measures。Sales 和 Sale Lines 是不同粒度；不要将每条销售明细当成一笔销售。注释掉的候选关系不是已激活关系。
6. 对照下面的指标表。在 notebook 新建一个 Python 单元，用源模型执行 Q01 DAX，不使用 agent 作为唯一校验：

```python
import sempy.fabric as fabric
display(fabric.evaluate_dax(
    dataset="CCRetail",
    workspace=WORKSPACE,
    dax_string="""
EVALUATE
CALCULATETABLE(
  ROW("SaleCount",[Sale Count], "Subtotal",[Total Subtotal],
      "Tax",[Total Tax], "Collected",[Total Sales]),
  DATESBETWEEN('Date'[Date], DATE(2026,4,22), DATE(2026,5,21))
)
"""))
```

| 指标 | 正确定义 |
|---|---|
| Total Sales / Total Subtotal | 含税收款 / 未税收入，当前税为 0 但概念不同 |
| Total Profit / Profit Margin % | 明细利润合计 / 利润合计除以未税收入 |
| Customer Count | 不同客户数，排除空客户 |
| Energy Cost CNY / CTR / Conversion Rate | 能耗成本 / 汇总点击除曝光 / 汇总转化除点击 |

预期 Q01：56,995 单，subtotal 与 collected 均为 100,376,744.84 CNY，tax 为 0。（此结果以 S01 的默认 seed、锚点和数据完整导入为前提；自定义数据或日期不能直接套用。）金额与[参考值](docs/reference-answers.json)对到分；显示格式可能取整，应查原始返回值。

检查到同名模型时会停止，不自动删除。（若同名检查返回零行零列并报 `KeyError: 'Dataset Name'`，不能据此认定没有同名模型；先核对实际工作区和可见模型，不要移除检查后继续创建。）中途配置失败可能留下部分模型；记录失败单元，核对权限/字段后再选择恢复或新的示例名称，不盲目整本重跑。此时不承诺完整财年 YTD。

## S05：建立 baseline 与 Ontology

### S05-A：baseline Data Agent

1. workspace → **New item**，搜索 **Fabric data agent**，创建 `CCBaseline`。
2. 在自动打开的 OneLake catalog 中选择自己的 `CCRetail` → **Add**；在 Explorer 中勾选 Q01–Q04 所需表。（模型中的显示名为 `Sales`、`Sale Lines`、`Store`、`Products`、`Wastage`、`Fridge` 和 `Date`。）仅连接该历史模型，不额外连接遥测或其他业务源。
3. 打开 **Data agent instructions**，粘贴[问题目录](docs/queries.md)开头的英文指令。（复制“推荐英文指令”下的文本块，不是下面各问题的 SQL/KQL。）本路线的 semantic model 与 ontology 不支持添加 example query/question pairs；不要寻找 SQL/KQL 源才有的示例入口。
4. 在聊天区新建会话，依次提交 Q01–Q04 的英文原文。（Q04-B 是另一个需单独提交的歧义问题。）展开响应中的查询/步骤详情，保存来源、DAX/SQL、结果和是否截断。Q04-B 应要求澄清而非随意排名。
5. 将结果记录为 baseline。不预设它失败，也不把只返回少数明细认作全表聚合证明。

预期至少能追溯问题和实际来源；数值不一致先查身份、源、窗口和查询，不修改参考值迎合 agent。

### S05-B：从模型生成本体

1. 回 workspace 选择 `CCRetail`，在 ribbon 或 **...** 菜单选择 **Generate Ontology**。
2. 输入 `CCOntology`，确认目标 workspace，选择 **Create**。入口不可见时先检查先决条件与 Read+Build，不自行启用 tenant 设置。
3. 打开本体，逐一查看 Store、Products、Sales、Sale Lines、Fridge、Warehouse、Shipments、Customer 的实体详情，核对 **Properties / Relationships / Metrics**。
4. 在实体 **Configure** 中检查 keys：Store 为 Store ID、Fridge 为 Fridge ID、Sales 为 Sale ID。Sale Lines 需要 Sale ID + Product ID，不能仅按 Sale ID 去重。（当前生成器保证同一销售单中的商品不重复；换用其他数据时先核对这两列的组合是否唯一。）字段名以生成后的实际显示名为准；缺失键按当前编辑器选择这些已存在属性，保存后检查，不接受 agent 凭空造键。
5. 检查关系是否已绑定。若 Store–Fridge 关系缺失，Home → **Add relationship**，给出唯一名称，origin 选 Store、target 选 Fridge → **Create**；打开关系详情，直接关联时不启用 **Use mapping table?**，两端选择各自 Store ID 属性并保存。检查 origin/target 与属性，不只看画布有连线。
6. 同样核对 Sales–Sale Lines 的 Sale ID、Sale Lines–Products 的 Product ID、Shipments–Warehouse 的 Warehouse ID。需要 mapping table 的关系按实际 source table 配置，不用不存在的 join 表。
7. 在 Metrics 检查源模型与 `[Total Sales]`、`[Profit Margin %]` 的来源。DAX 仍由源模型拥有，不另造一套度量。
8. 在本体 **Explorer** 展开 **Overview** → **Rules**。选择 **+ Create rule**（已有规则则 **New rule**），Rule name 填 `Sales total must reconcile`，Rule definition 填 `Sales total must equal subtotal plus tax_total. The workshop uses a zero tax rate; this is not a tax policy.`。
9. **Linked ontology concepts** → **Add concept** → **Entity types** 选 Sales → **Save**，再在规则详情 **Save**。返回 Rules 列表，打开该条核对内容及关联。其他规则可按[中文释义](docs/rules.md)逐条补充；19 条 JSON 是参考，不是完整可执行部署包。保存失败先查必填项/重名，不把规则当授权、脱敏、告警或写回。

可选 Ontology Agent 辅助：打开 **Ontology agent**，在 **Plan** 模式提交下列提示，先审阅提议，再自行决定是否切 **Act** 应用。它不是替代上述人工核对：

```text
Use the existing CCRetail semantic model to build the CC Retail workshop ontology.
Reuse source-owned measures. Plan first and ask me to review.
Identify keys and relationships for Store, Products, Supplier, Warehouse, Fridge,
Sales, Sale Lines, Shipments, Employee and Customer.
Do not invent missing fields or perform operational actions.
Explain incomplete bindings and preserve source access controls.
```

逐项检查实体键、关系、数据源及 metric；发现缺失项时记录具体绑定以便排查。GraphModel 是可选的图执行层，执行 GQL 前需先创建 GraphModel。

## S06：准备 Eventhouse 和 KQL 表

开始实时连接前按[环境准备 A01–A04](docs/environment-setup.md#a01确认自己的-azure-目标)完成自己的 Azure 对象，并确认连接门槛。（A01–A04 包含 Azure 资源创建和角色配置，其中资源会产生费用；若只学习本节 Eventhouse/KQL 建表，可暂缓 Azure 部署。）不具备连接条件时本节可先建表学习，但不得把实时链路记为完成。

1. workspace → **New item** → 搜索 **Eventhouse**，创建 `CCEventhouse`。
2. 默认会出现同名 KQL database。为避免混淆，在 Eventhouse Explorer 的 **KQL Databases** 旁选 **+**，创建 `CCRealtime`，后续只使用该库。
3. 打开 `CCRealtime` 的查询编辑器，确认当前 database，复制 schema notebook 最后一节 Markdown 中的两条 `.create table` 命令，逐条执行。不要执行在 Spark 中，也不必先执行可选 retention 命令。
4. 在 KQL 查询编辑器执行 `.show tables`，应看到 `fridge_telemetry`、`truck_telemetry`。再分别执行 `.show table fridge_telemetry schema` 和 `.show table truck_telemetry schema` 核对列。

温度/位置为 real，门状态为 bool，`event_time` 为 datetime；两种结构不可混入同一张表。已有同名表时先比 schema，不删除重建来消除错误。保留策略会影响存储和费用，单独确认后才调整。

## S07：连接 Event Hubs 与 Eventstream

**先决门槛**：已有获批且在当前区域支持的私网连接及 workspace identity；若只能选择 Shared Access Key，停在此处，不获取 key 来绕过模板的 Entra-only 配置。以下使用官方 Extended features + 已有 streaming VNet gateway 路线，不创建或采购 gateway。采用 managed PE 的组织还需确认同一认证组合，详见环境页。

1. workspace → **New item** → **Eventstream**，创建 `CCFridgeStream`。
2. 打开编辑器，选 **Connect data sources**；已有内容则 **Edit** → **Add source** → **Connect data sources**。
3. 搜索 **Azure Event Hubs** → **Connect**，选择 **Extended features**。
4. 新建 connection：namespace 输入自己的 namespace 资源名，hub 为 `cc-fridge-telemetry`；connection 名自行命名。（这里填资源名，例如 `example-namespace`；S08 的 `.env` 才使用 `<name>.servicebus.windows.net` 完整域名，两处都不填 `privatelink` 域名。）
5. **Data gateway** 选择获批的 **[Streaming VNET]** 网关，**Authentication kind** 选择 **workspace identity**。核对其 ID 已在该 hub 获 Data Receiver；私网向导按官方说明跳过不支持的 test connection，不把“跳过测试”视为已连通。
6. consumer group 填 `cg-eventstream` → **Next**。（这是 A04 在对应 hub 下核对的 consumer group，不是默认的 `$Default`。）**Schema handling** 选 **Fixed schema**。示例 producer 发送原始 JSON，需要与连接器的 schema 配置匹配；Dynamic schema via headers 要求 Kafka header，不适用于本 producer。若页面要求 schema registry，而环境中没有匹配 JSON payload 的可用 schema，停止配置，向环境管理员确认后再继续。
7. 仅在该环境已有与 JSON payload 匹配且验证可用的 schema 时，在 **Add more schema(s)** 选择该 schema → **Choose** → **Next**；在 **Review + connect** 审阅 hub、身份、格式、source 名，选择 **Connect**，成功后 **Add**。回画布 **Publish**。若配置报错，保留诊断而不是继续发送。
8. 新建 `CCTruckStream`，重复同样步骤，hub 改成 `cc-truck-telemetry`，consumer group 仍是该 hub 自己的 `cg-eventstream`。

### 为两条流分别配置目的地

1. 冷柜 Eventstream 的 **Edit** 模式 → **Add destination** → **Eventhouse**，选择 **Direct ingestion**。
2. 填 destination 名，workspace 选自己的专用空间，Eventhouse 选 `CCEventhouse` → **Save**，检查连线 → **Publish**。（若出现 `Input schema`，选择源端已核对的 schema；若出现 `Write data with`，核对 `Payload only` 能否映射到 S06 的列。包含额外 metadata 的结构不能直接当作扁平表，无法匹配时停止。）
3. 在 **Live view** 的目的地节点选择 **Configure**，进入 **Get data**。database 选 `CCRealtime`，表选已有 `fridge_telemetry`，填写 data connection 名 → **Next**。
4. **Inspect the data** 选 JSON；**Edit columns** 按同名字段映射到 S06 的列，检查 datetime/real/bool 类型，忽略 `telemetry_type` 等额外字段 → **Apply** → **Finish**，审阅 Summary → **Close**。
5. 车辆流重复操作，目的表改为 `truck_telemetry`。不要两条流都送到冷柜表。

配置向导需要样本但尚无事件时，先保持当前配置，执行 S08 的一次有界发送后回到 **Configure** 完成检查；不要以无预览证明链路失败或成功。私网 Data Preview 可能受限，最终以 KQL 接收结果对账。

## S08：发送有界事件并对账

先运行离线样本，确认字段与数量：

```shell
python scripts/fridge_telemetry_producer.py --cycles 1
python scripts/truck_telemetry_producer.py --cycles 1
```

默认数据分别为每轮 248/52 条。离线只打印 JSON，没有发到 Azure。（本节所有 producer 命令默认读取仓库根目录的 `data`；若 S01 使用 `--output-root <输出目录>`，每条 producer 命令都要加 `--data-root <相同输出目录>`，使事件设备键与已上传的历史数据一致。离线事件时间固定在 2026-05-21，不随自定义锚点自动改变。）

确认 S07 网络、身份和目的地后，在仓库根准备项目环境：（若目的地需要样本才能完成映射，先确认来源和已发布的目的地，再按下文试发并回 S07 完成映射，之后才进行正式发送和对账。）

```shell
python -m venv .tools/producer-venv
```

安装依赖，按操作系统选择一组命令。

Windows（PowerShell）：

```powershell
.\.tools\producer-venv\Scripts\python.exe -m pip install -r scripts/requirements.txt
```

macOS：

```bash
.tools/producer-venv/bin/python -m pip install -r scripts/requirements.txt
```

在编辑器中复制 `scripts/.env.example` 为 `scripts/.env`；已有文件时只修改配置。将 namespace 改成 A03 输出的 `<name>.servicebus.windows.net`，两个 hub 名保持一致，不加入连接密钥。按组织方式登录后再运行，`DefaultAzureCredential` 使用获批身份。（它会按可用凭据链选择身份，不一定是浏览器当前账号；实际发送身份须具备对应 hub 的 Data Sender 角色。）

记录发送前后的 UTC 时间。先各发一轮用于配置目的地，之后按需运行：（试发时将下方两条命令的 `--cycles 3` 分别改成 `--cycles 1`；若目的地映射尚未完成，试发不保证落表，应单独记录，不计入后续三轮的发送数。）

Windows（PowerShell）：

```powershell
.\.tools\producer-venv\Scripts\python.exe scripts/fridge_telemetry_producer.py --send --cycles 3 --interval-seconds 300 --speedup 60
.\.tools\producer-venv\Scripts\python.exe scripts/truck_telemetry_producer.py --send --cycles 3 --interval-seconds 1800 --speedup 60
```

macOS：

```bash
.tools/producer-venv/bin/python scripts/fridge_telemetry_producer.py --send --cycles 3 --interval-seconds 300 --speedup 60
.tools/producer-venv/bin/python scripts/truck_telemetry_producer.py --send --cycles 3 --interval-seconds 1800 --speedup 60
```

两条命令依次运行；3 轮各自发送数预期 744/156，不包括之前的一轮。冷柜轮间等待约 5 秒，车辆约 30 秒；业务模拟跨度为 5/30 分钟，事件时间却是真实 UTC，不能用五月静态窗口查 live。

在 `CCRealtime` 查询编辑器将窗口替换为自己的实际 UTC 起止时间，先查原始数据：（用实际值替换尖括号，例如 `datetime(2026-05-21T00:00:00Z)`；起点包含、终点不包含，`readings` 是行数，`units` 的 `dcount` 是近似去重设备数。）

```kql
fridge_telemetry
| where event_time >= datetime(<start-utc>) and event_time < datetime(<end-utc>)
| summarize readings=count(), units=dcount(fridge_id),
            first=min(event_time), last=max(event_time)
```

车辆将表名改为 `truck_telemetry`、键改为 `truck_id`。等摄取完成后，对照实际成功轮次/发送数；检查设备键来自 S01，重试和重复摄取另计。数目不一致按 **producer 错误 → Event Hubs 接收指标 → Eventstream 状态/身份/映射 → KQL 时间窗口** 排查。发送成功不等于已落表，界面绿灯不代替计数。

### 可选：导入静态样本做五月窗口练习

这条路线绕过 Event Hubs，仅用于练习绑定和固定 Q05/Q06，**不是实时主线成功**。它仍写入 Fabric 并产生存储/查询费用；需具备 Eventhouse 编辑条件。不导入时，直接用实际 live 窗口完成后续练习。

1. 在 `CCRealtime` 打开 **Get data** → **Local file**，目标选择已有 `fridge_telemetry`。
2. **Browse for files** 选本地 `telemetry/fridge_telemetry_1week.csv` → **Next**。（S01 使用独立输出时，选择该输出目录下的 `telemetry` 文件；车辆样本同理。）
3. **Inspect** 选 CSV，开启 **First row is column header**，在 **Advanced** 开启 **Keep table schema**。逐列检查源与目标的顺序、datetime/real/bool 类型；CSV 按列序映射，不按推断结果增加一套新列。
4. 核对后 **Finish**，等待摄取完成；查询 `fridge_telemetry | where event_time >= datetime(2026-05-15) and event_time < datetime(2026-05-22) | count`，与 S01 该 CSV 的 `counts` 比。（直接比较总数要求该窗口原本没有其他事件；否则先记录已有数量并比较新增行数。）不要重复上传同一文件；它会追加，不会自动去重。
5. 车辆重复步骤，目标 `truck_telemetry`，文件 `telemetry/truck_telemetry_1week.csv`；用同一日期窗口计数对账。两表的默认一周行数分别为 499,968 和 17,472。

映射为空值、行数不符或失败时停止绑定，保存摄取错误。若已有五月样本，不再追加；默认锚点之外的数据必须使用对应窗口，不能继续套用固定答案。

## S09：把遥测绑定到业务实体

1. 打开 `CCOntology` → Fridge → **Configure** → **Manage property bindings** → **Add binding and properties**。
2. 在 **Property binding** 页面选择 **Add**，从 OneLake catalog 选 `CCRealtime.fridge_telemetry`。
3. 为主源和次源选择共同键：静态 Fridge 的实际 Fridge ID 属性，对应遥测 `fridge_id`，保存。不要用门店键替代设备键。
4. 检查新增属性，将 `event_time` 选作时序 timestamp/ordering 字段，温度、湿度、门状态映射到同名列。属性编辑器名称随 preview 可能变化；若看不到时序选项，停止并记录实际页面，不把普通属性绑定冒充时序。
5. 在 **Entity type properties** 检查字段，选择 **Save**，看到成功提示后 **Cancel** 关闭配置，返回 Configure 逐属性检查来源。字段重名自动产生 `_2` 时，核对含义再命名，避免把遥测键当另一台冷柜。
6. Truck 重复上述步骤，次源选 `truck_telemetry`，共同键为 Truck ID/`truck_id`，时间为 `event_time`；位置和货厢温度来自遥测，`LIVE-*` trip ID 不强连历史 Trips。
7. 通过本体查询设备及当前窗口读数，与 S08 原始 KQL 结果比。Q05 按每台冷柜自己的 `max_safe_temp_c` 判断越界；先查阈值再对账，不在 KQL 直接 join 未摄取的 Lakehouse 表。

预期可解释静态设备和时序属性的来源，并能对上实际窗口结果；看见 schema 不代表已经有实例。规则是调查上下文，不能声称温控导致损耗或已自动告警。

## S10：本体版 Agent、A/B 与低权限验证

1. workspace → **New item** → **Fabric data agent**，创建 `CCOntologyAgent`。
2. catalog 选 `CCOntology` → **Add**；不再附加其他数据源。配置与 baseline 相同的通用英文指令。
3. 新会话逐个运行 Q01–Q04，使用与 baseline 相同身份、原文、日期与历史来源，记录查询、结果、截断和澄清。（同样单独提交 Q04-B，检查是否要求澄清。）逐项对[参考查询](docs/queries.md)检查。
4. Q05/Q06 单独运行：静态数据用固定五月窗口，live 改为 S08 记录的实际窗口，并明确记录改动。（这两题依赖遥测，供已完成绑定的本体版 Agent 使用；只连接历史模型的 baseline 不具备该遥测源。）新增遥测能力不计入纯历史语义 A/B。
5. 中文 Q-CN01 只作探索，记录失败/歧义；不能用一次成功推断正式支持中文。
6. 如需由其他身份消费，在 Data Agent 页选择 **Publish**，在弹窗填写用途说明，确认发布，核对发布版本（发布版与草稿分离）。仅当已有批准共享范围时，在 agent 的 **Share / Manage permissions** 核对普通账号的访问入口和源权限。没有分享授权不操作共享，使用已准备好的测试入口。
7. 在独立浏览器 profile 登录普通账号，确认当前身份，打开准备好的 agent 链接，执行一个已批准问题，记录可访问的源和结果。（选择涉及低权限账号无权访问对象的问题，供下一步使用相同问题对照。）
8. 在另一 profile 登录已准备的低权限账号，对**明确无权限的对象/查询**执行同一测试，保存脱敏错误、时间、身份类别、目标和预期拒绝。（两种身份测试同一个已批准对象和同一问题；先确认普通账号有权访问、低权限账号无权访问，本步骤不自动配置这些权限。）账号若无法打开整个 agent，也明确记为 item 访问拒绝，不能写成源 RLS 已验证。

超时、网络不通或问题无法理解不算权限拒绝。分别使用普通账号和低权限账号执行查询；本体 PII 标签不替代 RLS/OLS/CLS 配置。

## S11：可选 MCP 与资源收尾

已有获批的 Foundry 模型和 Ontology MCP 目标时，按 [KWagent 指南](KWagent/README.md)建立独立环境；否则跳过。MCP 使用用户委托身份，不能套用 Event Hubs 发送身份，主线不要求创建 Foundry。

完成后：

1. 确认自己启动的 producer 已结束；长时间运行时 Ctrl+C，不结束其他人的进程。
2. 核对历史查询、DAX、本体键/绑定、两类实时、A/B 和权限测试结果，保留必要的脱敏诊断信息。
3. 在 Azure 自己的 RG 查看费用，检查 Fabric 容量与相关资源仍在运行的计费。停止 producer 不停止云费用。
4. 保留示例文件和脱敏证据。若需暂停或删除，由资源所有人按获批的明确专用对象操作；不执行宽范围资源组清理，不清理共享资源。

## 参考文档

- S02：[workspace](https://learn.microsoft.com/en-us/fabric/fundamentals/create-workspaces)、[Lakehouse](https://learn.microsoft.com/en-us/fabric/data-engineering/tutorial-build-lakehouse)、[Lakehouse schemas](https://learn.microsoft.com/en-us/fabric/data-engineering/lakehouse-schemas)、[notebook 使用](https://learn.microsoft.com/en-us/fabric/data-engineering/how-to-use-notebook)。
- S05/S09：[生成 Ontology](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-generate-from-semantic-models)、[关系](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-create-relationship-types)、[绑定](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-bind-data)、[业务规则](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-rules)。
- S05/S10：[Data Agent](https://learn.microsoft.com/en-us/fabric/data-science/how-to-create-data-agent)。
- S06/S07/S08：[Eventhouse](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/create-eventhouse)、[Event Hubs source](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-source-azure-event-hubs)、[Eventhouse destination](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-destination-kql-database)、[静态文件摄取](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/get-data-local-file)。
