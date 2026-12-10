"""Render parsed terminal text to a PNG preview."""

import os
import shutil
import subprocess
import unicodedata

from PIL import Image, ImageDraw, ImageFont

from . import palette as palettes

CANVAS = (1200, 500)
PAD = 34
FONT_SIZE = 18
LINE_HEIGHT = 26
FG = (0xD8, 0xD8, 0xD8)
BG = (0x0C, 0x0C, 0x0C)
BASELINE = 15
DIM = 0.625
FAMILY = "JetBrainsMono Nerd Font"

SUFFIX = {
    "Regular": "Regular",
    "Bold": "Bold",
    "Italic": "Italic",
    "Bold Italic": "BoldItalic",
}

FALLBACKS = [
    "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-{s}.ttf",
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-{s}.ttf",
    "/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-{s}.ttf",
    "/usr/share/fonts/TTF/JetBrainsMono-{s}.ttf",
    os.path.expanduser("~/Library/Fonts/JetBrainsMono-{s}.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-{s}.ttf",
]


def find_font(style="Regular"):
    if shutil.which("fc-match"):
        out = subprocess.run(
            ["fc-match", "-f", "%{file}", f"{FAMILY}:style={style}"],
            capture_output=True,
            text=True,
        ).stdout.strip()
        if out and os.path.exists(out):
            return out
    suffix = SUFFIX.get(style, style)
    for template in FALLBACKS:
        path = template.format(s=suffix)
        if os.path.exists(path):
            return path
    return None


def load_fonts(font=None, size=FONT_SIZE):
    def pick(style):
        if font:
            if style == "Regular":
                return font
            candidate = font.replace("Regular", SUFFIX[style])
            if os.path.exists(candidate):
                return candidate
        return find_font(style) or font or find_font("Regular")

    paths = {style: pick(style) for style in SUFFIX}
    if not paths["Regular"]:
        raise SystemExit("no monospace font found, pass --font")
    for style in SUFFIX:
        if not paths[style]:
            paths[style] = paths["Regular"]
    return {style: ImageFont.truetype(path, size) for style, path in paths.items()}


def advance(font, size=FONT_SIZE, path=None):
    fonts = load_fonts(path, size)
    return fonts["Regular"].getlength("M")


def dim(color, factor=DIM):
    return tuple(int(c * factor) for c in color)


def resolve_fg(style, colors, default):
    value = style.fg
    if style.bold and isinstance(value, int) and value < 8:
        # VTE's bold-is-bright: bold text uses the bright variant.
        value += 8
    return palettes.rgb(value, colors, default)


def _width(ch):
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def render(
    rows,
    *,
    palette="tango",
    fg=FG,
    bg=BG,
    size=CANVAS,
    pad=PAD,
    line_height=LINE_HEIGHT,
    font_size=FONT_SIZE,
    font=None,
):
    colors = palettes.resolve(palette)
    fonts = load_fonts(font, font_size)
    regular = fonts["Regular"]
    step = regular.getlength("M")
    width, height = size

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    for row_i, cells in enumerate(rows):
        baseline = pad + BASELINE + row_i * line_height
        top = pad + row_i * line_height
        if top >= height:
            break

        offsets = []
        used = 0
        for ch, _ in cells:
            offsets.append(used)
            used += _width(ch)

        col = 0
        while col < len(cells):
            style = cells[col][1]
            end = col + 1
            while end < len(cells) and cells[end][1] == style:
                end += 1

            x = pad + offsets[col] * step
            cells_wide = offsets[end - 1] + _width(cells[end - 1][0]) - offsets[col]
            run_width = cells_wide * step
            if x >= width:
                break

            fg_rgb = resolve_fg(style, colors, fg)
            bg_rgb = palettes.rgb(style.bg, colors, bg)
            if style.reverse:
                fg_rgb, bg_rgb = bg_rgb, fg_rgb
            if style.dim:
                fg_rgb = dim(fg_rgb)

            if bg_rgb != bg:
                draw.rectangle(
                    [x, top, x + run_width - 1, top + line_height - 1], fill=bg_rgb
                )

            text = "".join(ch for ch, _ in cells[col:end])
            face = regular
            if style.bold and style.italic:
                face = fonts["Bold Italic"]
            elif style.bold:
                face = fonts["Bold"]
            elif style.italic:
                face = fonts["Italic"]
            draw.text((x, baseline), text, font=face, fill=fg_rgb, anchor="ls")

            if style.underline:
                draw.line(
                    [x, baseline + 2, x + run_width - 1, baseline + 2], fill=fg_rgb
                )
            col = end

    return img


def parse_color(value):
    if value is None:
        return None
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError(f"invalid color {value!r}, expected rrggbb")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))
