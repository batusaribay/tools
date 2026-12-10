from preview import ansi


def test_plain_text():
    assert ansi.plain("one\ntwo") == ["one", "two"]


def test_bright_green_prompt():
    rows = ansi.parse("\x1b[92m$\x1b[0m echo")
    assert rows[0][0] == ("$", ansi.Style(fg=10))
    assert rows[0][1] == (" ", ansi.Style())


def test_indexed_color():
    rows = ansi.parse("\x1b[38;5;14mX\x1b[0m")
    assert rows[0][0][1].fg == 14


def test_truecolor():
    rows = ansi.parse("\x1b[38;2;1;2;3mX")
    assert rows[0][0][1].fg == (1, 2, 3)


def test_attributes():
    style = ansi.apply_sgr(ansi.DEFAULT, "1;2;3;4;7")
    assert style.bold and style.dim and style.italic
    assert style.underline and style.reverse


def test_reset_clears_style():
    style = ansi.apply_sgr(ansi.Style(fg=1, bold=True), "0")
    assert style == ansi.Style()


def test_osc_is_skipped():
    assert ansi.plain("\x1b]52;c;Zm9v\x07text") == ["text"]


def test_tab_expands_to_eight():
    assert ansi.plain("a\tb") == ["a       b"]
