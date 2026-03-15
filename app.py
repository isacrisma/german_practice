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
            try:
                active_id = int(raw_id) if raw_id is not None else None
            except (ValueError, TypeError):
                active_id = None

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
    # NOTE: Do NOT call st.query_params.clear() here. All Streamlit tab blocks execute
    # on every rerun regardless of which tab is visible. Clearing here would erase
    # correction_id while the user is still in Tab 1, breaking the detail panel.
    # Stale correction_ids are already handled gracefully: Tab 1 silently ignores
    # correction_id if no matching correction exists in session state.
    st.subheader("Vokabeln üben")

    # ── Atomic session state init ─────────────────────────────────────────
    # due_words_map stores {id: word_dict} so card display never needs a raw DB call.
    # This adds a 6th key beyond the spec's 5 — it is part of the same atomic group.
    TAB2_KEYS = ("due_ids", "due_words_map", "reviewed_ids", "session_counts", "revealed", "add_feedback")
    if any(k not in st.session_state for k in TAB2_KEYS):
        due_words = db.get_due_words()
        st.session_state["due_ids"] = [w["id"] for w in due_words]
        st.session_state["due_words_map"] = {w["id"]: w for w in due_words}
        st.session_state["reviewed_ids"] = set()
        st.session_state["session_counts"] = {"again": 0, "hard": 0, "easy": 0}
        st.session_state["revealed"] = False
        st.session_state["add_feedback"] = None

    due_ids = st.session_state["due_ids"]
    reviewed_ids = st.session_state["reviewed_ids"]

    # ── Determine current card ────────────────────────────────────────────
    current_id = next((wid for wid in due_ids if wid not in reviewed_ids), None)

    # ── Summary screen ────────────────────────────────────────────────────
    if current_id is None:
        counts = st.session_state["session_counts"]
        total = len(reviewed_ids)

        if total == 0:
            st.info("No words due for review today. Add some words in the Write tab!")
        else:
            st.success(f"Session complete! {total} word{'s' if total != 1 else ''} reviewed.")
            st.markdown(
                f"Again: **{counts['again']}** &nbsp;|&nbsp; "
                f"Hard: **{counts['hard']}** &nbsp;|&nbsp; "
                f"Easy: **{counts['easy']}**",
                unsafe_allow_html=True,
            )
            if st.button("Start new session"):
                for k in TAB2_KEYS:
                    st.session_state.pop(k, None)
                st.rerun()

    else:
        # ── Card display ──────────────────────────────────────────────────
        # Word data comes from session state — no DB call needed here.
        word_data = st.session_state["due_words_map"].get(current_id, {})

        progress = len(reviewed_ids)
        total_due = len(due_ids)
        st.caption(f"{progress} / {total_due} words reviewed")
        st.progress(progress / total_due if total_due > 0 else 0)

        # st.markdown renders markdown — html_mod.escape() not needed for these trusted DB values.
        st.markdown(f"### {word_data.get('word', '')}")
        if word_data.get("example"):
            st.markdown(f"*{word_data['example']}*")

        if not st.session_state["revealed"]:
            if st.button("Reveal", type="primary"):
                st.session_state["revealed"] = True
                st.rerun()
        else:
            st.markdown(f"**{word_data.get('translation', '')}**")

            st.divider()
            col_a, col_h, col_e = st.columns(3)
            with col_a:
                if st.button("🔴 Again", use_container_width=True):
                    ok = db.update_review(current_id, "again")
                    if not ok:
                        st.error("Could not save review. Try again.")
                    else:
                        st.session_state["reviewed_ids"].add(current_id)
                        st.session_state["session_counts"]["again"] += 1
                        st.session_state["revealed"] = False
                        st.rerun()
            with col_h:
                if st.button("🟡 Hard", use_container_width=True):
                    ok = db.update_review(current_id, "hard")
                    if not ok:
                        st.error("Could not save review. Try again.")
                    else:
                        st.session_state["reviewed_ids"].add(current_id)
                        st.session_state["session_counts"]["hard"] += 1
                        st.session_state["revealed"] = False
                        st.rerun()
            with col_e:
                if st.button("🟢 Easy", use_container_width=True):
                    ok = db.update_review(current_id, "easy")
                    if not ok:
                        st.error("Could not save review. Try again.")
                    else:
                        st.session_state["reviewed_ids"].add(current_id)
                        st.session_state["session_counts"]["easy"] += 1
                        st.session_state["revealed"] = False
                        st.rerun()

    # ── Manual word addition ──────────────────────────────────────────────
    st.divider()
    st.markdown("**Add a word manually**")

    with st.form("manual_add_form", clear_on_submit=True):
        new_word = st.text_input("German word or expression *")
        new_translation = st.text_input("English translation *")
        new_example = st.text_input("Example sentence (optional)")
        submitted = st.form_submit_button("Add to deck")

        if submitted:
            if not new_word.strip() or not new_translation.strip():
                st.warning("Word and translation are required.")
            else:
                inserted = db.add_word(
                    new_word.strip(),
                    new_translation.strip(),
                    new_example.strip(),
                    "manual",
                )
                st.session_state["add_feedback"] = "added" if inserted else "duplicate"

    # Display-then-clear feedback (subscript safe: add_feedback is always present post-init)
    feedback = st.session_state["add_feedback"]
    if feedback == "added":
        st.success("Added!")
    elif feedback == "duplicate":
        st.info("Already in your deck.")
    st.session_state["add_feedback"] = None
