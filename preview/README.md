# preview

Render terminal output to a PNG preview, in the style used across my projects:
1200x500, JetBrains Mono 18, 34px margins, the Tango palette on a near black
canvas.

## Usage

```bash
preview run -o preview.png -- dictionary serendipity
preview tui -o preview.png --size 100x22 --keys C-End -- text-editor notes.md
preview render capture.ansi -o preview.png
```

`run` starts a command in a pty with a green `$ ` prompt and `NO_PAGER=1`, so
colors and wrapping behave like a real terminal. `tui` drives tmux at a fixed
size, presses keys, and captures the screen, for full screen apps. `render`
takes an ANSI capture file and only rasterizes it.

## Defaults

| setting | value |
| --- | --- |
| canvas | 1200x500 |
| font | JetBrains Mono Nerd Font, 18 |
| line height | 26 |
| margins | 34 |
| text | `#d8d8d8` |
| background | `#0c0c0c` |
| dim text | 62.5 percent |
| palette | tango |

Bold text uses the bright variant of its color, which is what VTE does by
default and what the existing previews show.

## Palettes

`--palette` takes the six palettes GNOME Terminal ships: `gnome`, `tango`,
`linux` (alias `console`), `xterm`, `rxvt`, `solarized`. It swaps the 16 color
slots only. The background and default text stay `#0c0c0c` and `#d8d8d8` unless
you pass `--bg` and `--fg`, since those were chosen for readability on GitHub
rather than taken from a terminal profile.

```bash
preview run -o preview.png --palette linux -- dictionary serendipity
preview run -o preview.png --palette gnome --bg 1e1e1e --fg cfcfcf -- dictionary serendipity
```

## Install

```bash
pip install "git+https://github.com/batusaribay/tools#subdirectory=preview"
```

`tui` needs tmux. The font is found through `fc-match`, with fallbacks to the
usual paths; `--font path/to/font.ttf` overrides it.

## License

This project is licensed under the [MIT License](../LICENSE).
