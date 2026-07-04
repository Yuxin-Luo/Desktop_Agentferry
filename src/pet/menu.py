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

# Right-click "🎬 动作" submenu — fixed-action one-shots.  See
# dev-doc/12 §3 for the GIF/voice pairings.
PLAY_ACTION_LABELS = {
    "idle1":  "🅰  idle1（叹气左顾右盼）",
    "idle2":  "🅱  idle2（睁大眼睛）",
    "idle3":  "🅲  idle3（举手跳跃）",
    "idle4":  "🅳  idle4（双手欢呼）",
    "drag":   "🪽  drag（扑动翅膀）",
    "ameath": "🕶  ameath（墨镜点头）",
}


def build_pet_menu(on_action, settings=None) -> QMenu:
    """Build the right-click menu.  `on_action(key)` is called for every
    leaf item.  The "🎬 动作" submenu uses key 'play:<action_name>' so
    a single dispatch in main.py can decide how to react.

    `settings` is read (not mutated) only to compute the 🔇 静音/🔊 静音
    label's checked state — keeps the menu visually in sync.
    """
    m = QMenu()
    for key in ("open_chat", "safe_zone", "cc_task"):
        a = m.addAction(ACTION_KEYS[key])
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    mute = m.addAction(ACTION_KEYS["toggle_mute"])
    mute.setCheckable(True)
    if settings is not None:
        mute.setChecked(not settings.sound.voice_enabled)
    mute.triggered.connect(lambda _=False, k="toggle_mute": on_action(k))

    # 🎬 动作 submenu (dev-doc/12 §3)
    action_menu = m.addMenu("🎬 动作")
    for act in PLAY_ACTION_LABELS:
        a = action_menu.addAction(PLAY_ACTION_LABELS[act])
        a.triggered.connect(lambda _=False, ac=act: on_action(f"play:{ac}"))

    m.addSeparator()
    for key in ("settings", "view_log"):
        a = m.addAction(ACTION_KEYS[key])
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    a = m.addAction(ACTION_KEYS["quit"])
    a.triggered.connect(lambda _=False, k="quit": on_action(k))
    return m
