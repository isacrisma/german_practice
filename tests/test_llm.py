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
