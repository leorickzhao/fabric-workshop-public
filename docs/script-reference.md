# 脚本与资源索引

命令在仓库根执行，先按 [README](../README.md#本地工作目录)设置工作目录。下文的 `python` 指当前项目选定的解释器；联网发送使用 S08 创建的虚拟环境解释器。库模块由入口导入，不单独执行。

## 本地数据与参考值

| 文件 | 实际作用、输入与输出 | 命令与结果 | 影响与失败处理 |
|---|---|---|---|
| `scripts/generate_data.py` | 根据 `workshop_config.py`、seed、日期锚点生成 27 历史 CSV 和两份静态遥测；以带 BOM 的 UTF-8 编码，便于 Excel 直接打开中文 | `python scripts/generate_data.py --seed 42 --anchor-date 2026-05-21`；打印各文件行数 | 不联网；覆盖受管 `data`/`telemetry` 同名文件。自定义实验使用 `--output-root .tools/experiment`；不要并发写同一目录 |
| `scripts/validate_workshop.py` | 只读检查文件/字段/主外键/日期/金额/遥测，输出 JSON 或 PASS/FAIL | `python scripts/validate_workshop.py --json`；看 `passed`、`counts`、`errors`、`examples`，成功退出 0 | 不写云；失败退出 1。先处理具体错误，不跳过检查 |
| `scripts/reference_answers.py` | 从 CSV 计算固定 Q01–Q06 参考值，输出 JSON 到 stdout | `python scripts/reference_answers.py`；Q01 应为 56,995 单、subtotal 100,376,744.84 CNY | 使用教材固定窗口。`--root` 可读独立输出，修改锚点后需同步问题 |
| `scripts/workshop_config.py` | 城市、门店、商品与日期/seed 常量 | 不单独运行，由生成器与校验器读取 | 修改后可能改变全部数据及参考值 |
| `scripts/telemetry.py` | 共享冷柜/车辆模拟、静态样本写入及 producer CLI 实现 | 由下面两个入口调用 | 非独立部署脚本；离线不加载 Azure SDK，`--send` 分支才连接 |

使用独立输出时，为生成器指定 `--output-root .tools/experiment`，生成后用 `python scripts/validate_workshop.py --root .tools/experiment --json` 校验。未指定 `--output-root` 时写入仓库数据。

## 遥测发送

| 文件 | 实际作用 | 命令与结果 | 影响与失败处理 |
|---|---|---|---|
| `scripts/fridge_telemetry_producer.py` | 每轮为清单内每台冷柜生成一条事件 | `python scripts/fridge_telemetry_producer.py --cycles 1`；JSON 到 stdout，完成统计到 stderr | 默认离线；默认数据一轮 248 事件，增加 `--send` 才上传 |
| `scripts/truck_telemetry_producer.py` | 每轮为 Active 车辆生成位置/温度事件 | `python scripts/truck_telemetry_producer.py --cycles 1` | 默认离线；默认数据一轮 52 事件；不是所有 73 台车都发送 |
| `scripts/.env.example` | namespace FQDN、两个 hub 名的配置模板 | S08 复制成 `scripts/.env` 并填获批目标 | 非脚本；不填密码或 token，不提交 `.env`；不会自动选择订阅 |
| `scripts/requirements.txt` | 发送分支的 Azure SDK、身份及 dotenv 依赖 | S08 中 `python -m pip install -r scripts/requirements.txt` | 只在隔离环境安装，不为离线生成安装 SDK |
| `scripts/test_fridge_EH.py` | 旧文件名的冷柜 producer 兼容入口 | 等价 `fridge_telemetry_producer.py`，不用于主线 | 不是接收/端到端测试；带 `--send` 同样会上传 |
| `scripts/test_truck_EH.py` | 旧文件名的车辆 producer 兼容入口 | 等价 `truck_telemetry_producer.py`，不用于主线 | 不是读取 Event Hubs 的诊断脚本 |
| `scripts/test_fridge.py` | 已停用的 IoT Hub 诊断入口 | 不运行；直接退出并提示使用冷柜 producer | 不读取设备密钥，不创建 IoT Hub |

`--cycles` 是正整数，默认 1；`--interval-seconds` 默认冷柜 300、车辆 1800；`--speedup` 只缩短轮间等待。producer 的标准输出和错误输出使用 UTF-8，重定向时请按 UTF-8 读取。离线时间固定，发送时间为真实 UTC，Ctrl+C 只停止自己的进程。失败会抛出错误，已成功的批次不会回滚；重试应重新记时间窗口和发送数，避免把重复事件当新增设备。

## Notebook

| 文件 | 实际作用 | 修改前核对 | 结果与风险 |
|---|---|---|---|
| `01_create_schema_nopart.ipynb` | 默认路线：27 历史表结构及额外 `dim_date` | Lakehouse、`ANCHOR_DATE`、`CONFIRM_DEDICATED_WORKSHOP` | 首次建空表；日期已存在时停止，不自动重建 |
| `01_create_schema.ipynb` | 替代路线：部分事实表物理分区 | 与默认路线二选一，在隔离目标比较 | 不是自动迁移；不要同目标连续跑两版 |
| `02_ingest_csvs.ipynb` | 将 `Files/CC/raw` 的 27 CSV 严格转换并逐表覆盖 | `LAKEHOUSE`、`RAW_PATH`、`ALLOW_TABLE_REPLACE`、`VERIFY_FULL_CONTENT` 与 schema | 覆盖须确认；逐表写入，不保证整体回滚 |
| `03_build_semantic_model.ipynb` | 安装 Fabric 依赖、创建 Direct Lake 模型、显示名、关系、DAX 和视图 | `DATASET`、`LAKEHOUSE`、`WORKSPACE`、`CONFIRM_NEW_WORKSHOP_MODEL` | 同名模型停止；部分配置失败不代表整个模型自动回滚，不盲目再跑 |

文件位于 [notebooks](../notebooks)。schema notebook 末尾另含 KQL 建表文本，必须在 Eventhouse 中运行，不是 Spark 代码。

`02_ingest_csvs.ipynb` 使用 `yyyy-MM-dd'T'HH:mm[:ss[.SSSSSSSSS]]XXX` 解析带偏移的行程时间，秒和 1–9 位小数秒可选；Spark 保留微秒精度。`ALLOW_TABLE_REPLACE` 默认是 `False`；仅在确认专用目标后设为 `True`，会覆盖映射的 27 张业务表，无需预先清空，也不修改 `dim_date` 或原始 CSV。

默认 `VERIFY_FULL_CONTENT=False` 只比较转换后输入和写入表的行数，还需与 S01 的 `counts` 对照；行数相同不能证明内容相同。设为 `True` 会比较全部行（包括重复行），但增加 Spark 负载和容量消耗。行数或内容在写入后核对，核对失败不会回滚当前已提交的覆盖或之前成功写入的表。

## Azure 模板与校验

| 文件 | 作用与关系 | 输入/输出与运行方式 |
|---|---|---|
| `scripts/validate_infra.ps1` | 离线编译主模板及匿名参数，**不部署、不登录、不执行 what-if** | `pwsh -File scripts/validate_infra.ps1`；输出 `.tools/infra-build/main.json` / `main.parameters.json`；缺编译器或编译失败时停止 |
| `infra/main.bicep` | RG scope 入口，先消息模块，再把 namespace ID 传给网络模块 | 区域/资源名/TU/分区/保留/地址；输出非秘密 FQDN、资源 ID、hub/consumer group 名 |
| `infra/modules/eventhubs.bicep` | 创建 namespace、两个 hub、各自 consumer group | 不分配角色，不输出密钥；Entra-only、TLS1.2、公网关闭 |
| `infra/modules/private-network.bicep` | 创建 VNet/subnet、namespace PE、私有 DNS 与关联 | 依赖 namespace ID；不提供本机 VPN 或 Fabric 网络接入 |
| `infra/main.example.bicepparam` | 匿名参数示例，仅供语法检查 | 复制为自己的 `*.local.bicepparam`，核对实际区域和名字；不是已获批部署参数 |

实际创建由 `az group create` 和 `az deployment group create` 完成，见[环境准备 A01–A04](environment-setup.md#a01确认自己的-azure-目标)。`what-if` 是写入前预览，不是部署脚本。创建会产生费用；失败先读部署错误，勿反复对共享资源尝试。

## 其他入口

- `tests/test_localization.py`：标准库本地回归。`python -m unittest discover -s tests -p test_localization.py -v` 会在 `.tools` 下生成临时夹具；不是 Azure/Fabric 连通测试。
- `KWagent/agent.py`：可选 Python MCP 客户端，使用已有 Foundry 模型和用户委托身份；需单独环境，见 [KWagent 指南](../KWagent/README.md)。不要套用 Event Hubs 的应用身份。
- 图示编辑方法见[图示说明](diagrams/README.md)。
