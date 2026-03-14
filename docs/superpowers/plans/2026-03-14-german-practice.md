# German Practice App Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local Streamlit web app for C1-level German writing practice with inline AI corrections and spaced repetition vocabulary review.

**Architecture:** Three Python files with clear responsibilities: `db.py` (SQLite persistence), `llm.py` (Claude API calls), `app.py` (Streamlit UI with two tabs). The database and AI layers are tested independently; the UI is verified manually.

**Tech Stack:** Python 3.10+, Streamlit ≥1.32, Anthropic SDK ≥0.25, SQLite (stdlib), python-dotenv

---

## File Map

| File | Responsibility |
|---|---|
| `requirements.txt` | Pinned dependencies |
| `.env.example` | API key template (committed) |
| `.env` | Actual API key (gitignored) |
| `db.py` | DB path setup, `init_db`, `add_word`, `get_due_words`, `compute_srs`, `update_review` |
| `llm.py` | `get_prompt`, `get_correction` — all Claude API logic |
| `app.py` | Streamlit app: CSS injection, tab routing, Tab 1 (Write), Tab 2 (Practice), `build_correction_html` helper |
| `tests/test_db.py` | Unit tests for all `db.py` functions |
| `tests/test_llm.py` | Unit tests for `llm.py` with mocked Anthropic client |

---

## Chunk 1: Foundation — Project Setup + db.py + llm.py

### Task 1: Project setup

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `tests/__init__.py`
- Verify: `.gitignore` (already exists; confirm `.env` and `data/` are excluded)

