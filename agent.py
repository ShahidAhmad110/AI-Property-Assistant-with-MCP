from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

load_dotenv(Path(__file__).resolve().parent / ".env")

PROJECT_DIR = Path(__file__).resolve().parent
PYTHON = Path(sys.executable)
SYSTEM_PROMPT = (
    "You are a property assistant for listings in Pakistan. "
    "Use tools to search properties, look up customers, and manage viewings. "
    "Available cities include Islamabad, Karachi, Lahore, Peshawar, and Quetta. "
    "Never invent property, customer, or viewing data. "
    "If a search returns nothing, say so and suggest a looser filter."
)


class AgentState(TypedDict):
    """Conversation memory that LangGraph passes from node to node."""

    messages: Annotated[list[AnyMessage], add_messages]


def _require_groq_key() -> str:
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("Set GROQ_API_KEY in the .env file before running the agent.")
    return api_key


async def load_mcp_tools():
    """Start the MCP server and convert its tools into LangChain tools."""
    client = MultiServerMCPClient(
        {
            "property-assistant": {
                "command": str(PYTHON),
                "args": [str(PROJECT_DIR / "mcp_server.py")],
                "transport": "stdio",
                "cwd": str(PROJECT_DIR),
                "env": {
                    **os.environ,
                    "PYTHONUNBUFFERED": "1",
                    "PYTHONIOENCODING": "utf-8",
                },
            }
        }
    )
    return await client.get_tools()


def build_graph(tools):
    """Build the assistant <-> tools loop."""
    model = ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
        api_key=_require_groq_key(),
    ).bind_tools(tools)

    def assistant(state: AgentState) -> dict:
        response = model.invoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [response]}

    graph = StateGraph(AgentState)
    graph.add_node("assistant", assistant)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "assistant")
    graph.add_conditional_edges("assistant", tools_condition)
    graph.add_edge("tools", "assistant")
    return graph.compile(checkpointer=MemorySaver())


def _message_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and "text" in block:
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


async def ask(graph, question: str, thread_id: str = "cli") -> str:
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content=question)]},
        config={"configurable": {"thread_id": thread_id}},
    )
    return _message_text(result["messages"][-1].content)


async def chat() -> None:
    print("Connecting to Property Assistant MCP tools...")
    tools = await load_mcp_tools()
    print("Loaded tools:", ", ".join(tool.name for tool in tools))
    graph = build_graph(tools)
    print("LangGraph agent is ready. Type a question, or 'quit' to exit.\n")

    while True:
        question = input("You: ").strip()
        if not question:
            continue
        if question.lower() in {"quit", "exit", "q"}:
            break
        answer = await ask(graph, question)
        print(f"Assistant: {answer}\n")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    asyncio.run(chat())
