from src.chat.history import History


def test_append_and_get():
    h = History(max_turns=3)
    h.append({"role": "user", "content": "a"})
    h.append({"role": "assistant", "content": "b"})
    msgs = h.get_messages()
    assert len(msgs) == 2


def test_rolling_window():
    h = History(max_turns=2)
    for i in range(5):
        h.append({"role": "user", "content": str(i)})
    msgs = h.get_messages()
    assert len(msgs) == 2
    assert msgs[-1]["content"] == "4"
