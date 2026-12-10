from preview import ansi, render


def colors(img):
    return {color for _, color in img.getcolors(1_000_000)}


def test_canvas_and_background():
    img = render.render(ansi.parse("hi"))
    assert img.size == (1200, 500)
    assert img.getpixel((0, 0)) == render.BG


def test_text_is_drawn():
    img = render.render(ansi.parse("M"))
    assert any(color != render.BG for _, color in img.getcolors(1_000_000))


def test_palette_is_used():
    rows = ansi.parse("\x1b[38;5;14mM")
    assert colors(render.render(rows, palette="tango")) != colors(
        render.render(rows, palette="linux")
    )


def test_bold_is_bright():
    tango = render.resolve_fg(ansi.Style(fg=6, bold=True), render.palettes.PALETTES["tango"], render.FG)
    assert tango == (0x34, 0xE2, 0xE2)


def test_dim_value():
    assert render.dim((216, 216, 216)) == (135, 135, 135)


def test_background_override():
    img = render.render(ansi.parse("M"), bg=(0, 0, 0))
    assert img.getpixel((0, 0)) == (0, 0, 0)


def test_parse_color():
    assert render.parse_color("#0c0c0c") == (12, 12, 12)
    assert render.parse_color("d8d8d8") == (216, 216, 216)
