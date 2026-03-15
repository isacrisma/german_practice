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


def get_correction(prompt: str, user_text: str) -> dict:
    """Get correction from Claude. Returns parsed dict. Raises json.JSONDecodeError on bad response."""
    content = _CORRECTION_TEMPLATE.format(prompt=prompt, user_text=user_text)
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": content}],
    )
    return json.loads(msg.content[0].text.strip())


def get_prompt() -> str:
    """Generate a C1-level German writing prompt. Raises on API failure."""
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=256,
        messages=[{"role": "user", "content": _PROMPT_GENERATION_MSG}],
    )
    return msg.content[0].text.strip()
