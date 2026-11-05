# 环境准备与 Azure 资源

每位学生使用自己的资源。先核对以下条件；不满足时自行准备后再开始。本文不包含账号注册、容量采购、权限申请或租户开关启用教程。

## 参会先决条件

### 账号、许可与权限

- 可登录全球商业云 Azure 和 Fabric 的组织 Microsoft Entra 账号；不是世纪互联环境。
- 自己可用的 Azure subscription，已确认组织策略、配额、区域和费用承担人。
- 可用的付费 Fabric F2+，或符合条件且启用 Fabric 的 P1+ 容量。最低 SKU 不保证并发或所有功能；需确认 Ontology、Data Agent、Spark、实时与私网功能在所选区域可用。
- 组织已批准并配置所需 Fabric/AI 租户设置、数据处理与驻留要求，包括适用的跨地域处理/存储设置。不要为实验自行绕过组织策略。
- 创建 Fabric workspace、关联已有容量及创建实验 item 的权限。
- 自己实验 workspace 的 Admin 权限（用于身份和网络配置）；不借此给普通查询账号过高权限。
- 创建/查询 Lakehouse、模型、Ontology、Eventhouse、Eventstream、Data Agent 的相应权限；从模型生成/绑定 Ontology 需要模型 Read + Build。
- 为语义模型配置所需的写权限和容量设置，能在 Fabric notebook 使用 `semantic-link-labs`。直接通过 Data Agent 查询模型的 Read 要求与 Ontology 的 Read + Build 要求不同。
- Azure 资源部署权限，以及在指定 hub 范围管理所需角色分配、审批 private endpoint 的权限或已有获批执行人。
- producer 身份具备目标 hub 的 Azure Event Hubs Data Sender；Fabric 接收身份具备 Data Receiver。新建 hub 后按下文配置。
- 两个可切换的查询身份：普通学员账号，以及对明确测试对象没有访问权的低权限账号。不得共用密码或提交 token。

### 网络与成本

