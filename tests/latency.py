"""Measure key-to-output latency on a responsive 120x32 PTY, without a GUI."""
import argparse
import fcntl
import os
from pathlib import Path
import pty
import re
import select
import statistics
import struct
import tempfile
import termios
import time

ROOT = Path(__file__).resolve().parents[1]


def receive(fd, timeout, markers=()):
    end = time.perf_counter() + timeout
    output = bytearray()
    while time.perf_counter() < end:
        if not select.select([fd], [], [], max(0, end - time.perf_counter()))[0]:
            break
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        # Answer fzf's initial terminal probes. Ignoring them adds an artificial
        # 500 ms timeout to every new fzf process in older plugin versions.
        for probe in re.findall(rb"\x1b\[(?:6n|\?2004\$p)", chunk):
            os.write(fd, b"\x1b[1;1R" if probe == b"\x1b[6n" else b"\x1b[?2004;2$y")
        output.extend(chunk)
        if markers and all(marker in output for marker in markers):
            return
    if markers:
        raise RuntimeError(f"did not see {markers!r} in terminal output")


def run(root, tmp, samples):
    repo = tmp / "files"
    repo.mkdir()
    data = (ROOT / "tests/check.py").read_bytes() * 32
    for i in range(4):
        size = (4 if i < 2 else 255) * 1024
        (repo / f"file{i}.py").write_bytes((f"# SHOW{i}\n".encode() + data)[:size])

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(repo)
        os.environ.update(TERM="xterm-256color", HOME=str(tmp), TMPDIR=str(tmp))
        os.environ.pop("ESCDELAY", None)
        os.environ.pop("REX_PLUGIN_SSH", None)
        fcntl.ioctl(1, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 120, 0, 0))
        program = str(root / "libexec/files")
        os.execv(program, [program])

    def measure(key, *markers):
        receive(fd, 0.18)
        start = time.perf_counter()
        os.write(fd, key)
        receive(fd, 5, markers)
        return (time.perf_counter() - start) * 1000

    try:
        receive(fd, 5, [b"SHOW0"])
        for i, size in ((0, 4), (2, 255)):
            if i:
                measure(b"\x1b[B", b"SHOW1")
                measure(b"\x1b[B", b"SHOW2")
            receive(fd, 0.65)
            marker = f"SHOW{i}".encode()
            times = {"Tab": [], "Esc": [], "Move": []}
            for _ in range(samples):
                times["Tab"].append(measure(b"\t", marker, b"Esc/Tab back"))
                times["Esc"].append(measure(b"\x1b", b"Files ", marker))
            for _ in range(samples):
                times["Move"].append(measure(b"\x1b[B", f"SHOW{i+1}".encode()))
                times["Move"].append(measure(b"\x1b[A", marker))
            print(f"{size} KiB median ms", {k: round(statistics.median(v), 2)
                                          for k, v in times.items()}, flush=True)
    finally:
        os.close(fd)
        os.waitpid(pid, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=ROOT)
    parser.add_argument("--samples", type=int, default=7)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rex-latency-") as directory:
        run(args.root.resolve(), Path(directory), args.samples)
