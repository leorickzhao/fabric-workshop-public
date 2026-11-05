# 可选外部 Ontology MCP 客户端

此 Python CLI 使用 Microsoft Agent Framework、已有 Foundry 模型和 Fabric Ontology MCP。
本客户端是可选实验，不影响主线课程。

先确认 MCP preview 的付费容量、用户委托身份、源权限与网络要求。
当前 Ontology MCP 不支持 Service Principal，不能套用 Event Hubs 的应用身份。
没有已批准 Foundry endpoint/model 或 MCP URL 时跳过，不自动购买或部署模型。

从 `<repo-path>` 创建独立环境：

```shell
python -m venv .venv
```

Windows（PowerShell）：

```powershell
.\.venv\Scripts\python.exe -m pip install -r KWagent/requirements.txt
```

macOS：

```bash
.venv/bin/python -m pip install -r KWagent/requirements.txt
```

在编辑器中复制 `KWagent/.env.example` 为 `KWagent/.env`，填写获批的模型、端点和 Ontology MCP URL。已有 `.env` 时只修改配置，不覆盖或提交该文件。按组织方式登录 Azure CLI；确认网络和用户委托权限后运行：

Windows（PowerShell）：

```powershell
.\.venv\Scripts\python.exe KWagent/agent.py
```

macOS：

```bash
.venv/bin/python KWagent/agent.py
```

预期出现 CLI 提示并能发现本体 schema；缺配置、认证或工具初始化失败时停止，保留脱敏错误，不使用高权限共享身份绕过。

使用 [正式英文问题目录](../docs/queries.md)，模型先发现 schema/属性/关系并查源，再回答和引用。
输入 `exit` 退出。中文展示不等于 Data Agent 正式中文查询支持；消费者限制须分别验证。

[Agent Framework](https://github.com/microsoft/agent-framework) /
[Ontology MCP](https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-mcp-server)。
