import html as html_mod
import json
import streamlit as st
import db
import llm

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="Deutsch Üben", layout="centered")

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Hide Streamlit branding */
    #MainMenu, footer { visibility: hidden; }

    /* Typography */
    html, body, [class*="css"] { font-family: 'Georgia', serif; }

    /* Buttons */
    .stButton > button {
        border-radius: 6px;
        font-size: 14px;
    }

    /* Correction detail panel */
    .detail-panel {
        background: #f8f9fa;
        border-left: 3px solid #ffc107;
        padding: 12px 16px;
        border-radius: 4px;
        margin-top: 8px;
    }

    /* Text area */
    .stTextArea textarea {
        font-family: 'Georgia', serif;
        font-size: 15px;
    }
</style>
""", unsafe_allow_html=True)

# ── DB init ───────────────────────────────────────────────────────────────────
db.init_db()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["✍️ Write", "🃏 Practice"])

with tab1:
    st.write("Tab 1 coming soon.")

with tab2:
    st.write("Tab 2 coming soon.")
