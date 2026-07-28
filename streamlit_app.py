"""Entrypoint: streamlit run streamlit_app.py"""
import streamlit as st

from app.agent import DocumentAgent
from app.mcp_client import MCPClient
from app.ui import chat, sidebar, styles

st.set_page_config(page_title="Document Copilot · MCP + Nemotron", page_icon="📄", layout="centered")
styles.inject(st)

st.markdown('<div class="app-title">📄 Document Copilot</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="app-subtitle">'
    '<span class="badge">MCP</span><span class="badge">NVIDIA Nemotron</span>'
    'Chat with your documents through a real MCP tool-calling agent.</div>',
    unsafe_allow_html=True,
)

if "mcp_client" not in st.session_state:
    with st.spinner("Starting MCP server..."):
        st.session_state.mcp_client = MCPClient()

if "agent" not in st.session_state:
    st.session_state.agent = DocumentAgent(st.session_state.mcp_client)

sidebar.render(st.session_state.mcp_client)
chat.render(st.session_state.agent)
