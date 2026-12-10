"""Capture terminal output: a pty for commands, tmux for full screen apps."""

import fcntl
import os
import pty
import select
import struct
import subprocess
import termios
import time


def run(command, cols=120, rows=40, timeout=15.0):
    """Run a command in a pty and return its output with a styled prompt."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    env = os.environ.copy()
    env.update(
        TERM="xterm-256color",
        NO_PAGER="1",
        PAGER="cat",
        COLUMNS=str(cols),
        LINES=str(rows),
    )
    proc = subprocess.Popen(
        ["/bin/sh", "-c", command],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        start_new_session=True,
        close_fds=True,
    )
    os.close(slave)

    out = bytearray()
    start = time.time()
    while time.time() - start < timeout:
        ready, _, _ = select.select([master], [], [], 0.1)
        if ready:
            try:
                data = os.read(master, 65536)
            except OSError:
                break
            if not data:
                break
            out.extend(data)
        elif proc.poll() is not None:
            break
    if proc.poll() is None:
        proc.terminate()
    try:
        os.close(master)
    except OSError:
        pass

    prompt = f"\x1b[92m$\x1b[0m {command}\n"
    return prompt + out.decode("utf-8", "replace")


def parse_size(size):
    cols, rows = size.lower().split("x")
    return int(cols), int(rows)


def tui(command, size="100x22", keys="", delay=0.8, key_delay=0.35):
    """Run a full screen app in tmux, press keys, and capture the screen."""
    cols, rows = parse_size(size)
    session = f"preview-{os.getpid()}"
    subprocess.run(
        ["tmux", "kill-session", "-t", session], capture_output=True
    )
    subprocess.run(
        [
            "tmux",
            "new-session",
            "-d",
            "-s",
            session,
            "-x",
            str(cols),
            "-y",
            str(rows),
            "sh",
            "-c",
            command,
        ],
        check=True,
    )
    try:
        time.sleep(delay)
        for key in (k.strip() for k in keys.split(",") if k.strip()):
            subprocess.run(
                ["tmux", "send-keys", "-t", session, key], capture_output=True
            )
            time.sleep(key_delay)
        return subprocess.run(
            ["tmux", "capture-pane", "-t", session, "-p", "-e"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    finally:
        subprocess.run(
            ["tmux", "kill-session", "-t", session], capture_output=True
        )
