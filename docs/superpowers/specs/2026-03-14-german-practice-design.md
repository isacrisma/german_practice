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
| AI | Claude API | Best-quality corrections and prompt generation |
| Styling | Custom CSS via `st.markdown` + inline HTML/JS | Clean look without rough Streamlit defaults |

---

## File Structure

```
german-practice/
├── app.py            # Main Streamlit app — navigation and layout
├── llm.py            # All Claude API calls (prompt generation + correction)
├── db.py             # All SQLite reads and writes
├── data/
│   └── german.db     # Auto-created on first run
├── .env              # ANTHROPIC_API_KEY (never committed)
├── .gitignore        # Excludes .env and data/
└── requirements.txt  # streamlit, anthropic, python-dotenv
```

Each file has one clear responsibility. The total file count is intentionally small so the codebase remains fully legible.

---

## Data Model

Single SQLite table: `vocabulary`

| Field | Type | Purpose |
|---|---|---|
| `id` | INTEGER PK | Row identifier |
| `word` | TEXT | German word or expression |
| `translation` | TEXT | English meaning |
| `example` | TEXT | Sentence it appeared in (from correction or manual entry) |
| `source` | TEXT | `"correction"` or `"manual"` |
| `added_date` | DATE | When added |
| `interval` | INTEGER | Days until next review (SRS) |
| `ease` | REAL | Ease factor for SM-2 algorithm (default 2.5) |
| `due_date` | DATE | Next scheduled review date |
| `reviews` | INTEGER | Total number of times reviewed |

---

## SRS Algorithm (Simplified SM-2)

After each review the user rates: **Again / Hard / Easy**

| Rating | Effect |
|---|---|
| Again | Reset interval to 1 day, lower ease slightly |
| Hard | Interval × 1.2, lower ease slightly |
| Easy | Interval × ease factor, raise ease slightly |

New cards start with `interval = 1`, `ease = 2.5`, `due_date = today`.

---

## Tab 1 — Write

1. On load, call Claude to generate a **random C1-level writing prompt** (1-2 sentences, varied topics: opinion, culture, current events, everyday life)
2. User writes their response in a text area
3. User clicks **Submit**
4. Claude returns structured JSON:
   ```json
   {
     "corrected_text": "...",
     "corrections": [
       {
         "original": "...",
         "corrected": "...",
         "explanation": "...",
         "example": "..."
       }
     ],
     "suggested_vocabulary": [
       {
         "word": "...",
         "translation": "...",
         "example": "..."
       }
     ]
   }
   ```
5. The corrected text is rendered as **inline HTML** with corrections highlighted/underlined
6. Clicking a highlighted span opens a detail panel below the text showing:
   - The correction explanation
   - A natural usage example
   - An **Add to deck** button (saves word/expression to `vocabulary` table with `source = "correction"`)
7. Suggested vocabulary also appears as a list with individual **Add to deck** buttons

---

## Tab 2 — Practice

1. On load, query `vocabulary` where `due_date <= today`, show count of words due
2. One word at a time:
   - Display: German word/expression + example sentence (context)
   - User thinks, then clicks **Reveal**
   - Translation appears
   - User clicks: **Again** / **Hard** / **Easy**
   - SRS fields updated in DB
3. Progress indicator: "3 / 12 words reviewed"
4. When all due words are done: small summary (words reviewed, % easy)
5. Manual word addition: a simple form at the bottom of this tab (word, translation, example)

---

## Styling

- Custom CSS injected via `st.markdown(unsafe_allow_html=True)` at app startup
- Corrections rendered via `st.components.v1.html` or `st.markdown` with injected JS
- Goals: clean typography, readable layout, highlighted corrections visually distinct (e.g. soft yellow or underline), no rough Streamlit widget defaults
- No external CSS frameworks — keep it self-contained

---

## What This App Is Not

- Not a multi-user app — no auth, no accounts
- Not a mobile app
- Not a flashcard system for simple vocabulary — focused on C1-level expressions and naturalistic usage
- Not a grammar explainer — explanations are brief and inline, not tutorial-style

---

## Success Criteria

- Writing session: prompt appears, text submitted, corrections shown inline and clickable within a single page interaction
- Vocabulary session: all due words cycle through with SRS updates persisted to DB
- Adding a word from a correction requires one click
- The full codebase fits in 3 Python files + DB, legible in one sitting
