from unittest.mock import MagicMock, patch
import json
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
