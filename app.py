import time

import streamlit as st
from agent.react_agent import ReactAgent

st.title("云商城 · 会员运营智能助手")
st.caption("RAG 知识库问答 · 会员消费查询 · 月度经营报告 · 多轮对话")
st.divider()

if "agent" not in st.session_state:
    st.session_state["agent"] = ReactAgent()

if "message" not in st.session_state:
    st.session_state["message"] = []

with st.sidebar:
    if st.button("清空对话", use_container_width=True):
        st.session_state["message"] = []
        st.rerun()

for message in st.session_state["message"]:
    st.chat_message(message["role"]).write(message["content"])

prompt = st.chat_input()

if prompt:
    st.chat_message("user").write(prompt)

    # 本轮之前的历史（不含当前提问），一并交给模型，实现多轮对话
    history = list(st.session_state["message"])

    with st.spinner("智能客服思考中..."):
        res_stream = st.session_state["agent"].execute_stream(prompt, history)

        def typewriter(gen):
            # execute_stream 已经只产出最终答复的增量，这里负责逐字打字效果
            for delta in gen:
                for char in delta:
                    time.sleep(0.01)
                    yield char

        try:
            final_text = st.chat_message("assistant").write_stream(typewriter(res_stream))
            if isinstance(final_text, list):
                final_text = "".join(str(x) for x in final_text)
        except Exception as e:
            st.error(f"生成失败：{e}")
            final_text = ""

    # 成功后一次性写入历史：UI 历史与模型历史始终是同一份
    if final_text:
        st.session_state["message"].append({"role": "user", "content": prompt})
        st.session_state["message"].append({"role": "assistant", "content": final_text})
