# German Practice App — Design Spec
**Date:** 2026-03-14
**Status:** Approved

---

## Overview

A personal local web app to improve German at C1 level. Addresses the gap in existing language apps that focus on simple German. Two core activities: writing practice with AI correction, and spaced repetition vocabulary review.

---

## Stack

| Layer | Choice | Reason |
|---|---|---|
| UI | Streamlit | Minimal files, runs in browser, supports custom CSS/HTML/JS |
| Database | SQLite | Zero-config, local, sufficient for personal use |
| AI | Claude API (`claude-sonnet-4-6`) | Best-quality corrections and prompt generation |
| Styling | Custom CSS via `st.markdown` + inline HTML/JS | Clean look without rough Streamlit defaults |

---

## File Structure

```
german-practice/
├── app.py            # Main Streamlit app — navigation and layout
├── llm.py            # All Claude API calls (prompt generation + correction)
├── db.py             # All SQLite reads and writes (creates data/ dir on first run)
├── data/
│   └── german.db     # Auto-created on first run; data/ created by db.py if missing
├── .env              # ANTHROPIC_API_KEY (never committed)
├── .gitignore        # Excludes .env and data/
└── requirements.txt  # See Dependencies section
```

Each file has one clear responsibility. The total file count is intentionally small so the codebase remains fully legible.

---

## Dependencies

```
streamlit>=1.32.0
anthropic>=0.25.0
python-dotenv>=1.0.0
```

---

## Data Model

Single SQLite table: `vocabulary`

| Field | Type | Purpose |
|---|---|---|
| `id` | INTEGER PK | Row identifier |
| `word` | TEXT UNIQUE | German word or expression — UNIQUE, duplicates silently ignored |
| `translation` | TEXT | English meaning |
| `example` | TEXT | Sentence it appeared in; empty string if not provided |
| `source` | TEXT | `"correction"`, `"suggestion"`, or `"manual"` |
| `added_date` | TEXT | ISO date string `"YYYY-MM-DD"` via `date.today().isoformat()` |
| `interval` | REAL | Days until next review (stored as float for SRS calculations) |
| `ease` | REAL | Ease factor, floor 1.3 (default 2.5) |
| `due_date` | TEXT | ISO date string `"YYYY-MM-DD"`; compared as string (ISO format sorts correctly) |
| `reviews` | INTEGER | Total times rated (increments on Again/Hard/Easy, not on Reveal) |

`word` has a UNIQUE constraint. Attempting to insert a duplicate is handled with `INSERT OR IGNORE`.

All date fields are stored as ISO strings. Comparisons use string comparison, which is correct for ISO-8601 format.

---

## SRS Algorithm (Simplified SM-2)

After each review the user rates: **Again / Hard / Easy**

Formula for `due_date`:
> `new_due_date = (date.today() + timedelta(days=round(new_interval))).isoformat()`

| Rating | New interval (written to DB) | Ease adjustment | Due date offset |
|---|---|---|---|
| Again | 1.0 | ease - 0.2 (floor 1.3) | today + 1 day |
| Hard | interval × 1.2 | ease - 0.15 (floor 1.3) | today + round(new_interval) days |
| Easy | interval × ease | ease + 0.1 | today + round(new_interval) days |

- On every rating, **both `interval` and `ease` are written back to the DB**, including on "Again" (interval reset to 1.0)
- New cards: `interval = 1.0`, `ease = 2.5`, `due_date = date.today().isoformat()`
- Maximum interval: 365 days; cap applied after multiplication, before rounding (i.e., `new_interval = min(new_interval, 365)` then `round(new_interval)`)
- `reviews` initial value for a new card: `0`; increments by 1 on every rating

---

## Tab 1 — Write

### Session state keys (Tab 1)

| Key | Type | Purpose |
|---|---|---|
| `prompt` | str | Cached writing prompt; cleared by "New prompt" button |
| `correction` | dict | Parsed JSON result from Claude after Submit |
| `added_ids` | set | Correction/suggestion IDs added to deck this prompt; cleared with "New prompt" |

