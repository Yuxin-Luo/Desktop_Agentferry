import logging
from pathlib import Path

_CFG_DONE = False

def get_logger(name: str) -> logging.Logger:
    global _CFG_DONE
    log = logging.getLogger(name)
    if not _CFG_DONE:
        cfg_dir = Path.home() / ".config" / "agentferry"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(name)s %(levelname)s %(message)s",
            handlers=[
                logging.FileHandler(cfg_dir / "agentferry.log"),
                logging.StreamHandler(),
            ],
        )
        _CFG_DONE = True
    return log
