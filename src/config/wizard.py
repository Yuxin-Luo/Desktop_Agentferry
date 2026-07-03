from pathlib import Path
from .settings import AppSettings, SafeZone, save_settings


def run_first_time(out_path: Path) -> AppSettings:
    cfg = AppSettings()
    print("Aemeath first-time setup")
    while True:
        p = input("Safe zone path (blank to finish): ").strip()
        if not p:
            break
        cfg.safe_zones.append(SafeZone(name=Path(p).name, path=p, default=not cfg.safe_zones))
    if not cfg.safe_zones:
        cfg.safe_zones.append(SafeZone(name="home", path=str(Path.home()), default=True))
    cfg.code_cli.api_key = input("Anthropic-format API key for code CLI: ").strip() or cfg.code_cli.api_key
    cfg.chat_api.api_key = input("Anthropic-format API key for chat: ").strip() or cfg.chat_api.api_key
    save_settings(cfg, out_path)
    return cfg
