# tools

Shared Rust crates and Python packages

## Crates

- `output`: output modes for rendered text. Paged output through `$PAGER` (less
  by default) whenever stdout is a terminal, plain stdout when piped, and slow
  printing at 1200 characters per minute. `NO_PAGER` disables paging, and less
  quits on its own when the text fits one screen.
- `speak`: local text-to-speech through Piper, with raw audio streamed to the
  system player.
- `theme`: semantic ANSI roles (heading, accent, muted, success, error) painted
  only when stdout is a terminal. No environment variables.

## Preview

`preview/` is a Python package that renders terminal output to a PNG preview in
the same 1200x500 style as the images in my other projects.

```bash
pip install "git+https://github.com/batusaribay/tools#subdirectory=preview"
preview run -o preview.png -- dictionary serendipity
preview tui -o preview.png --size 100x22 --keys C-End -- text-editor notes.md
```

It takes the six palettes GNOME Terminal ships (`gnome`, `tango`, `linux`,
`xterm`, `rxvt`, `solarized`) and keeps the background and text color fixed
unless `--bg` and `--fg` are given. See [`preview/README.md`](preview/README.md)
for the defaults and options.

## Usage

The crates are not published. Depend on them through Git:

```toml
output = { git = "https://github.com/batusaribay/tools" }
speak = { git = "https://github.com/batusaribay/tools" }
```

```rust
output::write(&text, output::Mode::Pager)?;
speak::say(&text)?;
```

Cargo finds each package by name inside the workspace.

## Speech setup

`speak` needs Piper 1.9 or newer, an English voice, and a player (`pw-play` or
`aplay`). It runs in the foreground, so Ctrl-C stops the voice.

Install Piper with `pipx install piper-tts` or `uv tool install piper-tts`, then
download the default voice to the shared data directory:

```bash
mkdir -p ~/.local/share/speak/voices
cd ~/.local/share/speak/voices
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx.json
```

To use another model, set its path in `~/.config/speak/config.toml`:

```toml
voice = "~/.local/share/speak/voices/en_GB-alba-medium.onnx"
```

Missing Piper, a missing voice, and a missing player each return an error with
the missing piece.

## License

This project is licensed under the [MIT License](LICENSE).
