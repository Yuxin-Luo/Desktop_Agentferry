from src.chat.runner import ChatRunner
from src.chat.history import History
from src.pet.character import Character


class _FakeStream:
    def __init__(self, text):
        self._text = text
        self.started = False
    def __enter__(self):
        self.started = True
        return self
    def __exit__(self, *a):
        return False
    @property
    def text_stream(self):
        for ch in self._text:
            yield ch


class _FakeClient:
    class messages:
        @staticmethod
        def stream(model, max_tokens, system, messages):
            return _FakeStream("你好")


def test_runner_streams_reply():
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=_FakeClient(), character=c, history=History(max_turns=10))
    out = list(r.stream_reply("哈喽"))
    full = "".join(e["text"] for e in out if e["type"] == "delta")
    assert full == "你好"
    # and a "done" event at the end
    assert out[-1]["type"] == "done"


def test_runner_falls_back_on_error():
    class _BoomClient:
        class messages:
            @staticmethod
            def stream(*a, **kw):
                raise RuntimeError("rate limit")
    from src.utils.errors import ERROR_FALLBACK_PHRASE
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=_BoomClient(), character=c, history=History(max_turns=10))
    out = list(r.stream_reply("x"))
    assert out[-1]["type"] == "error"
    assert out[-1]["text"] == ERROR_FALLBACK_PHRASE