### Prompt generation

- On first render of Tab 1, call Claude to generate a prompt and store in `st.session_state["prompt"]`
- If the API call fails (any exception): show `st.error("Could not generate a prompt. Check your API key and connection.")` and a **Retry** button that clears `st.session_state["prompt"]` to trigger a new attempt on next rerun
- Subsequent reruns reuse the cached prompt
- **New prompt** button clears `prompt`, `correction`, and `added_ids` from session state, and calls `st.query_params.clear()`

### Input validation

Before calling the correction API:
- If `text_area` is empty: show `st.warning("Please write something first.")`, do not call API
- If Claude returns a response that cannot be parsed as JSON: show `st.error("Could not parse correction. Please try again.")`, do not update `st.session_state["correction"]`

### Claude prompt for generation (`llm.py`, model: `claude-sonnet-4-6`)

```
Generate a single writing prompt in English for a C1-level German learner.
The prompt should ask the user to write 3–5 sentences in German on a varied topic
(examples: an opinion on a current event, a short personal reflection, a reaction
to a cultural phenomenon, an everyday situation requiring nuanced expression).
Return only the prompt text, no extra commentary.
```

### Flow

1. Display the cached prompt (generate via Claude if absent)
2. User writes response in a `st.text_area`
3. User clicks **Submit** → validate input → call `llm.get_correction(prompt, user_text)`
4. On Submit, clear `correction` and `added_ids` from session state before storing the new result (ensures suggestion indices are always fresh for the current response)
5. Store parsed result in `st.session_state["correction"]`
5. Render corrected text as interactive inline HTML
6. Render suggested vocabulary list below

### Correction ID contract

Claude is instructed to return 1-based sequential integers for `corrections[].id` (1, 2, 3, …). The app does not validate or normalize these IDs — it trusts Claude's output. If Claude returns non-sequential or non-unique IDs, behavior is undefined but will only affect which detail panel is shown; it will not cause a crash.

### Claude correction prompt (`llm.py`, model: `claude-sonnet-4-6`)

```
You are a German language expert. The user was asked to write in German in response
to this prompt: "{prompt}"

Their response was: "{user_text}"

Return a JSON object with this exact structure:
{
  "corrected_text": "the fully corrected version of their text",
  "corrections": [
    {
      "id": 1,
      "original": "the exact substring from user_text that was wrong",
      "corrected": "the corrected version",
      "explanation": "brief explanation of the error (grammar, style, register, etc.)",
      "example": "a natural example sentence using the corrected form",
      "word": "the key word or expression being corrected",
      "translation": "English meaning of that word/expression"
    }
  ],
  "suggested_vocabulary": [
    {
      "word": "a C1-level word or expression the user could have used",
      "translation": "English meaning",
      "example": "a natural German sentence using it"
    }
  ]
}
Return only valid JSON. No markdown, no extra text.
```

### Vocabulary save mappings

**From a correction item** (`source = "correction"`):
- `vocabulary.word` ← `correction.word`
- `vocabulary.translation` ← `correction.translation`
- `vocabulary.example` ← `correction.example`

**From a suggested vocabulary item** (`source = "suggestion"`):
- `vocabulary.word` ← `suggestion.word`
- `vocabulary.translation` ← `suggestion.translation`
- `vocabulary.example` ← `suggestion.example`

### `added_ids` tracking

`st.session_state["added_ids"]` is a set of `(type, index)` tuples:
- For corrections: `("correction", int(correction["id"]))` — after `json.loads`, JSON integers are already Python `int`; cast explicitly with `int()` for safety
- For suggestions: `("suggestion", i)` — `i` is the 0-based list index from `suggested_vocabulary`

The matching check in `app.py` uses: `("correction", int(active_id)) in st.session_state["added_ids"]` — consistent with the `int()` cast applied to `raw_id` from query params.

Suggested vocabulary items have no `id` field in the Claude schema; list index is used for deduplication. Since `added_ids` is cleared on every Submit, stale indices from a previous correction result are never present.

