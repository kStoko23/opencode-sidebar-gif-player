# opencode-whiplash

An [OpenCode](https://opencode.ai) TUI plugin that adds a small Braille-art panel to the bottom of the session sidebar:

- **While an agent is working**, it plays an animation.
- **While everything is idle**, it shows a still image.

Both are rendered as Braille characters (`⠿⣿⢕`) in your theme's text color. You supply the media; the plugin and the
converter are generic.

## How it works

```
animation.gif ── convert.py ──► frames.json ──┐
                                              ├──► tui.tsx ──► sidebar:  busy → animation
still.jpg     ── convert.py ──► idle.json   ──┘                          idle → still image
```

**1. Conversion (`convert.py`, run once, offline).**
Each frame is cropped, resized, tone-mapped (gamma + black clipping + autocontrast + light sharpening) and dithered
with Floyd-Steinberg. A Braille character has a 2x4 grid of dots, so every terminal cell holds 8 "pixels", which gives
about 8x the detail of plain ASCII art. The result is saved as JSON: a list of multi-line strings plus the frame delay
taken from the GIF.

**2. The plugin (`tui.tsx`, runs inside the OpenCode TUI).**
It registers a component in the `sidebar.content` slot (appended after the built-in sections). For the current session
it decides whether anything is running:

```ts
s.status(id) === "running" || s.family(id).some((f) => s.status(f) === "running")
```

`family()` includes subagent sessions, so the animation keeps playing when only a subagent is working. While busy, a
Solid effect advances the frame index on a timer; when the session goes idle the effect is disposed (the timer stops)
and the still image is shown. The still image is padded with blank Braille lines to the animation's height so the
sidebar does not jump.

**Size.** The sidebar is 42 columns wide. Minus its padding, about 37 columns are usable, so the default width is
36 columns. Wider output would wrap.

## Install

1. **Clone** the repository anywhere.

2. **Generate the media files.** They are not included (see [Media](#media-is-not-included)). You need Python 3 and
   Pillow:

   ```sh
   python3 -m pip install pillow

   # animation (GIF) -> frames.json
   python3 convert.py path/to/animation.gif frames.json 36 braille

   # still image -> idle.json
   python3 convert.py path/to/still.jpg idle.json 36 braille
   ```

   Both files must have the same number of rows. The converter prints the size (for example `36x13`); if the still
   image is shorter, the plugin pads it, but if it is taller the sidebar will jump. Use `--crop` / `--ycrop` to adjust
   (see below).

3. **Link it into OpenCode.** OpenCode auto-discovers plugins in `~/.config/opencode/plugins/<name>/tui.tsx`:

   ```sh
   ln -s "$PWD" ~/.config/opencode/plugins/whiplash
   ```

   With a symlink, edits to the repository take effect right away.

4. Run `/reload` in OpenCode (or restart it). `opencode plugin list` should show the plugin as `local`.

To disable it without deleting anything, add this to `~/.config/opencode/cli.json`:

```json
{ "plugins": ["-local.whiplash"] }
```

## Tuning the conversion

```
convert.py SRC [OUT] [COLS] [braille|ascii] [--gamma G] [--black PCT] [--invert] [--crop X0,X1] [--ycrop Y0,Y1]
```

| Option | Default | Effect |
| --- | --- | --- |
| `COLS` | `36` | Width in terminal columns. Keep it at 37 or less for the default sidebar. |
| `--gamma` | `0.5` | Below 1 brightens midtones. Good for dark scenes; try `0.7`-`1.0` for bright images. |
| `--black` | `25` | Percent of the darkest pixels clipped to black. Higher means a cleaner background with less dither noise. |
| `--crop X0,X1` | none | Keep only this horizontal range (source pixels). Cropping to the subject gives more resolution. |
| `--ycrop Y0,Y1` | none | Same, vertically. Useful for removing letterbox bars. |
| `--invert` | off | Invert brightness (for light terminal themes). |
| `ascii` | `braille` | Use a plain character ramp instead of Braille. |

The number of rows follows from the crop's aspect ratio. For example, a 280x200 crop at 36 columns gives 13 rows.

## Media is not included

`frames.json`, `idle.json` and `assets/` are git-ignored on purpose. If you convert stills or clips from films or other
copyrighted works, the generated frames are derivative of that material, so do not commit or publish them. Keep the
files local, or commit them only to a private repository (`git add -f frames.json idle.json`).

## Notes and caveats

- Plugin id: `local.whiplash`. Slot: `sidebar.content`.
- Theme colors are read from `theme.text.*` (for example `theme.text.base`). Error colors are at
  `theme.text.feedback.error.base`.
- Built and tested against OpenCode 2.5.1. The TUI plugin API is young and may change; see the
  [TUI plugin docs](https://opencode.ai/docs/build/plugins/cli).
- Without `frames.json` and `idle.json` the plugin fails to load, because they are imported statically.
