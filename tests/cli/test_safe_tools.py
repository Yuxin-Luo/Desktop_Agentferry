"""Tests for cli.safe_tools (dev-doc/20 §3.5).

Policy invariants:
  - Default whitelist = {Read, Glob, Grep, LS} — strict 4 items.
  - User-added entries in settings.cc.safe_tools EXTEND (not replace) the default.
  - Side-effect tools (Write/Edit/Copy/Delete/Bash/...) MUST be False even
    if accidentally listed in settings, by user policy decision #7.
"""
from config.settings import AppSettings, CcConfig
from cli.safe_tools import _DEFAULT_SAFE, is_safe_tool


def test_default_safe_has_exactly_four_read_only_tools():
    """Strict 4-item whitelist — see dev-doc/20 §3.5 + user decision #7."""
    assert _DEFAULT_SAFE == {"Read", "Glob", "Grep", "LS"}


def test_is_safe_tool_default_reads():
    """All 4 default tools return True with empty settings."""
    s = AppSettings()  # cc.safe_tools = []
    for tool in ("Read", "Glob", "Grep", "LS"):
        assert is_safe_tool(tool, s) is True


def test_is_safe_tool_extra_from_settings():
    """User-listed extra tools join the whitelist (additive only)."""
    s = AppSettings(cc=CcConfig(safe_tools=["WebSearch", "WebFetch"]))
    for tool in ("Read", "WebSearch", "WebFetch"):
        assert is_safe_tool(tool, s) is True


def test_is_safe_tool_write_is_false():
    """Even if user misconfigures settings, Write must remain False.
    This is the policy invariant from dev-doc/20 §3.5 user decision #7:
    side-effect tools are NEVER auto-allowed, period.
    """
    s = AppSettings(cc=CcConfig(safe_tools=["Write"]))
    assert is_safe_tool("Write", s) is False


def test_is_safe_tool_edit_is_false():
    """Edit (in-place file modification) is side-effect → must prompt."""
    s = AppSettings(cc=CcConfig(safe_tools=["Edit"]))
    assert is_safe_tool("Edit", s) is False


def test_is_safe_tool_bash_is_false():
    """Bash (arbitrary command execution) is side-effect → must prompt."""
    s = AppSettings(cc=CcConfig(safe_tools=["Bash"]))
    assert is_safe_tool("Bash", s) is False


def test_is_safe_tool_unknown_tool_is_false():
    """A tool name not in default AND not in user list → False."""
    s = AppSettings(cc=CcConfig(safe_tools=["WebSearch"]))
    assert is_safe_tool("SomeRandomTool", s) is False


def test_is_safe_tool_handles_none_safe_tools():
    """cc.safe_tools=None (corrupt settings.json) must not crash."""
    s = AppSettings(cc=CcConfig(safe_tools=None))
    # All 4 defaults still auto-allowed; Write still denied.
    assert is_safe_tool("Read", s) is True
    assert is_safe_tool("Write", s) is False


def test_is_safe_tool_case_sensitive():
    """Tool names are case-sensitive (claude CLI emits PascalCase)."""
    s = AppSettings()
    assert is_safe_tool("read", s) is False
    assert is_safe_tool("Read", s) is True