- [ ] **Step 1: Verify .gitignore covers .env and data/**

The `.gitignore` was created during brainstorming. Confirm it contains:
```
.env
data/
```
If not, add those lines before proceeding.

- [ ] **Step 2: Create requirements.txt**

```
streamlit>=1.32.0
anthropic>=0.25.0
python-dotenv>=1.0.0
pytest>=8.0.0
```

- [ ] **Step 3: Create .env.example**

```
ANTHROPIC_API_KEY=your_key_here
```

- [ ] **Step 4: Create tests/__init__.py**

Empty file — makes `tests/` a Python package.

```bash
mkdir -p tests && touch tests/__init__.py
```

- [ ] **Step 5: Create virtual environment and install dependencies**

```bash
cd /Users/isabel/Documents/Projects/personal_projects/german-practice
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Expected: packages install without errors.

- [ ] **Step 6: Copy .env.example and add your API key**

```bash
cp .env.example .env
# Open .env and set ANTHROPIC_API_KEY=sk-ant-...
```

- [ ] **Step 7: Commit**

```bash
git add requirements.txt .env.example tests/__init__.py
git commit -m "feat: project setup — dependencies and test scaffold"
```

---

### Task 2: db.py — init and schema

**Files:**
- Create: `db.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_db.py`:

```python
import sqlite3
import pytest
import db


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    """Redirect db.DB_PATH to a temp file and init the schema."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    yield


def test_init_db_creates_vocabulary_table(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='vocabulary'")
    assert cur.fetchone() is not None
    conn.close()


def test_init_db_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.init_db()  # Should not raise
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
source venv/bin/activate
pytest tests/test_db.py -v
```

Expected: `ModuleNotFoundError: No module named 'db'` or `AttributeError`

- [ ] **Step 3: Create db.py with init_db**

```python
from pathlib import Path
import sqlite3
from datetime import date, timedelta

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = str(DATA_DIR / "german.db")

EASE_FLOOR = 1.3


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vocabulary (
            id          INTEGER PRIMARY KEY,
            word        TEXT UNIQUE NOT NULL,
            translation TEXT NOT NULL,
            example     TEXT NOT NULL DEFAULT '',
            source      TEXT NOT NULL,
            added_date  TEXT NOT NULL,
            interval    REAL NOT NULL DEFAULT 1.0,
            ease        REAL NOT NULL DEFAULT 2.5,
            due_date    TEXT NOT NULL,
            reviews     INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_db.py -v
```

Expected: all 2 tests PASS

- [ ] **Step 5: Commit**

```bash
git add db.py tests/test_db.py
git commit -m "feat: db.py init_db with vocabulary schema"
```

---

### Task 3: db.py — add_word

**Files:**
- Modify: `db.py`
- Modify: `tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_db.py`:

```python
def test_add_word_returns_true_on_insert(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    result = db.add_word("Weltanschauung", "worldview", "Das ist meine Weltanschauung.", "manual")
    assert result is True


def test_add_word_returns_false_on_duplicate(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Weltanschauung", "worldview", "", "manual")
    result = db.add_word("Weltanschauung", "worldview", "", "manual")
    assert result is False


def test_add_word_stores_correct_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Fingerspitzengefühl", "intuition", "Er hat Fingerspitzengefühl.", "correction")
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM vocabulary WHERE word = 'Fingerspitzengefühl'").fetchone()
    assert row["translation"] == "intuition"
    assert row["source"] == "correction"
    assert row["interval"] == 1.0
    assert row["ease"] == 2.5
    assert row["reviews"] == 0
    conn.close()
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_db.py::test_add_word_returns_true_on_insert -v
```

Expected: `AttributeError: module 'db' has no attribute 'add_word'`

- [ ] **Step 3: Implement add_word in db.py**

Add after `init_db`:

```python
def add_word(word: str, translation: str, example: str, source: str) -> bool:
    """Insert a word. Returns True if inserted, False if duplicate."""
    today = date.today().isoformat()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """INSERT OR IGNORE INTO vocabulary
           (word, translation, example, source, added_date, interval, ease, due_date, reviews)
           VALUES (?, ?, ?, ?, ?, 1.0, 2.5, ?, 0)""",
        (word, translation, example, source, today, today),
    )
    conn.commit()
    inserted = cur.rowcount == 1
    conn.close()
    return inserted
```

- [ ] **Step 4: Run all db tests**

```bash
pytest tests/test_db.py -v
```

Expected: all 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add db.py tests/test_db.py
git commit -m "feat: db.add_word with INSERT OR IGNORE"
```

---

### Task 4: db.py — get_due_words

**Files:**
- Modify: `db.py`
- Modify: `tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

Add `from datetime import date, timedelta` to the **top** of `tests/test_db.py` (with the other imports), then add these tests:

```python
def test_get_due_words_returns_due_words(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Sehnsucht", "longing", "", "manual")
    result = db.get_due_words()
    assert len(result) == 1
    assert result[0]["word"] == "Sehnsucht"


def test_get_due_words_excludes_future_cards(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Sehnsucht", "longing", "", "manual")
    # Manually push due_date into the future
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    future = (date.today() + timedelta(days=5)).isoformat()
    conn.execute("UPDATE vocabulary SET due_date = ?", (future,))
    conn.commit()
    conn.close()
    result = db.get_due_words()
    assert len(result) == 0


def test_get_due_words_orders_by_due_date_then_id(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Alpha", "a", "", "manual")
    db.add_word("Beta", "b", "", "manual")
    # Both due today — should come back in id order
    result = db.get_due_words()
    assert result[0]["word"] == "Alpha"
    assert result[1]["word"] == "Beta"
```

- [ ] **Step 2: Run to confirm failure**

```bash
pytest tests/test_db.py::test_get_due_words_returns_due_words -v
```

Expected: `AttributeError: module 'db' has no attribute 'get_due_words'`

- [ ] **Step 3: Implement get_due_words**

Add to `db.py`:

```python
def get_due_words() -> list[dict]:
    """Return all vocabulary rows with due_date <= today, ordered by due_date ASC, id ASC."""
    today = date.today().isoformat()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM vocabulary WHERE due_date <= ? ORDER BY due_date ASC, id ASC",
        (today,),
    )
    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows
```

- [ ] **Step 4: Run all db tests**

```bash
pytest tests/test_db.py -v
```

Expected: all 8 tests PASS

- [ ] **Step 5: Commit**

```bash
git add db.py tests/test_db.py
git commit -m "feat: db.get_due_words ordered by due_date, id"
```

---

### Task 5: db.py — compute_srs and update_review

**Files:**
- Modify: `db.py`
- Modify: `tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_db.py`:

```python
def test_compute_srs_again():
    interval, ease, due_date = db.compute_srs(5.0, 2.5, "again")
    assert interval == 1.0
    assert ease == pytest.approx(2.3)
    assert due_date == (date.today() + timedelta(days=1)).isoformat()


def test_compute_srs_hard():
    interval, ease, due_date = db.compute_srs(5.0, 2.5, "hard")
    assert interval == pytest.approx(6.0)
    assert ease == pytest.approx(2.35)
    assert due_date == (date.today() + timedelta(days=6)).isoformat()


def test_compute_srs_easy():
    interval, ease, due_date = db.compute_srs(5.0, 2.5, "easy")
    assert interval == pytest.approx(12.5)
    assert ease == pytest.approx(2.6)
    assert due_date == (date.today() + timedelta(days=13)).isoformat()


def test_compute_srs_ease_floor():
    # Repeated "again" ratings should not drop ease below 1.3
    _, ease, _ = db.compute_srs(1.0, 1.3, "again")
    assert ease == pytest.approx(1.3)


def test_compute_srs_interval_cap():
    interval, _, _ = db.compute_srs(300.0, 2.5, "easy")
    assert interval == 365.0


def test_update_review_persists_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Weltschmerz", "world-weariness", "", "manual")
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    word_id = conn.execute("SELECT id FROM vocabulary WHERE word = 'Weltschmerz'").fetchone()[0]
    conn.close()

    result = db.update_review(word_id, "easy")
    assert result is True

    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM vocabulary WHERE id = ?", (word_id,)).fetchone()
    conn.close()

    assert row["interval"] == pytest.approx(2.5)  # 1.0 * 2.5
    assert row["ease"] == pytest.approx(2.6)
    assert row["reviews"] == 1


def test_update_review_returns_false_for_missing_id(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    result = db.update_review(9999, "easy")
    assert result is False
```

- [ ] **Step 2: Run to confirm failure**

```bash
pytest tests/test_db.py::test_compute_srs_again -v
```

Expected: `AttributeError: module 'db' has no attribute 'compute_srs'`

- [ ] **Step 3: Implement compute_srs and update_review**

Add to `db.py`:

```python
def compute_srs(interval: float, ease: float, rating: str) -> tuple[float, float, str]:
    """Return (new_interval, new_ease, new_due_date) for a given rating."""
    if rating == "again":
        new_interval = 1.0
        new_ease = max(EASE_FLOOR, ease - 0.2)
    elif rating == "hard":
        new_interval = interval * 1.2
        new_ease = max(EASE_FLOOR, ease - 0.15)
    elif rating == "easy":
        new_interval = interval * ease
        new_ease = ease + 0.1
    else:
        raise ValueError(f"Unknown rating: {rating!r}")
    new_interval = min(new_interval, 365.0)
    new_due_date = (date.today() + timedelta(days=round(new_interval))).isoformat()
    return new_interval, new_ease, new_due_date


def update_review(word_id: int, rating: str) -> bool:
    """Apply SRS update for a rating. Returns True on success, False if word not found or DB error."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT interval, ease FROM vocabulary WHERE id = ?", (word_id,))
    row = cur.fetchone()
    if row is None:
        conn.close()
        return False
    interval, ease = row
    new_interval, new_ease, new_due_date = compute_srs(interval, ease, rating)
    try:
        cur.execute(
            "UPDATE vocabulary SET interval = ?, ease = ?, due_date = ?, reviews = reviews + 1 WHERE id = ?",
            (new_interval, new_ease, new_due_date, word_id),
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()
```

- [ ] **Step 4: Run all db tests**

```bash
pytest tests/test_db.py -v
```

Expected: all 15 tests PASS

- [ ] **Step 5: Commit**

```bash
git add db.py tests/test_db.py
git commit -m "feat: SRS algorithm — compute_srs and update_review"
```

---

### Task 6: llm.py — get_prompt

**Files:**
- Create: `llm.py`
- Create: `tests/test_llm.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_llm.py`:

```python
from unittest.mock import MagicMock, patch
import llm


def _make_message(text: str):
    """Helper: build a fake Anthropic message response."""
    content_block = MagicMock()
    content_block.text = text
    msg = MagicMock()
    msg.content = [content_block]
    return msg


def test_get_prompt_returns_string(monkeypatch):
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_message("Write 3 sentences about climate policy.")
    monkeypatch.setattr(llm, "_client", mock_client)

    result = llm.get_prompt()

    assert isinstance(result, str)
    assert len(result) > 0
    mock_client.messages.create.assert_called_once()


def test_get_prompt_strips_whitespace(monkeypatch):
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_message("  Write something.  \n")
    monkeypatch.setattr(llm, "_client", mock_client)

    result = llm.get_prompt()
    assert result == "Write something."
```

- [ ] **Step 2: Run to confirm failure**

```bash
pytest tests/test_llm.py -v
```

Expected: `ModuleNotFoundError: No module named 'llm'`

- [ ] **Step 3: Create llm.py with get_prompt**

```python
import json
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-sonnet-4-6"

_client = None


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        _client = Anthropic()
    return _client


_PROMPT_GENERATION_MSG = (
    "Generate a single writing prompt in English for a C1-level German learner. "
    "The prompt should ask the user to write 3–5 sentences in German on a varied topic "
    "(examples: an opinion on a current event, a short personal reflection, a reaction "
    "to a cultural phenomenon, an everyday situation requiring nuanced expression). "
    "Return only the prompt text, no extra commentary."
)

_CORRECTION_TEMPLATE = """\
You are a German language expert. The user was asked to write in German in response to this prompt:
"{prompt}"

Their response was:
"{user_text}"

Return a JSON object with this exact structure:
{{
  "corrected_text": "the fully corrected version of their text",
  "corrections": [
    {{
      "id": 1,
      "original": "the exact substring from user_text that was wrong",
      "corrected": "the corrected version",
      "explanation": "brief explanation of the error (grammar, style, register, etc.)",
      "example": "a natural example sentence using the corrected form",
      "word": "the key word or expression being corrected",
      "translation": "English meaning of that word/expression"
    }}
  ],
  "suggested_vocabulary": [
    {{
      "word": "a C1-level word or expression the user could have used",
      "translation": "English meaning",
      "example": "a natural German sentence using it"
    }}
  ]
}}
Return only valid JSON. No markdown, no extra text.\
"""


def get_prompt() -> str:
    """Generate a C1-level German writing prompt. Raises on API failure."""
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=256,
        messages=[{"role": "user", "content": _PROMPT_GENERATION_MSG}],
    )
    return msg.content[0].text.strip()
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_llm.py -v
```

Expected: 2 tests PASS

- [ ] **Step 5: Commit**

```bash
git add llm.py tests/test_llm.py
git commit -m "feat: llm.get_prompt with Claude API"
```

---

### Task 7: llm.py — get_correction

**Files:**
- Modify: `llm.py`
- Modify: `tests/test_llm.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_llm.py`:

```python
import json

_SAMPLE_CORRECTION = {
    "corrected_text": "Ich bin der Meinung, dass dies wichtig ist.",
    "corrections": [
        {
            "id": 1,
            "original": "Ich denke",
            "corrected": "Ich bin der Meinung",
            "explanation": "More formal register for C1.",
            "example": "Ich bin der Meinung, dass wir handeln müssen.",
            "word": "der Meinung sein",
            "translation": "to be of the opinion",
        }
    ],
    "suggested_vocabulary": [
        {
            "word": "behaupten",
            "translation": "to claim",
            "example": "Er behauptet, dass er recht hat.",
        }
    ],
}


def test_get_correction_returns_parsed_dict(monkeypatch):
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_message(json.dumps(_SAMPLE_CORRECTION))
    monkeypatch.setattr(llm, "_client", mock_client)

    result = llm.get_correction("Write about climate.", "Ich denke das ist wichtig.")

    assert result["corrected_text"] == _SAMPLE_CORRECTION["corrected_text"]
    assert len(result["corrections"]) == 1
    assert result["corrections"][0]["id"] == 1


def test_get_correction_raises_on_invalid_json(monkeypatch):
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _make_message("not json at all")
    monkeypatch.setattr(llm, "_client", mock_client)

    try:
        llm.get_correction("prompt", "text")
        assert False, "Should have raised"
    except json.JSONDecodeError:
        pass
```

- [ ] **Step 2: Run to confirm failure**

```bash
pytest tests/test_llm.py::test_get_correction_returns_parsed_dict -v
```

Expected: `AttributeError: module 'llm' has no attribute 'get_correction'`

- [ ] **Step 3: Implement get_correction**

Add to `llm.py`:

```python
def get_correction(prompt: str, user_text: str) -> dict:
    """Get correction from Claude. Returns parsed dict. Raises json.JSONDecodeError on bad response."""
    content = _CORRECTION_TEMPLATE.format(prompt=prompt, user_text=user_text)
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": content}],
    )
    return json.loads(msg.content[0].text.strip())
```

- [ ] **Step 4: Run all tests**

```bash
pytest tests/ -v
```

Expected: all 19 tests PASS

- [ ] **Step 5: Commit**

```bash
git add llm.py tests/test_llm.py
git commit -m "feat: llm.get_correction with structured JSON response"
```

---

## Chunk 2: app.py — Streamlit UI

### Task 8: app.py — skeleton, CSS, tab structure

**Files:**
- Create: `app.py`

- [ ] **Step 1: Create app.py with CSS and tab skeleton**

```python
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
```

- [ ] **Step 2: Smoke test — run the app**

```bash
source venv/bin/activate
streamlit run app.py
```

Expected: browser opens, two tabs visible ("✍️ Write" and "🃏 Practice"), no errors in terminal.

- [ ] **Step 3: Stop the app (Ctrl+C) and commit**

```bash
git add app.py
git commit -m "feat: app.py skeleton with CSS and tab structure"
```

---

### Task 9: app.py — Tab 1 prompt generation

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Replace Tab 1 stub with prompt generation logic**

Replace the `with tab1:` block:

```python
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
```

- [ ] **Step 2: Run the app and verify**

```bash
streamlit run app.py
```

Manual checks:
- Prompt appears on load
- "New prompt" button generates a new one
- Empty submit shows warning
- Non-empty submit calls Claude and shows spinner (requires valid API key in `.env`)

- [ ] **Step 3: Commit**

```bash
git add app.py
git commit -m "feat: Tab 1 prompt generation and submit flow"
```

---

### Task 10: app.py — build_correction_html and inline correction rendering

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add build_correction_html helper above the tab section**

Add this function before the `st.tabs(...)` line:

```python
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
```

- [ ] **Step 2: Add correction rendering inside the Tab 1 block, after the submit button**

Add below the `except Exception:` block (still inside `with tab1:`):

```python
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
```

- [ ] **Step 3: Run the app and verify correction rendering**

```bash
streamlit run app.py
```

Manual checks:
- After submitting German text, corrected version appears in the HTML component
- Corrected words are highlighted in soft yellow
- Hovering shows darker yellow
- Clicking a highlighted word changes the URL query param (check browser URL bar)

- [ ] **Step 4: Commit**

```bash
git add app.py
git commit -m "feat: inline correction HTML with clickable spans"
```

---

### Task 11: app.py — detail panel and Add to deck

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add query param reading and detail panel below the HTML component**

Add after the `st.components.v1.html(...)` line (still inside the `if not corrections:` else block):

```python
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
```

- [ ] **Step 2: Add suggested vocabulary section**

Add after the closing of the `if not corrections:` block (still inside `if "correction" in st.session_state:`):

```python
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
```

- [ ] **Step 3: Run the app and verify end-to-end Tab 1 flow**

```bash
streamlit run app.py
```

Manual checks:
- Submit text → corrections appear highlighted
- Click a highlighted word → detail panel shows explanation and example
- Click "Add to deck" → button changes to "Added ✓", word saved to DB
- Suggested vocabulary section appears below corrections
- Each suggestion has "Add" button that changes to "Added ✓"
- "New prompt" clears everything and loads a new prompt

- [ ] **Step 4: Commit**

```bash
git add app.py
git commit -m "feat: Tab 1 detail panel, add to deck, suggested vocabulary"
```

---

### Task 12: app.py — Tab 2 session init and card display

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Replace the Tab 2 stub with session init and card display**

Replace the `with tab2:` block:

```python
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
```

- [ ] **Step 2: Run app and verify Tab 2 card display**

```bash
streamlit run app.py
```

Manual checks (first add a word via Tab 1 to have something to practice):
- Tab 2 shows progress bar and word
- If no words due: shows info message
- "Reveal" button shows translation

- [ ] **Step 3: Commit**

```bash
git add app.py
git commit -m "feat: Tab 2 session init, card display, reveal"
```

---

### Task 13: app.py — rating buttons, summary, manual word addition

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Add rating buttons after the revealed translation block**

Add inside the `else:` block (after the `st.markdown(f"**{...translation...}**")` line):

```python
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
```

- [ ] **Step 2: Add manual word addition form below the card/summary block**

Add after the closing of the `if current_id is None: ... else: ...` block (still inside `with tab2:`):

```python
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
```

- [ ] **Step 3: Run the full app and verify end-to-end**

```bash
streamlit run app.py
```

Manual checks for Tab 2:
- Words due today appear one at a time
- "Reveal" shows translation
- "Again / Hard / Easy" advance to next card and update progress bar
- Rated cards do not reappear in the same session
- After all words: summary screen shows counts
- "Start new session" reloads the queue
- Manual add form: adding a new word shows "Added!", duplicate shows "Already in your deck."

Manual checks cross-tab:
- Add a word via Tab 1 "Add to deck", then open Tab 2 → word appears if Tab 2 session not yet started
- If Tab 2 session already running, new word from Tab 1 does not appear until next session

- [ ] **Step 4: Run all automated tests one final time**

```bash
pytest tests/ -v
```

Expected: all 19 tests PASS

- [ ] **Step 5: Final commit**

```bash
git add app.py
git commit -m "feat: Tab 2 rating buttons, summary, manual word add — app complete"
```

---

## Done

The app is complete. To run:

```bash
cd /Users/isabel/Documents/Projects/personal_projects/german-practice
source venv/bin/activate
streamlit run app.py
```

Open `http://localhost:8501` in your browser.
