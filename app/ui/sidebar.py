"""Document management sidebar.

Every mutation (ingest/delete) and every read (list) goes through the MCP
client's call_tool — the sidebar has no direct import of mcp_server internals,
so the Streamlit host only ever talks to the document store over the MCP
protocol, same as the agent does.
"""
import re

import streamlit as st

from app.mcp_client import MCPClient
from config import settings

_LIST_LINE_RE = re.compile(r"^- (.+) \(doc_id=(\w+), (\d+) chunks\)$")


def _parse_document_list(raw: str) -> list[dict]:
    docs = []
    for line in raw.splitlines():
        match = _LIST_LINE_RE.match(line.strip())
        if match:
            source, doc_id, count = match.groups()
            docs.append({"source": source, "doc_id": doc_id, "chunk_count": int(count)})
    return docs


def render(mcp_client: MCPClient) -> None:
    with st.sidebar:
        st.markdown("### Documents")
        st.caption("Upload PDFs, Markdown, or text files. Indexed via the `ingest_document` MCP tool.")

        uploaded = st.file_uploader(
            "Upload a document", type=["pdf", "txt", "md"], label_visibility="collapsed"
        )
        if uploaded is not None:
            if st.button("Ingest", use_container_width=True):
                dest = settings.uploads_path / uploaded.name
                dest.write_bytes(uploaded.getvalue())
                with st.spinner(f"Indexing {uploaded.name}..."):
                    result = mcp_client.call_tool("ingest_document", {"file_path": str(dest)})
                st.success(result)
                st.rerun()

        st.divider()

        raw_list = mcp_client.call_tool("list_documents", {})
        docs = _parse_document_list(raw_list)

        if not docs:
            st.caption("No documents indexed yet.")
        else:
            st.caption(f"{len(docs)} document(s) indexed")
            for doc in docs:
                col1, col2 = st.columns([4, 1])
                with col1:
                    st.markdown(f"**{doc['source']}**  \n`{doc['chunk_count']} chunks`")
                with col2:
                    if st.button("✕", key=f"del_{doc['doc_id']}", help="Delete"):
                        mcp_client.call_tool("delete_document", {"doc_id": doc["doc_id"]})
                        st.rerun()

        st.divider()
        with st.expander("How this works"):
            st.markdown(
                "- Streamlit spawns `mcp_server/server.py` as a subprocess and talks "
                "to it over the **MCP stdio protocol** — not a direct function import.\n"
                "- Documents are chunked, embedded locally (`sentence-transformers`), "
                "and stored in **Chroma**.\n"
                "- Nemotron runs a ReAct-style loop, calling the `search_documents` "
                "MCP tool when it needs document context, then answers with citations."
            )
