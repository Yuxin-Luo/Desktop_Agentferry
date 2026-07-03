import textwrap
from src.pet.character import Character

def test_parse_basic():
    md = textwrap.dedent("""
    # 桌宠人设
    ## 基本
    - 名字: Aemeath
    - 物种: 电子幽灵
    ## 性格
    - 调皮、爱吐槽
    ## 行为约束
    - 不读用户文件
    """).strip()
    c = Character.from_markdown(md)
    sp = c.build_system_prompt(user_name="主人")
    assert "Aemeath" in sp
    assert "不读用户文件" in sp
    assert "主人" in sp

def test_defaults_when_missing_sections():
    c = Character.from_markdown("# 桌宠人设\n")
    sp = c.build_system_prompt()
    assert "Aemeath" in sp  # default name
    assert "不读用户文件" in sp  # default constraint
