"""Measure preview latency on a responsive 120x32 PTY, without GUI rendering."""
import argparse
import fcntl
import math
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


def receive(fd, timeout, markers=(), total=None):
    """Time the first matching screen text and the final fzf line counter separately."""
    start = time.perf_counter()
    end = start + timeout
    output = bytearray()
    first = None
    while time.perf_counter() < end:
        if not select.select([fd], [], [], max(0, end - time.perf_counter()))[0]:
            break
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        # Answer fzf's terminal probes. Ignoring them adds a 500 ms timeout.
        for probe in re.findall(rb"\x1b\[(?:6n|\?2004\$p)", chunk):
            os.write(fd, b"\x1b[1;1R" if probe == b"\x1b[6n" else b"\x1b[?2004;2$y")
        output.extend(chunk)
        if markers and all(marker in output for marker in markers):
            elapsed = (time.perf_counter() - start) * 1000
            if first is None:
                first = elapsed
            # Disregard counters left by the previous item before our marker.
            if total is None or output.find(total, output.index(markers[0])) >= 0:
                return first, elapsed
    if markers:
        raise RuntimeError(f"missing {markers!r} or final count {total!r} in terminal output")


def report(size, timings):
    for operation, times in timings.items():
        p95 = sorted(times)[math.ceil(.95 * len(times)) - 1]
        print(f"{size:3d} KiB {operation:14s} n={len(times):2d} "
              f"median={statistics.median(times):6.2f} ms  P95={p95:6.2f} ms", flush=True)


def run(root, tmp, samples):
    repo = tmp / "files"
    repo.mkdir()
    source = (ROOT / "tests/check.py").read_bytes() * 32
    fixtures = {}
    for size in (4, 255):
        fixtures[size] = []
        for i in range(samples + 1):
            marker = f"SHOW{size:03d}_{i:04d}".encode()
            data = (b"# " + marker + b"\n" + source)[:size * 1024 - 1] + b"\n"
            (repo / f"file{size:03d}_{i:04d}.py").write_bytes(data)
            fixtures[size].append((marker, b"1/%d" % data.count(b"\n")))

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(repo)
        os.environ.update(TERM="xterm-256color", HOME=str(tmp), TMPDIR=str(tmp))
        os.environ.pop("ESCDELAY", None)
        os.environ.pop("REX_PLUGIN_SSH", None)
        fcntl.ioctl(1, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 120, 0, 0))
        program = str(root / "libexec/files")
        os.execv(program, [program])

    def measure(key, *markers, total=None):
        receive(fd, 0.08)
        os.write(fd, key)
        return receive(fd, 5, markers, total)

    try:
        for size, items in fixtures.items():
            marker, total = items[0]
            if size == 4:
                receive(fd, 5, [marker], total)
            else:
                measure(b"\x1b[B", marker, total=total)
            times = {key: [] for key in ("Tab", "Esc", "First frame", "Complete", "Revisit")}
            for _ in range(samples):
                times["Tab"].append(measure(b"\t", marker, b"Esc/Tab back")[0])
                times["Esc"].append(measure(b"\x1b", b"Files ", marker)[0])
            for (previous, prior_count), (marker, total) in zip(items, items[1:]):
                first, complete = measure(b"\x1b[B", marker, total=total)
                times["First frame"].append(first)
                times["Complete"].append(complete)
                times["Revisit"].append(measure(b"\x1b[A", previous, total=prior_count)[1])
                measure(b"\x1b[B", marker, total=total)
            report(size, times)
    finally:
        os.close(fd)
        os.waitpid(pid, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=ROOT)
    parser.add_argument("--samples", type=int, default=10)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    with tempfile.TemporaryDirectory(prefix="rex-latency-") as directory:
        run(args.root.resolve(), Path(directory), args.samples)
