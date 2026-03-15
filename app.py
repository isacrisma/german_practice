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

def build_correction_html(corrected_text: str, corrections: list) -> str:
    """Build an HTML string with clickable correction spans."""
    remaining = corrected_text
    parts = []

    for corr in corrections:
        target = corr["corrected"]
        idx = remaining.find(target)
        if idx == -1:
            continue  # Silently skip if not found
        if idx > 0:
            parts.append(html_mod.escape(remaining[:idx]))
        cid = int(corr["id"])
        parts.append(
            f'<span class="correction" data-id="{cid}" onclick="selectCorrection({cid})">'
            f'{html_mod.escape(target)}</span>'
        )
        remaining = remaining[idx + len(target):]

    if remaining:
        parts.append(html_mod.escape(remaining))

    js = """
<script>
function selectCorrection(id) {
  var url = new URL(window.parent.location.href);
  url.searchParams.set("correction_id", String(id));
  window.parent.location.href = url.toString();
}
</script>"""

    css = """
<style>
body {
  font-family: Georgia, serif;
  font-size: 16px;
  line-height: 1.9;
  padding: 12px 16px;
  margin: 0;
  color: #212529;
}
.correction {
  background: #fff3cd;
  cursor: pointer;
  border-radius: 3px;
  padding: 1px 4px;
  border-bottom: 2px solid #ffc107;
}
.correction:hover { background: #ffd966; }
</style>"""

    return css + js + "<div>" + "".join(parts) + "</div>"


# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["✍️ Write", "🃏 Practice"])

with tab1:
    st.subheader("Schreib etwas auf Deutsch")

    # ── Prompt: generate once, cache in session state ──────────────────────
    if "prompt" not in st.session_state:
        try:
            st.session_state["prompt"] = llm.get_prompt()
        except Exception:
            st.error("Could not generate a prompt. Check your API key and connection.")
            if st.button("Retry", key="retry_prompt"):
                st.session_state.pop("prompt", None)
                st.rerun()
            st.stop()

    st.info(st.session_state["prompt"])

    col1, col2 = st.columns([1, 5])
    with col1:
        if st.button("New prompt"):
            st.query_params.clear()
            for key in ("prompt", "correction", "added_ids"):
                st.session_state.pop(key, None)
            st.rerun()

    # ── Writing area ───────────────────────────────────────────────────────
    user_text = st.text_area("Your response in German:", height=180, key="user_text")

    if st.button("Submit", type="primary"):
        if not user_text.strip():
            st.warning("Please write something first.")
        else:
            # Clear stale correction state before new submission
            st.session_state.pop("correction", None)
            st.session_state.pop("added_ids", None)
            with st.spinner("Checking your German…"):
                try:
                    st.session_state["correction"] = llm.get_correction(
                        st.session_state["prompt"], user_text
                    )
                except json.JSONDecodeError:
                    st.error("Could not parse correction. Please try again.")
                except Exception:
                    st.error("API error. Check your connection and try again.")

    # ── Correction output ──────────────────────────────────────────────────
    if "correction" in st.session_state:
        correction_data = st.session_state["correction"]
        corrections = correction_data.get("corrections", [])
        corrected_text = correction_data.get("corrected_text", "")

        st.divider()
        st.markdown("**Corrected version**")

        if not corrections:
            st.success("Keine Korrekturen notwendig! 🎉")
        else:
            html_str = build_correction_html(corrected_text, corrections)
            st.components.v1.html(html_str, height=300, scrolling=True)

with tab2:
    st.write("Tab 2 coming soon.")
