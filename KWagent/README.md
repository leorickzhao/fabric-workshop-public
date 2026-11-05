# 可选外部 Ontology MCP 客户端

此 Python CLI 使用 Microsoft Agent Framework、已有 Foundry 模型和 Fabric Ontology MCP。
**它不是主线前置条件，云端连接尚待验证。**

先确认 MCP preview 的付费容量、用户委托身份、源权限与网络要求。
当前 Ontology MCP 不支持 Service Principal，不能套用 Event Hubs 的应用身份。
没有已批准 Foundry endpoint/model 或 MCP URL 时跳过，不自动购买或部署模型。

从自己的仓库根执行以下命令，创建独立环境、安装依赖并复制配置（已有 `.env` 时只编辑，不覆盖）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r KWagent\requirements.txt
Copy-Item -LiteralPath KWagent\.env.example -Destination KWagent\.env
```

用编辑器打开 `KWagent\.env`，填写自己的已批准模型/端点及 Ontology MCP URL。各字段见 `.env.example`，不要填共享密码或提交 `.env`。自行按组织方式登录 Azure CLI；确认费用、网络和用户委托权限后执行：

```powershell
.\.venv\Scripts\python.exe KWagent\agent.py
```

预期出现 CLI 提示并能发现本体 schema；缺配置、认证或工具初始化失败时停止，保留脱敏错误，不使用高权限共享身份绕过。

使用 [正式英文问题目录](../docs/queries.md)，模型先发现 schema/属性/关系并查源，再回答和引用。
输入 `exit` 退出。中文展示不等于 Data Agent 正式中文查询支持；消费者限制须分别验证。
源码包含 JSON-RPC notification 兼容补丁，SDK/API 变化需再次核对；
本机语法通过不等于 MCP 初始化、长会话 token 有效性或问数已验证。

[Agent Framework](https://github.com/microsoft/agent-framework) /
[Ontology MCP](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server)。
