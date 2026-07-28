"""Chat rendering: message history plus a collapsible agent trace showing
exactly which MCP tools were called and what they returned."""
import streamlit as st

from app.agent import AgentStep, DocumentAgent


def _render_steps(steps: list[AgentStep]) -> None:
    tool_steps = [s for s in steps if s.kind == "tool_call"]
    if not tool_steps:
        return
    label = f"Agent trace ({len(tool_steps)} tool call{'s' if len(tool_steps) != 1 else ''})"
    with st.expander(label):
        for s in tool_steps:
            st.markdown(f"**→ `{s.tool}`**({s.arguments})")
            st.markdown(f'<div class="trace-tool">{s.observation}</div>', unsafe_allow_html=True)


def render(agent: DocumentAgent) -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("steps"):
                _render_steps(msg["steps"])

    user_input = st.chat_input("Ask a question about your documents...")
    if not user_input:
        return

    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[:-1]
        if m["role"] in ("user", "assistant")
    ]

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                answer, steps = agent.run(user_input, history=history)
            except Exception as e:
                answer, steps = f"Error: {e}", []
        st.markdown(answer)
        _render_steps(steps)

    st.session_state.messages.append({"role": "assistant", "content": answer, "steps": steps})
