"""Minimal CSS injection — kept light so native Streamlit widgets stay usable
and don't fight the browser's light/dark theme."""

CSS = """
<style>
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 2rem; max-width: 900px; }

.app-title { font-size: 1.6rem; font-weight: 700; margin-bottom: 0.1rem; }
.app-subtitle { color: var(--text-color-secondary, #8892a4); font-size: 0.9rem; margin-bottom: 1.2rem; }

.badge {
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 0.15rem 0.6rem;
    border-radius: 12px;
    border: 1px solid rgba(99, 102, 241, 0.4);
    color: #6366f1;
    background: rgba(99, 102, 241, 0.08);
    margin-right: 0.4rem;
    letter-spacing: 0.02em;
}

.trace-tool {
    font-family: ui-monospace, SFMono-Regular, monospace;
    font-size: 0.78rem;
    padding: 0.5rem 0.75rem;
    border-radius: 6px;
    background: rgba(99, 102, 241, 0.06);
    border-left: 3px solid #6366f1;
    margin-bottom: 0.4rem;
    white-space: pre-wrap;
    overflow-x: auto;
}

.doc-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.85rem;
    padding: 0.4rem 0;
    border-bottom: 1px solid rgba(128,128,128,0.15);
}
</style>
"""


def inject(st):
    st.markdown(CSS, unsafe_allow_html=True)
