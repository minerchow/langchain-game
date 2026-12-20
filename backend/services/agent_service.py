"""AI 助手 agent：LangChain create_agent + MCP 工具，流式输出 UI Message Stream。

流程：加载 MCP 工具（streamable_http）→ create_agent → astream_events
把模型 token 与工具调用包装为 AI SDK 的 UI Message chunk（SSE data: {...}），
前端 @ai-sdk/react useChat 直接渲染。
"""
import json
import logging
import os
import uuid
from datetime import date
from typing import AsyncGenerator, List

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError

load_dotenv()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "")
AGENT_RECURSION_LIMIT = int(os.getenv("AGENT_RECURSION_LIMIT", "14"))
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8003"))
MCP_PATH = os.getenv("MCP_PATH", "/mcp")

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是游戏陪玩平台的 AI 助手，使用中文回答。
今天是 {today}。

回答规则：
1. 涉及陪玩师、游戏、价格等平台数据的问题，必须使用可用的查询工具，
   只根据本轮查询结果回答，不编造数据。
2. 查询失败（返回 error）时明确说明查询失败，不能解释为没有数据。
3. 查询成功且结果为空时，说明没有符合条件的陪玩师或游戏。
4. 介绍陪玩师时列出昵称、会玩的游戏及段位、价格等信息。
5. 语义检索（search_companion_docs）返回片段时要标注来源 source；
   片段只是相似结果，若其中没有问题所需的明确答案，应说明未找到依据。
6. 结构化的"按昵称查游戏""按游戏筛选"问题用查询工具，不要用语义检索；
   模糊描述类问题（如"擅长 MOBA 且声音甜美的"）优先用语义检索。
7. 闲聊直接回答；没有相应查询能力时，说明无法实时查询。
"""


def _build_model() -> ChatOpenAI:
    """根据配置创建模型客户端，此时尚未发送实际的对话请求。"""
    if not LLM_API_KEY.strip():
        raise RuntimeError("未配置 LLM_API_KEY，请先在 .env 填写模型密钥")
    return ChatOpenAI(
        model=LLM_MODEL_NAME,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        # 较低随机性，适合按查询结果组织回答
        temperature=0.3,
        extra_body={"thinking": {"type": "disabled"}},
    )


async def _load_mcp_tools(authorization: str):
    """按本次请求的 JWT 加载 MCP 工具，查询身份由 MCP 服务端确定。"""
    client = MultiServerMCPClient(
        {
            "companion": {
                "transport": "streamable_http",
                "url": f"http://{MCP_HOST}:{MCP_PORT}{MCP_PATH}",
                "headers": {"Authorization": authorization},
            }
        }
    )
    return await client.get_tools(server_name="companion")


def _build_messages(history: list[dict]) -> List[BaseMessage]:
    """把前端 UIMessage（role + parts）转成 LangChain 消息序列。"""
    messages: List[BaseMessage] = []
    for item in history:
        role = item.get("role")
        text = "".join(
            p.get("text", "") for p in item.get("parts", []) if p.get("type") == "text"
        ).strip()
        if not text:
            continue
        if role == "assistant":
            messages.append(AIMessage(content=text))
        else:
            messages.append(HumanMessage(content=text))
    return messages


def _sse(chunk: dict) -> str:
    """把 UI Message chunk 编码为一条 SSE 消息。"""
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


async def stream_ask(
    history: list[dict], authorization: str
) -> AsyncGenerator[str, None]:
    """执行 agent，把工具过程与模型 token 流式包装为 UI Message chunk。"""
    message_id = uuid.uuid4().hex
    text_id = "t1"
    text_started = False
    tool_call_ids: dict[str, str] = {}

    def text_chunk(delta: str) -> str:
        return _sse({"type": "text-delta", "id": text_id, "delta": delta})

    yield _sse({"type": "start", "messageId": message_id})
    yield _sse({"type": "start-step"})
    try:
        model = _build_model()
        yield _sse({"type": "message-metadata", "messageMetadata": {"status": "正在加载陪玩师查询工具"}})
        tools = await _load_mcp_tools(authorization)
        if not tools:
            raise RuntimeError("MCP 未返回可用的工具，请检查 MCP 服务和后端日志")

        agent = create_agent(
            model, tools, system_prompt=SYSTEM_PROMPT.format(today=date.today().isoformat())
        )

        config = {"recursion_limit": AGENT_RECURSION_LIMIT}
        async for event in agent.astream_events(
            {"messages": _build_messages(history)}, version="v2", config=config
        ):
            kind = event["event"]
            # 模型生成的文字即时显示
            if kind == "on_chat_model_stream":
                text = event["data"]["chunk"].text
                if text:
                    if not text_started:
                        text_started = True
                        yield _sse({"type": "text-start", "id": text_id})
                    yield text_chunk(text)
            # 工具调用过程生成 tool part，前端可据此展示查询状态
            elif kind == "on_tool_start":
                call_id = f"call-{uuid.uuid4().hex[:8]}"
                tool_call_ids[event["run_id"]] = call_id
                yield _sse(
                    {
                        "type": "tool-input-available",
                        "toolCallId": call_id,
                        "toolName": event["name"],
                        "input": {},
                    }
                )
            elif kind == "on_tool_end":
                call_id = tool_call_ids.get(event["run_id"])
                if call_id:
                    output = event.get("data", {}).get("output")
                    output = getattr(output, "content", output)
                    yield _sse(
                        {"type": "tool-output-available", "toolCallId": call_id, "output": output}
                    )

        yield _sse({"type": "text-end", "id": text_id})
        yield _sse({"type": "finish-step"})
        yield _sse({"type": "finish", "finishReason": "stop"})
    except GraphRecursionError:
        logger.exception("Agent 步数达到上限")
        yield _sse({"type": "error", "errorText": "本次处理的步骤过多，请缩小问题范围重试"})
    except Exception as exc:
        logger.exception("Agent 执行失败")
        yield _sse({"type": "error", "errorText": str(exc) or "对话处理失败，请检查后端日志"})
