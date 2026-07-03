from pathlib import Path
from PyQt6.QtGui import QMovie
from .state_machine import PetState

ASSET_ROOT = Path(__file__).resolve().parents[2] / "assets" / "ameath" / "gifs"

# GIF mapping for 8 PetState values — only files that actually exist in assets/ameath/gifs/
# Mapping rationale (documented in task-5-report.md):
#   IDLE          -> idle1.gif  (primary idle pose)
#   HOVER_BUBBLE  -> idle2.gif  (second idle variant, different pose)
#   CHAT_ACTIVE   -> idle3.gif  (third idle variant, more active feel)
#   WAITING       -> idle4.gif  (fourth idle variant, waiting posture)
#   CLI_THINKING  -> screen1.gif (screen variant — working/thinking at screen)
#   CLI_CELEBRATE -> ameath.gif (main character — celebration moment)
#   CLI_ERROR     -> drag.gif   (drag animation suggests frustration/struggle)
#   CLI_LONG_WAIT -> screen2.gif (screen variant — tired/long-wait feel)
GIF_PATHS: dict[PetState, str] = {
    PetState.IDLE: "idle1.gif",
    PetState.HOVER_BUBBLE: "idle2.gif",
    PetState.CHAT_ACTIVE: "idle3.gif",
    PetState.WAITING: "idle4.gif",
    PetState.CLI_THINKING: "screen1.gif",
    PetState.CLI_CELEBRATE: "ameath.gif",
    PetState.CLI_ERROR: "drag.gif",
    PetState.CLI_LONG_WAIT: "screen2.gif",
}


def gif_for_state(s: PetState) -> QMovie:
    rel = GIF_PATHS.get(s, "idle1.gif")
    p = ASSET_ROOT / rel
    if not p.exists():
        # graceful fallback: if we don't yet have the GIF, return an empty QMovie
        return QMovie()
    return QMovie(str(p))
