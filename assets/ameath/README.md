# ameath assets (verbatim copy)

All files in this directory are **untouched copies** of the asset
folder shipped inside the upstream **ameath** project
(<https://github.com/sinlatansen/ameath>).  We redistribute them under
the upstream MIT license; see `LICENSES/ameath-ASSETS-CREDIT.md` and
`LICENSES/LICENSE-MIT-ameath.txt` for attribution and full text.

## What is here

```
gifs/
├── ameath.gif        ← CLI_CELEBRATE — main character with sunglasses to music
├── drag.gif          ← DRAG_VISUAL    — wing-fluttering (during real mouse drag)
├── idle1.gif         ← IDLE slot 1    — sighing, looking around
├── idle2.gif         ← IDLE slot 2    — staring wide-eyed
├── idle3.gif         ← IDLE slot 3    — happy right-hand wave, jumping
├── idle4.gif         ← IDLE slot 4    — both hands cheering
├── move.gif          ← (v2, autonomous wander — not wired yet)
├── screen1.gif       ← CLI_THINKING   — preparing, eager
├── screen2.gif       ← CLI_LONG_WAIT  — tapping buttons
├── screen3.gif       ← (闲置 — currently unmapped; reserved)
└── screen4.gif       ← CLI_ERROR      — crying
```

```
sound/voice/    ← 8 short voice WAVs that pair with idle / drag / move
├── 嘿嘿.wav
├── 看这里.wav
├── 嗯.wav
├── 嗯，嘿嘿.wav
├── 嗯，哼哼.wav
├── 你，看见我了.wav
├── 现实系统，侵入完成.wav
└── 一起去拯救世界吧.wav

sound/music/    ← 4 background songs that play one-shot after N minutes idle
├── 纸飞机.mp3
├── 碎花.mp3
├── 那颗星梦见的春日.mp3
└── 远航星的告别.mp3
```

## Voice / GIF pairings (per `dev-doc/9-Ameath-Respursed-Introduction.txt`)

| Triggering action | Voice candidates (file matches the spoken onomatopoeia) |
|-------------------|-----------------------------------------------------------|
| `idle1.gif`        | 嗯.wav                                                    |
| `idle2.gif`        | 看这里.wav, 你，看见我了.wav                              |
| `idle3.gif`        | 嗯，嘿嘿.wav, 嗯，哼哼.wav                                |
| `idle4.gif`        | 嗯，嘿嘿.wav, 嗯，哼哼.wav                                |
| `drag.gif`         | 嘿嘿.wav                                                  |
| `ameath.gif`       | 现实系统，侵入完成.wav, 一起去拯救世界吧.wav              |
| `move.gif`         | 嘿嘿.wav, 看这里.wav, 嗯，嘿嘿.wav, … (deferred to v2)    |

Mappings live in `src/pet/sound_manager.py` as the `VOICE_BY_ACTION`
dict.

## Why a verbatim copy (and not a symlink to `Reference/`)

- Rule 8 of `Agent Rules.txt` requires all source code (and we treat
  third-party asset files analogously to shipping code) to live under
  our repo root, not under `Reference/` which is the read-only research
  dropbox.
- The packaging spec (`packaging/aemeath.spec`) bundles
  `assets/ameath/` into the wheel/sdist; symlinks would break under
  PyInstaller.
- A verbatim copy makes `git log` track upstream asset history
  cleanly during reproduction.

## Attribution reminder (`CLAUDE.md` §8)

❗ **Do not delete or blur the original author's copyright or
attribution.**  The MIT license text and the `_BLZ_` GIF素材 credit
travel with these files in every redistribution.
