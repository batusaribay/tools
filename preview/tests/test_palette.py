from preview import palette


def test_all_palettes_have_sixteen_colors():
    for name, colors in palette.PALETTES.items():
        assert len(colors) == 16, name


def test_tango_bright_cyan():
    assert palette.resolve("tango")[14] == (0x34, 0xE2, 0xE2)


def test_console_alias():
    assert palette.resolve("console") == palette.PALETTES["linux"]


def test_color256_cube():
    assert palette.color256(16, palette.PALETTES["tango"]) == (0, 0, 0)
    assert palette.color256(196, palette.PALETTES["tango"]) == (255, 0, 0)


def test_unknown_palette():
    try:
        palette.resolve("nope")
    except ValueError as e:
        assert "unknown palette" in str(e)
    else:
        raise AssertionError("expected ValueError")
