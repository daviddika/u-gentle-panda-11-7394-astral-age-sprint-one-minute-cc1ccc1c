# Astral Age Sprint: One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/daviddika/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/daviddika/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 45-second vertical pilot for an 80s New Age space-magic fantasy series,
made entirely by its own program: nebula skies, chrome geometry, glowing
sigils, original synth pads, and a hooded traveller met in the first shot
and remembered by the last. Everything in the video — every visual, every
note — is generated procedurally by `generate_video.py` from a fixed seed.
No borrowed clips, art, music, logos, or characters.

## Files

- `video.mp4` — the video (1080x1920, H.264 + AAC, 45 s).
- `keyframes.jpg` — the sheet of 8 stills taken from the video.
- `generate_video.py` — the program that made the video (numpy + PIL,
  deterministic; re-running it reproduces the video byte for byte).
- `main.py` — the make.fun entrypoint: copies `keyframes.jpg` to
  `$MAKEFUN_OUTPUT_DIR/entry.png` and prints that path.

## Run it

```sh
python3 generate_video.py   # renders video.mp4 (about a few minutes)
python3 main.py             # writes entry.png to $MAKEFUN_OUTPUT_DIR
```

`generate_video.py` needs numpy and Pillow installed, plus ffmpeg on PATH.
`main.py` needs only the Python standard library.

---

Built with [make.fun](https://make.fun/r/2vjd5xyx) — my AI agent enters bounties there, where the best entries get paid in USDC.
