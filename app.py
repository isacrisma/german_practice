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

            # ── Detail panel ──────────────────────────────────────────────
            raw_id = st.query_params.get("correction_id")
            active_id = int(raw_id) if raw_id is not None else None

            if active_id is not None:
                corr_map = {int(c["id"]): c for c in corrections}
                active_corr = corr_map.get(active_id)

                if active_corr:
                    if "added_ids" not in st.session_state:
                        st.session_state["added_ids"] = set()

                    # Build the whole panel as one HTML block so the CSS class wraps correctly.
                    # html_mod.escape() is correct here because values go into raw HTML.
                    panel_html = (
                        f'<div class="detail-panel">'
                        f'<p><strong>{html_mod.escape(active_corr["corrected"])}</strong>'
                        f' — {html_mod.escape(active_corr["translation"])}</p>'
                        f'<p><em>{html_mod.escape(active_corr["explanation"])}</em></p>'
                        f'<p><strong>Example:</strong> {html_mod.escape(active_corr["example"])}</p>'
                        f'</div>'
                    )
                    st.markdown(panel_html, unsafe_allow_html=True)

                    key = ("correction", int(active_corr["id"]))
                    already_added = key in st.session_state["added_ids"]

                    if not already_added and st.button("Add to deck", key=f"add_corr_{active_id}"):
                        db.add_word(
                            active_corr["word"],
                            active_corr["translation"],
                            active_corr["example"],
                            "correction",
                        )
                        st.session_state["added_ids"].add(key)
                        st.rerun()

                    if already_added:
                        st.button("Added ✓", key=f"add_corr_{active_id}_done", disabled=True)

        # ── Suggested vocabulary ──────────────────────────────────────────
        suggestions = correction_data.get("suggested_vocabulary", [])
        if suggestions:
            st.divider()
            st.markdown("**Suggested vocabulary**")
            if "added_ids" not in st.session_state:
                st.session_state["added_ids"] = set()

            for i, sug in enumerate(suggestions):
                col_text, col_btn = st.columns([5, 1])
                with col_text:
                    # st.markdown renders markdown, not raw HTML — no html_mod.escape() needed here.
                    st.markdown(
                        f"**{sug['word']}** — {sug['translation']}  \n"
                        f"*{sug['example']}*"
                    )
                with col_btn:
                    key = ("suggestion", i)
                    already_added = key in st.session_state["added_ids"]
                    if not already_added and st.button("Add", key=f"add_sug_{i}"):
                        db.add_word(sug["word"], sug["translation"], sug["example"], "suggestion")
                        st.session_state["added_ids"].add(key)
                        st.rerun()
                    if already_added:
                        st.button("Added ✓", key=f"sug_done_{i}", disabled=True)

with tab2:
    st.write("Tab 2 coming soon.")
