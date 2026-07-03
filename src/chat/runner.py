"""ChatRunner: streaming Anthropic-format chat with rolling history + error fallback."""
from __future__ import annotations
from typing import Iterator, Optional

from src.pet.character import Character
from src.chat.history import History
from src.utils.errors import ERROR_FALLBACK_PHRASE
from src.utils.log import get_logger

_log = get_logger("aemeath.chat")
_LOG_PATH = None


def log_chat_error(exc: Exception) -> None:
    """Append a chat error line to chat_errors.log."""
    import time
    from pathlib import Path
    global _LOG_PATH
    if _LOG_PATH is None:
        _LOG_PATH = Path.home() / ".config" / "agentferry" / "chat_errors.log"
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _LOG_PATH.open("a") as f:
        f.write(f"{time.time():.0f}\t{exc.__class__.__name__}\t{exc}\n")


class ChatRunner:
    def __init__(self, client, character: Character, history: History,
                 model: str = "claude-haiku-4-5-20251001", max_tokens: int = 300):
        self.client = client
        self.character = character
        self.history = history
        self.model = model
        self.max_tokens = max_tokens

    def stream_reply(self, user_text: str) -> Iterator[dict]:
        self.history.append({"role": "user", "content": user_text})
        try:
            with self.client.messages.stream(
                model=self.model,
                max_tokens=self.max_tokens,
                system=self.character.build_system_prompt(),
                messages=self.history.get_messages(),
            ) as stream:
                buf = ""
                for delta in stream.text_stream:
                    buf += delta
                    yield {"type": "delta", "text": delta}
                self.history.append({"role": "assistant", "content": buf})
                yield {"type": "done", "text": buf}
        except Exception as e:
            log_chat_error(e)
            _log.warning(f"chat api error: {e}")
            yield {"type": "error", "text": ERROR_FALLBACK_PHRASE}
