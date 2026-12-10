"""ANSI terminal previews: render captures to the 1200x500 house style."""

import argparse
import shlex
import sys

from . import ansi, capture, render
from .palette import ALIASES, PALETTES

__version__ = "0.1.0"


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="preview",
        description="Render terminal output to a PNG preview.",
    )
    parser.add_argument("-V", "--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="mode", required=True)

    def common(p):
        p.add_argument("-o", "--output", default="preview.png")
        p.add_argument(
            "--palette",
            default="tango",
            choices=sorted(PALETTES) + sorted(ALIASES),
        )
        p.add_argument("--fg", default=None, help="default text color, rrggbb")
        p.add_argument("--bg", default=None, help="canvas background, rrggbb")
        p.add_argument("--canvas", default=None, help="WxH, default 1200x500")
        p.add_argument("--pad", type=int, default=render.PAD)
        p.add_argument("--font", default=None)
        p.add_argument("--font-size", type=int, default=render.FONT_SIZE)
        p.add_argument("--line-height", type=int, default=render.LINE_HEIGHT)

    p = sub.add_parser("render", help="render an ANSI capture file")
    common(p)
    p.add_argument("input")

    p = sub.add_parser("run", help="run a command in a pty and render it")
    common(p)
    p.add_argument("--cols", type=int, default=120)
    p.add_argument("--rows", type=int, default=40)
    p.add_argument("command", nargs=argparse.REMAINDER)

    p = sub.add_parser("tui", help="capture a full screen app through tmux")
    common(p)
    p.add_argument("--size", default="100x22")
    p.add_argument("--keys", default="", help="comma separated tmux keys")
    p.add_argument("--delay", type=float, default=0.8)
    p.add_argument("--key-delay", type=float, default=0.35)
    p.add_argument("command", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    fg = render.parse_color(args.fg) or render.FG
    bg = render.parse_color(args.bg) or render.BG
    canvas = parse_canvas(args.canvas)

    if args.mode == "render":
        with open(args.input, encoding="utf-8", errors="replace") as f:
            text = f.read()
        if canvas is None:
            canvas = render.CANVAS
    elif args.mode == "run":
        command = shlex.join(strip_dashes(args.command))
        if not command:
            parser.error("run needs a command after --")
        text = capture.run(command, cols=args.cols, rows=args.rows)
        if canvas is None:
            canvas = render.CANVAS
    else:
        command = shlex.join(strip_dashes(args.command))
        if not command:
            parser.error("tui needs a command after --")
        text = capture.tui(
            command,
            size=args.size,
            keys=args.keys,
            delay=args.delay,
            key_delay=args.key_delay,
        )
        if canvas is None:
            cols, rows = capture.parse_size(args.size)
            step = render.advance(None, args.font_size, args.font)
            canvas = (
                args.pad * 2 + round(cols * step),
                args.pad * 2 + rows * args.line_height,
            )

    rows = ansi.parse(text)
    img = render.render(
        rows,
        palette=args.palette,
        fg=fg,
        bg=bg,
        size=canvas,
        pad=args.pad,
        line_height=args.line_height,
        font_size=args.font_size,
        font=args.font,
    )
    img.save(args.output)
    print(f"wrote {args.output} ({img.width}x{img.height})")
    return 0


def parse_canvas(value):
    if not value:
        return None
    width, height = value.lower().split("x")
    return int(width), int(height)


def strip_dashes(command):
    command = list(command)
    while command and command[0] == "--":
        command.pop(0)
    return command


if __name__ == "__main__":
    sys.exit(main())
