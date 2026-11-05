# Azure 资源模板

入口为 [main.bicep](main.bicep)，参数示例为 [main.example.bicepparam](main.example.bicepparam)。
在专用教学资源组中部署；已有资源可按[环境准备](../docs/environment-setup.md)核对后复用。

## 资源与关系

| 资源 | 作用 |
|---|---|
| Standard Event Hubs namespace | 接收冷柜与车辆遥测，使用 Entra 身份认证 |
| 两个 Event Hub | 分别接收 `cc-fridge-telemetry`、`cc-truck-telemetry` |
| 每个 hub 的 `cg-eventstream` | 为 Fabric 接收方保留独立消费进度 |
| VNet 与 subnet | 放置 namespace 的 private endpoint |
| Private endpoint、私有 DNS 与 VNet link | 提供 namespace 的私网入口与名称解析 |

模板关闭公网访问和 SAS，使用 TLS 1.2，不输出密钥。
Fabric 容量、workspace、VPN、网关和 RBAC 不由模板创建。

## 编译模板

从 `<repo-path>` 执行，Windows 和 macOS 均需 PowerShell 7 与 Bicep CLI：

```shell
pwsh -File scripts/validate_infra.ps1
```

输出位于 `.tools/infra-build/`：

- `main.json`：主模板编译后的 ARM JSON。
- `main.parameters.json`：示例参数编译后的参数文件。

脚本只做本地编译。缺少 Bicep 或编译失败时，按错误提示处理后重新运行。

## 部署

按[环境准备 A01–A04](../docs/environment-setup.md#a01确认自己的-azure-目标)填写实际参数、预览变更，再部署并配置角色。
部署前确认 producer 和 Fabric 到 Event Hubs 的私网路径、Entra 权限及 JSON/schema 配置。
