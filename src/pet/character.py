from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Dict


@dataclass
class Character:
    name: str = "Aemeath"
    species: str = "电子幽灵"
    personality: List[str] = field(default_factory=lambda: ["调皮", "爱吐槽", "偶尔认真"])
    constraints: List[str] = field(default_factory=lambda: [
        "不读用户文件",
        "不跑 shell 命令",
        "不改任何设置",
        "不知道的事说唔...不太确定",
    ])
    examples: Dict[str, str] = field(default_factory=lambda: {
        "招手": "嗯哼~找我有事喵?",
        "兜底": "抱歉我的语音交互功能现在又死掉了呢",
    })

    @classmethod
    def from_markdown(cls, md_text: str) -> "Character":
        c = cls()
        sections = re.split(r"^##\s+", md_text, flags=re.MULTILINE)
        for sec in sections[1:]:
            title, *body = sec.split("\n", 1)
            title = title.strip()
            body_text = body[0] if body else ""
            bullets = [re.sub(r"^-\s+", "", line).strip() for line in body_text.splitlines() if line.startswith("-")]
            if title == "基本":
                for b in bullets:
                    if "名字" in b:
                        c.name = b.split(":", 1)[1].strip()
                    elif "物种" in b:
                        c.species = b.split(":", 1)[1].strip()
            elif title == "性格":
                if bullets:
                    joined = "、".join(b.rstrip("。,") for b in bullets)
                    c.personality = [joined]
            elif title == "行为约束":
                if bullets:
                    c.constraints = bullets
        return c

    def build_system_prompt(self, user_name: str = "主人") -> str:
        pp = "、".join(self.personality)
        cons = "\n".join(f"- {x}" for x in self.constraints)
        examples = "\n".join(f"- {k}: {v}" for k, v in self.examples.items())
        return (
            f"你是 {self.name}({self.species})。回应用户 {user_name} 的简短提问。\n"
            f"性格: {pp}。\n"
            f"行为约束(必须遵守):\n{cons}\n"
            f"例台词:\n{examples}"
        )
