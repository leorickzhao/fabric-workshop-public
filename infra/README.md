# 离线 Bicep 交付与验证状态

入口 [main.bicep](main.bicep)，匿名参数 [main.example.bicepparam](main.example.bicepparam)。
依赖结构/假设见 [基础设施提案](../.azure/infrastructure-plan.json)；
该文件的 `approved` **仅代表用户明确要求生成本地代码，不是费用、权限、网络或部署批准**。
现有资源应优先复用，不能把本新建模板直接对着共享空间运行。

配置包含 Standard Event Hubs namespace、两个 hub 与独立 consumer group；
新建教学 VNet/subnet、namespace private endpoint、私有 DNS 与 link。
不创建 Fabric SaaS items、不购买 Fabric 容量、不创建 Foundry、不分配 RBAC、不输出 keys。
本机/Fabric 接入仍需另外验证，见 [环境准备](../docs/environment-setup.md)。

## 本地实际结果（2026-11-02）

```text
az bicep build --file infra\main.bicep --outfile .tools\main.arm.json
Exit code: 0

.\scripts\validate_infra.ps1
PASS: offline Bicep and example parameter compilation; no Azure deployment was executed.
Exit code: 0
```

使用 Bicep CLI `0.48.1`。对编译后的 ARM 另做只读检查：
namespace `publicNetworkAccess=Disabled`、`disableLocalAuth=true`、TLS1.2；无 listKeys/秘密输出。
该检查不是云上 Policy、名称可用性、配额、网络或完整安全扫描。

## Checkov：Unavailable，不是通过

本机只有 Windows ARM64 Python 3.14。项目隔离环境的安装无法满足 Checkov 的
`rustworkx>=0.13,<1` 二进制依赖；停止无进展的版本回溯后，对该依赖单独验证得到：

```text
ERROR: Could not find a version that satisfies the requirement rustworkx<1,>=0.13 (from versions: none)
ERROR: No matching distribution found for rustworkx<1,>=0.13
Exit code: 1
```

没有运行成功的 Checkov 报告，**不能宣称“扫描通过/无高危问题”**。
应在兼容的 x64/Linux 扫描环境使用 Checkov 再检查 `infra/`，不得把手工检查等价为扫描。
没有因此降级 TLS、打开公网或启用 SAS。完整 IaC hardened validation gate 仍未通过。

## 本轮自检

| 项目 | 状态 |
|---|---|
| Bicep 与匿名参数实际编译 | PASS，exit 0 |
| Checkov 无未解决高危/严重项 | **FAIL/Unavailable**，未能安装，不能给出扫描结论 |
| 安全默认值 | PASS（本地控制检查）：私有 endpoint、关闭公网、Entra/RBAC 模式、TLS1.2、无秘密；角色待管理员另批 |
| 引用已有资源、不重建它们 | N/A，未提供实际资源；本模板只用于新建专用资源，已有资源应先复用 |
| 文件与来源边界 | PASS，IaC 位于 `infra/`，原许可与不可变来源 manifest 保留 |

不会执行部署；真实区域/费用/RBAC、Fabric connector 私网/身份支持和 cloud what-if
都是后续门槛，不能用本页结果替代。
