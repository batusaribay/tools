"""Parse ANSI styled terminal text into rows of styled cells."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Style:
    fg: int | tuple[int, int, int] | None = None
    bg: int | tuple[int, int, int] | None = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    reverse: bool = False


DEFAULT = Style()


def parse(text):
    """Return a list of rows, each a list of (character, Style)."""
    rows = [[]]
    style = DEFAULT
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\x1b":
            i, style = _escape(text, i, style)
            if i < 0:
                break
            continue
        if ch == "\n":
            rows.append([])
        elif ch == "\r":
            pass
        elif ch == "\t":
            col = len(rows[-1])
            rows[-1].extend([(" ", style)] * (8 - col % 8))
        elif ch >= " ":
            rows[-1].append((ch, style))
        i += 1
    return rows


def _escape(text, i, style):
    """Consume one escape sequence, returning (next index, style)."""
    if i + 1 >= len(text):
        return -1, style
    if text[i + 1] == "[":
        j = i + 2
        while j < len(text) and not ("\x40" <= text[j] <= "\x7e"):
            j += 1
        if j >= len(text):
            return -1, style
        if text[j] == "m":
            style = apply_sgr(style, text[i + 2 : j])
        return j + 1, style
    if text[i + 1] == "]":
        j = i + 2
        while j < len(text):
            if text[j] == "\x07":
                return j + 1, style
            if text[j] == "\x1b" and j + 1 < len(text) and text[j + 1] == "\\":
                return j + 2, style
            j += 1
        return -1, style
    return i + 2, style


def apply_sgr(style, params):
    nums = [int(p) for p in params.split(";") if p != ""] or [0]
    k = 0
    while k < len(nums):
        n = nums[k]
        if n == 0:
            style = DEFAULT
        elif n == 1:
            style = replace(style, bold=True)
        elif n == 2:
            style = replace(style, dim=True)
        elif n == 3:
            style = replace(style, italic=True)
        elif n == 4:
            style = replace(style, underline=True)
        elif n == 7:
            style = replace(style, reverse=True)
        elif n == 22:
            style = replace(style, bold=False, dim=False)
        elif n == 23:
            style = replace(style, italic=False)
        elif n == 24:
            style = replace(style, underline=False)
        elif n == 27:
            style = replace(style, reverse=False)
        elif n == 39:
            style = replace(style, fg=None)
        elif n == 49:
            style = replace(style, bg=None)
        elif 30 <= n <= 37:
            style = replace(style, fg=n - 30)
        elif 90 <= n <= 97:
            style = replace(style, fg=n - 90 + 8)
        elif 40 <= n <= 47:
            style = replace(style, bg=n - 40)
        elif 100 <= n <= 107:
            style = replace(style, bg=n - 100 + 8)
        elif n in (38, 48) and k + 1 < len(nums):
            target = "fg" if n == 38 else "bg"
            if nums[k + 1] == 5 and k + 2 < len(nums):
                style = replace(style, **{target: nums[k + 2]})
                k += 2
            elif nums[k + 1] == 2 and k + 4 < len(nums):
                style = replace(
                    style, **{target: (nums[k + 2], nums[k + 3], nums[k + 4])}
                )
                k += 4
        k += 1
    return style


def plain(text):
    """Rows of text with escapes removed."""
    return ["".join(ch for ch, _ in row) for row in parse(text)]