### Rendering corrections

If `corrections` is an empty array (user's text had no errors), skip the inline HTML block and show a brief message: "Keine Korrekturen notwendig!" instead. Still render `suggested_vocabulary` if present.

### Inline correction interaction (JS-to-Streamlit bridge)

**Note:** This bridge relies on the iframe and parent page sharing the same origin. This is always true for local Streamlit deployments (both on `localhost`). It will break if the app is served via a cross-origin proxy.

The corrected text is rendered inside `st.components.v1.html(html_string, height=300, scrolling=True)`. The `height=300` is a fixed intentional choice — content that overflows scrolls within the component. No dynamic height calculation is needed.

The HTML string is built by iterating through `corrections` in order and replacing the **first remaining occurrence** of each `correction.corrected` substring in the unconsumed portion of `corrected_text`. Each match is wrapped in a correction span; the surrounding text is rendered as escaped plain text. If a `corrected` substring is not found in the remaining text (e.g., Claude returned an id mismatch), that correction is skipped silently. Non-corrected text between spans is rendered as plain escaped text nodes (no wrapper element). Full structure:

```html
<div>
  plain text ...
  <span class="correction" data-id="1" onclick="selectCorrection(1)">corrected word</span>
  ... more plain text ...
</div>
```

JS click handler:
```javascript
function selectCorrection(id) {
  const url = new URL(window.parent.location.href);
  url.searchParams.set("correction_id", id);
  window.parent.location.href = url.toString();
}
```

This triggers a full Streamlit rerun. In `app.py`:
```python
raw_id = st.query_params.get("correction_id")
active_id = int(raw_id) if raw_id is not None else None
```

`int()` cast is required — `st.query_params` returns strings.

If `active_id` matches a correction in `st.session_state["correction"]`, render the detail panel below the HTML component (explanation, example, Add to deck button). If the user clicks the same span twice, `correction_id` does not change in the URL, so no Streamlit rerun is triggered and the panel remains visible. Clicking a different span overwrites `correction_id` and triggers a new rerun with the new active panel. There is no toggle-off behavior — the panel only closes when "New prompt" is clicked or Tab 2 is selected.

If `active_id` is set but no matching correction exists in session state (e.g., after "New prompt" cleared the session), silently ignore it — do not render the detail panel.

**Clearing the query param:**
- When **New prompt** is clicked: call `st.query_params.clear()` before clearing session state keys
- When the user switches to Tab 2: call `st.query_params.clear()` at the top of Tab 2's render block
- If `correction_id` is present in query params but no matching correction exists in session state: silently ignore, do not render the detail panel

### "Add to deck" button behavior

- Calls `db.add_word(...)` with `INSERT OR IGNORE`; return value is ignored in Tab 1 (silent success regardless of duplicate)
- Button label changes to **Added ✓** for that item (tracked via `st.session_state["added_ids"]`)
- No error shown for duplicates — silent success

---

## Tab 2 — Practice

### Session state keys (Tab 2)

| Key | Type | Purpose |
|---|---|---|
| `due_ids` | list[int] | IDs of words due today, ordered by `due_date ASC, id ASC` |
| `reviewed_ids` | set[int] | IDs rated this session |
| `session_counts` | dict | `{"again": 0, "hard": 0, "easy": 0}` |
| `revealed` | bool | Whether current card is in revealed state |
| `add_feedback` | str or None | `"added"`, `"duplicate"`, or `None`; shown after manual add, cleared on next form submit |

All five keys are treated as an **atomic group**: membership is checked with `key in st.session_state` (not by value). `add_feedback` is initialized to `None` and always remains in session state after initialization — it is never deleted, only set to `None`. "Cleared" throughout this spec means `= None`, not `del`. If any one key is absent (e.g., first render, hot-reload), all five are reinitialized together from scratch.

### Session lifecycle

- On first render of Tab 2, if `due_ids` is not in session state (or atomic group is broken): query `vocabulary` where `due_date <= date.today().isoformat()` ordered by `due_date ASC, id ASC`; initialize all session state keys
- On first load there is no Start session button — session begins automatically
- **Start new session** button appears only on the summary screen; clears all five session state keys, triggering fresh initialization on next rerun

### Flow

1. Initialize session state (if needed, see above)
2. Current word = first ID in `due_ids` not in `reviewed_ids`; all rated cards (Again, Hard, or Easy) are excluded from the current session — no special re-queue logic for any rating
3. If no current word → show summary screen
4. Display: German word + example sentence
5. Progress: `f"{len(reviewed_ids)} / {len(due_ids)} words reviewed"`
6. **Reveal** button → set `revealed = True`, rerun; translation appears (does not increment `reviews`)
7. **Again / Hard / Easy** → update DB (interval, ease, due_date, reviews); if the DB write fails, show `st.error("Could not save review. Try again.")` and do not advance the card; on success add ID to `reviewed_ids`, increment `session_counts[rating]`, set `revealed = False`, rerun

### Summary screen

Replaces card UI entirely. Shows:
- Total reviewed: N words
- Again: X | Hard: Y | Easy: Z
- **Start new session** button

### Words added in Tab 1

Written to DB immediately with `due_date = date.today().isoformat()`. Appear in Tab 2 due queue only if session state has not yet been initialized (including the case where Tab 2 has never been opened in the current Streamlit session — this is intentional). If a session is already in progress (`due_ids` is in session state), newly added words do not interrupt it and appear in the next session.

### Suggested vocabulary rendering

If `suggested_vocabulary` is an empty array, render nothing — no section header, no list. Only render the section if there is at least one item.

### Manual word addition

Form at the bottom of Tab 2:
- `word` — required
- `translation` — required
- `example` — optional (stored as empty string if blank)
- `source` is always `"manual"` for entries added via this form
- On submit: call `db.add_word(..., source="manual")` which returns `True` if a row was inserted, `False` if duplicate (`cursor.rowcount == 1` check); set `st.session_state["add_feedback"]` to `"added"` or `"duplicate"` accordingly
- `add_feedback` is displayed immediately after the form using the display-then-clear pattern: read the value, render it, then set `st.session_state["add_feedback"] = None` in the same rerun so it does not persist to the next render

---

## File path handling in `db.py`

Use `Path(__file__).parent / "data"` as the base directory for the database, not a relative path from the working directory. This ensures the `data/` folder is always created next to `db.py` regardless of where `streamlit run` is invoked from.

```python
from pathlib import Path
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "german.db"
```

---

## Styling

- Custom CSS injected via `st.markdown(unsafe_allow_html=True)` at app startup
- Highlighted correction spans: soft yellow background + pointer cursor
- `st.components.v1.html` used for corrected text block: `height=300, scrolling=True`
- No external CSS frameworks

---

## Startup / First Run

`db.py` on import:
1. Creates `data/` directory relative to its own file location (see above)
2. Opens `german.db`
3. Runs `CREATE TABLE IF NOT EXISTS vocabulary (...)` (idempotent)

No manual setup required beyond `pip install -r requirements.txt` and setting `ANTHROPIC_API_KEY` in `.env`.

---

## What This App Is Not

- Not multi-user — no auth, no accounts
- Not a mobile app
- Not a simple vocabulary flashcard system — focused on C1-level expressions
- Not a grammar tutorial — explanations are brief and inline
- Not designed for cross-origin deployment — JS bridge assumes same-origin (local only)

---

## Success Criteria

- Writing session: prompt cached in session state, corrections rendered inline with clickable highlights, detail panel updates via query param, `active_id` type-cast correctly, stale query param cleared on new prompt, one-click add with visual confirmation
- Vocabulary session: due words loaded once per session ordered by due date, SRS updates (interval + ease) written back to DB on every rating, "Again" cards do not reappear in same session, summary shows rating breakdown
- First run: `data/` and `german.db` created relative to `db.py` location automatically
- Error states: empty submission and JSON parse failure handled gracefully
- Full codebase: 3 Python files + DB
