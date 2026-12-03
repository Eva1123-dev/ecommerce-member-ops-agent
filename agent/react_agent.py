from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage
from model.factory import chat_model
from utils.prompt_loader import load_system_prompts
from agent.tools.agent_tools import (rag_summarize, get_logistics_eta, get_member_city, get_member_id,
                                     get_current_month, fetch_external_data, fill_context_for_report)
from agent.tools.middleware import monitor_tool, log_before_model, report_prompt_switch

# 只把最近 N 轮发给模型，避免长报告把上下文撑爆（UI 历史仍完整保留）
MAX_HISTORY_TURNS = 10


class ReactAgent:
    def __init__(self):
        self.agent = create_agent(
            model=chat_model,
            system_prompt=load_system_prompts(),
            tools=[rag_summarize, get_logistics_eta, get_member_city, get_member_id,
                   get_current_month, fetch_external_data, fill_context_for_report],
            middleware=[monitor_tool, log_before_model, report_prompt_switch],
        )

    @staticmethod
    def _build_messages(query: str, history: list[dict] | None) -> list:
        """UI 历史 -> 模型输入。

        只回传 user / assistant 的纯文本，不回传 ToolMessage 和模型思考过程，
        否则工具输出会占满上下文，也会把中间态当成「上一轮的正式答复」。
        """
        recent = (history or [])[-(MAX_HISTORY_TURNS * 2):]
        messages = []

        for item in recent:
            content = item.get("content")
            if not content or not isinstance(content, str):
                continue
            if item.get("role") == "user":
                messages.append(HumanMessage(content=content))
            elif item.get("role") == "assistant":
                messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=query))
        return messages

    def execute_stream(self, query: str, history: list[dict] | None = None):
        """流式产出「最终答复」的增量文本；history 只读，由调用方维护。"""
        input_dict = {"messages": self._build_messages(query, history)}

        # 第三个参数 context 是 runtime 上下文，用作动态提示词切换标记；
        # 每轮新建一个 dict，多轮之间互不污染
        final_text = ""
        for chunk in self.agent.stream(input_dict, stream_mode="values", context={"report": False}):
            msg = chunk["messages"][-1]

            # 带 tool_calls 的 AIMessage 是思考/工具调用；ToolMessage 是工具结果，都不作为正文
            if not isinstance(msg, AIMessage) or getattr(msg, "tool_calls", None):
                continue
            if not isinstance(msg.content, str) or not msg.content.strip():
                continue

            text = msg.content.strip()
            if text == final_text:
                continue
            delta = text[len(final_text):] if text.startswith(final_text) else text
            final_text = text
            if delta:
                yield delta


if __name__ == '__main__':
    agent = ReactAgent()

    for chunk in agent.execute_stream("PLUS 会员有哪些权益？七天无理由退货怎么算？"):
        print(chunk, end="", flush=True)