- producer 所在机器已有到教学 VNet 的获批网络路径和私有 DNS 解析能力；VPN/ExpressRoute/执行机由学生自行准备，本模板不创建它们。
- Fabric 到 Event Hubs 的私网路径及 Entra 认证组合已经确认，见[连接门槛](#连接门槛先于部署)。
- 浏览器、Python、依赖包下载和 Fabric notebook 的网络符合组织要求。
- 文件上传所依赖的组织服务已可用；若当前上传流程要求 OneDrive，需事先配置好，不在课堂注册或开通。
- 已确认 Fabric 容量、Event Hubs TU、保留、private endpoint、DNS、网关及其他网络费用，知道如何查看和停止相应计费；预算告警不是硬支出上限。
- 仅操作明确的专用教学资源；共享资源不在覆盖或清理范围。

### 本地与数据

- Windows PowerShell、Python 3.11+，可读写课程目录；先运行 `python --version` 确认。
- Azure CLI 2.53+、Bicep CLI 0.22+ 可用（用于 `.bicepparam`）；用 `az version`、`bicep --version` 核对。`validate_infra.ps1` 也能读取仓库 `.tools\azure-cli\bin\bicep.exe`。
- 能从[README](../README.md#本地工作目录)设置自己的 `$WorkshopRoot`；以下命令都从仓库根执行。
- 已取得 `data`、`telemetry`、`scripts`、`notebooks`、`infra`、`ontology`、`docs` 文件；只使用课程合成数据。
- 可创建项目虚拟环境并安装 `scripts\requirements.txt`；只检查本地数据时不需要 Azure SDK。
- 可选外部 MCP：已有获批的 Foundry endpoint/model、Ontology MCP URL、用户委托权限及独立 Python 依赖环境；未准备则跳过，不影响主线。

## 实验中创建什么

账号、订阅、容量及外部接入条件是自备条件。下列对象是在学生自己的环境里按指南创建的实验对象，不要求课前已全部存在。

| 对象/资源类型 | 作用与关系 | 创建入口 |
|---|---|---|
| 专用 Resource Group | 容纳本次 Azure 实验对象，不容纳 Fabric SaaS item | `az group create` |
| `Microsoft.EventHub/namespaces`，Standard | 接收两类事件，提供 Entra 认证 endpoint | `infra/main.bicep` |
| `namespaces/eventhubs`，两个 hub | `cc-fridge-telemetry`、`cc-truck-telemetry`，分离两种事件结构 | Event Hubs 模块 |
| 每个 hub 的 `consumergroups` | `cg-eventstream`，为接收方保留独立消费进度 | Event Hubs 模块 |
| `Microsoft.Network/virtualNetworks` 与 subnet | 放置 Azure 侧 private endpoint | 网络模块 |
| `Microsoft.Network/privateEndpoints` | 为 namespace 建立 Azure VNet 内访问入口 | 网络模块，依赖 namespace ID |
| `privateDnsZones`、`virtualNetworkLinks`、private DNS zone group | 将 namespace 名解析到 PE，关联教学 VNet | 网络模块 |
| Fabric workspace 与 identity | 承载课程 item；接收身份可用于 Extended Event Hubs 连接 | Fabric Portal |
| Lakehouse、语义模型、Ontology、两个 Data Agent | 历史数据、指标、业务上下文及对照查询 | [学员指南](../Instructions.md) |
| Eventhouse/KQL database、表、Eventstream | 接收、存储和查询实时事件 | 学员指南 |

Bicep 不创建 Fabric 容量、workspace、RBAC、VPN、执行机、Foundry 或 streaming VNet gateway。Fabric SaaS 不部署在学生的 Azure RG/VNet 内。逐文件作用见[脚本索引](script-reference.md)。

## 连接门槛先于部署

**当前 Entra + 私网端到端组合仍待用户环境验证。先确认可用方案，再创建收费资源。**

2026-11-03 核对的官方文档提供两类能力：

- [Event Hubs connector](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/add-source-azure-event-hubs)：Extended features 支持 workspace identity；私网时文档给出 streaming VNet data gateway 选项。
- [Eventstream managed private endpoint](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/event-streams/set-up-private-endpoint)：支持特定区域、需 Workspace Admin，Azure 端须批准请求；该文档没有明确证明它与上述 workspace identity 的组合在所有环境成立。
- Extended 的 Schema handling 要求关联 schema；[schema set 文档](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/schema-sets/create-manage-event-schemas)描述 Avro 定义。课程 producer 发送原始 JSON，不保证该组合兼容；先验证，要求未满足时停在 S07，不通过切换 SAS 或修改 payload 绕过。

它们不能简单拼成已验证教程。现有模板只创建 Azure VNet 内 PE，既不创建 Fabric managed PE，也不创建 gateway。如果你没有已确认支持的连接路径，**停在这里，记录为“实时连接条件未满足”**；可以继续历史、本体实验，但不能宣称完成整场实时主线。不要切成 Shared Access Key，模板禁用本地认证；不要开放公网或自动购买网关。

若已有获批 streaming VNet gateway 及其接入网络，使用[学员指南 S07](../Instructions.md#s07连接-event-hubs-与-eventstream)的 Extended/workspace identity 路线。若组织选用 managed PE，先按官方支持矩阵确认所用认证组合；仅创建 PE 后不能认定成功。

## A01：确认自己的 Azure 目标

本节是将来由学生执行的创建指引，不是要求现在执行。先在终端运行 `az account show --query "{subscription:id,tenant:tenantId}" -o table`；未登录时由本人按组织方式登录，不粘贴凭据到教材。

确认目标、费用与专用资源后，在同一 PowerShell 终端设置：

```powershell
$SubscriptionId = '<your-subscription-id>'
$ResourceGroup = '<your-dedicated-resource-group>'
$Location = '<approved-azure-region>'
$Namespace = '<globally-unique-namespace>'
az account set --subscription $SubscriptionId
az account show --query "{subscription:id,tenant:tenantId}" -o table
```

预期输出是你自己的订阅和租户。不一致时停止。区域不得直接照抄参数示例；还要满足 Fabric 功能、网络和组织策略要求。

## A02：准备参数与离线编译

1. 在编辑器中复制 `infra\main.example.bicepparam` 为 `infra\workshop.local.bicepparam`。该后缀已忽略，不提交真实配置。
2. 保留 `using './main.bicep'`，将 `location` 改为 `$Location` 的实际值；填入自己的 `namespaceName`，用匿名 `workloadName`。不要将 PowerShell 变量直接写进 bicepparam。
3. 核对 `throughputUnits`、`partitionCount`、`retentionHours` 和 VNet/subnet 地址，确认不会与已有网络重叠。模板默认值是教学示例，不是容量估算。
4. 在仓库根执行：

```powershell
.\scripts\validate_infra.ps1
bicep build-params infra\workshop.local.bicepparam --outfile .tools\infra-build\workshop.parameters.json
```

预期两次编译无错误。首个脚本只编译模板和匿名参数，不验证实际目标参数，更不部署；第二条补编译你的参数。未找到 Bicep 时停止并自行准备工具，不临时修改全局 Python 依赖。

## A03：预览并创建 Azure 实验资源

确认[连接门槛](#连接门槛先于部署)后再执行。先创建专用 RG，这一步已经会写入 Azure：

```powershell
az group create --subscription $SubscriptionId --name $ResourceGroup --location $Location
az deployment group what-if --subscription $SubscriptionId --resource-group $ResourceGroup --template-file infra\main.bicep --parameters infra\workshop.local.bicepparam --mode Incremental
```

审阅全部 create/modify/delete。预期只创建上表的教学对象；出现共享对象修改、意外删除、Policy/配额/名称错误时停止。`what-if` 不证明网络连通或权限正确。

只有确认预览、费用与目标后，才执行：

```powershell
az deployment group create --subscription $SubscriptionId --resource-group $ResourceGroup --name cc-telemetry --template-file infra\main.bicep --parameters infra\workshop.local.bicepparam --mode Incremental
az deployment group show --subscription $SubscriptionId --resource-group $ResourceGroup --name cc-telemetry --query properties.outputs -o json
```

预期部署成功，并输出 namespace FQDN/ID、hub 名、consumer group、VNet/PE ID；不输出密钥。保存这些非秘密输出供 S07 使用。创建失败先查看失败操作，不盲目重复部署；已有批准资源可复用，但应逐项核对类型、实体名、身份和网络，不把新建模板用于改写共享资源。

## A04：在 Azure Portal 检查对象与权限

1. 打开 [Azure Portal](https://portal.azure.com)，选择 **Resource groups**，按 A01 的订阅找到自己的 RG。
2. 打开 Event Hubs namespace，进入 **Event Hubs**，分别打开两个 hub，再进入 **Consumer groups**，确认各有 `cg-eventstream`。
3. 回到 namespace 的 **Networking**，确认公网访问关闭，Azure 侧 private endpoint connection 为 Approved。PE 的 IP 应属于模板 subnet。
4. 在可接入该 VNet 的 producer 机器执行：

```powershell
Resolve-DnsName "$Namespace.servicebus.windows.net"
Test-NetConnection "$Namespace.servicebus.windows.net" -Port 5671
```

应解析到私有地址且 TCP 成功；失败检查学生自备网络和 DNS，不修改成公网。TCP 成功仍不证明应用授权。

角色配置只由具备权限且获批的学生/管理员执行：

1. 在 namespace → **Event Hubs** 打开冷柜 hub，选择 **Access control (IAM)** → **Add** → **Add role assignment**。
2. 选择 **Azure Event Hubs Data Sender** → **Next**，成员选择实际 producer 用户/受管身份，核对对象 ID，**Review + assign**。不得给低权限测试账号此角色。
3. 在车辆 hub 对同一 producer 身份重复操作。角色作用域停在 hub，不用 Owner 替代数据角色。
4. 在 S02 已创建的 Fabric workspace → **Workspace settings** → **Workspace identity** 查看 identity。新 workspace 若没有身份，由已获批的 Workspace Admin 选择 **+ Workspace identity**；确认创建后检查 State 为 Active，复制其 ID。此操作创建由 Fabric 管理的 Entra 服务主体和配套 app registration，不创建或保管密码；不得任意选择其他服务主体代替。
5. 回到每个 hub 的 IAM，以相同向导将 **Azure Event Hubs Data Receiver** 分配给该 workspace identity。检查 Role assignments 中角色、成员和 scope 均正确；等待权限生效后测试。

若采用已确认的 Fabric managed PE 路径：workspace → **Workspace settings** → **Network security** → **Create**，填写 namespace resource ID、目标子资源 **Azure Event Hub**；Azure namespace → **Networking** → **Private endpoint connections** 选择对应 Fabric 请求，核对后批准。回 Fabric 确认 Approved。**这不代替认证组合核验**，也不等于给本机建立网络路径。

## 费用、停止与保留

费用包括容量运行时间、Event Hubs TU/保留、PE、DNS 及学生自备接入资源。价格按实际区域与合同查询：[Fabric](https://azure.microsoft.com/en-us/pricing/details/microsoft-fabric/)、[Event Hubs](https://azure.microsoft.com/en-us/pricing/details/event-hubs/)。

producer 轮数有上限，也可 Ctrl+C；停止发送不停止资源计费。Azure Portal → 自己的 RG → **Cost analysis** 查看费用；Fabric 容量由其管理入口查看状态和计费。暂停与删除不同，不保证暂停后零费用。需要清理时，逐项核对专用资源和依赖，由资源所有人按批准范围操作，勿使用宽范围删除脚本。

## 文档依据与验证状态

核对日期：2026-11-03。以上是文档与代码核对，未执行云部署或 Portal 实测。

- [Bicep 参数文件](https://learn.microsoft.com/en-us/azure/azure-resource-manager/bicep/parameter-files)
- [Bicep CLI 部署](https://learn.microsoft.com/en-us/azure/azure-resource-manager/bicep/deploy-cli)
- [Azure 角色分配](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal)
- [创建和管理 workspace identity](https://learn.microsoft.com/en-us/fabric/security/workspace-identity)
- Eventstream 官方链接见连接门槛；各步实际结果写入[试走记录](workshop-trial-run.md)。
- 既有离线编译与 Checkov 不可用记录见 [infra/README](../infra/README.md)，不把编译通过称为安全扫描通过。
