from PyQt6.QtWidgets import QMenu

ACTION_KEYS = {
    "open_chat": "💬 打开对话",
    "safe_zone": "📁 安全区设置",
    "cc_task": "🔌 Claude Code 任务",
    "toggle_mute": "🔊 静音",
    "settings": "⚙ 设置",
    "view_log": "📋 查看日志",
    "quit": "⏻ 退出",
}


def build_pet_menu(on_action) -> QMenu:
    m = QMenu()
    for key, label in [
        ("open_chat", ACTION_KEYS["open_chat"]),
        ("safe_zone", ACTION_KEYS["safe_zone"]),
        ("cc_task", ACTION_KEYS["cc_task"]),
    ]:
        a = m.addAction(label)
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    a = m.addAction(ACTION_KEYS["toggle_mute"])
    a.setCheckable(True)
    a.triggered.connect(lambda _=False, k="toggle_mute": on_action(k))
    m.addSeparator()
    for key in ("settings", "view_log"):
        a = m.addAction(ACTION_KEYS[key])
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    a = m.addAction(ACTION_KEYS["quit"])
    a.triggered.connect(lambda _=False, k="quit": on_action(k))
    return m
