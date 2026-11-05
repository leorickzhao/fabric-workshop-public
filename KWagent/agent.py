"""可选交互式 MCP 客户端；需要已批准的 Fabric 与 Foundry 环境。"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from azure.identity.aio import AzureCliCredential
from httpx import AsyncClient

from agent_framework import MCPStreamableHTTPTool, AgentSession
from agent_framework.foundry import FoundryChatClient


FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"

SYSTEM_PROMPT = (
    "You are an assistant that answers questions about a Microsoft Fabric "
    "ontology. Always use the Fabric ontology MCP tools to discover the "
    "schema (classes, properties, relationships) and to query the data "
    "before answering. Cite the entities and properties you used. If a "
    "question is ambiguous, ask a brief clarifying question."
)


async def _normalize_notification_responses(response) -> None:
    # 兼容补丁：仅给缺 result/error 的 JSON-RPC 响应补空 result，
    # 避免客户端结构校验失败；不是吞掉服务端明确返回的错误。
    if response.status_code != 200:
        return
    content_type = response.headers.get("content-type", "")
    if "application/json" not in content_type:
        return
    body = await response.aread()
    try:
        obj = json.loads(body)
    except Exception:
        return
    if not isinstance(obj, dict):
        return
    if "method" in obj or "result" in obj or "error" in obj:
        return
    if "id" not in obj:
        return
    obj["result"] = {}
    new_body = json.dumps(obj).encode("utf-8")
    response._content = new_body
    if "content-length" in response.headers:
        response.headers["content-length"] = str(len(new_body))


async def _get_fabric_token(credential: AzureCliCredential) -> str:
    token = await credential.get_token(FABRIC_SCOPE)
    return token.token


async def run() -> None:
    load_dotenv(Path(__file__).with_name(".env"))

    project_endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
    model_deployment = os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"]
    mcp_url = os.environ["FABRIC_ONTOLOGY_MCP_URL"]
    tenant_id: Optional[str] = os.environ.get("AZURE_TENANT_ID") or None

    cred_kwargs = {"tenant_id": tenant_id} if tenant_id else {}

    # 两个 scope 共用用户委托身份；需用户先自行交互登录。
    async with AzureCliCredential(**cred_kwargs) as credential:
        fabric_token = (await credential.get_token(FABRIC_SCOPE)).token

        # 初次 initialize 握手也需发送身份头，不能只在后续 tool 调用附加。
        async with AsyncClient(
            headers={"Authorization": f"Bearer {fabric_token}"},
            follow_redirects=True,
            timeout=60.0,
            event_hooks={"response": [_normalize_notification_responses]},
        ) as http_client:
            async with MCPStreamableHTTPTool(
                name="fabric_ontology",
                url=mcp_url,
                http_client=http_client,
            ) as ontology_tool:
                chat_client = FoundryChatClient(
                    project_endpoint=project_endpoint,
                    model=model_deployment,
                    credential=credential,
                )
                agent = chat_client.as_agent(
                    name="fabric-ontology-agent",
                    instructions=SYSTEM_PROMPT,
                    tools=[ontology_tool],
                )

                print("澄川 Ontology MCP 客户端（可选）；输入 exit 退出。\n")

                thread = AgentSession()

                while True:
                    try:
                        question = input("CC Agent> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print()
                        break

                    if question.lower() in {"exit", "quit"}:
                        break
                    if not question:
                        continue

                    try:
                        result = await agent.run(question, session=thread)
                    except Exception as ex:  # noqa: BLE001
                        print(f"[error] {ex}", file=sys.stderr)
                        continue

                    print(f"\nagent> {result}\n")


if __name__ == "__main__":
    asyncio.run(run())
